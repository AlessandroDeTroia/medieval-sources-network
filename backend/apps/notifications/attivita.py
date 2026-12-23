"""Attività in corso (REQ-UI-29): ogni lavoro in coda si registra da sé, dalla messa in coda alla fine.

I segnali di Celery coprono tutti i lavori, anche quelli che partono di notte senza nessuno davanti:
- ``before_task_publish``: messo in coda (solo con un broker vero; in esecuzione immediata non scatta);
- ``task_prerun``: iniziato (crea la voce se manca);
- ``task_success`` e ``task_failure``: finito, con un riassunto dell'esito o il messaggio d'errore.

Chi ha avviato il lavoro dall'interfaccia si registra con :func:`avviata_da` subito dopo la messa in coda.
Un lavoro «in corso» da più di ``ORE_SENZA_NOTIZIE`` ore probabilmente si è interrotto (riavvio del worker):
l'elenco lo dice, invece di mostrarlo per sempre come in corso.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import json
from datetime import timedelta

from celery.signals import before_task_publish, task_failure, task_prerun, task_success
from django.utils import timezone

from apps.notifications.models import Attivita

ORE_SENZA_NOTIZIE = 6
S = Attivita.Stato


def _edizione(eid):
    from apps.sources.models import Edizione
    ed = Edizione.objects.filter(pk=eid).first()
    return ed.titolo if ed else f"edizione {eid}"


def _fonte(sid):
    from apps.sources.models import Source
    s = Source.objects.filter(pk=sid).first()
    return s.title if s else f"fonte {sid}"


def _fonte_slug(slug):
    from apps.sources.models import Source
    s = Source.objects.filter(slug=slug).first()
    return s.title if s else slug


def _arricchimento(lid):
    from apps.prosopography.models import Arricchimento
    a = Arricchimento.objects.filter(pk=lid).first()
    return getattr(a, "modulo", "") or f"lavoro {lid}"


#: nome del lavoro → (tipo, titolo dagli argomenti, oggetto, collegamento)
DESCRIZIONI = {
    "apps.sources.tasks.importa_edizione_dal_portale": (
        "importazione", lambda a: f"Importazione di «{_edizione(a[0])}»", lambda a: f"edizione:{a[0]}",
        "/amministrazione?scheda=edizioni"),
    "apps.sources.tasks.import_source_version": (
        "importazione", lambda a: f"Importazione di una versione di «{_fonte(a[0])}»", lambda a: f"fonte:{a[0]}", "/fonti"),
    "apps.sources.tasks.aggiorna_catalogo_dei_portali": (
        "catalogo", lambda a: "Aggiornamento del catalogo dei portali", lambda a: "catalogo", "/amministrazione?scheda=edizioni"),
    "apps.sources.tasks.aggiornamento_notturno_fonti": (
        "aggiornamento notturno", lambda a: "Aggiornamento notturno: catalogo ed edizioni seguite", lambda a: "catalogo",
        "/amministrazione?scheda=edizioni"),
    "apps.sources.tasks.elimina_fonti": (
        "eliminazione", lambda a: (f"Eliminazione di «{_fonte(a[0][0])}»" if len(a[0]) == 1
                                   else f"Eliminazione di {len(a[0])} fonti"),
        lambda a: f"gruppo:{a[2]}" if len(a) > 2 and a[2] else f"fonte:{a[0][0]}", "/fonti"),
    "apps.sources.tasks.aggiorna_riferimenti_dei_passi": (
        "riferimenti", lambda a: (f"Riferimenti DTS dei passi di «{_fonte_slug(a[0])}»" if a and a[0]
                                  else "Riferimenti DTS dei passi delle fonti di Textor"),
        lambda a: f"riferimenti:{a[0] if a and a[0] else 'tutte'}", "/amministrazione?scheda=textor"),
    "apps.quality.tasks.decidi_selezione": (
        "decisioni", lambda a: f"Decisione «{a[1]}» su {len(a[0])} anomalie", lambda a: "decisioni", "/revisione"),
    "apps.quality.tasks.run_checks": (
        "controlli", lambda a: "Controlli su tutta la base", lambda a: "controlli", "/revisione"),
    "apps.quality.tasks.portal_checks_after_import": (
        "controlli", lambda a: "Controlli sull'intera base dopo un'importazione (lavoro rimasto in coda)",
        lambda a: "controlli", "/revisione"),
    "apps.prosopography.tasks.esegui_arricchimento": (
        "arricchimento", lambda a: f"Arricchimento: {_arricchimento(a[0])}", lambda a: f"arricchimento:{a[0]}",
        "/amministrazione?scheda=arricchimenti"),
    "apps.prosopography.tasks.pulizia_notturna_schede": (
        "pulizia", lambda a: "Pulizia notturna delle schede senza menzioni", lambda a: "schede", "/schede"),
    "apps.networks.tasks.compute_network": (
        "rete", lambda a: "Calcolo di una rete", lambda a: f"specifica:{a[0]}", "/esplora"),
    "apps.networks.tasks.scalda_esplorazione": (
        "rete", lambda a: "Preparazione dell'esplorazione di partenza", lambda a: "esplora", "/esplora"),
    "apps.networks.tasks.verify_network": (
        "rete", lambda a: "Verifica di robustezza di una rete", lambda a: f"rete:{a[0]}", "/esplora"),
}


def descrivi(compito: str, args) -> dict:
    tipo, titolo, oggetto, collegamento = DESCRIZIONI.get(
        compito, ("altro", lambda a: compito.rsplit(".", 1)[-1].replace("_", " "), lambda a: "", ""))
    args = list(args or [])
    try:
        return {"tipo": tipo, "titolo": titolo(args)[:300], "oggetto": oggetto(args)[:100], "collegamento": collegamento}
    except Exception:                                      # argomenti inattesi: il titolo generico basta
        return {"tipo": tipo, "titolo": compito.rsplit(".", 1)[-1].replace("_", " ")[:300], "oggetto": "",
                "collegamento": collegamento}


#: oggetto → parametro che, nella sezione del collegamento, indica la riga da mostrare
RIGHE = {
    "arricchimento": ("/amministrazione?scheda=arricchimenti", "lavoro"),
    "edizione": ("/amministrazione?scheda=edizioni", "edizione"),
}


def alla_riga(collegamento: str, oggetto: str) -> str:
    """Il collegamento alla riga dell'oggetto («arricchimento:7»), non solo alla sua sezione.

    Si calcola quando si legge, così vale anche per le attività e le notifiche registrate prima."""
    if collegamento == "/":          # Fonti e corpus, prima che la pagina iniziale presentasse il progetto (REQ-UI-49)
        return "/fonti"
    nome, _, numero = (oggetto or "").partition(":")
    sezione, parametro = RIGHE.get(nome, ("", ""))
    return f"{collegamento}&{parametro}={numero}" if sezione and collegamento == sezione and numero.isdigit() else collegamento


def riassumi(compito: str, risultato) -> str:
    """L'esito in una frase, dove lo si sa dire; altrimenti il risultato com'è, accorciato."""
    if isinstance(risultato, dict) and risultato.get("stato") == "interrotto":
        return ("Interrotto da un amministratore: le modifiche sono state annullate" if compito.endswith("esegui_arricchimento")
                else "Interrotta da un amministratore: le modifiche sono state annullate")
    if compito.endswith(("importa_edizione_dal_portale", "import_source_version")) and isinstance(risultato, dict):
        frase = (f"Nuova versione {risultato.get('versione')}" if risultato.get("nuova")
                 else f"Nessuna novità: il contenuto coincide con la versione {risultato.get('versione')}")
        return frase + _controlli(risultato)
    if compito.endswith("aggiornamento_notturno_fonti") and isinstance(risultato, dict):
        nuove = sum(1 for e in risultato.get("edizioni", []) if isinstance(e, dict) and e.get("nuova"))
        errori = sum(1 for e in risultato.get("edizioni", []) if isinstance(e, dict) and e.get("errore"))
        return (f"{len(risultato.get('edizioni', []))} edizioni seguite: {nuove} con novità, {errori} con errori"
                + _controlli(risultato))
    if compito.endswith("aggiorna_catalogo_dei_portali") and isinstance(risultato, dict):
        return " · ".join(f"{p}: non aggiornato, {x['errore']}" if x.get("errore") else
                          f"{p}: {x.get('edizioni')} edizioni, {x.get('nuove')} nuove, {x.get('cambiate')} cambiate"
                          for p, x in risultato.items() if isinstance(x, dict))
    if compito.endswith("esegui_arricchimento") and isinstance(risultato, dict):
        return str(risultato.get("errore") or risultato.get("esito") or risultato.get("stato") or "")[:500]
    if compito.endswith("aggiorna_riferimenti_dei_passi") and isinstance(risultato, dict):
        frase = f"{risultato.get('passi_aggiornati', 0)} passi con il riferimento"
        if risultato.get("passi_diversi"):
            frase += (f"; {risultato['passi_diversi']} passi con un testo diverso dall'originale: la versione va "
                      "rielaborata (rielabora_versione)")
        if risultato.get("versioni_illeggibili"):
            frase += f"; {risultato['versioni_illeggibili']} originali illeggibili"
        return frase
    if compito.endswith("decidi_selezione") and isinstance(risultato, dict):
        return f"{risultato.get('fatte')} anomalie decise, {risultato.get('saltate')} saltate"
    if compito.endswith("elimina_fonti") and isinstance(risultato, dict):
        return (f"{risultato.get('fonti')} fonti, {risultato.get('versioni')} versioni, {risultato.get('documenti')} documenti; "
                f"{risultato.get('schede_eliminate')} schede eliminate, {risultato.get('schede_conservate')} conservate")
    if compito.endswith("pulizia_notturna_schede") and isinstance(risultato, dict):
        if risultato.get("saltata"):
            return f"Non fatta: {risultato['saltata']}"
        return (f"{risultato.get('eliminate')} schede eliminate, {risultato.get('conservate')} senza menzioni conservate"
                + _controlli(risultato))
    if risultato is None:
        return ""
    return json.dumps(risultato, ensure_ascii=False, default=str)[:500]


def _controlli(risultato: dict) -> str:
    c = risultato.get("controlli")
    if c is None:
        return ""
    return f" · controlli sull'intera base {c}" if isinstance(c, str) else " · controlli sull'intera base fatti"


def _voce(task_id: str, compito: str, args) -> Attivita:
    a = Attivita.objects.filter(task_id=task_id).first() if task_id else None
    return a or Attivita(task_id=task_id or "", compito=compito, **descrivi(compito, args))


@before_task_publish.connect
def _in_coda(sender=None, headers=None, body=None, **kw):
    headers = headers or {}
    tid = headers.get("id")
    if not tid or Attivita.objects.filter(task_id=tid).exists():
        return
    args = body[0] if isinstance(body, (list, tuple)) and body else ()
    _voce(tid, sender or headers.get("task", ""), args).save()


@task_prerun.connect
def _iniziata(task_id=None, task=None, args=None, **kw):
    a = _voce(task_id, task.name, args)
    a.stato, a.iniziata_il = S.IN_CORSO, timezone.now()
    a.save()


@task_success.connect
def _finita(sender=None, result=None, **kw):
    tid = sender.request.id if sender is not None else None
    a = Attivita.objects.filter(task_id=tid).first() if tid else None
    if a:
        interrotta = isinstance(result, dict) and result.get("stato") == "interrotto"
        a.stato, a.finita_il, a.esito = (S.INTERROTTA if interrotta else S.FINITA), timezone.now(), riassumi(a.compito, result)
        a.save(update_fields=["stato", "finita_il", "esito"])


@task_failure.connect
def _errore(sender=None, task_id=None, exception=None, args=None, **kw):
    a = _voce(task_id, getattr(sender, "name", ""), args)
    a.stato, a.finita_il, a.esito = S.ERRORE, timezone.now(), f"{type(exception).__name__}: {exception}"[:1000]
    a.save()


def avviata_da(task_id: str, user) -> None:
    """Chi ha messo il lavoro in coda dall'interfaccia."""
    if task_id and getattr(user, "is_authenticated", False):
        Attivita.objects.filter(task_id=task_id).update(avviata_da=user)


def senza_notizie(a: Attivita, adesso=None) -> bool:
    adesso = adesso or timezone.now()
    inizio = a.iniziata_il or a.creata_il
    return a.stato in (S.IN_CODA, S.IN_CORSO) and inizio < adesso - timedelta(hours=ORE_SENZA_NOTIZIE)
