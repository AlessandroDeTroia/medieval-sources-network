"""Confronto tra nomi per la ricerca di duplicati candidati.

Similarità di Jaro-Winkler (Jaro 1989; Winkler 1990), il comparatore di stringhe del modello di
record linkage di Fellegi e Sunter (1969), con confronto limitato ai nomi dello stesso blocco
(indicizzazione per blocchi: Christen 2012, cap. 4). Prima del confronto i nomi si normalizzano:
minuscole, senza diacritici né punteggiatura, con le grafie latine equivalenti ricondotte
(j → i, v → u), così «Iacopo», «Jacopo» e «Iacobus» non si allontanano per sola grafia.

Medieval Sources Network – opera di Alessandro De Troia
(alessandrodetroia@gmail.com, ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

REFERENCES = ["Fellegi e Sunter 1969", "Jaro 1989", "Winkler 1990", "Christen 2012"]


@lru_cache(maxsize=1 << 17)
def normalize(name: str) -> str:
    """Le stesse parole e gli stessi nomi tornano migliaia di volte nei controlli: il risultato si tiene."""
    s = "".join(c for c in unicodedata.normalize("NFKD", name or "") if not unicodedata.combining(c))
    s = re.sub(r"[\W_]+", " ", s.lower())               # apostrofi e punteggiatura separano le parole
    s = s.encode("ascii", "ignore").decode().replace("j", "i").replace("v", "u")
    return re.sub(r"\s+", " ", s).strip()


def jaro(a: str, b: str) -> float:
    if a == b:
        return 1.0
    if not a or not b:
        return 0.0
    window = max(max(len(a), len(b)) // 2 - 1, 0)
    used_b = [False] * len(b)
    matches_a = []
    for i, ch in enumerate(a):
        for j in range(max(0, i - window), min(len(b), i + window + 1)):
            if not used_b[j] and b[j] == ch:
                used_b[j] = True
                matches_a.append(ch)
                break
    m = len(matches_a)
    if m == 0:
        return 0.0
    matches_b = [b[j] for j in range(len(b)) if used_b[j]]
    transpositions = sum(x != y for x, y in zip(matches_a, matches_b)) / 2
    return (m / len(a) + m / len(b) + (m - transpositions) / m) / 3


def jaro_winkler(a: str, b: str, prefix_scale: float = 0.1, max_prefix: int = 4) -> float:
    """Jaro-Winkler: premia un prefisso comune fino a quattro caratteri (Winkler 1990)."""
    j = jaro(a, b)
    prefix = 0
    for x, y in zip(a[:max_prefix], b[:max_prefix]):
        if x != y:
            break
        prefix += 1
    return round(j + prefix * prefix_scale * (1 - j), 6)


def block_key(name: str, size: int = 3) -> str:
    """Chiave di blocco: le prime lettere del nome normalizzato."""
    return normalize(name).replace(" ", "")[:size]


def candidate_pairs(items: list[tuple[object, str, str]], threshold: float = 0.92, size: int = 3):
    """Coppie di elementi simili dello stesso blocco.

    ``items`` = (identificativo, gruppo, nome): si confrontano solo elementi di gruppi diversi
    (per esempio fonti diverse). Dà una alla volta (id_a, id_b, similarità) con similarità ≥ soglia.
    """
    blocks: dict[str, list[tuple[object, str, str]]] = {}
    for item_id, group, name in items:
        blocks.setdefault(block_key(name, size), []).append((item_id, group, normalize(name)))
    for key in sorted(blocks):
        if not key:
            continue
        members = sorted(blocks[key], key=lambda x: str(x[0]))
        per_nome: dict[str, list[int]] = {}
        for i, (_id, _group, name) in enumerate(members):
            per_nome.setdefault(name, []).append(i)
        for na, posti in per_nome.items():
            # gli stessi nomi tornano da fonti diverse: ogni punteggio si calcola una volta, e si tiene solo finché si
            # confronta ``na`` (tenerli tutti, in un blocco come «san», costava centinaia di MB)
            punteggi: dict[str, float] = {}
            for i in posti:
                a, ga, _na = members[i]
                for b, gb, nb in members[i + 1:]:
                    if ga == gb:
                        continue
                    score = punteggi.get(nb)
                    if score is None:
                        score = punteggi[nb] = jaro_winkler(na, nb)
                    if score >= threshold:
                        yield a, b, score
