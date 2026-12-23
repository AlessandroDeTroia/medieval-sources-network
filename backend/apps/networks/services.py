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
from datetime import date

import networkx as nx
from django.conf import settings
from django.db.models import Q

from apps.factoids.models import Mention, Provenance
from apps.prosopography.models import Entity
from apps.prosopography.vista import Vista
from apps.networks.models import NetworkRun, NetworkSpec
from apps.sources.models import Concordanza, Document, SourceVersion
from rfm.network import measures
from rfm.errori import DatiNonValidi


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
    weight: dict[str, float] = field(default_factory=dict)       # unità → peso aoristico (1 senza periodo)
    document: dict[str, int] = field(default_factory=dict)       # unità → documento
    excluded: dict[str, set[int]] = field(default_factory=lambda: {"non_datati": set(), "fuori_periodo": set()})
    ereditate: dict[int, str] = field(default_factory=dict)      # documento pesato con una data ereditata → origine
    # documenti che una concordanza accettata dice essere lo stesso atto (REQ-VAL-32) → il documento che li rappresenta
    atto: dict[int, int] = field(default_factory=dict)
    concordanze: list[tuple[int, int]] = field(default_factory=list)  # le coppie usate, nell'impronta della rete
    vita: object | None = None                                   # il filtro «solo persone in vita», se chiesto (REQ-ANA-35)

    def without(self, group: dict[str, object], value: object) -> "Units":
        """Le stesse unità senza quelle di una sezione o di una fonte."""
        keep = {k for k in self.units if group[k] != value}
        kept = Units(section={k: v for k, v in self.section.items() if k in keep},
                     source={k: v for k, v in self.source.items() if k in keep},
                     weight={k: v for k, v in self.weight.items() if k in keep},
                     document={k: v for k, v in self.document.items() if k in keep},
                     labels=self.labels, kinds=self.kinds, atto=self.atto, concordanze=self.concordanze,
                     vita=self.vita)
        kept.units = defaultdict(set, {k: v for k, v in self.units.items() if k in keep})
        nodes = {e for members in kept.units.values() for e in members}
        kept.counts = defaultdict(int, {e: c for e, c in self.counts.items() if e in nodes})
        return kept

    def without_section(self, section: str) -> "Units":
        return self.without(self.section, section)

    def without_source(self, version_id: int) -> "Units":
        return self.without(self.source, version_id)


def period_bounds(filters: dict | None) -> tuple[date, date] | None:
    """Periodo dei filtri (anni «dal» e «al», inclusi), o None se non è indicato."""
    filters = filters or {}
    if filters.get("dal") is None and filters.get("al") is None:
        return None
    start = int(filters.get("dal") or 1)
    end = int(filters.get("al") or 9999)
    return date(min(start, end), 1, 1), date(max(start, end), 12, 31)


def aoristic_weight(not_before: date | None, not_after: date | None, period: tuple[date, date]) -> float | None:
    """Quota dell'intervallo di datazione che cade nel periodo (Ratcliffe 2000); None se il documento non è datato.

    Ogni giorno dell'intervallo ha lo stesso peso: un atto datato «1269-1270» pesa 0,5 nel 1270.
    """
    if not_before is None and not_after is None:
        return None
    a, b = not_before or not_after, not_after or not_before
    if a > b:
        a, b = b, a
    overlap = (min(b, period[1]) - max(a, period[0])).days + 1
    return max(overlap, 0) / ((b - a).days + 1)


def collect_units(versions, kinds: list[str], unit: str = "sentence", include_inferred: bool = False,
                  filters: dict | None = None, entita: set[int] | None = None) -> Units:
    """Legge le menzioni e le raggruppa per unità (frase, paragrafo o documento), con le entità canoniche.

    Con un periodo nei filtri ogni unità pesa quanto la parte della datazione del suo documento che cade
    nel periodo (peso aoristico); i documenti non datati e quelli fuori periodo restano fuori e si contano.
    Con ``filters["date"] == "ereditate"`` un documento senza data propria usa quella della fonte o della
    raccolta (REQ-ARR-26); quali documenti l'hanno usata resta in ``Units.ereditate``.

    I documenti che una concordanza accettata dice essere lo stesso atto, una sua copia o il suo regesto (REQ-VAL-32)
    si legano in ``Units.atto``: la rete conta una volta sola la co-presenza che l'atto attesta in più edizioni.
    Con ``filters["concordanze"] == "separate"`` ogni documento conta da sé, come prima.

    Con ``filters["vita"]`` una persona conta in un documento solo se poteva essere in vita negli anni del documento che
    cadono nel periodo (REQ-ANA-35, ``apps.networks.vita``); chi è uscito resta contato in ``Units.vita``.

    Con ``entita`` si leggono solo le menzioni di quelle schede, per una rete ego: i legami tra loro sono gli stessi
    della rete intera. Si leggono per intero anche i documenti con una concordanza accettata, perché un atto può legarne
    due che le citano attraverso un terzo che cita solo altri.
    """
    # Si leggono solo le colonne che servono, senza costruire oggetti: con decine di edizioni e centinaia di migliaia
    # di menzioni la lettura degli oggetti completi era la parte più lenta dell'esplorazione (REQ-NF-06).
    qs = Mention.objects.filter(segment__document__version__in=versions, entity__kind__in=kinds or ["person"]).nelle_reti()
    vista = Vista.da_filtri(filters)                # vista comune, o le decisioni personali registrate nei filtri
    if not include_inferred:
        qs = qs.exclude(provenance=Provenance.INFERENCE)
    if entita is not None:
        coppie = Concordanza.objects.filter(stato=Concordanza.Stato.ACCETTATA, relazione__in=CONCORDANZE_STESSO_ATTO)
        concordanti = {d for c in coppie.values_list("documento_a_id", "documento_b_id") for d in c}
        qs = qs.filter(Q(entity_id__in=entita) | Q(segment__document__in=concordanti))
    period = period_bounds(filters)
    u = Units()
    doc_weight: dict[int, float | None] = {}
    eredi = None
    if period and (filters or {}).get("date") == "ereditate":
        from apps.sources.datazione import per_documento
        eredi = per_documento(Document.objects.filter(version__in=versions))
    from apps.networks import vita
    u.vita = vita.filtro(filters, vista, period)
    esclusi = vista.esclusi_comuni()
    canonico: dict[int, int] = {}
    righe = qs.values_list("entity_id", "entity__kind", "segment_id", "segment__paragraph", "segment__document_id",
                           "segment__document__xml_id", "segment__document__version_id",
                           "segment__document__date_not_before", "segment__document__date_not_after", "provenance")
    for ent, kind, seg, par, doc, xml_id, ver, dnb, dna, prov in righe.iterator(chunk_size=20000):
        eid = canonico.get(ent)
        if eid is None:
            eid = canonico[ent] = vista.canonico(ent)
        if vista.esclusa_id(ent, eid, esclusi):
            continue
        w = 1
        if period:
            if doc not in doc_weight:
                doc_weight[doc] = aoristic_weight(dnb, dna, period)
                d = eredi.get(doc) if eredi is not None and doc_weight[doc] is None else None
                if d is not None:
                    doc_weight[doc] = aoristic_weight(d.da, d.a, period)
                    if doc_weight[doc]:
                        u.ereditate[doc] = d.origine
            w = doc_weight[doc]
            if w is None:
                u.excluded["non_datati"].add(doc)
                continue
            if w == 0:
                u.excluded["fuori_periodo"].add(doc)
                continue
        if u.vita and kind == "person":
            d = eredi.get(doc) if eredi is not None and dnb is None and dna is None else None
            if not u.vita.conta(eid, *((d.da, d.a) if d is not None else (dnb, dna))):
                continue
        if unit == "document":                          # fonti documentarie: co-presenza nello stesso atto
            key = f"d{doc}"
        elif unit == "sentence":
            key = str(seg)
        else:
            key = f"{doc}|{par}"
        u.units[key].add(eid)
        u.weight[key] = w
        u.document[key] = doc
        u.section[key] = xml_id
        u.source[key] = ver
        u.counts[eid] += 1
        u.inferred[eid] += prov == Provenance.INFERENCE
        u.kinds.setdefault(eid, kind)
    if (filters or {}).get("concordanze") != "separate":
        u.atto, u.concordanze = atti_concordanti(set(u.document.values()))
    ids = list(u.counts)
    for i in range(0, len(ids), 20000):                 # il nome della scheda canonica
        u.labels.update(Entity.objects.filter(pk__in=ids[i:i + 20000]).values_list("pk", "label"))
    return u


#: relazioni di concordanza per cui due documenti attestano lo stesso atto; «citato» è un altro atto
CONCORDANZE_STESSO_ATTO = ("stesso_atto", "copia", "regesto")


def atti_concordanti(documenti: set[int]) -> tuple[dict[int, int], list[tuple[int, int]]]:
    """Dai documenti della rete, quelli che le concordanze accettate legano: documento → rappresentante dell'atto
    (il documento più antico nel database del gruppo, unione e ricerca), e le coppie usate."""
    if len(documenti) < 2:
        return {}, []
    coppie = sorted(Concordanza.objects.filter(
        stato=Concordanza.Stato.ACCETTATA, relazione__in=CONCORDANZE_STESSO_ATTO,
        documento_a_id__in=documenti, documento_b_id__in=documenti).values_list("documento_a_id", "documento_b_id"))
    padre: dict[int, int] = {}

    def radice(x: int) -> int:
        while padre.setdefault(x, x) != x:
            padre[x] = padre[padre[x]]
            x = padre[x]
        return x
    for a, b in coppie:
        ra, rb = radice(a), radice(b)
        if ra != rb:
            padre[max(ra, rb)] = min(ra, rb)
    return {d: radice(d) for d in padre}, [tuple(c) for c in coppie]


def graph_from_units(u: Units) -> nx.Graph:
    """La rete di co-occorrenza. La co-presenza di due entità in un atto attestato da più documenti concordanti
    (``Units.atto``) vale quanto nel documento che la attesta di più, non la somma: due edizioni dello stesso atto
    non sono due incontri (REQ-VAL-32)."""
    g = nx.Graph()
    for eid in sorted(u.counts):                            # ordine fisso: risultati riproducibili
        g.add_node(eid, label=u.labels[eid], tipo=u.kinds[eid], menzioni=u.counts[eid],
                   menzioni_inferite=u.inferred.get(eid, 0))
    per_atto: dict[tuple[int, int, int], dict[int, float]] = defaultdict(lambda: defaultdict(int))
    for key, members in u.units.items():
        w = u.weight.get(key, 1)
        atto = u.atto.get(u.document.get(key)) if u.atto else None
        for a, b in itertools.combinations(sorted(members), 2):
            if atto is not None:
                per_atto[(atto, a, b)][u.document[key]] += w
            elif g.has_edge(a, b):
                g[a][b]["weight"] += w
            else:
                g.add_edge(a, b, weight=w)
    for (_, a, b), per_doc in sorted(per_atto.items()):
        w = max(per_doc.values())
        if g.has_edge(a, b):
            g[a][b]["weight"] += w
        else:
            g.add_edge(a, b, weight=w)
    if u.concordanze:
        g.graph["documenti_concordanti"] = len(u.atto)
        g.graph["atti_concordanti"] = len(set(u.atto.values()))
        g.graph["concordanze"] = [list(c) for c in u.concordanze]
    if u.vita:
        g.graph["date_di_vita"] = u.vita.impronta({*u.counts, *u.vita.non_in_vita})
    for _, _, d in g.edges(data=True):
        if isinstance(d["weight"], float):
            d["weight"] = round(d["weight"], 4)
        d["distanza"] = 1.0 / d["weight"]
    return g


def persone_dei_filtri(value) -> list[int]:
    """Le persone di una rete ego: un numero (come nelle reti salvate prima) o un elenco di numeri."""
    if value in (None, "", []):
        return []
    items = value if isinstance(value, (list, tuple)) else [value]
    return sorted({int(x) for x in items})


def ego_filter(g: nx.Graph, center, radius: int = 1) -> nx.Graph:
    """Rete ego: la persona, chi è a distanza «raggio» e i legami tra loro (Crossley et al. 2015).

    Con più persone, l'unione delle loro reti ego e tutti i legami tra chi vi compare: si vede così
    se le cerchie si toccano e attraverso chi.
    """
    centers = persone_dei_filtri(center)
    if not centers:
        return g
    r = max(1, min(int(radius), 2))
    nodes: set = set()
    for c in centers:
        if c in g:
            nodes |= set(nx.single_source_shortest_path_length(g, c, cutoff=r))
    ego = g.subgraph(nodes).copy()
    ego.graph.update(g.graph)
    return ego


def build_graph(spec: NetworkSpec, versions, units: Units | None = None, relazioni=None) -> nx.Graph:
    """La rete di una specifica: la co-presenza e, se nei filtri ci sono livelli accesi, le relazioni dichiarate di
    quei livelli con i pesi combinati (REQ-ANA-15); poi la rete ego delle persone scelte.

    ``relazioni`` (una ``livelli.Raccolta``) evita di rileggerle quando chi chiama le ha già raccolte."""
    filters = spec.filters or {}
    if units is None:
        units = collect_units(versions, spec.kinds, spec.unit, spec.include_inferred, filters)
    g = graph_from_units(units)
    if (filters.get("livelli") or {}).get("accesi"):
        from apps.networks import livelli
        if relazioni is None:
            relazioni = livelli.raccogli(versions, spec.kinds, spec.include_inferred, filters)
        g = livelli.sovrapponi(g, units, relazioni, filters["livelli"])
    return ego_filter(g, filters.get("persona"), int(filters.get("raggio") or 1))


def riduci(g: nx.Graph, limite: int, da_tenere=()) -> tuple[nx.Graph, dict | None]:
    """La rete mostrata: se supera ``limite`` nodi, i nodi più legati (forza, cioè la somma dei pesi dei legami,
    sull'intera rete) con i legami tra loro, più le persone scelte. Prima il quadro e il contesto di ciò che
    interessa, poi l'espansione a richiesta (van Ham e Perer 2009, doi:10.1109/TVCG.2009.108)."""
    if limite <= 0 or g.number_of_nodes() <= limite:
        return g, None
    forza = dict(g.degree(weight="weight"))
    scelti = [n for n in da_tenere if n in g]
    ordine = sorted((n for n in g if n not in set(scelti)), key=lambda n: (-forza[n], n))
    tenuti = set(scelti) | set(ordine[:max(0, limite - len(scelti))])
    sub = g.subgraph(tenuti).copy()
    info = {"nodi_totali": g.number_of_nodes(), "archi_totali": g.number_of_edges(), "nodi": sub.number_of_nodes(),
            "archi": sub.number_of_edges(), "limite": limite, "criterio": "forza",
            "forza_minima": min((forza[n] for n in tenuti if n not in set(scelti)), default=0)}
    return sub, info


def analyse(spec: NetworkSpec, versions: list[SourceVersion], units: Units | None = None, limite: int = 0,
            pivot: int | None = None, grafo: nx.Graph | None = None) -> dict:
    """Costruisce la rete e ne calcola misure, parametri e impronta, senza salvarla.

    ``units`` evita di rileggere le menzioni quando chi chiama le ha già raccolte con la stessa specifica.
    Con ``limite`` (esplorazione) la rete oltre quella dimensione si riduce ai nodi più legati e le misure si
    calcolano sulla rete mostrata, con ``pivot`` pivot per le stime: il risultato lo dichiara in ``ridotta``.
    Le reti salvate si calcolano sempre intere (REQ-NF-06). ``grafo`` è la rete già costruita da chi chiama.
    Con i livelli accesi (REQ-ANA-15) ``strati`` descrive gli archi che hanno relazioni dichiarate.
    """
    g = grafo if grafo is not None else build_graph(spec, versions, units)
    g, ridotta = riduci(g, limite, persone_dei_filtri((spec.filters or {}).get("persona")))
    m = measures(g, pivot=pivot, rapida=bool(limite)) if g.number_of_edges() else {}
    stats = {k: v for k, v in g.graph.items() if isinstance(v, (int, float))}
    stats.setdefault("nodi", g.number_of_nodes())
    stats.setdefault("archi", g.number_of_edges())
    params = {"metodo": spec.method, "unita": spec.unit, "tipi": spec.kinds, "include_inferenze": spec.include_inferred,
              "filtri": spec.filters, "versioni": {v.pk: v.sha256 for v in versions},
              "profilo": str(spec.profile) if spec.profile else None}
    if g.graph.get("concordanze"):                  # le concordanze usate fanno parte della rete: nell'impronta
        params["concordanze"] = g.graph["concordanze"]
    if g.graph.get("date_di_vita"):                 # le date lette da Wikidata cambiano: l'impronta dice quali
        params["date_di_vita"] = g.graph["date_di_vita"]
    edges = sorted([a, b, d["weight"]] for a, b, d in g.edges(data=True))
    nodes = [[n, d["label"], d["menzioni"], d["tipo"], d["menzioni_inferite"]] for n, d in g.nodes(data=True)]
    out = {"params": params, "stats": stats, "nodes": nodes, "edges": edges, "ridotta": ridotta,
           "measures": {str(k): v for k, v in m.items()}, "sha256": fingerprint(params, edges)}
    if ((spec.filters or {}).get("livelli") or {}).get("accesi"):
        from apps.networks import livelli
        righe, totale = livelli.archi(g)
        out["strati"] = {"archi": righe, "totale": totale,      # avvertenze sulla rete mostrata, non su quella intera
                         "avvertenze": livelli.avvertenze(g, spec.filters["livelli"], livelli.etichette())}
    return out


def fingerprint(params: dict, edges: list) -> str:
    """Impronta di una rete: parametri (con versioni delle fonti e filtri) e archi pesati."""
    return hashlib.sha256(json.dumps({"params": params, "edges": edges}, sort_keys=True).encode()).hexdigest()


def compute(spec: NetworkSpec, version_ids: list[int]) -> NetworkRun:
    versions = list(SourceVersion.objects.filter(pk__in=version_ids))
    result = analyse(spec, versions)
    result.pop("ridotta", None)                         # la rete salvata è sempre intera
    result.pop("strati", None)                          # si rileggono dall'esplorazione con gli stessi filtri
    run = NetworkRun.objects.create(spec=spec, **result)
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
                 autore="Alessandro De Troia (ORCID 0009-0004-0661-6516) – Medieval Sources Network",
                 crediti=settings.MSN_PROJECT["crediti"])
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
        raise DatiNonValidi(f"formato non previsto: {fmt} (disponibili: {', '.join(EXPORT_FORMATS)})")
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
