"""Errori con un messaggio scritto per chi usa il portale.

Un'eccezione qualsiasi può portare nel testo dettagli interni (percorsi, valori, messaggi delle librerie): l'API non
la mostra. Mostra solo il ``messaggio`` degli errori di questo modulo, scritto apposta; per tutti gli altri vale una
frase generica, e il dettaglio resta nei registri del server.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import logging

log = logging.getLogger(__name__)

GENERICO = "la richiesta contiene dati non validi"
LAVORO_FALLITO = "il lavoro non è riuscito: il dettaglio è nei registri del server"


class ErrorePubblico(Exception):
    """Un errore il cui ``messaggio`` si può mostrare a chi ha fatto la richiesta."""

    def __init__(self, messaggio: str):
        super().__init__(messaggio)
        self.messaggio = messaggio


class DatiNonValidi(ErrorePubblico, ValueError):
    """La richiesta non si può esaudire così com'è, e il messaggio dice perché."""


def messaggio(errore: BaseException, altrimenti: str = GENERICO) -> str:
    """Il messaggio da mostrare: quello scritto per l'utente, o ``altrimenti`` se l'errore non ne ha uno."""
    if isinstance(errore, ErrorePubblico):
        return errore.messaggio
    log.warning("errore non previsto in una richiesta", exc_info=errore)
    return altrimenti
