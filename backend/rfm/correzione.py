"""Quanto cambia una rete quando si corregge un'identità: due schede unite o una divisa (REQ-VAL-22).

Rossi, Villa-Vialaneix e Hautefeuille (2014) avvertono che le centralità sono molto sensibili a questi errori: una
persona divisa ne perde, due persone unite ne guadagnano, spesso come falso ponte. Dopo la correzione si rifà la rete e
si confronta con quella di prima:

- **centralità**: grado, forza (somma dei pesi) e betweenness delle schede corrette, con il posto in classifica, e le
  altre schede che si spostano di più; per l'intera classifica il tau di Kendall e i primi dieci che restano. Sulle reti
  grandi la betweenness è una stima, e le due reti usano gli **stessi pivot**, scelti tra i nodi comuni: con pivot
  diversi si vedrebbe la differenza dei campioni e non quella della correzione;
- **comunità**: l'algoritmo di Louvain dà risultati un po' diversi a ogni avvio (Blondel et al. 2008), quindi una sola
  partizione prima e una dopo non dicono nulla. Si ripete con più semi e si confrontano le partizioni con l'indice di
  Rand corretto (Hubert e Arabie 1985): quanto si somigliano quelle di prima e quelle di dopo, e quanto si somigliano
  tra loro quelle di prima. Se le due somiglianze sono vicine, la correzione non ha cambiato i gruppi.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import random
from collections import Counter
from itertools import combinations, product
from math import comb

import networkx as nx

from rfm.network import EXACT_LIMIT
from rfm.robustness import kendall, top_overlap

MODULO = "rfm.correzione"
VERSIONE = "0.1"
REFERENCES = ["Rossi, Villa-Vialaneix e Hautefeuille 2014", "Freeman 1977", "Brandes e Pich 2007", "Kendall 1938",
              "Blondel et al. 2008", "Hubert e Arabie 1985"]
SEMI = (42, 43, 44, 45, 46)                 # avvii di Louvain
LAVORO, PIVOT_MINIMI, PIVOT_MASSIMI = 2_000_000, 32, 200       # pivot × (nodi + archi): il calcolo resta in pochi secondi
MISURE = ("grado", "forza", "betweenness")
PRIMI = 10
ALTRE = 5                                   # altre schede mostrate: quelle che si spostano di più
IN_VISTA = 50                               # tra le prime tante per betweenness: più giù i posti cambiano per un nulla
#: sotto questa differenza tra le due somiglianze i gruppi si considerano gli stessi
TOLLERANZA_COMUNITA = .05


def rand_corretto(a: dict, b: dict) -> float:
    """Indice di Rand corretto tra due partizioni (nodo → gruppo) sui nodi comuni: 1 se uguali, circa 0 se a caso."""
    nodi = a.keys() & b.keys()
    if len(nodi) < 2:
        return 1.0
    insieme = sum(comb(n, 2) for n in Counter((a[x], b[x]) for x in nodi).values())
    di_a = sum(comb(n, 2) for n in Counter(a[x] for x in nodi).values())
    di_b = sum(comb(n, 2) for n in Counter(b[x] for x in nodi).values())
    atteso = di_a * di_b / comb(len(nodi), 2)
    massimo = (di_a + di_b) / 2
    return 1.0 if massimo == atteso else (insieme - atteso) / (massimo - atteso)


def _pivot(prima: nx.Graph, dopo: nx.Graph, corrette: set) -> list | None:
    """Gli stessi pivot per le due reti, o None se sono abbastanza piccole per il calcolo esatto."""
    n = max(prima.number_of_nodes(), dopo.number_of_nodes())
    if n <= EXACT_LIMIT:
        return None
    comuni = sorted((prima.nodes & dopo.nodes) - corrette)
    archi = max(prima.number_of_edges(), dopo.number_of_edges())
    quanti = min(PIVOT_MASSIMI, max(PIVOT_MINIMI, LAVORO // (n + archi)), len(comuni))
    return random.Random(SEMI[0]).sample(comuni, quanti)


def _betweenness(g: nx.Graph, pivot: list | None) -> dict:
    if pivot is None:
        return nx.betweenness_centrality(g, weight="distanza", normalized=True)
    stima = nx.betweenness_centrality_subset(g, pivot, list(g), normalized=True, weight="distanza")
    return {x: v * g.number_of_nodes() / len(pivot) for x, v in stima.items()}


def _posti(valori: dict) -> dict:
    """Posto in classifica: 1 per il valore più alto, lo stesso posto a parità."""
    posto, out, precedente = 0, {}, None
    for i, (x, v) in enumerate(sorted(valori.items(), key=lambda t: -t[1]), start=1):
        if v != precedente:
            posto, precedente = i, v
        out[x] = posto
    return out


def _misure(g: nx.Graph, pivot: list | None) -> dict[str, dict]:
    return {"grado": dict(g.degree()), "forza": dict(g.degree(weight="weight")), "betweenness": _betweenness(g, pivot)}


def _comunita(g: nx.Graph) -> list[dict]:
    out = []
    for seme in SEMI:
        gruppi = nx.community.louvain_communities(g, weight="weight", seed=seme) if g.number_of_edges() else [{x} for x in g]
        out.append({x: i for i, c in enumerate(gruppi) for x in c})
    return out


def _media(valori: list[float]) -> float:
    return sum(valori) / len(valori)


def confronta(prima: nx.Graph, dopo: nx.Graph, schede_prima: list, schede_dopo: list) -> dict:
    """Che cosa cambia tra le due reti; ``schede_prima`` e ``schede_dopo`` sono le schede corrette in ciascuna."""
    corrette = {*schede_prima, *schede_dopo}
    pivot = _pivot(prima, dopo, corrette)
    ma, mb = _misure(prima, pivot), _misure(dopo, pivot)
    pa, pb = ({m: _posti(v) for m, v in x.items()} for x in (ma, mb))

    def scheda(g: nx.Graph, misure: dict, posti: dict, x) -> dict:
        return {"id": x, "nome": g.nodes[x]["label"], **{m: round(misure[m][x], 6) for m in MISURE},
                "posti": {m: posti[m][x] for m in MISURE}}

    altre = (prima.nodes & dopo.nodes) - corrette
    in_vista = [x for x in altre if min(pa["betweenness"][x], pb["betweenness"][x]) <= IN_VISTA
                and pa["betweenness"][x] != pb["betweenness"][x]]
    in_vista.sort(key=lambda x: (-abs(pa["betweenness"][x] - pb["betweenness"][x]), pb["betweenness"][x], x))
    comuni_a, comuni_b = ({m: {x: v[m][x] for x in altre} for m in MISURE} for v in (ma, mb))
    ca, cb = _comunita(prima), _comunita(dopo)
    solo = lambda partizioni: [{x: c[x] for x in altre} for c in partizioni]
    ra, rb = solo(ca), solo(cb)
    # semi diversi anche tra prima e dopo: con lo stesso seme le partizioni si somiglierebbero di più per costruzione
    stabilita = _media([rand_corretto(ra[i], ra[j]) for i, j in combinations(range(len(SEMI)), 2)])
    somiglianza = _media([rand_corretto(ra[i], rb[j]) for i, j in product(range(len(SEMI)), repeat=2) if i != j])

    def insieme(partizioni: list[dict], schede: list) -> int | None:
        presenti = [x for x in schede if x in partizioni[0]]
        return sum(len({c[x] for x in presenti}) == 1 for c in partizioni) if len(presenti) > 1 else None

    return {
        "prima": {"nodi": prima.number_of_nodes(), "archi": prima.number_of_edges(),
                  "schede": [scheda(prima, ma, pa, x) for x in schede_prima if x in prima]},
        "dopo": {"nodi": dopo.number_of_nodes(), "archi": dopo.number_of_edges(),
                 "schede": [scheda(dopo, mb, pb, x) for x in schede_dopo if x in dopo]},
        "altre": [{"id": x, "nome": dopo.nodes[x]["label"], "prima": pa["betweenness"][x], "dopo": pb["betweenness"][x]}
                  for x in in_vista[:ALTRE]],
        "classifica": {m: {"tau": kendall(comuni_a[m], comuni_b[m]), "primi": top_overlap(comuni_a[m], comuni_b[m], PRIMI)}
                       for m in ("forza", "betweenness")},
        "comunita": {"prima": round(_media([len(set(c.values())) for c in ca]), 1),
                     "dopo": round(_media([len(set(c.values())) for c in cb]), 1),
                     "somiglianza": round(somiglianza, 3), "stabilita": round(stabilita, 3),
                     "cambiano": stabilita - somiglianza > TOLLERANZA_COMUNITA, "prove": len(SEMI),
                     "insieme_prima": insieme(ca, schede_prima), "insieme_dopo": insieme(cb, schede_dopo)},
        "pivot": len(pivot) if pivot else None, "modulo": f"{MODULO} {VERSIONE}",
    }
