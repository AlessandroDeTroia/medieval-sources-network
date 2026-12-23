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


@dataclass(frozen=True)
class Vita:
    """Anni estremi, compresi. ``nascita`` e ``morte`` sono gli intervalli letti; None se l'estremo è solo limitato."""
    da: int
    a: int
    nascita: tuple[int, int] | None = None
    morte: tuple[int, int] | None = None
    floruit: tuple[int, int] | None = None
    archivi: tuple[str, ...] = ()              # da dove vengono le date usate (REQ-ARR-35)

    def tocca(self, da: int, a: int) -> bool:
        """Vero se la persona può essere stata in vita in almeno un anno tra ``da`` e ``a``."""
        return self.da <= a and self.a >= da


def _insieme(intervalli: list[tuple[int, int]]) -> tuple[int, int] | None:
    return (min(x[0] for x in intervalli), max(x[1] for x in intervalli)) if intervalli else None


def vita(date: Iterable[tuple[str, int | None, int | None]]) -> Vita | None:
    """Dalle date ``(tipo, anno_da, anno_a)`` di una persona; None se mancano o si contraddicono.

    Più date dello stesso tipo valgono tutte: si prende l'intervallo che le contiene. Tra archivi diversi sceglie prima
    chi chiama (``rfm.gerarchia``).
    Il floruit conta solo se non c'è né nascita né morte."""
    per_tipo: dict[str, list[tuple[int, int]]] = {"nascita": [], "morte": [], "floruit": []}
    for tipo, da, a in date:
        if tipo not in per_tipo or (da is None and a is None):
            continue
        x, y = da if da is not None else a, a if a is not None else da
        per_tipo[tipo].append((min(x, y), max(x, y)))
    n, m, f = (_insieme(per_tipo[t]) for t in ("nascita", "morte", "floruit"))
    if n and m:
        return Vita(n[0], m[1], n, m, f) if n[0] <= m[1] else None
    if n:
        return Vita(n[0], n[1] + DURATA_MASSIMA, n, None, f)
    if m:
        return Vita(m[0] - DURATA_MASSIMA, m[1], None, m, f)
    if f:
        return Vita(f[0] - DURATA_MASSIMA, f[1] + DURATA_MASSIMA, None, None, f)
    return None
