"""Misure di rete: valori su grafi noti e riproducibilità."""
import networkx as nx
import pytest

from rfm.network import measures


def pesato(edges):
    g = nx.Graph()
    for a, b, w in edges:
        g.add_edge(a, b, weight=w, distanza=1 / w)
    return g


@pytest.mark.req("REQ-ANA-01")
def test_stella_il_centro_ha_le_centralita_massime():
    g = pesato([("c", x, 1) for x in "abcde" if x != "c"])
    m = measures(g)
    assert m["c"]["grado"] == 4 and m["c"]["betweenness"] == pytest.approx(1.0)
    assert m["a"]["betweenness"] == 0
    assert g.graph["nodi"] == 5 and g.graph["archi"] == 4 and g.graph["componenti"] == 1


@pytest.mark.req("REQ-ANA-01")
def test_betweenness_usa_la_distanza_inversa_del_peso():
    # a–b forte (peso 10) e b–c forte: il percorso a–b–c (0,2) batte l'arco diretto a–c debole (1)
    g = pesato([("a", "b", 10), ("b", "c", 10), ("a", "c", 1)])
    assert measures(g)["b"]["betweenness"] == pytest.approx(1.0)
    assert measures(g)["a"]["forza"] == 11


@pytest.mark.req("REQ-ANA-01")
def test_eigenvector_solo_sulla_componente_principale():
    g = pesato([("a", "b", 1), ("b", "c", 1), ("c", "a", 1), ("x", "y", 1)])
    m = measures(g)
    assert m["x"]["eigenvector"] == 0.0 and m["a"]["eigenvector"] > 0
    assert g.graph["componenti"] == 2 and g.graph["nodi_componente_principale"] == 3


@pytest.mark.req("REQ-ANA-01", "REQ-RET-06")
def test_comunita_riproducibili_con_seme_fisso():
    g = nx.connected_caveman_graph(4, 5)
    for a, b in g.edges:
        g[a][b].update(weight=1, distanza=1)
    first = {n: d["comunita"] for n, d in measures(g.copy()).items()}
    second = {n: d["comunita"] for n, d in measures(g.copy()).items()}
    assert first == second
    assert len(set(first.values())) == 4


@pytest.mark.req("REQ-ANA-01")
def test_rete_minima_di_due_nodi():
    m = measures(pesato([("a", "b", 2)]))
    assert m["a"]["eigenvector"] == pytest.approx(2 ** -0.5) == m["b"]["eigenvector"]
    assert m["a"]["forza"] == 2 and m["a"]["comunita"] == m["b"]["comunita"]


@pytest.mark.req("REQ-ANA-01")
def test_misure_con_componente_principale_di_due_nodi():
    """Reti piccole (es. luoghi marcati dall'editore in poche carte): l'autovettore resta definito."""
    g = nx.Graph()
    g.add_edge("Napoli", "Montoro", weight=1, distanza=1.0)
    g.add_nodes_from(["Salerno", "Bari"])
    m = measures(g)
    assert m["Napoli"]["eigenvector"] == pytest.approx(2 ** -0.5) == m["Montoro"]["eigenvector"]
    assert m["Salerno"]["eigenvector"] == 0.0 and g.graph["componenti"] == 3
