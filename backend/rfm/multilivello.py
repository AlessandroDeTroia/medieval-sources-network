"""Relazioni a più livelli: raccolta in strati, deduzioni brevi e misure multiplex (REQ-ARR-19, REQ-RET-02, REQ-ANA-16).

Ogni legame tra due schede ha un tipo del vocabolario comune (``config/relazioni.json``) e quindi uno o più livelli
semantici (parentela, politico, feudale…). La co-presenza nel testo è un livello a sé. Gli stessi nodi, legati in
modi diversi, formano una rete **multiplex**, caso particolare delle reti multilivello (Kivelä et al. 2014,
doi:10.1093/comnet/cnu016). Da qui:

- **misure per livello**: nodi, legami, densità, componenti, chi ha più legami;
- **sovrapposizione dei legami** tra due livelli (coppie collegate in entrambi) e media su tutti, come in
  Battiston, Nicosia e Latora (2014, doi:10.1103/PhysRevE.89.032804);
- **coefficiente di partecipazione** di ogni nodo ai livelli (stessi autori): 0 se tutti i legami stanno in un
  livello, 1 se sono divisi in parti uguali fra tutti;
- **contrasti**: chi è tra i più collegati in un livello e non ha legami in un altro. È la domanda di Padgett e
  Ansell (1993, doi:10.1086/230190) sui Medici; qui si dice sempre quanti legami ha l'altro livello, perché
  l'assenza in un livello povero di dati non dice nulla;
- **comunità per livello confrontate**: le comunità di Louvain (Blondel et al. 2008,
  doi:10.1088/1742-5468/2008/10/P10008) di ogni livello, confrontate a due a due sulle schede presenti in entrambi
  con l'informazione mutua normalizzata (Danon et al. 2005, doi:10.1088/1742-5468/2005/09/P09008) e l'indice di Rand
  corretto (Hubert, Arabie 1985, doi:10.1007/BF01908075); per i gruppi più grandi di un livello, in quanti gruppi
  dell'altro si dividono i loro membri.

**Deduzioni** (REQ-ARR-19). Due regole brevi e dichiarate, con certezza non superiore alla più bassa delle
premesse e la catena delle prove:

- ``fratelli-per-genitore-comune``: A figlio di P e B figlio di P → A fratello o sorella di B;
- ``affinita-per-matrimonio``: A coniuge di B, e B figlio di P o fratello di S → A affine di P (o di S).

Le deduzioni partono solo da legami non dedotti (nessuna catena di deduzioni) e non si creano se tra le due schede
c'è già un legame di parentela. Restano inferenze: fuori dalle misure finché non si chiedono.

Nessuna dipendenza da Django. Medieval Sources Network – opera di Alessandro De Troia (ORCID
0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import itertools
import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field

import networkx as nx

from rfm import tipi_relazione
from rfm.durata import Durata

MODULO = "rfm.multilivello"
VERSIONE = "0.1"
COPRESENZA = "copresenza"
CERTEZZE = ("low", "medium", "high")
REGOLE = {
    "fratelli-per-genitore-comune": "A figlio di P e B figlio di P: A e B fratelli",
    "affinita-per-matrimonio": "A coniuge di B; B figlio di P o fratello di S: A affine di P o di S",
}
#: oltre tanti figli (o coniugi) per una stessa scheda la regola non si applica: è più probabile un'identificazione
#: sbagliata (più persone omonime in una scheda) che una famiglia così numerosa, e le coppie crescerebbero col quadrato
MASSIMO_PER_SCHEDA = 20
#: quante deduzioni si elencano nella risposta (il totale si dice sempre)
ELENCO_DEDUZIONI = 200
#: quanti nodi si mostrano tra i più collegati e nei contrasti
PRIMI = 5
#: un livello entra nei contrasti come «livello in cui si è centrali» solo con almeno tanti legami
MINIMO_LEGAMI_CONTRASTO = 3
#: oltre tanti legami un livello non si divide in comunità qui (di solito la co-presenza di un ambito grande):
#: costerebbe secondi, e le comunità della co-presenza sono già quelle del grafo di Esplora
COMUNITA_MAX_LEGAMI = 30000
#: un gruppo si elenca, e si segue nell'altro livello, con almeno tante schede
MINIMO_GRUPPO = 3
#: sotto tante schede in comune il confronto tra due livelli si dà, ma si dice che non si legge
MINIMO_COMUNI = 10
#: seme fisso di Louvain: stessi dati, stesse comunità
SEME = 42


@dataclass(frozen=True)
class Legame:
    """Un legame tra due schede canoniche. ``a`` è il soggetto: «a figlio di b»."""
    a: int
    b: int
    tipo: str
    livelli: tuple[str, ...]
    origine: str                      # fonte, modulo, studioso, wikidata, norman-sicily, deduzione, copresenza
    certezza: str = "high"
    simmetrico: bool = False
    prova: tuple[str, ...] = ()       # «f12» fattoide, «w7» dato esterno, «u…» unità di testo
    peso: float = 1.0
    regola: str = ""
    validato: bool = True             # falso per le inferenze non ancora riviste
    durata: Durata | None = None      # da quando a quando vale, se lo si è chiesto (REQ-RET-10)


def _min_cert(*cs: str) -> str:
    return min(cs, key=lambda c: CERTEZZE.index(c) if c in CERTEZZE else 0)


def _coppia(a: int, b: int) -> tuple[int, int]:
    return (a, b) if a <= b else (b, a)


# ------------------------------------------------------------------ deduzioni
def deduci(legami: list[Legame], scartate: Counter | None = None) -> list[Legame]:
    """Legami dedotti con le due regole di parentela, dalle sole premesse non dedotte.

    Le schede con più di ``MASSIMO_PER_SCHEDA`` figli o coniugi non generano deduzioni e si contano in ``scartate``.
    """
    scartate = scartate if scartate is not None else Counter()
    base = [x for x in legami if x.origine != "deduzione" and x.a != x.b]
    parenti: set[tuple[int, int]] = {_coppia(x.a, x.b) for x in base if "parentela" in x.livelli}
    figli = defaultdict(list)                  # genitore -> [(figlio, legame)]
    genitori = defaultdict(list)               # figlio -> [(genitore, legame)]
    coniugi = defaultdict(list)
    fratelli = defaultdict(list)
    for x in base:
        if x.tipo == "figlio-di":
            figli[x.b].append((x.a, x))
            genitori[x.a].append((x.b, x))
        elif x.tipo == "coniuge-di":
            coniugi[x.a].append((x.b, x))
            coniugi[x.b].append((x.a, x))
        elif x.tipo == "fratello-di":
            fratelli[x.a].append((x.b, x))
            fratelli[x.b].append((x.a, x))
    out: dict[tuple[str, int, int], Legame] = {}

    def aggiungi(a, b, tipo, regola, premesse):
        k = _coppia(a, b)
        if a == b or k in parenti or (tipo, *k) in out:
            return
        out[(tipo, *k)] = Legame(
            a=k[0], b=k[1], tipo=tipo, livelli=("parentela",), origine="deduzione", simmetrico=True,
            certezza=_min_cert(*(p.certezza for p in premesse)), regola=regola, validato=False,
            prova=tuple(sorted({q for p in premesse for q in p.prova})))

    for p, lista in sorted(figli.items()):
        if len(lista) > MASSIMO_PER_SCHEDA:
            scartate["genitori_con_troppi_figli"] += 1
            continue
        for (x, lx), (y, ly) in itertools.combinations(sorted(lista, key=lambda t: t[0]), 2):
            aggiungi(x, y, "fratello-di", "fratelli-per-genitore-comune", (lx, ly))
    for a, lista in sorted(coniugi.items()):
        if len(lista) > MASSIMO_PER_SCHEDA:
            scartate["schede_con_troppi_coniugi"] += 1
            continue
        for b, lab in lista:
            for p, lbp in genitori.get(b, []):
                aggiungi(a, p, "affine-di", "affinita-per-matrimonio", (lab, lbp))
            for s, lbs in fratelli.get(b, []):
                aggiungi(a, s, "affine-di", "affinita-per-matrimonio", (lab, lbs))
    return [out[k] for k in sorted(out)]


# ------------------------------------------------------------------ strati
def strati(legami: list[Legame], livelli: list[str] | None = None,
           pronti: dict[str, nx.Graph] | None = None) -> dict[str, nx.Graph]:
    """Un grafo non orientato per livello; ogni arco conta i legami, i tipi e le origini.

    ``pronti`` sono livelli già costruiti altrove (la co-presenza dalle unità di testo): si usano come sono, con
    ``g.graph["origini"]`` e ``g.graph["tipi"]`` già contati, senza ricopiarne centinaia di migliaia di archi.
    """
    out: dict[str, nx.Graph] = {liv: g for liv, g in (pronti or {}).items() if livelli is None or liv in livelli}
    for x in legami:
        if x.a == x.b:
            continue
        for liv in x.livelli:
            if livelli is not None and liv not in livelli:
                continue
            g = out.setdefault(liv, nx.Graph())
            if g.has_edge(x.a, x.b):
                d = g[x.a][x.b]
                d["n"] += 1
                d["peso"] += x.peso
                d["tipi"].add(x.tipo)
                d["origini"][x.origine] += 1
            else:
                g.add_edge(x.a, x.b, n=1, peso=x.peso, tipi={x.tipo}, origini=Counter([x.origine]))
    for liv in livelli or []:
        out.setdefault(liv, nx.Graph())
    return out


def misure(g: nx.Graph, nomi: dict[int, str] | None = None, primi: int = PRIMI) -> dict:
    nomi = nomi or {}
    n, m = g.number_of_nodes(), g.number_of_edges()
    comp = sorted((len(c) for c in nx.connected_components(g)), reverse=True) if n else []
    gradi = sorted(g.degree, key=lambda t: (-t[1], t[0]))[:primi]
    return {
        "nodi": n, "legami": m,
        "densita": round(nx.density(g), 4) if n > 1 else 0.0,
        "componenti": len(comp), "componente_maggiore": comp[0] if comp else 0,
        "primi": [{"id": v, "nome": nomi.get(v, str(v)), "grado": k} for v, k in gradi],
    }


def coppie_per_livello(gs: dict[str, nx.Graph]) -> dict[str, set[tuple[int, int]]]:
    return {liv: {_coppia(a, b) for a, b in g.edges} for liv, g in gs.items()}


def sovrapposizione(gs: dict[str, nx.Graph], insiemi: dict[str, set] | None = None) -> dict:
    """Coppie collegate in due livelli (assolute e come indice di Jaccard) e sovrapposizione media.

    La media è quella di Battiston et al. (2014): per ogni coppia collegata in almeno un livello, la quota dei livelli
    in cui è collegata; 1/M se ogni coppia sta in un solo livello, 1 se ogni coppia è collegata in tutti.
    """
    insiemi = insiemi if insiemi is not None else coppie_per_livello(gs)
    coppie = []
    for x, y in itertools.combinations(sorted(insiemi), 2):
        comuni = len(insiemi[x] & insiemi[y])
        unione = len(insiemi[x] | insiemi[y])
        coppie.append({"a": x, "b": y, "comuni": comuni, "jaccard": round(comuni / unione, 4) if unione else 0.0})
    quante = Counter(c for s in insiemi.values() for c in s)
    livelli_pieni = len([s for s in insiemi.values() if s])
    media = (sum(quante.values()) / (livelli_pieni * len(quante))) if quante and livelli_pieni else 0.0
    return {"coppie": coppie, "media": round(media, 4),
            "coppie_collegate": len(quante), "coppie_in_piu_livelli": sum(1 for k in quante.values() if k > 1)}


def partecipazione(gs: dict[str, nx.Graph]) -> dict[int, dict]:
    """Grado sovrapposto o_i = Σ k_i^α e coefficiente P_i = M/(M−1) · (1 − Σ (k_i^α / o_i)²) (Battiston et al. 2014).

    M è il numero dei livelli che hanno almeno un legame: un livello vuoto (nessuna relazione trovata, o livello che
    non riguarda le fonti scelte) non deve abbassare la partecipazione di tutti.
    """
    gs = {liv: g for liv, g in gs.items() if g.number_of_edges()}
    m = len(gs)
    out: dict[int, dict] = {}
    nodi = set().union(*(g.nodes for g in gs.values())) if gs else set()
    for v in nodi:
        k = {liv: (g.degree(v) if v in g else 0) for liv, g in gs.items()}
        o = sum(k.values())
        p = (m / (m - 1)) * (1 - sum((x / o) ** 2 for x in k.values())) if m > 1 and o else 0.0
        out[v] = {"o": o, "gradi": k, "P": round(p, 4), "livelli": sum(1 for x in k.values() if x)}
    return out


def contrasti(gs: dict[str, nx.Graph], nomi: dict[int, str] | None = None, primi: int = PRIMI) -> list[dict]:
    """Chi è tra i più collegati in un livello e non ha legami in un altro, con le dimensioni di quell'altro."""
    nomi = nomi or {}
    tutti = set().union(*(g.nodes for g in gs.values())) if gs else set()
    out = []
    for x, gx in sorted(gs.items()):
        if gx.number_of_edges() < MINIMO_LEGAMI_CONTRASTO:
            continue
        testa = [v for v, k in sorted(gx.degree, key=lambda t: (-t[1], t[0]))[:primi] if k >= 2]
        for y, gy in sorted(gs.items()):
            if y == x or gy.number_of_edges() == 0:
                continue
            for v in testa:
                if v in tutti and (v not in gy or gy.degree(v) == 0):
                    out.append({"id": v, "nome": nomi.get(v, str(v)), "centrale_in": x, "grado": gx.degree(v),
                                "senza_legami_in": y, "legami_dell_altro_livello": gy.number_of_edges(),
                                "nodi_dell_altro_livello": gy.number_of_nodes()})
    return out


def _chiave_peso(g: nx.Graph) -> str | None:
    """Il peso degli archi: ``peso`` nei livelli delle relazioni, ``weight`` nella co-presenza costruita dal testo."""
    for _, _, d in g.edges(data=True):
        return "peso" if "peso" in d else "weight" if "weight" in d else None
    return None


def _gruppi(g: nx.Graph, nomi: dict[int, str], primi: int) -> tuple[dict[int, int], list[dict], float]:
    """Comunità di Louvain di un livello: a quale gruppo va ogni scheda, i gruppi in ordine di grandezza (con la
    scheda più collegata, che dà il nome al gruppo) e la modularità."""
    chiave = _chiave_peso(g)
    comms = sorted(nx.community.louvain_communities(g, weight=chiave, seed=SEME), key=lambda c: (-len(c), min(c)))
    di = {v: i for i, c in enumerate(comms) for v in c}
    gruppi = []
    for i, c in enumerate(comms):
        testa = sorted(c, key=lambda v: (-g.degree(v), v))[:primi]
        gruppi.append({"gruppo": i, "dimensione": len(c),
                       "membri": [{"id": v, "nome": nomi.get(v, str(v)), "grado": g.degree(v)} for v in testa]})
    return di, gruppi, round(nx.community.modularity(g, comms, weight=chiave), 4)


def confronta_partizioni(px: dict[int, int], py: dict[int, int]) -> dict:
    """Due partizioni confrontate sulle schede che hanno entrambe.

    - ``nmi``: informazione mutua normalizzata, 2·I(X;Y)/(H(X)+H(Y)) (Danon et al. 2005): 0 se i gruppi di un livello
      non dicono nulla di quelli dell'altro, 1 se coincidono. Nessun valore se entrambe hanno un gruppo solo.
    - ``ari``: indice di Rand corretto per il caso (Hubert, Arabie 1985): 0 come per partizioni casuali, 1 se
      coincidono, negativo se si accordano meno del caso.
    """
    comuni = px.keys() & py.keys()
    n = len(comuni)
    if n < 2:
        return {"comuni": n, "nmi": None, "ari": None}
    tab = Counter((px[v], py[v]) for v in comuni)
    ax, by = Counter(px[v] for v in comuni), Counter(py[v] for v in comuni)

    def entropia(c: Counter) -> float:
        return -sum(k / n * math.log(k / n) for k in c.values())

    hx, hy = entropia(ax), entropia(by)
    info = sum(k / n * math.log(k * n / (ax[a] * by[b])) for (a, b), k in tab.items())
    nmi = round(max(0.0, min(1.0, 2 * info / (hx + hy))), 4) if hx + hy > 0 else None

    def coppie(k: int) -> float:
        return k * (k - 1) / 2

    insieme = sum(coppie(k) for k in tab.values())
    sa, sb = sum(coppie(k) for k in ax.values()), sum(coppie(k) for k in by.values())
    atteso = sa * sb / coppie(n)
    massimo = (sa + sb) / 2
    ari = round((insieme - atteso) / (massimo - atteso), 4) if massimo != atteso else None
    return {"comuni": n, "nmi": nmi, "ari": ari}


def _divisi(x: str, y: str, px: dict[int, int], py: dict[int, int], gruppi_x: list[dict], primi: int) -> list[dict]:
    """Per i gruppi più grandi del livello ``x``: i loro membri presenti anche in ``y``, in quanti gruppi di ``y``
    stanno e quanti ne ha il gruppo più numeroso."""
    membri = defaultdict(list)
    for v, i in px.items():
        if v in py:
            membri[i].append(v)
    out = []
    for gr in gruppi_x:
        comuni = membri.get(gr["gruppo"], [])
        if gr["dimensione"] < MINIMO_GRUPPO or len(comuni) < MINIMO_GRUPPO:
            continue
        dove = Counter(py[v] for v in comuni)
        out.append({"livello": x, "altro": y, "gruppo": gr["gruppo"], "capo": gr["membri"][0],
                    "dimensione": gr["dimensione"], "comuni": len(comuni), "gruppi_nell_altro": len(dove),
                    "nel_maggiore": dove.most_common(1)[0][1]})
        if len(out) >= primi:
            break
    return out


def comunita(gs: dict[str, nx.Graph], nomi: dict[int, str] | None = None, primi: int = PRIMI) -> dict:
    """Comunità di ogni livello con legami e confronto a due a due (REQ-ANA-16)."""
    nomi = nomi or {}
    livelli, partizioni, gruppi = [], {}, {}
    for liv, g in gs.items():
        m = g.number_of_edges()
        if not m:
            continue
        if m > COMUNITA_MAX_LEGAMI:
            livelli.append({"codice": liv, "calcolate": False, "legami": m,
                            "motivo": f"più di {COMUNITA_MAX_LEGAMI} legami: le comunità di questo livello si vedono "
                                      "nel grafo di Esplora"})
            continue
        partizioni[liv], gruppi[liv], q = _gruppi(g, nomi, primi)
        livelli.append({"codice": liv, "calcolate": True, "legami": m, "comunita": len(gruppi[liv]),
                        "modularita": q, "gruppi": [x for x in gruppi[liv] if x["dimensione"] >= MINIMO_GRUPPO][:primi],
                        "in_gruppi_piccoli": sum(x["dimensione"] for x in gruppi[liv] if x["dimensione"] < MINIMO_GRUPPO)})
    confronti = []
    for x, y in itertools.combinations(sorted(partizioni), 2):
        c = confronta_partizioni(partizioni[x], partizioni[y])
        confronti.append({"a": x, "b": y, **c, "pochi": c["comuni"] < MINIMO_COMUNI,
                          "divisi": [*_divisi(x, y, partizioni[x], partizioni[y], gruppi[x], primi),
                                     *_divisi(y, x, partizioni[y], partizioni[x], gruppi[y], primi)]})
    return {"livelli": livelli, "confronti": confronti}


def misure_aggregata(gs: dict[str, nx.Graph], insiemi: dict[str, set], nomi: dict[int, str] | None = None,
                     primi: int = PRIMI) -> dict:
    """Le stesse misure di :func:`misure` sulla rete aggregata, contate dalle coppie senza costruire un altro grafo."""
    nomi = nomi or {}
    nodi = set().union(*(g.nodes for g in gs.values())) if gs else set()
    coppie = set().union(*insiemi.values()) if insiemi else set()
    grado = Counter()
    padre = {v: v for v in nodi}

    def radice(v):
        while padre[v] != v:
            padre[v] = padre[padre[v]]
            v = padre[v]
        return v

    for a, b in coppie:
        grado[a] += 1
        grado[b] += 1
        ra, rb = radice(a), radice(b)
        if ra != rb:
            padre[ra] = rb
    comp = sorted(Counter(radice(v) for v in nodi).values(), reverse=True)
    n, m = len(nodi), len(coppie)
    testa = sorted(((v, grado[v]) for v in nodi), key=lambda t: (-t[1], t[0]))[:primi]
    return {"nodi": n, "legami": m, "densita": round(2 * m / (n * (n - 1)), 4) if n > 1 else 0.0,
            "componenti": len(comp), "componente_maggiore": comp[0] if comp else 0,
            "primi": [{"id": v, "nome": nomi.get(v, str(v)), "grado": k} for v, k in testa]}


def _riassunto(g: nx.Graph) -> tuple[dict, dict]:
    if "origini" in g.graph:
        return dict(g.graph["origini"]), dict(g.graph["tipi"])
    origini, tipi = Counter(), Counter()
    for _, _, d in g.edges(data=True):
        origini.update(d["origini"])
        tipi.update(d["tipi"])
    return dict(origini), dict(tipi)


def _gerarchia(g: nx.Graph, livello: str, tipi: dict[str, dict] | None) -> list[dict]:
    """I tipi di un livello in gerarchia; la co-presenza non ha tipi."""
    if not tipi or livello == COPRESENZA:
        return []
    coppie: dict[str, set] = defaultdict(set)
    for a, b, d in g.edges(data=True):
        for t in d["tipi"]:
            coppie[t].add(_coppia(a, b))
    return tipi_relazione.albero(coppie, tipi)


@dataclass
class Valutazione:
    livelli: list[dict] = field(default_factory=list)
    aggregata: dict = field(default_factory=dict)
    sovrapposizione: dict = field(default_factory=dict)
    partecipazione: list[dict] = field(default_factory=list)
    distribuzione: dict = field(default_factory=dict)
    contrasti: list[dict] = field(default_factory=list)
    comunita: dict = field(default_factory=dict)
    deduzioni: list[dict] = field(default_factory=list)
    deduzioni_totale: int = 0
    avvertenze: list[str] = field(default_factory=list)


def valuta(legami: list[Legame], livelli: list[str], etichette: dict[str, str] | None = None,
           nomi: dict[int, str] | None = None, deduzioni: bool = False, primi: int = PRIMI,
           pronti: dict[str, nx.Graph] | None = None, tipi: dict[str, dict] | None = None,
           relazioni: dict[str, dict] | None = None) -> Valutazione:
    """Misure per livello e tra livelli sui ``livelli`` scelti (la co-presenza è ``COPRESENZA``).

    ``relazioni`` restringe un livello a un tipo e ai più specifici (REQ-MOD-05), dopo le deduzioni: le premesse di una
    deduzione valgono anche se il loro tipo non è tra quelli scelti. Con il vocabolario ``tipi`` ogni livello ha i suoi
    tipi in gerarchia, con le coppie che ognuno comprende."""
    etichette, nomi = etichette or {}, nomi or {}
    scartate = Counter()
    dedotti = deduci(legami, scartate) if deduzioni else []
    dedotti = tipi_relazione.restringi(dedotti, relazioni)
    tutti = tipi_relazione.restringi(legami, relazioni) + dedotti
    gs = strati(tutti, livelli, pronti)
    insiemi = coppie_per_livello(gs)
    v = Valutazione()
    for liv in livelli:
        g = gs[liv]
        origini, conteggi = _riassunto(g)
        v.livelli.append({"codice": liv, "etichetta": etichette.get(liv, liv), **misure(g, nomi, primi),
                          "origini": origini, "tipi": conteggi, "gerarchia": _gerarchia(g, liv, tipi)})
    v.aggregata = misure_aggregata(gs, insiemi, nomi, primi)
    v.sovrapposizione = sovrapposizione(gs, insiemi)
    part = partecipazione(gs)
    v.partecipazione = [{"id": n, "nome": nomi.get(n, str(n)), **d}
                        for n, d in sorted(part.items(), key=lambda t: (-t[1]["P"], -t[1]["o"], t[0]))
                        if d["livelli"] > 1][:max(primi * 4, 20)]
    v.distribuzione = dict(sorted(Counter(d["livelli"] for d in part.values()).items()))
    v.contrasti = contrasti(gs, nomi, primi)
    v.comunita = comunita({liv: gs[liv] for liv in livelli}, nomi, primi)
    v.deduzioni = [{"a": x.a, "b": x.b, "nome_a": nomi.get(x.a, str(x.a)), "nome_b": nomi.get(x.b, str(x.b)),
                    "tipo": x.tipo, "regola": x.regola, "certezza": x.certezza, "prove": list(x.prova)}
                   for x in dedotti[:ELENCO_DEDUZIONI]]
    v.deduzioni_totale = len(dedotti)
    pieni = [liv for liv in livelli if gs[liv].number_of_edges()]
    vuoti = [f"«{etichette.get(liv, liv)}»" for liv in livelli if liv not in pieni]
    if vuoti:
        v.avvertenze.append(f"Nessun legame {'nel livello' if len(vuoti) == 1 else 'nei livelli'} {', '.join(vuoti)} "
                            "per l'ambito scelto: le fonti non dichiarano ancora quali livelli le riguardano, quindi "
                            "non si distingue un livello non applicabile da uno senza relazioni trovate.")
    if COPRESENZA in pieni and len(pieni) > 1:
        cop = gs[COPRESENZA].number_of_edges()
        altri = sum(gs[liv].number_of_edges() for liv in pieni if liv != COPRESENZA)
        if cop > altri:
            v.avvertenze.append(f"La co-presenza ha {cop} legami contro {altri} degli altri livelli insieme: nella rete "
                                "aggregata può nascondere la struttura delle relazioni dichiarate.")
    if scartate:
        v.avvertenze.append(f"Regole di parentela non applicate a {sum(scartate.values())} schede con più di "
                            f"{MASSIMO_PER_SCHEDA} figli o coniugi: probabilmente più persone in una scheda sola.")
    if dedotti:
        v.avvertenze.append(f"{len(dedotti)} legami dedotti con le regole di parentela {VERSIONE}: sono inferenze, "
                            "con la certezza più bassa delle premesse.")
    return v
