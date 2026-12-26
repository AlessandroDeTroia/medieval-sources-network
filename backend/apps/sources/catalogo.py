"""Catalogo delle edizioni dei portali e importazione direttamente dal portale.

- `aggiorna_catalogo` legge gli elenchi dei portali e aggiorna le `Edizione`: nuove, cambiate, non più elencate.
  Un elenco che perde di colpo più di metà delle edizioni note si rifiuta: di solito è parziale.
- `importa_edizione` scarica un'edizione e la importa come versione della sua fonte. Se il contenuto non è
  cambiato (stessa impronta) non nasce una versione nuova: l'esito lo dice. Se però è cambiato l'indice dei luoghi
  o delle persone, in un modo che tocca l'edizione, la versione si rilegge con quello nuovo (REQ-CON-15).
- `aggiorna_seguite` ripete l'importazione per le edizioni con «segui» attivo (ogni notte, con Celery beat).
- `aggiorna_importate` la ripete per tutte le edizioni già importate, a richiesta.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import logging
import tempfile
from pathlib import Path

from django.db import transaction
from django.utils import timezone

from rfm.connectors.mezzogiorno import usa_autorita
from rfm.portali import PORTALI, ErrorePortale, Fetch, VoceCatalogo, http_fetch

from .models import Edizione, Source, SourceVersion
from .services import aggiorna_indici, import_version

log = logging.getLogger(__name__)

NOME_PORTALE = {"textor": "Textor", "mezzogiorno-medievale": "Mezzogiorno medievale", "openmgh": "openMGH"}
CAMPI = ("titolo", "url", "gruppo", "curatori", "periodo", "consistenza", "doi", "dimensione", "note", "tipo")
MINIMO_PER_IL_CONFRONTO = 10     # sotto, una riga tolta pesa troppo per dire che l'elenco è parziale


def _fonte_esistente(ed: Edizione) -> Source | None:
    """La fonte già presente per l'edizione: stesso indirizzo nel portale, oppure lo slug convenzionale."""
    return (Source.objects.filter(connector=ed.portale, portal_url=ed.url).first()
            or Source.objects.filter(connector=ed.portale, slug=ed.slug_fonte).first())


def _collega_fonti(portale: str, edizioni: list[Edizione]) -> list[Edizione]:
    """Come `_fonte_esistente`, per un intero elenco e con una sola lettura; restituisce le edizioni collegate."""
    per_url, per_slug = {}, {}
    for f in Source.objects.filter(connector=portale).order_by("pk"):
        per_slug[f.slug] = f
        if f.portal_url:
            per_url.setdefault(f.portal_url, f)
    collegate = []
    for ed in edizioni:
        if ed.fonte_id is None and (fonte := per_url.get(ed.url) or per_slug.get(ed.slug_fonte)):
            ed.fonte = fonte
            collegate.append(ed)
    return collegate


@transaction.atomic
def aggiorna_catalogo(portali: list[str] | None = None, fetch: Fetch | None = None, adesso=None,
                      anche_se_ridotto: bool = False) -> dict:
    """Senza ``portali`` li legge tutti: uno che non risponde resta com'era, con ``{"errore": …}`` nel riepilogo, e non
    ferma gli altri. Se non ne risponde nessuno, o se il portale è stato chiesto per nome, l'errore si solleva.

    Un elenco senza più di metà delle edizioni note vale come un errore, salvo ``anche_se_ridotto``: segnarle «non più
    elencate» ne fermerebbe l'aggiornamento."""
    adesso, fetch = adesso or timezone.now(), fetch or http_fetch
    riepilogo, errori = {}, []
    for nome in portali or list(PORTALI):
        note = {ed.codice: ed for ed in Edizione.objects.filter(portale=nome).select_related("fonte")}
        try:
            voci = {v.codice: v for v in PORTALI[nome].catalogo(fetch)}
            presenti = [ed for ed in note.values() if ed.presente]
            mancanti = [ed.pk for ed in presenti if ed.codice not in voci]
            if len(presenti) >= MINIMO_PER_IL_CONFRONTO and 2 * len(mancanti) > len(presenti) and not anche_se_ridotto:
                raise ErrorePortale(f"{NOME_PORTALE[nome]}: nell'elenco mancano {len(mancanti)} delle {len(presenti)} "
                                    "edizioni note, probabilmente è parziale; il catalogo resta com'era")
        except ErrorePortale as exc:
            errori.append(exc)
            if portali or len(errori) == len(PORTALI):
                raise
            log.warning("catalogo di %s non aggiornato: %s", nome, exc)
            riepilogo[nome] = {"errore": str(exc)}
            continue
        campi = [c for c in CAMPI if c not in getattr(PORTALI[nome], "non_dichiarati", ())]
        nuove, cambiate = [], 0
        for v in voci.values():
            ed = note.get(v.codice)
            if ed is None:
                nuove.append(Edizione(portale=nome, codice=v.codice, presente=True, visto_il=adesso,
                                      **{c: getattr(v, c) for c in CAMPI}))
                continue
            diverse = [c for c in campi if getattr(ed, c) != getattr(v, c)]
            if diverse:
                cambiate += 1
                # il tipo è solo una proposta: se è già stata importata, la fonte ha il suo
                for c in diverse:
                    if c != "tipo" or ed.fonte_id is None:
                        setattr(ed, c, getattr(v, c))
                if "titolo" in diverse and ed.fonte_id:   # il nome della fonte segue il portale, se non è stato scelto
                    from apps.sources.gruppi import segui_portale
                    segui_portale(ed.fonte, ed.titolo)
                ed.save(update_fields=diverse)
        viste = [note[c] for c in voci if c in note]
        Edizione.objects.filter(pk__in=[ed.pk for ed in viste]).update(presente=True, visto_il=adesso)
        for ed in _collega_fonti(nome, viste):
            ed.save(update_fields=["fonte"])
        _collega_fonti(nome, nuove)
        Edizione.objects.bulk_create(nuove, batch_size=1000)
        Edizione.objects.filter(pk__in=mancanti).update(presente=False)
        riepilogo[nome] = {"edizioni": len(voci), "nuove": len(nuove), "cambiate": cambiate,
                           "non_piu_elencate": len(mancanti)}
    return riepilogo


def _voce(ed: Edizione) -> VoceCatalogo:
    return VoceCatalogo(portale=ed.portale, codice=ed.codice, titolo=ed.titolo, url=ed.url)


def _documenti(versione: SourceVersion) -> str:
    """Quanti documenti la versione nuova cambia rispetto a quella che era in uso (REQ-AGG-04)."""
    conti = ((versione.meta or {}).get("mirata") or {}).get("documenti")
    return ": documenti " + ", ".join(f"{k} {n}" for k, n in conti.items()) if conti else ""


def importa_edizione(ed: Edizione, fetch: Fetch | None = None, adesso=None) -> tuple[SourceVersion, bool]:
    """Scarica e importa; restituisce la versione e se è nuova. L'esito resta registrato sull'edizione.

    ``versione.riletta`` è il riepilogo della rilettura con gli indici nuovi, o None (REQ-CON-15)."""
    adesso, fetch = adesso or timezone.now(), fetch or http_fetch
    try:
        with tempfile.TemporaryDirectory(prefix="msn-portale-") as tmp:
            percorso = PORTALI[ed.portale].scarica(_voce(ed), Path(tmp), fetch)
            fonte = ed.fonte or _fonte_esistente(ed)
            if fonte is None:
                fonte = Source.objects.create(
                    slug=ed.slug_fonte, title=ed.titolo, portal=NOME_PORTALE[ed.portale], portal_url=ed.url,
                    connector=ed.portale, kind=ed.tipo, editor=ed.curatori[:300])
            elif not fonte.portal_url:
                fonte.portal_url = ed.url
                fonte.save(update_fields=["portal_url"])
            prima = set(fonte.versions.values_list("pk", flat=True))
            # gli authority file scaricati con l'edizione hanno la precedenza su quelli configurati
            with usa_autorita(Path(tmp) if ed.portale == "mezzogiorno-medievale" else None):
                versione = import_version(fonte, percorso)
            versione.riletta = (aggiorna_indici(versione, Path(tmp))
                                if versione.pk in prima and ed.portale == "mezzogiorno-medievale" else None)
    except Exception as exc:
        ed.controllata_il, ed.esito = adesso, f"errore: {exc}"[:500]
        ed.save(update_fields=["controllata_il", "esito"])
        from apps.notifications.models import Notifica
        from apps.notifications.servizi import ad_amministratori
        ad_amministratori(Notifica.Tipo.IMPORTAZIONE, f"Importazione non riuscita: «{ed.titolo}»", testo=str(exc)[:300],
                          collegamento=f"/amministrazione?scheda=edizioni&q={ed.codice}", esito=Notifica.Esito.ERRORE,
                          chiave=f"errore-importazione:{ed.pk}:{adesso:%Y-%m-%d}")
        raise
    nuova = versione.pk not in prima
    ed.fonte, ed.controllata_il = fonte, adesso
    ed.esito = (f"nuova versione {versione.pk} ({versione.outcome}){_documenti(versione)}" if nuova
                else f"versione {versione.pk} riletta con gli indici aggiornati ({versione.outcome})" if versione.riletta
                else f"nessuna novità: il contenuto coincide con la versione {versione.pk}")
    if versione.riletta and versione.riletta["identificativi_cambiati"]:
        ed.esito = (f"{ed.esito}; identificativi corretti nell'indice, da controllare nelle schede: "
                    + ", ".join(versione.riletta["identificativi_cambiati"]))[:500]
    ed.save(update_fields=["fonte", "controllata_il", "esito"])
    from apps.sources.datazione import coperture_dal_catalogo
    coperture_dal_catalogo()                    # periodo coperto dal catalogo, solo dove la fonte non ne ha uno
    return versione, nuova


def aggiorna_seguite(fetch: Fetch | None = None, adesso=None) -> list[dict]:
    """Ogni edizione seguita e ancora elencata: scaricamento e importazione; un errore non ferma le altre."""
    return _aggiorna(Edizione.objects.filter(segui=True), "edizioni seguite", fetch, adesso)


def aggiorna_importate(portale: str | None = None, fetch: Fetch | None = None, adesso=None) -> list[dict]:
    """Ogni edizione già importata e ancora elencata, seguita o no: per esempio dopo un nuovo indice dei luoghi."""
    qs = Edizione.objects.filter(fonte__versions__isnull=False).distinct()
    return _aggiorna(qs.filter(portale=portale) if portale else qs, "edizioni importate", fetch, adesso)


def _aggiorna(edizioni, fase: str, fetch: Fetch | None, adesso) -> list[dict]:
    esiti = []
    # una fonte disattivata non si aggiorna (REQ-AGG-09): «segui» resta, e riprende quando la fonte si riattiva
    from rfm.avanzamento import ciclo
    for ed in ciclo(list(edizioni.filter(presente=True).exclude(fonte__attiva=False)), fase=fase):
        try:
            versione, nuova = importa_edizione(ed, fetch, adesso)
            esiti.append({"edizione": ed.pk, "versione": versione.pk, "nuova": nuova,
                          "riletta": bool(versione.riletta)})
        except Exception as exc:   # registrato sull'edizione da importa_edizione
            log.warning("aggiornamento di %s non riuscito: %s", ed, exc)
            esiti.append({"edizione": ed.pk, "errore": str(exc)})
    return esiti
