"""Misure di rete su NetworkX, dalle reti piccole di una singola cronaca alle decine di migliaia di nodi.

Pesi e distanze: Newman 2001, Opsahl et al. 2010 (la distanza di un arco è 1/peso).
Betweenness: Freeman 1977, Brandes 2001; oltre EXACT_LIMIT nodi è stimata da un campione di pivot
con seme fisso (Brandes e Pich 2007), e il numero di pivot è dichiarato tra le statistiche della rete.
Closeness: Freeman 1978/79; oltre CLOSENESS_LIMIT nodi è stimata dalle distanze da un campione di pivot
(Eppstein e Wang 2004, doi:10.7155/jgaa.00081), con lo stesso seme, e anche questo numero è dichiarato.
Sulle reti grandi il numero di pivot si adatta alla dimensione (``pivot_per``) perché il calcolo resti
nell'ordine dei minuti; ``pivot`` lo fissa (l'esplorazione usa pochi pivot per rispondere in pochi secondi).
Eigenvector: Bonacich 1987 (sulla componente principale). Comunità: Blondel et al. 2008,
con seme fisso perché il risultato sia riproducibile.
"""
from __future__ import annotations

import math

import networkx as nx


EXACT_LIMIT = 1000      # nodi oltre i quali la betweenness è stimata
CLOSENESS_LIMIT = 1000  # nodi oltre i quali la closeness è stimata
PIVOTS = 500
LAVORO = 20_000_000     # pivot × (nodi + archi) oltre cui i pivot si riducono (minimo MIN_PIVOTS)
MIN_PIVOTS = 32


def pivot_per(g: nx.Graph) -> int:
    """Pivot per le stime: PIVOTS, ridotti sulle reti molto grandi perché il calcolo resti trattabile."""
    return min(PIVOTS, max(MIN_PIVOTS, LAVORO // max(1, g.number_of_nodes() + g.number_of_edges())))


def closeness_stimata(g: nx.Graph, k: int, seed: int = 42, distance: str = "distanza") -> dict:
    """Closeness con la correzione di Wasserman e Faust, come ``nx.closeness_centrality``, stimata dalle
    distanze da ``k`` pivot della stessa componente (Eppstein e Wang 2004). Le componenti piccole si calcolano
    esatte."""
    import random
    n = g.number_of_nodes()
    out: dict = {}
    rnd = random.Random(seed)
    for comp in nx.connected_components(g):
        r = len(comp)
        if r == 1:
            out.update({v: 0.0 for v in comp})
            continue
        if r <= max(k, 50):
            esatta = nx.closeness_centrality(g.subgraph(comp), distance=distance)
            out.update({v: c * (r - 1) / (n - 1) for v, c in esatta.items()})
            continue
        pivots = rnd.sample(sorted(comp), k)
        somma: dict = {v: 0.0 for v in comp}
        for s in pivots:
            for v, d in nx.single_source_dijkstra_path_length(g, s, weight=distance).items():
                somma[v] += d
        for v in comp:
            quanti = k - (v in pivots)              # la distanza da sé stesso non conta
            media = somma[v] / quanti if quanti else 0.0
            out[v] = (1 / media) * (r - 1) / (n - 1) if media > 0 else 0.0
    return out


def measures(g: nx.Graph, seed: int = 42, pivot: int | None = None, rapida: bool = False) -> dict[str, dict]:
    """Misure dei nodi e statistiche della rete. ``rapida`` (esplorazione): niente coefficiente di clustering medio,
    il più costoso sulle reti dense; si calcola nelle reti salvate."""
    deg = dict(g.degree())
    strength = dict(g.degree(weight="weight"))
    n_nodes = g.number_of_nodes()
    k = min(pivot or pivot_per(g), n_nodes)
    if n_nodes > EXACT_LIMIT or (pivot and pivot < n_nodes):
        btw = nx.betweenness_centrality(g, k=k, seed=seed, weight="distanza", normalized=True)
        g.graph["betweenness_pivot"] = k
    else:
        btw = nx.betweenness_centrality(g, weight="distanza", normalized=True)
    if n_nodes > CLOSENESS_LIMIT or (pivot and pivot < n_nodes):
        clo = closeness_stimata(g, k, seed)
        g.graph["closeness_pivot"] = k
    else:
        clo = nx.closeness_centrality(g, distance="distanza")
    giant = g.subgraph(max(nx.connected_components(g), key=len))
    if giant.number_of_nodes() <= 2:
        # due nodi collegati: l'autovettore principale è simmetrico (il metodo sparso richiede almeno 3 nodi)
        eig = {n: 1 / math.sqrt(giant.number_of_nodes()) for n in giant}
    else:
        eig = nx.eigenvector_centrality_numpy(giant, weight="weight")
    comms = nx.community.louvain_communities(g, weight="weight", seed=seed)
    comm_of = {n: i for i, c in enumerate(sorted(comms, key=len, reverse=True)) for n in c}
    out = {}
    for n in g.nodes:
        out[n] = {
            "grado": deg[n], "forza": strength[n], "betweenness": btw[n],
            "closeness": clo[n], "eigenvector": eig.get(n, 0.0), "comunita": comm_of[n],
        }
        g.nodes[n].update(out[n])
    g.graph.update({
        "nodi": g.number_of_nodes(), "archi": g.number_of_edges(),
        "densita": nx.density(g), "componenti": nx.number_connected_components(g),
        "nodi_componente_principale": giant.number_of_nodes(),
        **({} if rapida else {"clustering_medio": nx.average_clustering(g, weight="weight")}),
        "comunita": len(comms), "modularita": nx.community.modularity(g, comms, weight="weight"),
    })
    return out
