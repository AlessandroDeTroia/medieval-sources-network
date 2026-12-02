"""Misure di rete su NetworkX: adatte a reti piccole come una singola cronaca.

Pesi e distanze: Newman 2001, Opsahl et al. 2010 (la distanza di un arco è 1/peso).
Betweenness: Freeman 1977, Brandes 2001; oltre EXACT_LIMIT nodi è stimata da un campione di pivot
con seme fisso (Brandes e Pich 2007), e il numero di pivot è dichiarato tra le statistiche della rete.
Closeness: Freeman 1978/79.
Eigenvector: Bonacich 1987 (sulla componente principale). Comunità: Blondel et al. 2008,
con seme fisso perché il risultato sia riproducibile.
"""
from __future__ import annotations

import math

import networkx as nx


EXACT_LIMIT = 1000      # nodi oltre i quali la betweenness è stimata
PIVOTS = 500


def measures(g: nx.Graph, seed: int = 42) -> dict[str, dict]:
    deg = dict(g.degree())
    strength = dict(g.degree(weight="weight"))
    n_nodes = g.number_of_nodes()
    if n_nodes > EXACT_LIMIT:
        k = min(PIVOTS, n_nodes)
        btw = nx.betweenness_centrality(g, k=k, seed=seed, weight="distanza", normalized=True)
        g.graph["betweenness_pivot"] = k
    else:
        btw = nx.betweenness_centrality(g, weight="distanza", normalized=True)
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
        "clustering_medio": nx.average_clustering(g, weight="weight"),
        "comunita": len(comms), "modularita": nx.community.modularity(g, comms, weight="weight"),
    })
    return out
