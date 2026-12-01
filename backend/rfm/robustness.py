"""Robustezza delle misure e modelli nulli per le reti di co-occorrenza.

Due domande che lo storico deve porsi prima di interpretare una rete:

1. **Le classifiche reggono?** Si ricalcolano le misure cambiando le scelte di costruzione
   (inferenze incluse o no, unità frase o paragrafo, una sezione della fonte tolta alla volta) e si
   confrontano le classifiche con il tau di Kendall (Kendall 1938) e con la sovrapposizione dei primi
   k nodi. Il metodo segue lo studio della robustezza delle centralità con dati imperfetti
   (Borgatti, Carley e Krackhardt 2006).

2. **La struttura è più di quanto ci si aspetta dal caso?** Una rete di co-occorrenza è la
   proiezione di una rete bimodale unità di testo × persone. Il modello nullo conserva il numero di
   unità in cui compare ogni persona e il numero di persone di ogni unità (modello a sequenze di gradi
   fisse, FDSM: Neal, Domagalski e Sagan 2021), campionato con l'algoritmo curveball (Strona et al.
   2014). Anche le reti casuali hanno modularità alta (Guimerà, Sales-Pardo e Amaral 2004): per
   questo modularità, clustering e centralità si confrontano con la distribuzione nulla, con z e p.

Medieval Sources Network – opera di Alessandro De Troia
(alessandrodetroia@gmail.com, ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import itertools
import math
import random
from collections.abc import Hashable, Iterable, Sequence

import networkx as nx
from scipy.stats import kendalltau

from rfm.network import measures

REFERENCES = [
    "Kendall 1938", "Borgatti, Carley e Krackhardt 2006", "Strona et al. 2014",
    "Neal, Domagalski e Sagan 2021", "Guimerà, Sales-Pardo e Amaral 2004",
]
GLOBAL_STATS = ("archi", "clustering_medio", "modularita", "comunita", "nodi_componente_principale")
NODE_STATS = ("grado", "betweenness")


# ------------------------------------------------------------------ confronto di classifiche
def kendall(a: dict[Hashable, float], b: dict[Hashable, float]) -> float | None:
    """Tau-b di Kendall sui nodi comuni; None se meno di 3 nodi o valori tutti uguali."""
    common = sorted(set(a) & set(b), key=str)
    if len(common) < 3:
        return None
    tau = kendalltau([a[n] for n in common], [b[n] for n in common]).statistic
    return None if tau is None or math.isnan(tau) else round(float(tau), 4)


def top(values: dict[Hashable, float], k: int) -> list[Hashable]:
    return [n for n, _ in sorted(values.items(), key=lambda x: (-x[1], str(x[0])))[:k]]


def top_overlap(a: dict[Hashable, float], b: dict[Hashable, float], k: int = 10) -> float | None:
    """Quota dei primi k nodi di ``a`` che restano tra i primi k di ``b``."""
    k = min(k, len(a), len(b))
    if k == 0:
        return None
    return round(len(set(top(a, k)) & set(top(b, k))) / k, 4)


def compare(base: dict[Hashable, dict], other: dict[Hashable, dict],
            names: Sequence[str] = ("forza", "betweenness"), k: int = 10) -> dict:
    """Confronta le misure di due reti sugli stessi nodi."""
    out = {"nodi_comuni": len(set(base) & set(other)),
           "nodi_persi": len(set(base) - set(other)), "nodi_nuovi": len(set(other) - set(base))}
    for name in names:
        a = {n: m[name] for n, m in base.items()}
        b = {n: m[name] for n, m in other.items()}
        out[name] = {"tau": kendall(a, b), f"primi_{k}": top_overlap(a, b, k)}
    return out


# ------------------------------------------------------------------ rete bimodale e proiezione
def projection(units: Iterable[Iterable[Hashable]], nodes: Iterable[Hashable] = ()) -> nx.Graph:
    """Rete di co-occorrenza: un arco per ogni coppia nella stessa unità, peso = unità condivise."""
    g = nx.Graph()
    g.add_nodes_from(sorted(nodes, key=str))
    for members in units:
        members = sorted(set(members), key=str)
        g.add_nodes_from(members)
        for a, b in itertools.combinations(members, 2):
            if g.has_edge(a, b):
                g[a][b]["weight"] += 1
            else:
                g.add_edge(a, b, weight=1)
    for _, _, d in g.edges(data=True):
        d["distanza"] = 1.0 / d["weight"]
    return g


def curveball(units: Sequence[Sequence[Hashable]], rng: random.Random, trades: int | None = None) -> list[list]:
    """Campione dal modello nullo: stesse dimensioni delle unità e stesse presenze per nodo.

    A ogni scambio due unità mettono in comune gli elementi che non condividono e se li
    ridistribuiscono a caso, mantenendo ciascuna la propria dimensione (Strona et al. 2014).
    """
    rows = [sorted(set(u), key=str) for u in units]
    if len(rows) < 2:
        return rows
    for _ in range(trades if trades is not None else 5 * len(rows)):
        i, j = rng.sample(range(len(rows)), 2)
        a, b = set(rows[i]), set(rows[j])
        only_a, only_b = a - b, b - a
        if not only_a or not only_b:
            continue
        pool = sorted(only_a | only_b, key=str)
        rng.shuffle(pool)
        shared = a & b
        rows[i] = sorted(shared | set(pool[:len(only_a)]), key=str)
        rows[j] = sorted(shared | set(pool[len(only_a):]), key=str)
    return rows


def _stats(g: nx.Graph, seed: int) -> tuple[dict, dict]:
    m = measures(g, seed=seed) if g.number_of_edges() else {}
    glob = {k: g.graph.get(k, 0) for k in GLOBAL_STATS}
    glob["archi"] = g.number_of_edges()
    node = {n: {"grado": g.degree(n), "betweenness": m.get(n, {}).get("betweenness", 0.0)} for n in g.nodes}
    return glob, node


def _summary(observed: float, sample: list[float]) -> dict:
    n = len(sample)
    mean = sum(sample) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in sample) / (n - 1)) if n > 1 else 0.0
    extreme = sum(1 for x in sample if abs(x - mean) >= abs(observed - mean) - 1e-12)
    return {"osservato": round(observed, 6), "media": round(mean, 6), "dev": round(sd, 6),
            "z": round((observed - mean) / sd, 3) if sd > 0 else None,
            "p": round((extreme + 1) / (n + 1), 4)}


def null_model(units: Sequence[Sequence[Hashable]], samples: int = 100, seed: int = 42,
               trades: int | None = None) -> dict:
    """Confronta la rete osservata con ``samples`` reti del modello nullo.

    Restituisce, per le statistiche globali e per grado e betweenness di ogni nodo, il valore
    osservato, la media e la deviazione nulle, lo z e il p empirico a due code
    ((numero di campioni almeno altrettanto estremi + 1) / (campioni + 1)).
    """
    units = [list(u) for u in units if u]
    nodes = sorted({n for u in units for n in u}, key=str)
    obs_glob, obs_node = _stats(projection(units, nodes), seed)
    rng = random.Random(seed)
    glob_samples = {k: [] for k in GLOBAL_STATS}
    node_samples = {n: {k: [] for k in NODE_STATS} for n in nodes}
    for i in range(samples):
        g = projection(curveball(units, rng, trades), nodes)
        sg, sn = _stats(g, seed + i + 1)
        for k in GLOBAL_STATS:
            glob_samples[k].append(sg[k])
        for n in nodes:
            for k in NODE_STATS:
                node_samples[n][k].append(sn[n][k])
    return {
        "metodo": "modello a sequenze di gradi fisse (unità × persone), campionato con curveball",
        "campioni": samples, "seme": seed, "unita": len(units), "nodi": len(nodes),
        "riferimenti": REFERENCES[2:],
        "globali": {k: _summary(obs_glob[k], glob_samples[k]) for k in GLOBAL_STATS},
        "per_nodo": {str(n): {k: _summary(obs_node[n][k], node_samples[n][k]) for k in NODE_STATS} for n in nodes},
    }
