"""Com'è fatta la risposta di Textor sullo stato delle proposte (REQ-CON-13), da mostrare a chi sviluppa il portale.

Textor non documenta il formato di ``GET /proposals``: se cambiasse, si rivede da qui. Queste funzioni lo leggono e ne stampano la forma: nomi dei
campi, numeri, date, esiti e identificativi delle proposte. Ogni altro testo (note, nomi, passi, indirizzi) diventa
«testo, N caratteri». La chiave non compare. Sono solo letture: nulla si invia e nulla si salva.

Il file si regge da solo, senza altre parti del portale nuove: si può anche incollare in ``manage.py shell``.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
import json
import re
from collections import Counter

NOTI = {"pending", "applied", "accepted", "rejected", "duplicate", "already_applied", "already_present",
        "markup", "suggestion", "correction"}
DATA = re.compile(r"\d{1,9}|\d{4}-\d\d-\d\d([T ][\d:.]{5,15}(Z|[+-]\d\d:?\d\d)?)?")
CAMPI_ESITO = {"status", "stato", "state", "decision", "esito"}


def forma(x, visibili=frozenset(), campo="", quanti=3):
    """La stessa struttura, senza i testi: restano numeri, date, esiti e gli identificativi in ``visibili``."""
    if isinstance(x, dict):
        return {(k if re.fullmatch(r"[\w-]{1,40}", str(k)) else "‹chiave›"): forma(v, visibili, str(k), quanti)
                for k, v in x.items()}
    if isinstance(x, list):
        return [forma(v, visibili, campo, quanti) for v in x[:quanti]] + ([f"‹altri {len(x) - quanti}›"] if len(x) > quanti else [])
    if not isinstance(x, str):
        return x
    parola = re.fullmatch(r"[A-Za-z_-]{1,30}", x) and campo.lower() in CAMPI_ESITO | {"type"}
    if x == "" or x in visibili or x.lower() in NOTI or parola or DATA.fullmatch(x):
        return x
    return f"‹testo, {len(x)} caratteri›"


def esiti(x, conto=None):
    """Quante volte compare ogni esito, in tutta la risposta."""
    conto = Counter() if conto is None else conto
    for k, v in (x.items() if isinstance(x, dict) else enumerate(x) if isinstance(x, list) else ()):
        if str(k).lower() in CAMPI_ESITO and isinstance(v, str):
            conto[f"{k}={forma(v, campo=str(k))}"] += 1
        esiti(v, conto)
    return conto


def mostra(scrivi=print, massimo=3):
    from apps.sources import textor_proposte
    from apps.sources.models import InvioTextor
    invii = list(InvioTextor.objects.filter(stato="inviato").order_by("-inviato_il"))
    scrivi(f"Invii arrivati a Textor: {len(invii)}")
    if not invii:
        return
    visibili = {str(v) for i in invii for v in (i.id_esterno, i.id_textor, i.edizione) if v}

    def stampa(titolo, dati):
        scrivi(f"\n== {titolo}")
        scrivi(json.dumps(forma(dati, visibili), ensure_ascii=False, indent=1))
        if esiti(dati):
            scrivi(f"esiti: {dict(esiti(dati))}")

    def chiedi(**params):
        try:
            codice, dati = textor_proposte.richiesta("GET", "proposals", params)
        except (OSError, RuntimeError) as exc:
            scrivi(f"\n== GET {params}: {type(exc).__name__}")
            return
        stampa(f"GET {params}: {codice}", dati)

    for i in invii[:massimo]:
        stampa(f"Invio {i.id_esterno}, {i.edizione}, {i.voci.count()} voci, HTTP {i.codice_http}: risposta all'invio", i.risposta)
        scrivi(f"letto finora: {dict(Counter(i.voci.values_list('esito', flat=True)))}, numero di Textor: {i.id_textor or 'nessuno'}")
    chiedi(since=min(i.inviato_il or i.creato_il for i in invii).date().isoformat())
    chiedi(ext=invii[0].id_esterno)
    chiedi(id=invii[0].id_esterno)
    if invii[0].id_textor:
        chiedi(id=invii[0].id_textor)
