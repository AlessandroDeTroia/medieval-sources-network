"""Calcolo di una rete dall'archivio di lavoro, con parametri e impronta salvati.

Riferimenti per i parametri: Newman 2001 e Opsahl et al. 2010 (pesi e distanze),
Freeman 1978/79 e Brandes 2001 (betweenness), Bonacich 1987 (eigenvector),
Blondel et al. 2008 (comunità). Co-occorrenza per documento: proiezione a una modalità della
rete di affiliazione attori–documenti (Breiger 1974; Wasserman e Faust 1994, cap. 8).
"""
from __future__ import annotations

import csv
import hashlib
import io
import itertools
import json
from collections import defaultdict
from dataclasses import dataclass, field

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


@dataclass
class Units:
    """Rete bimodale unità di testo × entità, da cui si proietta la rete di co-occorrenza."""
    units: dict[str, set[int]] = field(default_factory=lambda: defaultdict(set))
    section: dict[str, str] = field(default_factory=dict)        # unità → sezione della fonte (xml:id)
    source: dict[str, int] = field(default_factory=dict)         # unità → versione della fonte
    labels: dict[int, str] = field(default_factory=dict)
    kinds: dict[int, str] = field(default_factory=dict)
    counts: dict[int, int] = field(default_factory=lambda: defaultdict(int))
    inferred: dict[int, int] = field(default_factory=lambda: defaultdict(int))

    def without(self, group: dict[str, object], value: object) -> "Units":
        """Le stesse unità senza quelle di una sezione o di una fonte."""
        keep = {k for k in self.units if group[k] != value}
        kept = Units(section={k: v for k, v in self.section.items() if k in keep},
                     source={k: v for k, v in self.source.items() if k in keep},
                     labels=self.labels, kinds=self.kinds)
        kept.units = defaultdict(set, {k: v for k, v in self.units.items() if k in keep})
        nodes = {e for members in kept.units.values() for e in members}
        kept.counts = defaultdict(int, {e: c for e, c in self.counts.items() if e in nodes})
        return kept

    def without_section(self, section: str) -> "Units":
        return self.without(self.section, section)

    def without_source(self, version_id: int) -> "Units":
        return self.without(self.source, version_id)


def collect_units(versions, kinds: list[str], unit: str = "sentence", include_inferred: bool = False) -> Units:
    """Legge le menzioni e le raggruppa per unità (frase o paragrafo), con le entità canoniche."""
    qs = (Mention.objects.filter(segment__document__version__in=versions, entity__kind__in=kinds or ["person"])
          .select_related("entity", "entity__merged_into", "segment", "segment__document"))
    if not include_inferred:
        qs = qs.exclude(provenance=Provenance.INFERENCE)
    u = Units()
    for m in qs.iterator(chunk_size=5000):
        if m.entity.attrs.get("escluso_dalle_reti"):
            continue
        eid = _canonical(m.entity)
        if unit == "document":                          # fonti documentarie: co-presenza nello stesso atto
            key = f"d{m.segment.document_id}"
        elif unit == "sentence":
            key = str(m.segment_id)
        else:
            key = f"{m.segment.document_id}|{m.segment.paragraph}"
        u.units[key].add(eid)
        u.section[key] = m.segment.document.xml_id
        u.source[key] = m.segment.document.version_id
        u.counts[eid] += 1
        u.inferred[eid] += m.provenance == Provenance.INFERENCE
        u.labels.setdefault(eid, m.entity.label if eid == m.entity.pk else m.entity.merged_into.label)
        u.kinds.setdefault(eid, m.entity.kind)
    return u


def graph_from_units(u: Units) -> nx.Graph:
    g = nx.Graph()
    for eid in sorted(u.counts):                            # ordine fisso: risultati riproducibili
        g.add_node(eid, label=u.labels[eid], tipo=u.kinds[eid], menzioni=u.counts[eid],
                   menzioni_inferite=u.inferred.get(eid, 0))
    for members in u.units.values():
        for a, b in itertools.combinations(sorted(members), 2):
            if g.has_edge(a, b):
                g[a][b]["weight"] += 1
            else:
                g.add_edge(a, b, weight=1)
    for _, _, d in g.edges(data=True):
        d["distanza"] = 1.0 / d["weight"]
    return g


def build_graph(spec: NetworkSpec, versions) -> nx.Graph:
    return graph_from_units(collect_units(versions, spec.kinds, spec.unit, spec.include_inferred))


def compute(spec: NetworkSpec, version_ids: list[int]) -> NetworkRun:
    versions = list(SourceVersion.objects.filter(pk__in=version_ids))
    g = build_graph(spec, versions)
    m = measures(g) if g.number_of_edges() else {}
    stats = {k: v for k, v in g.graph.items() if isinstance(v, (int, float))}
    params = {"metodo": spec.method, "unita": spec.unit, "tipi": spec.kinds, "include_inferenze": spec.include_inferred,
              "filtri": spec.filters, "versioni": {v.pk: v.sha256 for v in versions},
              "profilo": str(spec.profile) if spec.profile else None}
    edges = sorted([a, b, d["weight"]] for a, b, d in g.edges(data=True))
    nodes = [[n, d["label"], d["menzioni"], d["tipo"], d["menzioni_inferite"]] for n, d in g.nodes(data=True)]
    payload = json.dumps({"params": params, "edges": edges}, sort_keys=True)
    run = NetworkRun.objects.create(spec=spec, params=params, stats=stats, nodes=nodes, edges=edges,
                                    measures={str(k): v for k, v in m.items()},
                                    sha256=hashlib.sha256(payload.encode()).hexdigest())
    run.versions.set(versions)
    return run


# ----------------------------------------------------------------- esportazione
EXPORT_FORMATS = {
    "graphml": ("application/graphml+xml", "graphml"),
    "gexf": ("application/gexf+xml", "gexf"),
    "csv-nodi": ("text/csv", "csv"),
    "csv-archi": ("text/csv", "csv"),
}
NODE_COLUMNS = ["grado", "forza", "betweenness", "closeness", "eigenvector", "comunita"]


def run_graph(run: NetworkRun) -> nx.Graph:
    """Ricostruisce dal risultato salvato la rete con attributi, misure e parametri."""
    g = nx.Graph(rete=run.spec.name, impronta=run.sha256,
                 parametri=json.dumps(run.params, ensure_ascii=False, sort_keys=True),
                 autore="Alessandro De Troia (ORCID 0009-0004-0661-6516) – Medieval Sources Network")
    for node in run.nodes:
        nid, label, menzioni, tipo, inferite = (list(node) + [None, None])[:5]
        g.add_node(nid, label=label, tipo=tipo or "", menzioni=menzioni, menzioni_inferite=inferite or 0,
                   **{k: v for k, v in run.measures.get(str(nid), {}).items() if k in NODE_COLUMNS})
    for a, b, w in run.edges:
        g.add_edge(a, b, weight=w)
    return g


def export_run(run: NetworkRun, fmt: str) -> tuple[bytes, str, str]:
    """Esporta una rete calcolata: (contenuto, tipo MIME, nome del file)."""
    if fmt not in EXPORT_FORMATS:
        raise ValueError(f"formato non previsto: {fmt} (disponibili: {', '.join(EXPORT_FORMATS)})")
    content_type, ext = EXPORT_FORMATS[fmt]
    g = run_graph(run)
    if fmt == "graphml":
        data = "\n".join(nx.generate_graphml(g)).encode()
    elif fmt == "gexf":
        data = "\n".join(nx.generate_gexf(g)).encode()
    else:
        buf = io.StringIO()
        w = csv.writer(buf)
        if fmt == "csv-nodi":
            w.writerow(["id", "etichetta", "tipo", "menzioni", "menzioni_inferite", *NODE_COLUMNS])
            for n, d in sorted(g.nodes(data=True), key=lambda x: -x[1].get("forza", 0)):
                w.writerow([n, d["label"], d["tipo"], d["menzioni"], d["menzioni_inferite"],
                            *[d.get(c, "") for c in NODE_COLUMNS]])
        else:
            w.writerow(["sorgente", "destinazione", "etichetta_sorgente", "etichetta_destinazione", "peso"])
            for a, b, d in sorted(g.edges(data=True), key=lambda x: -x[2]["weight"]):
                w.writerow([a, b, g.nodes[a]["label"], g.nodes[b]["label"], d["weight"]])
        data = buf.getvalue().encode("utf-8")
    return data, content_type, f"rete-{run.pk}-{fmt}.{ext}"
