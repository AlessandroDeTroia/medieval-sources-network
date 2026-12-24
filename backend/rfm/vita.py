"""Estremi della vita di una persona dalle date di un archivio esterno, senza dipendere dal database (REQ-ANA-35).

Serve a dire chi **non** era in vita in certi anni, non a datare. Per questo gli estremi sono i più larghi che le date
permettono: dalla prima nascita possibile all'ultima morte possibile. «Morto nel XIII secolo» vale fino al 1300.
Quando si conosce un solo estremo l'altro si limita con una durata massima della vita dichiarata, scelta larga
apposta: è una convenzione per non tenere in vita per sempre chi ha solo la data di nascita, non una stima.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

#: anni di vita oltre i quali, con un solo estremo noto, una persona non si considera più in vita
DURATA_MASSIMA = 100

#: anni estremi di una data; None dove la data è aperta
Intervallo = tuple[int | None, int | None]

#: anni dopo la morte entro cui una data non è ancora fuori posto (calendari e stili dell'anno diversi)
MARGINE = 1


def dopo_la_morte(da: int | None, morte: int | None) -> bool:
    """Una data che comincia in ``da`` cade dopo l'ultima morte possibile, con il margine di un anno (REQ-VAL-G7)."""
    return da is not None and morte is not None and da > morte + MARGINE


def prima_della_nascita(a: int | None, nascita: int | None) -> bool:
    """Una data che finisce in ``a`` cade prima della prima nascita possibile (REQ-VAL-G7)."""
    return a is not None and nascita is not None and a < nascita


@dataclass(frozen=True)
class Vita:
    """Anni estremi, compresi. ``nascita`` e ``morte`` sono gli intervalli letti, None se mancano; un estremo
    None è una data aperta («dopo il 1267»)."""
    da: int
    a: int
    nascita: Intervallo | None = None
    morte: Intervallo | None = None
    floruit: Intervallo | None = None
    archivi: tuple[str, ...] = ()              # da dove vengono le date usate (REQ-ARR-35)

    def tocca(self, da: int, a: int) -> bool:
        """Vero se la persona può essere stata in vita in almeno un anno tra ``da`` e ``a``."""
        return self.da <= a and self.a >= da


def insieme(intervalli: list[Intervallo]) -> Intervallo | None:
    """L'intervallo che li contiene; un estremo è None solo se nessuno lo dice."""
    if not intervalli:
        return None
    return (min((x for x, _ in intervalli if x is not None), default=None),
            max((y for _, y in intervalli if y is not None), default=None))


def vita(date: Iterable[tuple[str, int | None, int | None]]) -> Vita | None:
    """Dalle date ``(tipo, anno_da, anno_a)`` di una persona; None se mancano o si contraddicono.

    Più date dello stesso tipo valgono tutte: si prende l'intervallo che le contiene. Tra archivi diversi sceglie prima
    chi chiama (``rfm.gerarchia``).
    Il floruit conta solo se non c'è né nascita né morte."""
    per_tipo: dict[str, list[Intervallo]] = {"nascita": [], "morte": [], "floruit": []}
    for tipo, da, a in date:
        if tipo not in per_tipo or (da is None and a is None):
            continue
        per_tipo[tipo].append((da, a) if da is None or a is None else (min(da, a), max(da, a)))
    n, m, f = (insieme(per_tipo[t]) for t in ("nascita", "morte", "floruit"))
    if n or m:
        prima, ultima = _estremi(n, m)
        return Vita(prima, ultima, n, m, f) if prima <= ultima else None
    if f:
        return Vita(_primo(f) - DURATA_MASSIMA, _ultimo(f) + DURATA_MASSIMA, None, None, f)
    return None


def _primo(x: Intervallo) -> int:
    return x[0] if x[0] is not None else x[1]


def _ultimo(x: Intervallo) -> int:
    return x[1] if x[1] is not None else x[0]


def _estremi(n: Intervallo | None, m: Intervallo | None) -> tuple[int, int]:
    """Prima nascita e ultima morte possibili. Chi manca, o è aperto dalla parte che conta, si limita con la durata
    massima: «morto dopo il 1267» non vuol dire morto nel 1267, «nato prima del 1200» non vuol dire nato nel 1200."""
    if n and n[0] is not None:
        prima = n[0]
    else:
        prima = min(([_primo(m) - DURATA_MASSIMA] if m else [n[1] - DURATA_MASSIMA]) + ([n[1]] if n else []))
    if m and m[1] is not None:
        ultima = m[1]
    else:
        ultima = max(([_ultimo(n) + DURATA_MASSIMA] if n else [m[0] + DURATA_MASSIMA]) + ([m[0]] if m else []))
    return prima, ultima
