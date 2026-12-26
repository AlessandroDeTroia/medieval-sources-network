"""Appartenenze a un gruppo ed eventi con più partecipanti: vocabolario e peso degli indizi (REQ-MOD-04).

Un'appartenenza è un'affermazione di uno studioso, con ruolo, periodo, passi e indizi. Non si deduce da nulla: né dal
comparire insieme, né da una comunità calcolata. Qui si dice soltanto quanto la sostengono gli indizi raccolti:

- un passo che la dice in modo esplicito basta;
- senza, servono indizi di natura diversa, in passi diversi: lo stesso titolo ripetuto in dieci atti resta un titolo;
- un titolo o un giuramento da solo è un indizio, non una prova.

La struttura viene dalla prova dell'appartenenza nel diritto penale (Cass. pen., Sez. Un., n. 33748/2005 e
n. 36958/2021), non la sua soglia: docs/bibliografia-centri-di-potere.md.

Nessuna dipendenza da Django. Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
AGPL-3.0-or-later.
"""
from __future__ import annotations

import json
from collections.abc import Hashable, Iterable
from functools import lru_cache
from pathlib import Path

CONFIG = Path(__file__).parent / "config" / "appartenenze.json"
#: i sostegni con cui la certezza può essere alta, se nessun indizio è contrario
SUFFICIENTI = ("dichiarata", "concordi")


@lru_cache(maxsize=2)
def carica(path: str | Path = CONFIG) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def etichette(elenco: str) -> dict[str, str]:
    """codice → nome di una delle liste del vocabolario, nell'ordine in cui si mostrano."""
    return {v["codice"]: v["etichetta"] for v in carica()[elenco]}


def sostegno(indizi: Iterable[tuple[str, Hashable]]) -> str:
    """Quanto la sostengono gli indizi a favore. ``indizi``: coppie (tipo, passo)."""
    coppie = set(indizi)
    if not coppie:
        return "senza"
    if {t for t, _ in coppie} & {v["codice"] for v in carica()["indizi"] if v["basta"]}:
        return "dichiarata"
    # natura diversa e passi diversi: due tipi letti nella stessa frase sono ancora una testimonianza sola
    return "concordi" if any(a != b and p != q for a, p in coppie for b, q in coppie) else "debole"
