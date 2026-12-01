"""Calcolo di una rete dall'archivio di lavoro, con parametri e impronta salvati.

Riferimenti per i parametri: Newman 2001 e Opsahl et al. 2010 (pesi e distanze),
Freeman 1978/79 e Brandes 2001 (betweenness), Bonacich 1987 (eigenvector),
Blondel et al. 2008 (comunità).
"""
from __future__ import annotations

import hashlib
import itertools
import json
from collections import defaultdict

import networkx as nx

from apps.factoids.models import Mention, Provenance
from apps.networks.models import NetworkRun, NetworkSpec
from apps.sources.models import SourceVersion
from rfm.network import measures


def _canonical(entity) -> int:
    seen = set()
    while entity.merged_into_id and entity.pk not in seen:
        seen.add(entity.pk)
        entity = entity.merged_into
    return entity.pk


def build_graph(spec: NetworkSpec, versions) -> nx.Graph:
    qs = (Mention.objects.filter(segment__document__version__in=versions, entity__kind__in=spec.kinds or ["person"])
          .select_related("entity", "entity__merged_into", "segment"))
    if not spec.include_inferred:
        qs = qs.exclude(provenance=Provenance.INFERENCE)
    units: dict[str, set[int]] = defaultdict(set)
    labels: dict[int, str] = {}
    counts: dict[int, int] = defaultdict(int)
    for m in qs.iterator(chunk_size=5000):
        if m.entity.attrs.get("escluso_dalle_reti"):
            continue
        eid = _canonical(m.entity)
        key = str(m.segment_id) if spec.unit == "sentence" else f"{m.segment.document_id}|{m.segment.paragraph}"
        units[key].add(eid)
        counts[eid] += 1
        labels.setdefault(eid, m.entity.label if eid == m.entity.pk else m.entity.merged_into.label)

    g = nx.Graph()
    for eid in sorted(counts):                              # ordine fisso: risultati riproducibili
        g.add_node(eid, label=labels[eid], menzioni=counts[eid])
    for members in units.values():
        for a, b in itertools.combinations(sorted(members), 2):
            if g.has_edge(a, b):
                g[a][b]["weight"] += 1
            else:
                g.add_edge(a, b, weight=1)
    for _, _, d in g.edges(data=True):
        d["distanza"] = 1.0 / d["weight"]
    return g


def compute(spec: NetworkSpec, version_ids: list[int]) -> NetworkRun:
    versions = list(SourceVersion.objects.filter(pk__in=version_ids))
    g = build_graph(spec, versions)
    m = measures(g) if g.number_of_edges() else {}
    stats = {k: v for k, v in g.graph.items() if isinstance(v, (int, float))}
    params = {"metodo": spec.method, "unita": spec.unit, "tipi": spec.kinds, "include_inferenze": spec.include_inferred,
              "filtri": spec.filters, "versioni": {v.pk: v.sha256 for v in versions},
              "profilo": str(spec.profile) if spec.profile else None}
    edges = sorted([a, b, d["weight"]] for a, b, d in g.edges(data=True))
    nodes = [[n, d["label"], d["menzioni"]] for n, d in g.nodes(data=True)]
    payload = json.dumps({"params": params, "edges": edges}, sort_keys=True)
    run = NetworkRun.objects.create(spec=spec, params=params, stats=stats, nodes=nodes, edges=edges,
                                    measures={str(k): v for k, v in m.items()},
                                    sha256=hashlib.sha256(payload.encode()).hexdigest())
    run.versions.set(versions)
    return run
