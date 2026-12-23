"""Gerarchia degli archivi esterni: quale data vale quando non concordano, senza dipendere dal database (REQ-ARR-35).

Per ogni tipo di data (nascita, morte, floruit) valgono solo le date del primo archivio, nell'ordine scelto, che la dà;
gli altri servono dove il primo tace. Una data aperta dalla parte che conta («morto dopo il 1267» non dice entro quando)
non basta: si passa all'archivio che segue, e la si usa solo se nessuno dice di più. Più date dello stesso archivio
restano tutte. Nessun dato si cancella: si sceglie solo quale usare.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence

#: archivi che danno date di vita, con il nome da mostrare, nell'ordine predefinito (docs/gerarchia-archivi.md)
ARCHIVI = {"norman-sicily": "Norman Sicily Project", "wikidata": "Wikidata"}


def _basta(tipo: str, da: int | None, a: int | None) -> bool:
    if tipo == "nascita":
        return da is not None
    if tipo == "morte":
        return a is not None
    return da is not None or a is not None


def prevalenti(righe: Iterable[Sequence], ordine: Sequence[str]) -> dict[str, list[Sequence]]:
    """Per tipo di data, le righe che valgono. Ogni riga comincia con ``(archivio, tipo, anno_da, anno_a)``.

    Un archivio fuori dall'ordine viene dopo tutti gli altri."""
    per_tipo: dict[str, dict[str, list[Sequence]]] = defaultdict(lambda: defaultdict(list))
    for r in righe:
        if r[2] is not None or r[3] is not None:
            per_tipo[r[1]][r[0]].append(r)
    posto = {a: i for i, a in enumerate(ordine)}
    out = {}
    for tipo, archivi in per_tipo.items():
        in_fila = sorted(archivi, key=lambda a: (posto.get(a, len(posto)), a))
        scelto = next((a for a in in_fila if any(_basta(tipo, r[2], r[3]) for r in archivi[a])), in_fila[0])
        out[tipo] = archivi[scelto]
    return out


def discordi(righe: Iterable[Sequence]) -> set[str]:
    """I tipi di data su cui due archivi non hanno nemmeno un anno in comune («ca. 1232» e 1230 concordano)."""
    per_tipo: dict[str, dict[str, list[tuple[float, float]]]] = defaultdict(lambda: defaultdict(list))
    for archivio, tipo, da, a, *_ in righe:
        if da is not None or a is not None:
            per_tipo[tipo][archivio].append((float("-inf") if da is None else da, float("inf") if a is None else a))
    out = set()
    for tipo, archivi in per_tipo.items():
        estremi = [(min(x for x, _ in v), max(y for _, y in v)) for v in archivi.values()]
        if max(x for x, _ in estremi) > min(y for _, y in estremi):
            out.add(tipo)
    return out
