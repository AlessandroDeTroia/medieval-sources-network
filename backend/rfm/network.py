"""Costruzione delle reti di co-occorrenza e calcolo delle misure.

Prototipo su NetworkX: adatto a reti piccole come una singola cronaca.
Ogni rete porta con se' i parametri con cui e' stata generata.
"""
from __future__ import annotations

import csv
import itertools
import json
from collections import defaultdict
from pathlib import Path

import networkx as nx


def build(corpus, validator, extra_mentions=(), *, unit="sentence", kinds=("person",),
          include_inferred=False, name="rete") -> nx.Graph:
    ents = corpus.entities
    mentions = list(corpus.mentions) + (list(extra_mentions) if include_inferred else [])
    seg_div = {s.id: s.div for s in corpus.segments}
    seg_par = {s.id: f"{s.div}|{s.paragraph}" for s in corpus.segments}

    members: dict[str, dict[str, set]] = defaultdict(lambda: defaultdict(set))   # unita' -> entita' -> provenienze
    marked = defaultdict(int)
    inferred = defaultdict(int)
    for m in mentions:
        if not m.entity_id or m.entity_id not in ents or ents[m.entity_id].kind not in kinds:
            continue
        eid = validator.canonical_id(m.entity_id)
        if eid in validator.excluded:
            continue
        key = m.segment_id if unit == "sentence" else seg_par[m.segment_id]
        members[key][eid].add(m.provenance)
        if m.provenance == "prov-inference":
            inferred[eid] += 1
        else:
            marked[eid] += 1

    g = nx.Graph(name=name)
    for eid in sorted(set(marked) | set(inferred)):   # ordine fisso: risultati riproducibili
        e = ents[eid]
        ext = [x for x in e.external_ids if x not in validator.ignored_ids.get(eid, set())]
        g.add_node(eid, label=e.label, categoria=e.attrs.get("categoria", ""),
                   wikidata=ext[0] if ext else "", menzioni=marked[eid], menzioni_inferite=inferred[eid])

    for unit_id, ents_in in members.items():
        for a, b in itertools.combinations(sorted(ents_in), 2):
            only_inf = ents_in[a] == {"prov-inference"} or ents_in[b] == {"prov-inference"}
            if g.has_edge(a, b):
                g[a][b]["weight"] += 1
                g[a][b]["da_inferenza"] += int(only_inf)
            else:
                g.add_edge(a, b, weight=1, da_inferenza=int(only_inf))
    for a, b, d in g.edges(data=True):
        d["distanza"] = 1.0 / d["weight"]

    g.graph.update({
        "unita": unit, "tipi": ",".join(kinds), "include_inferenze": include_inferred,
        "fonte": corpus.source_id, "sha256_fonte": corpus.meta.get("sha256"),
        "escluse": len(validator.excluded), "ricondotte": len(validator.canonical),
    })
    return g


def measures(g: nx.Graph, seed: int = 42) -> dict[str, dict]:
    deg = dict(g.degree())
    strength = dict(g.degree(weight="weight"))
    btw = nx.betweenness_centrality(g, weight="distanza", normalized=True)
    clo = nx.closeness_centrality(g, distance="distanza")
    giant = g.subgraph(max(nx.connected_components(g), key=len))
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


def export(g: nx.Graph, outdir: str | Path, stem: str) -> list[Path]:
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    files = [outdir / f"{stem}.gexf", outdir / f"{stem}.graphml",
             outdir / f"{stem}_nodi.csv", outdir / f"{stem}_archi.csv", outdir / f"{stem}_parametri.json"]
    nx.write_gexf(g, files[0])
    nx.write_graphml(g, files[1])
    cols = ["id", "label", "categoria", "wikidata", "menzioni", "menzioni_inferite",
            "grado", "forza", "betweenness", "closeness", "eigenvector", "comunita"]
    with open(files[2], "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for n, d in sorted(g.nodes(data=True), key=lambda x: -x[1].get("forza", 0)):
            w.writerow([n] + [d.get(c, "") for c in cols[1:]])
    with open(files[3], "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["sorgente", "destinazione", "label_sorgente", "label_destinazione", "peso", "da_inferenza"])
        for a, b, d in sorted(g.edges(data=True), key=lambda x: -x[2]["weight"]):
            w.writerow([a, b, g.nodes[a]["label"], g.nodes[b]["label"], d["weight"], d["da_inferenza"]])
    files[4].write_text(json.dumps(g.graph, ensure_ascii=False, indent=2), encoding="utf-8")
    return files
