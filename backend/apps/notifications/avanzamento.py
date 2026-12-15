"""Avanzamento e interruzione dei lavori in coda, condivisi tra worker e server attraverso la cache (REQ-ARR-29).

Il worker scrive dove è arrivato sotto ``avanzamento:<task_id>``; il server lo legge per l'elenco delle attività e
per il pannello degli arricchimenti. Un amministratore che chiede di interrompere scrive ``interrompi:<task_id>``: alla
segnalazione successiva il lavoro solleva :class:`rfm.avanzamento.Interrotto` e la sua transazione si annulla.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from django.core.cache import cache

from rfm.avanzamento import Interrotto

DURATA = 24 * 3600


def _chiave(task_id: str) -> str:
    return f"msn:avanzamento:{task_id}"


def _stop(task_id: str) -> str:
    return f"msn:interrompi:{task_id}"


def leggi(task_id: str) -> dict | None:
    return cache.get(_chiave(task_id)) if task_id else None


def chiedi_interruzione(task_id: str) -> None:
    cache.set(_stop(task_id), True, DURATA)


def interruzione_chiesta(task_id: str) -> bool:
    return bool(task_id) and bool(cache.get(_stop(task_id)))


def registro(task_id: str):
    """La funzione che :func:`rfm.avanzamento.segui` chiama: scrive l'avanzamento e controlla la richiesta di stop."""
    def segnala(dati: dict) -> None:
        if not task_id:
            return
        cache.set(_chiave(task_id), {**dati, "interruzione_chiesta": interruzione_chiesta(task_id)}, DURATA)
        if interruzione_chiesta(task_id):
            raise Interrotto("interrotto da un amministratore")
    return segnala


def dimentica(task_id: str) -> None:
    cache.delete_many([_chiave(task_id), _stop(task_id)])
