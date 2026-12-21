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

from django.core.cache import cache
from django.db import transaction
from django.db.models.signals import post_delete, post_save

DURATA = 6 * 3600
CHIAVE_GENERAZIONE = "esplora:generazione"


def generazione() -> int:
    g = cache.get(CHIAVE_GENERAZIONE)
    if g is None:
        cache.add(CHIAVE_GENERAZIONE, 1, None)
        g = cache.get(CHIAVE_GENERAZIONE) or 1
    return int(g)


def invalida(**_kw) -> None:
    """Fa salire la generazione. La chiamano i segnali e, a mano, chi scrive in blocco (bulk_create non li manda).

    Dentro una transazione sale anche al commit: chi legge nel frattempo vede ancora i dati di prima e potrebbe
    metterli in cache con la generazione nuova."""
    _sali()
    if transaction.get_connection().in_atomic_block:
        transaction.on_commit(_sali)


def _sali() -> None:
    try:
        cache.incr(CHIAVE_GENERAZIONE)
    except ValueError:                                # chiave assente (cache svuotata): si ricomincia
        cache.set(CHIAVE_GENERAZIONE, 2, None)


def chiave(tipo: str, dati: dict) -> str:
    testo = json.dumps(dati, sort_keys=True, default=str)
    return f"esplora:{tipo}:{generazione()}:{hashlib.sha256(testo.encode()).hexdigest()}"


def memorizza(tipo: str, dati: dict, calcola):
    """Il risultato in cache per ``dati``, calcolato con ``calcola()`` se manca; dice anche se veniva dalla cache."""
    k = chiave(tipo, dati)
    valore = cache.get(k)
    if valore is not None:
        return valore, True
    valore = calcola()
    cache.set(k, valore, DURATA)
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
