"""Cache delle esplorazioni (REQ-NF-06).

Una stessa esplorazione (ambito, filtri, vista, versioni in uso) dà sempre lo stesso risultato finché i dati non
cambiano: lo si conserva nella cache (Valkey in produzione) e lo si ricalcola solo quando serve. Ogni modifica a
schede, identificativi, fonti, versioni, documenti e menzioni fa salire una **generazione** comune che entra nella chiave: i risultati di
prima non si leggono più e scadono da soli. Le decisioni personali entrano nella chiave con l'impronta della vista.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import hashlib
import json
import time

from django.core.cache import cache
from django.db import transaction
from django.db.models.signals import post_delete, post_save

DURATA = 6 * 3600
CHIAVE_GENERAZIONE = "esplora:generazione"
#: le schede (tipi «schede-…») hanno una generazione loro: dipendono da meno dati, e una relazione decisa o un dato letto
#: da Wikidata non deve far ricontare tutte le menzioni a chi apre l'elenco
CHIAVE_SCHEDE = "schede:generazione"
SENZA_EFFETTO_SULLE_SCHEDE = ("Factoid", "DatoEsterno", "Concordanza")


def generazione(quale: str = CHIAVE_GENERAZIONE) -> int:
    g = cache.get(quale)
    if g is None:
        cache.add(quale, 1, None)
        g = cache.get(quale) or 1
    return int(g)


def invalida(sender=None, **_kw) -> None:
    """Fa salire la generazione. La chiamano i segnali e, a mano, chi scrive in blocco (bulk_create non li manda).

    Dentro una transazione sale anche al commit: chi legge nel frattempo vede ancora i dati di prima e potrebbe
    metterli in cache con la generazione nuova."""
    quali = [CHIAVE_GENERAZIONE]
    if getattr(sender, "__name__", "") not in SENZA_EFFETTO_SULLE_SCHEDE:
        quali.append(CHIAVE_SCHEDE)
    _sali(quali)
    if transaction.get_connection().in_atomic_block:
        transaction.on_commit(lambda: _sali(quali))


def _sali(quali: list[str]) -> None:
    for k in quali:
        try:
            cache.incr(k)
        except ValueError:                            # chiave assente (cache svuotata): si ricomincia
            cache.set(k, 2, None)


def chiave(tipo: str, dati: dict) -> str:
    testo = json.dumps(dati, sort_keys=True, default=str)
    g = generazione(CHIAVE_SCHEDE if tipo.startswith("schede-") else CHIAVE_GENERAZIONE)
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
    from apps.prosopography.models import DatoEsterno, Entity, ExternalId
    from apps.sources.models import Concordanza, Document, Source, SourceVersion
    # gli identificativi contano per la faccetta «identificata» delle Schede, le date dei documenti per gli anni,
    # relazioni e parentele esterne per la valutazione a più livelli, le concordanze per gli atti contati una volta
    for modello in (Entity, ExternalId, Source, SourceVersion, Document, Mention, Factoid, DatoEsterno, Concordanza):
        post_save.connect(invalida, sender=modello, dispatch_uid=f"esplora-{modello.__name__}-salva")
        post_delete.connect(invalida, sender=modello, dispatch_uid=f"esplora-{modello.__name__}-elimina")
