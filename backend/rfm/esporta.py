"""Scrittura di una rete nei formati di scambio (REQ-ESP-01, docs/esporta.md), senza Django.

Rete aggregata (un legame per coppia): GraphML, GEXF e due tabelle CSV, nodi e legami.

Rete a più livelli (un legame per coppia **e livello**, con il peso di quel livello, prima dei pesi dati ai livelli):

- ``graphml-livelli``: GraphML con archi paralleli, uno per livello, nell'attributo ``livello``;
- ``csv-livelli``: la stessa cosa in tabella;
- ``muxviz``: uno ZIP con l'elenco esteso degli archi, i livelli, i nodi e la configurazione di muxViz
  (De Domenico, Porter e Arenas 2014, doi:10.1093/comnet/cnu038);
- ``multinet``: uno ZIP con il file ``.mpx`` che leggono il pacchetto R ``multinet`` e la libreria Python ``uunet``.

I livelli sono non orientati, come nella rete di Esplora, e tra un livello e l'altro non ci sono archi: gli stessi
nodi stanno in tutti (rete *multiplex*; Kivelä et al. 2014, doi:10.1093/comnet/cnu016).

Il grafo in ingresso ha nodi con ``label``, ``tipo``, ``menzioni``, ``menzioni_inferite`` e le misure, archi con
``weight`` e, quando ci sono livelli accesi, ``strati``: ``{livello: peso}``.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import csv
import io
import re
import unicodedata
import zipfile
from collections import Counter
from xml.sax.saxutils import escape

import networkx as nx

from rfm.errori import DatiNonValidi

FORMATI = {
    "graphml": ("application/graphml+xml", "graphml"),
    "gexf": ("application/gexf+xml", "gexf"),
    "csv-nodi": ("text/csv", "csv"),
    "csv-archi": ("text/csv", "csv"),
}
FORMATI_LIVELLI = {
    "graphml-livelli": ("application/graphml+xml", "graphml"),
    "csv-livelli": ("text/csv", "csv"),
    "muxviz": ("application/zip", "zip"),
    "multinet": ("application/zip", "zip"),
}
MISURE = ["grado", "forza", "betweenness", "closeness", "eigenvector", "comunita"]
#: data fissa dei file nello ZIP: stessa rete, stesso file
DATA_ZIP = (1980, 1, 1, 0, 0, 0)


def scrivi(g: nx.Graph, formato: str) -> bytes:
    """La rete nel ``formato`` chiesto, uno di ``FORMATI`` o di ``FORMATI_LIVELLI``."""
    if formato in FORMATI_LIVELLI:
        if not g.graph.get("livelli"):
            raise DatiNonValidi("i formati a più livelli vogliono almeno un livello delle relazioni acceso")
        return _LIVELLI[formato](g)
    if formato not in FORMATI:
        raise DatiNonValidi(f"formato non previsto: {formato} (disponibili: {', '.join([*FORMATI, *FORMATI_LIVELLI])})")
    return _AGGREGATA[formato](g)


# ------------------------------------------------------------------ rete aggregata
def _piatta(g: nx.Graph) -> nx.Graph:
    """Copia con i soli attributi che GraphML e GEXF sanno scrivere: i livelli di un arco diventano ``peso_<livello>``."""
    out = nx.Graph(**_testata(g))
    out.add_nodes_from((n, dict(d)) for n, d in g.nodes(data=True))
    for a, b, d in g.edges(data=True):
        strati = d.get("strati") or {}
        out.add_edge(a, b, weight=d["weight"], **{f"peso_{k}": v for k, v in strati.items()}, **_prove(d))
    return _numeri_uniformi(out)


def _testata(g: nx.Graph) -> dict:
    """Gli attributi della rete come testo; il vocabolario dei tipi serve solo a scrivere, non si esporta."""
    return {k: "; ".join(v) if isinstance(v, (list, tuple)) else v for k, v in g.graph.items() if k != "livelli_dei_tipi"}


def _prove(d: dict) -> dict:
    """Tipi, origini e certezze delle relazioni di un legame, come testo; nulla per la sola co-presenza."""
    if not d.get("tipi"):
        return {}
    return {"tipi": "; ".join(d["tipi"]), "origini": "; ".join(f"{k}: {n}" for k, n in (d.get("origini") or {}).items()),
            "certezze": "; ".join(d.get("certezze") or []), "validato": bool(d.get("validato"))}


def _numeri_uniformi(g):
    """Un attributo con interi e decimali diventerebbe due colonne con lo stesso nome: qui si scrive tutto in decimali."""
    for righe in ([d for _, d in g.nodes(data=True)], [d for *_, d in g.edges(data=True)]):
        misti = {k for d in righe for k, v in d.items() if isinstance(v, float)}
        for d in righe:
            for k in misti & d.keys():
                d[k] = float(d[k])
    return g


def _graphml(g: nx.Graph) -> bytes:
    return "\n".join(nx.generate_graphml(_piatta(g))).encode()


def _gexf(g: nx.Graph) -> bytes:
    testo = "\n".join(nx.generate_gexf(_piatta(g)))
    # networkx non scrive nel GEXF gli attributi della rete: attribuzione e impronta vanno nella descrizione
    nota = "; ".join(f"{k}: {v}" for k, v in _testata(g).items())
    return testo.replace("</creator>", f"</creator>\n    <description>{escape(nota)}</description>", 1).encode()


def _tabella(intestazione: list[str], righe) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(intestazione)
    w.writerows(righe)
    return buf.getvalue().encode("utf-8")


def _csv_nodi(g: nx.Graph) -> bytes:
    misure = [*MISURE, "ponte"] if any("ponte" in d for _, d in g.nodes(data=True)) else MISURE
    return _tabella(["id", "etichetta", "tipo", "menzioni", "menzioni_inferite", *misure],
                    ([n, d["label"], d["tipo"], d["menzioni"], d["menzioni_inferite"], *[d.get(c, "") for c in misure]]
                     for n, d in sorted(g.nodes(data=True), key=lambda x: -x[1].get("forza", 0))))


def _csv_archi(g: nx.Graph) -> bytes:
    return _tabella(["sorgente", "destinazione", "etichetta_sorgente", "etichetta_destinazione", "peso"],
                    ([a, b, g.nodes[a]["label"], g.nodes[b]["label"], d["weight"]]
                     for a, b, d in sorted(g.edges(data=True), key=lambda x: -x[2]["weight"])))


# ------------------------------------------------------------------ rete a più livelli
def _per_livello(g: nx.Graph):
    """``(a, b, livello, peso, dati dell'arco)``: livello per livello, nell'ordine in cui sono accesi."""
    for liv in g.graph["livelli"]:
        for a, b, d in g.edges(data=True):
            w = (d.get("strati") or {}).get(liv)
            if w:
                yield a, b, liv, w, d


def _tipi_del_livello(g: nx.Graph, livello: str, d: dict) -> str:
    """I tipi del legame che stanno in quel livello (un legame può averne in livelli diversi)."""
    livelli_di = g.graph.get("livelli_dei_tipi") or {}
    return "; ".join(t for t in d.get("tipi") or [] if livello in livelli_di.get(t, [livello]))


def _graphml_livelli(g: nx.Graph) -> bytes:
    out = nx.MultiGraph(**_testata(g))
    out.add_nodes_from((n, dict(d)) for n, d in g.nodes(data=True))
    for a, b, liv, w, d in _per_livello(g):
        out.add_edge(a, b, key=f"{a}-{b}-{liv}", livello=liv, weight=w, tipi=_tipi_del_livello(g, liv, d))
    return "\n".join(nx.generate_graphml(_numeri_uniformi(out))).encode()


def _csv_livelli(g: nx.Graph) -> bytes:
    return _tabella(["sorgente", "destinazione", "etichetta_sorgente", "etichetta_destinazione", "livello", "peso", "tipi"],
                    ([a, b, g.nodes[a]["label"], g.nodes[b]["label"], liv, w, _tipi_del_livello(g, liv, d)]
                     for a, b, liv, w, d in _per_livello(g)))


def _una_riga(s) -> str:
    return re.sub(r"\s+", " ", str(s)).strip()


def _tra_virgolette(s: str) -> str:
    return '"' + _una_riga(s).replace('"', "'") + '"'


def _muxviz(g: nx.Graph) -> bytes:
    """I file di muxViz: nodi e livelli sono interi consecutivi da 1; i numeri delle schede stanno in una tabella a parte."""
    numero = {n: i for i, n in enumerate(g, 1)}
    livello = {liv: i for i, liv in enumerate(g.graph["livelli"], 1)}
    archi = [f"{numero[a]} {livello[liv]} {numero[b]} {livello[liv]} {w}" for a, b, liv, w, _ in _per_livello(g)]
    leggimi = "\n".join([
        "Rete a più livelli per muxViz (https://github.com/manlius/muxViz)", "",
        "config.txt         percorsi dei tre file che seguono, per l'interfaccia di muxViz",
        "archi.txt          elenco esteso: nodo, livello, nodo, livello, peso (non orientato, una riga per legame)",
        "livelli.txt        layerID e layerLabel", "nodi.txt           nodeID e nodeLabel",
        "corrispondenza.csv nodeID e numero della scheda nel portale", "",
        "Tra un livello e l'altro non ci sono archi: lo stesso nodo ha lo stesso nodeID in tutti i livelli.", "",
        *(f"{k}: {v}" for k, v in _testata(g).items()), ""])
    file = {
        "config.txt": "archi.txt;livelli.txt;nodi.txt\n",
        "archi.txt": "\n".join(archi) + "\n",
        "livelli.txt": "layerID layerLabel\n" + "".join(f"{i} {_tra_virgolette(liv)}\n" for liv, i in livello.items()),
        "nodi.txt": "nodeID nodeLabel\n" + "".join(f"{i} {_tra_virgolette(g.nodes[n]['label'])}\n" for n, i in numero.items()),
        "corrispondenza.csv": _tabella(["nodeID", "id", "etichetta", "tipo"],
                                       ([i, n, g.nodes[n]["label"], g.nodes[n]["tipo"]] for n, i in numero.items())).decode(),
        "LEGGIMI.txt": leggimi,
    }
    return _zip(file)


def _zip(file: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for nome, testo in file.items():
            voce = zipfile.ZipInfo(nome, DATA_ZIP)
            voce.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(voce, testo)
    return buf.getvalue()


def _nome_multinet(s: str) -> str:
    """Un nome che il lettore di multinet accetta: solo lettere ASCII, cifre e pochi segni (uunet 2.2.1 si ferma su
    accenti e virgole e toglie gli spazi). «Carlo d'Angiò» diventa ``Carlo_d_Angio``."""
    ascii_ = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9.]+", "_", ascii_).strip("_.") or "scheda"


def _multinet(g: nx.Graph) -> bytes:
    nomi = {n: _nome_multinet(d["label"]) for n, d in g.nodes(data=True)}
    quanti = Counter(nomi.values())
    nomi = {n: s if quanti[s] == 1 else f"{s}_{n}" for n, s in nomi.items()}      # il nome identifica l'attore
    if len(set(nomi.values())) < len(nomi):                 # un nome uguale a un altro col suo numero: numeri per tutti
        nomi = {n: f"{s}_{n}" for n, s in nomi.items()}
    righe = ["#TYPE", "multiplex", "", "#VERSION", "3.0", "",
             "#LAYERS", *(f"{liv},UNDIRECTED" for liv in g.graph["livelli"]), "",
             "#ACTOR ATTRIBUTES", "scheda,NUMERIC", "tipo,STRING", "menzioni,NUMERIC", "",
             "#EDGE ATTRIBUTES", *(f"{liv},weight,NUMERIC" for liv in g.graph["livelli"]), "",
             "#ACTORS", *(f"{nomi[n]},{n},{_nome_multinet(d['tipo'])},{d['menzioni']}" for n, d in g.nodes(data=True)), "",
             # ogni nodo in ogni livello: uunet rifiuta il file se un attore senza legami non sta in nessuno
             "#VERTICES", *(f"{nomi[n]},{liv}" for liv in g.graph["livelli"] for n in g), "",
             "#EDGES", *(f"{nomi[a]},{nomi[b]},{liv},{w}" for a, b, liv, w, _ in _per_livello(g))]
    leggimi = "\n".join([
        "Rete a più livelli per multinet (R, https://cran.r-project.org/package=multinet) e uunet (Python)", "",
        "rete.mpx           la rete: read_ml(\"rete.mpx\") in R, uunet.multinet.read(\"rete.mpx\") in Python",
        "corrispondenza.csv nome usato nel file, numero e nome della scheda nel portale", "",
        "Il formato non ammette accenti, virgole e spazi nei nomi: quelli veri sono nella corrispondenza.", "",
        *(f"{k}: {v}" for k, v in _testata(g).items()), ""])
    return _zip({
        "rete.mpx": "\n".join(righe) + "\n",
        "corrispondenza.csv": _tabella(["attore", "id", "etichetta", "tipo"],
                                       ([nomi[n], n, d["label"], d["tipo"]] for n, d in g.nodes(data=True))).decode(),
        "LEGGIMI.txt": leggimi,
    })


_AGGREGATA = {"graphml": _graphml, "gexf": _gexf, "csv-nodi": _csv_nodi, "csv-archi": _csv_archi}
_LIVELLI = {"graphml-livelli": _graphml_livelli, "csv-livelli": _csv_livelli, "muxviz": _muxviz, "multinet": _multinet}
