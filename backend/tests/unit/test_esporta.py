"""Formati di esportazione delle reti (REQ-ESP-01): si rileggono con gli strumenti che li usano, o riga per riga.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import csv
import io
import xml.etree.ElementTree as ET
import zipfile

import networkx as nx
import pytest

from rfm.errori import DatiNonValidi
from rfm.esporta import FORMATI, FORMATI_LIVELLI, scrivi


def rete(livelli=("parentela", "politico", "copresenza")) -> nx.Graph:
    """Tre schede sintetiche: 7–9 legate in due livelli e nel testo, 7–12 solo nel testo."""
    g = nx.Graph(rete="Prova", impronta="ab" * 32, autore="Alessandro De Troia", crediti="CESURA & altri")
    for n, nome, m in ((7, 'Manfredi, "re"', 5), (9, "Galvano Lancia", 3), (12, "Galvano Lancia", 1)):
        g.add_node(n, label=nome, tipo="person", menzioni=m, menzioni_inferite=0, grado=1, forza=m)
    if not livelli:
        g.add_edge(7, 9, weight=2)
        g.add_edge(7, 12, weight=0.5)
        return g
    g.graph.update(livelli=list(livelli), livelli_dei_tipi={"fratello-di": ["parentela"], "fedele-di": ["politico"]})
    g.add_edge(7, 9, weight=4, strati={"parentela": 1, "politico": 1, "copresenza": 2}, tipi=["fedele-di", "fratello-di"],
               origini={"fonte": 2}, certezze=["high"], validato=True)
    g.add_edge(7, 12, weight=0.5, strati={"copresenza": 0.5})
    return g


def righe(dati: bytes) -> list[dict]:
    return list(csv.DictReader(io.StringIO(dati.decode())))


@pytest.mark.req("REQ-ESP-01")
def test_graphml_dice_i_pesi_per_livello_e_non_ripete_le_colonne():
    dati = scrivi(rete(), "graphml")
    g = nx.read_graphml(io.BytesIO(dati), node_type=int)
    assert g[7][9]["weight"] == 4 and g[7][9]["peso_parentela"] == 1 and g[7][9]["tipi"] == "fedele-di; fratello-di"
    assert g[7][12]["weight"] == 0.5 and "tipi" not in g[7][12]
    assert g.graph["livelli"] == "parentela; politico; copresenza" and "livelli_dei_tipi" not in g.graph
    # pesi interi e decimali insieme: una colonna sola, non due con lo stesso nome
    chiavi = [(k.get("for"), k.get("attr.name")) for k in ET.fromstring(dati) if k.tag.endswith("key")]
    assert len(chiavi) == len(set(chiavi))


@pytest.mark.req("REQ-ESP-01", "REQ-NF-12")
def test_gexf_porta_attribuzione_e_impronta():
    radice = ET.fromstring(scrivi(rete(livelli=()), "gexf"))
    descrizione = next(e.text for e in radice.iter() if e.tag.endswith("description"))
    assert "Alessandro De Troia" in descrizione and "CESURA & altri" in descrizione and "ab" * 32 in descrizione


@pytest.mark.req("REQ-ESP-01")
def test_graphml_e_csv_con_un_legame_per_livello():
    g = nx.read_graphml(io.BytesIO(scrivi(rete(), "graphml-livelli")), node_type=int, force_multigraph=True)
    assert sorted(d["livello"] for d in g[7][9].values()) == ["copresenza", "parentela", "politico"]
    assert [d["weight"] for d in g[7][12].values()] == [0.5]
    r = righe(scrivi(rete(), "csv-livelli"))
    assert [(x["sorgente"], x["destinazione"], x["livello"], x["peso"], x["tipi"]) for x in r] == [
        ("7", "9", "parentela", "1", "fratello-di"), ("7", "9", "politico", "1", "fedele-di"),
        ("7", "9", "copresenza", "2", ""), ("7", "12", "copresenza", "0.5", "")]


@pytest.mark.req("REQ-ESP-01", "REQ-NF-12")
def test_muxviz_numera_nodi_e_livelli_da_uno():
    dati = scrivi(rete(), "muxviz")
    assert dati == scrivi(rete(), "muxviz")                       # stessa rete, stesso file
    with zipfile.ZipFile(io.BytesIO(dati)) as z:
        file = {n: z.read(n).decode() for n in z.namelist()}
    assert file["config.txt"] == "archi.txt;livelli.txt;nodi.txt\n" and set(file) >= {"archi.txt", "livelli.txt", "nodi.txt"}
    assert file["archi.txt"].splitlines() == ["1 1 2 1 1", "1 2 2 2 1", "1 3 2 3 2", "1 3 3 3 0.5"]
    assert file["livelli.txt"].splitlines() == ["layerID layerLabel", '1 "parentela"', '2 "politico"', '3 "copresenza"']
    assert file["nodi.txt"].splitlines()[:2] == ["nodeID nodeLabel", "1 \"Manfredi, 're'\""]
    assert [x["id"] for x in righe(file["corrispondenza.csv"].encode())] == ["7", "9", "12"]
    assert "Alessandro De Troia" in file["LEGGIMI.txt"]


@pytest.mark.req("REQ-ESP-01", "REQ-NF-12")
def test_multinet_nomi_unici_in_ascii_con_la_corrispondenza():
    g = rete()
    g.nodes[7]["label"] = "Carlo d'Angiò, re"
    with zipfile.ZipFile(io.BytesIO(scrivi(g, "multinet"))) as z:
        file = {n: z.read(n).decode() for n in z.namelist()}
    assert file["rete.mpx"].isascii()                             # il lettore si ferma su accenti, virgole e commenti
    sezioni = {b.split("\n")[0]: b.split("\n")[1:] for b in file["rete.mpx"].strip().split("\n\n")}
    assert sezioni["#LAYERS"] == ["parentela,UNDIRECTED", "politico,UNDIRECTED", "copresenza,UNDIRECTED"]
    assert sezioni["#ACTORS"] == ["Carlo_d_Angio_re,7,person,5", "Galvano_Lancia_9,9,person,3", "Galvano_Lancia_12,12,person,1"]
    # ogni attore in ogni livello: senza, uunet rifiuta il file quando un nodo non ha legami
    assert sezioni["#VERTICES"] == [f"{a.split(',')[0]},{liv.split(',')[0]}" for liv in sezioni["#LAYERS"] for a in sezioni["#ACTORS"]]
    assert sezioni["#EDGES"] == ["Carlo_d_Angio_re,Galvano_Lancia_9,parentela,1", "Carlo_d_Angio_re,Galvano_Lancia_9,politico,1",
                                 "Carlo_d_Angio_re,Galvano_Lancia_9,copresenza,2", "Carlo_d_Angio_re,Galvano_Lancia_12,copresenza,0.5"]
    assert righe(file["corrispondenza.csv"].encode())[0] == {"attore": "Carlo_d_Angio_re", "id": "7",
                                                             "etichetta": "Carlo d'Angiò, re", "tipo": "person"}
    assert "Alessandro De Troia" in file["LEGGIMI.txt"]


@pytest.mark.req("REQ-ESP-01")
def test_formati_a_piu_livelli_solo_con_i_livelli():
    for formato in FORMATI_LIVELLI:
        with pytest.raises(DatiNonValidi, match="almeno un livello"):
            scrivi(rete(livelli=()), formato)
    with pytest.raises(DatiNonValidi, match="formato non previsto"):
        scrivi(rete(), "pdf")
    assert not set(FORMATI) & set(FORMATI_LIVELLI)
