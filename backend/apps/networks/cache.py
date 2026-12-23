"""Cache delle esplorazioni (REQ-NF-06).

Una stessa esplorazione (ambito, filtri, vista, versioni in uso) dà sempre lo stesso risultato finché i dati non
cambiano: lo si conserva nella cache (Valkey in produzione) e lo si ricalcola solo quando serve. Ogni modifica a
schede, identificativi, fonti, versioni, documenti e menzioni fa salire una **generazione** comune che entra nella chiave: i risultati di
prima non si leggono più e scadono da soli. Le decisioni personali entrano nella chiave con l'impronta della vista.

Le schede hanno due accorgimenti in più, perché durante un'importazione o una rilettura non si debba ricalcolare tutto a
ogni richiesta (REQ-NF-20): le menzioni contate per versione dipendono solo da quella versione, e un lavoro (un compito
della coda o un comando) prepara lui l'elenco nuovo e solo dopo lo mette al posto di quello di prima, al più ogni
``PAUSA`` secondi e comunque quando finisce. Chi legge intanto trova pronto quello di prima. Ciò che cambia una persona
dal portale si vede sempre subito.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import hashlib
import json
import logging
import sys
import threading
import time
from pathlib import Path
from uuid import uuid4

from django.core.cache import cache
from django.db import transaction
from django.db.models.signals import post_delete, post_save

log = logging.getLogger(__name__)

DURATA = 6 * 3600
CHIAVE_GENERAZIONE = "esplora:generazione"
#: le schede (tipi «schede-…») hanno una generazione loro: dipendono da meno dati, e una relazione decisa o un dato letto
#: da Wikidata non deve far ricontare tutte le menzioni a chi apre l'elenco
CHIAVE_SCHEDE = "schede:generazione"
SENZA_EFFETTO_SULLE_SCHEDE = ("Factoid", "DatoEsterno", "Concordanza", "OpzioniModulo")
#: le menzioni contate per versione (schede.conti): una generazione di tutte e una per ciascuna
CHIAVE_MENZIONI = "menzioni:generazione"
#: per quanti secondi le scritture di un lavoro si raccolgono in un solo ricalcolo delle schede
PAUSA = 30
#: dopo quanti secondi senza aggiornamenti chi legge smette di aspettare che il lavoro lo faccia (è finito o interrotto)
SILENZIO = 120
_IN_PAUSA, _IN_SOSPESO, _RECENTE = "schede:pausa", "schede:in-sospeso", "schede:recente"
#: le generazioni che questo processo ha già alzato nella transazione aperta e che non ha più letto da allora
_locale = threading.local()


def di_versione(versione: int) -> str:
    return f"menzioni:versione:{versione}"


def _alzate() -> set[str]:
    if not hasattr(_locale, "alzate"):
        _locale.alzate = set()
    return _locale.alzate


def generazione(quale: str = CHIAVE_GENERAZIONE) -> int:
    _alzate().discard(quale)
    if quale == CHIAVE_SCHEDE:
        if (prossima := getattr(_locale, "prossima", None)) is not None:
            return prossima
        letti = cache.get_many([quale, _IN_SOSPESO, _RECENTE])
        if _IN_SOSPESO in letti and _RECENTE not in letti and cache.delete(_IN_SOSPESO):
            _incrementa(quale)
            letti = {}
        g = letti.get(quale) or cache.get(quale)
    else:
        g = cache.get(quale)
    if g is None:
        cache.add(quale, 1, None)
        g = cache.get(quale) or 1
    return int(g)


def generazioni(quali: list[str]) -> dict[str, int]:
    """Più generazioni in una lettura sola; quella che manca vale zero."""
    _alzate().difference_update(quali)
    trovate = cache.get_many(quali)
    return {k: int(trovate.get(k, 0)) for k in quali}


def invalida(sender=None, instance=None, origin=None, versioni=None, **_kw) -> None:
    """Fa salire la generazione. La chiamano i segnali e, a mano, chi scrive in blocco (bulk_create non li manda):
    con ``versioni`` dice di quali sono cambiate le menzioni (nessuna: ``()``), altrimenti si ricontano tutte.

    Dentro una transazione sale anche al commit: chi legge nel frattempo vede ancora i dati di prima e potrebbe
    metterli in cache con la generazione nuova. Finché chi scrive non rilegge, altre scritture della stessa
    transazione non aggiungono nulla: un'importazione di diecimila schede la alza due volte, non ventimila."""
    nome = getattr(sender, "__name__", "")
    quali = [CHIAVE_GENERAZIONE]
    if nome not in SENZA_EFFETTO_SULLE_SCHEDE:             # prima le menzioni, poi le schede che le leggono
        quali += [*_menzioni_toccate(nome, instance, origin, versioni), CHIAVE_SCHEDE]
    if not _in_transazione():
        _sali(quali)
        return
    connessione = transaction.get_connection()
    alzate = _alzate()
    if not _transazione_nota():                            # la prima scrittura: ciò che resta è di un'altra, chiusa
        alzate.clear()
        _locale.privata = None
    _sali([k for k in quali if k not in alzate])
    alzate.update(quali)
    in_coda = connessione.run_on_commit[-1] if connessione.run_on_commit else None
    if in_coda and isinstance(in_coda[1], _AlCommit) and in_coda[0] == set(connessione.savepoint_ids):
        in_coda[1].aggiungi(quali)
    else:
        transaction.on_commit(_AlCommit(quali))


def _transazione_nota() -> bool:
    """Nella transazione aperta si è già scritto: Django toglie i richiami quando si conferma o si annulla."""
    return any(isinstance(x[1], _AlCommit) for x in transaction.get_connection().run_on_commit)


class _AlCommit:
    """Le generazioni da alzare quando la transazione si conferma, ciascuna una volta e nell'ordine giusto."""

    def __init__(self, quali: list[str]):
        self.quali = dict.fromkeys(quali)

    def aggiungi(self, quali: list[str]) -> None:
        self.quali.update(dict.fromkeys(quali))

    def __call__(self) -> None:
        _sali(sorted(self.quali, key=lambda k: k == CHIAVE_SCHEDE))


def _menzioni_toccate(nome: str, instance, origin, versioni) -> list[str]:
    """Le generazioni delle menzioni che un cambiamento fa salire: quella delle versioni toccate, o quella di tutte."""
    if versioni is not None:
        return [di_versione(v) for v in versioni]
    if nome == "Document":
        return [di_versione(instance.version_id)]
    if nome == "Mention":
        modello = getattr(origin, "model", type(origin)).__name__ if origin is not None else ""
        if modello in ("Document", "SourceVersion", "Source"):   # lo dice già ogni documento eliminato
            return []
        if modello in ("", "Mention") and not hasattr(origin, "model"):
            from apps.sources.models import Segment
            v = Segment.objects.filter(pk=instance.segment_id).values_list("document__version_id", flat=True).first()
            return [di_versione(v)] if v else [CHIAVE_MENZIONI]
        return [CHIAVE_MENZIONI]
    return [] if nome else [CHIAVE_MENZIONI]


def _sali(quali: list[str]) -> None:
    for k in quali:
        if k != CHIAVE_SCHEDE or not (_in_un_lavoro() or getattr(_locale, "privata", None)):
            _incrementa(k)
        elif _in_transazione():
            # gli altri non vedono ancora nulla: si aggiorna al commit. Chi scrive, se rilegge, ha conti solo suoi
            _locale.privata = uuid4().hex
        elif cache.add(_IN_PAUSA, 1, PAUSA):
            _prepara_e_alza()
        else:
            cache.set(_IN_SOSPESO, 1, None)


def _in_transazione() -> bool:
    return transaction.get_connection().in_atomic_block


def _incrementa(k: str) -> None:
    try:
        cache.incr(k)
    except ValueError:                                # chiave assente (cache svuotata): si ricomincia
        cache.set(k, 2, None)


def _in_un_lavoro() -> bool:
    """Si sta eseguendo un compito della coda (non uno eseguito sul posto, come nel collaudo) o un comando."""
    from celery import current_task
    if current_task:
        return not current_task.request.is_eager
    return (Path(sys.argv[0]).name == "manage.py" and len(sys.argv) > 1
            and sys.argv[1] not in ("runserver", "shell", "test"))


def _prepara_e_alza() -> None:
    """Calcola l'elenco delle schede per la generazione che viene, poi la fa salire: chi legge non aspetta il calcolo."""
    from apps.prosopography.schede import scalda
    cache.delete(_IN_SOSPESO)                         # prima di leggere: ciò che si scrive da ora resta da vedere
    cache.set(_RECENTE, 1, SILENZIO)
    prossima = generazione(CHIAVE_SCHEDE) + 1
    _locale.prossima = prossima
    try:
        scalda()
    except Exception:                                 # il lavoro non si ferma per questo: calcolerà chi legge
        log.exception("elenco delle schede non preparato")
    finally:
        _locale.prossima = None
        _incrementa(CHIAVE_SCHEDE)


def chiudi_sospesi() -> None:
    """Alla fine di un lavoro: ciò che ha scritto durante la pausa si vede subito."""
    if cache.get(_IN_SOSPESO) is not None and not _in_transazione():
        _prepara_e_alza()


def chiave(tipo: str, dati: dict) -> str:
    testo = json.dumps(dati, sort_keys=True, default=str)
    g: int | str
    if tipo.startswith("schede-"):
        privata = getattr(_locale, "privata", None)
        if privata and not (_in_transazione() and _transazione_nota()):      # quella transazione è finita
            privata = _locale.privata = None
        g = privata or generazione(CHIAVE_SCHEDE)
        _alzate().discard(CHIAVE_SCHEDE)
    else:
        g = generazione()
    return f"esplora:{tipo}:{g}:{hashlib.sha256(testo.encode()).hexdigest()}"


def memorizza(tipo: str, dati: dict, calcola, una_volta: float = 0):
    """Il risultato in cache per ``dati``, calcolato con ``calcola()`` se manca; dice anche se veniva dalla cache.

    Con ``una_volta`` (secondi), se un'altra richiesta sta già facendo lo stesso calcolo la si aspetta fino a quel tempo
    invece di rifarlo: serve quando la pagina chiede insieme due cose che partono dallo stesso conto. Scaduto il tempo,
    o se l'altra non è riuscita, si calcola da sé."""
    k = chiave(tipo, dati)
    valore = cache.get(k)
    if valore is not None:
        return valore, True
    turno = f"{k}:in-corso"
    mio = not una_volta or cache.add(turno, 1, una_volta)
    if not mio:
        fine = time.monotonic() + una_volta
        while time.monotonic() < fine and cache.get(turno) is not None:
            time.sleep(0.05)
        valore = cache.get(k)
        if valore is not None:
            return valore, True
    try:
        valore = calcola()
        cache.set(k, valore, DURATA)
    finally:
        if una_volta and mio:
            cache.delete(turno)
    return valore, False


def collega() -> None:
    from apps.factoids.models import Factoid, Mention
    from apps.prosopography.models import DatoEsterno, Entity, ExternalId, OpzioniModulo
    from apps.sources.models import Concordanza, Document, Source, SourceVersion
    # gli identificativi contano per la faccetta «identificata» delle Schede, le date dei documenti per gli anni,
    # relazioni e parentele esterne per la valutazione a più livelli, le concordanze per gli atti contati una volta,
    # le opzioni per l'ordine degli archivi esterni (REQ-ARR-35)
    for modello in (Entity, ExternalId, Source, SourceVersion, Document, Mention, Factoid, DatoEsterno, Concordanza,
                    OpzioniModulo):
        post_save.connect(invalida, sender=modello, dispatch_uid=f"esplora-{modello.__name__}-salva")
        post_delete.connect(invalida, sender=modello, dispatch_uid=f"esplora-{modello.__name__}-elimina")
