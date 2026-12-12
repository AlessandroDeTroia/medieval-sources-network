"""Datazione ereditata: ogni frase, paragrafo e documento ha una data, propria o presa dal livello sopra (REQ-ARR-26).

La catena è: segmento → documento → fonte (periodo coperto dall'opera) → raccolta (periodo coperto). Si
prende il primo livello che ha almeno un estremo; la data dice sempre da quale livello viene.

Non si eredita mai:

- la data di redazione dell'opera: dice quando l'autore scriveva, non quando accadevano i fatti narrati
  (Saba Malaspina finisce di scrivere il 29 marzo 1285 e racconta dal 1250 al 1285);
- la data della pubblicazione moderna dell'edizione o dell'importazione nel portale: non sono date storiche.

Una data ereditata è quasi sempre molto più larga di una propria (un registro di quattro anni, una cronaca di
cinquanta). Con il peso aoristico (Ratcliffe 2000; Crema 2012) un intervallo largo si spalma uniforme sugli
anni: riempie la linea del tempo ma appiattisce i picchi e mette in tutti gli anni le stesse persone. Per
questo il portale le tiene distinte e le usa nelle analisi solo su richiesta (docs/date-ereditate.md).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

LIVELLI = ("segmento", "documento", "fonte", "raccolta")
PROPRIE = frozenset({"segmento", "documento"})


@dataclass(frozen=True)
class Datazione:
    da: date
    a: date
    origine: str                 # uno dei LIVELLI
    nota: str = ""               # chi dichiara il periodo (per fonte e raccolta)

    @property
    def ereditata(self) -> bool:
        return self.origine not in PROPRIE

    @property
    def anni(self) -> float:
        return ((self.a - self.da).days + 1) / 365.25

    def come_dict(self) -> dict:
        return {"da": self.da.isoformat(), "a": self.a.isoformat(), "origine": self.origine,
                "ereditata": self.ereditata, "nota": self.nota}


def intervallo(da: date | None, a: date | None) -> tuple[date, date] | None:
    """Estremi ordinati; un estremo solo vale per tutti e due; None se mancano entrambi."""
    if da is None and a is None:
        return None
    x, y = da or a, a or da
    return (x, y) if x <= y else (y, x)


def eredita(livelli: list[tuple[str, date | None, date | None, str]]) -> Datazione | None:
    """Il primo livello con una data, nell'ordine dato (dal più vicino al più largo)."""
    for origine, da, a, nota in livelli:
        i = intervallo(da, a)
        if i:
            return Datazione(i[0], i[1], origine, nota if origine not in PROPRIE else "")
    return None


def unione(intervalli: list[tuple[date, date]]) -> tuple[date, date] | None:
    """Intervallo più largo che li contiene tutti: con più raccolte, la scelta prudente."""
    return (min(x for x, _ in intervalli), max(y for _, y in intervalli)) if intervalli else None


_ANNI = re.compile(r"(?<!\d)(\d{3,4})(?!\d)")


def periodo(testo: str) -> tuple[date, date] | None:
    """Anni scritti in un catalogo («1266-1270», «1268», «aa. 1266–1270») → dal 1° gennaio al 31 dicembre.

    Si prendono il primo e l'ultimo anno; con anni fuori dal medioevo e dalla prima età moderna (prima del 400 o
    dopo il 1600) si rinuncia: probabilmente sono pagine, numeri d'inventario o anni di pubblicazione.
    """
    anni = [int(x) for x in _ANNI.findall(testo or "")]
    if not anni or any(y < 400 or y > 1600 for y in anni):
        return None
    return date(min(anni), 1, 1), date(max(anni), 12, 31)
