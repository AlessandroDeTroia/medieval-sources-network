"""Quanto cambiano centralità e comunità dopo una correzione d'identità (REQ-VAL-22).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from itertools import combinations

import networkx as nx
import pytest

from rfm import correzione

pytestmark = pytest.mark.req("REQ-VAL-22")


def rete(archi):
    g = nx.Graph()
    for a, b in archi:
        g.add_edge(a, b, weight=1, distanza=1.0)
    for x in g:
        g.nodes[x]["label"] = f"n{x}"
    return g


def due_ambienti():
    """Due gruppi di sei persone legati solo da 0, che in realtà sono due omonimi: 0 e 100."""
    sinistra, destra = range(1, 7), range(11, 17)
    dentro = [*combinations(sinistra, 2), *combinations(destra, 2)]
    prima = rete(dentro + [(0, x) for x in (1, 2, 3, 11, 12)])
    dopo = rete(dentro + [(0, x) for x in (1, 2, 3)] + [(100, x) for x in (11, 12)])
    return prima, dopo


def test_il_falso_ponte_scompare():
    prima, dopo = due_ambienti()
    e = correzione.confronta(prima, dopo, [0], [0, 100])
    assert e["prima"]["schede"][0]["posti"]["betweenness"] == 1
    assert e["prima"]["schede"][0]["grado"] == 5 and [s["grado"] for s in e["dopo"]["schede"]] == [3, 2]
    assert all(s["betweenness"] < .05 for s in e["dopo"]["schede"])
    assert e["comunita"]["insieme_dopo"] == 0 and e["comunita"]["insieme_prima"] is None
    assert not e["comunita"]["cambiano"] and e["pivot"] is None                 # gli altri restano dove erano
    assert not {x["id"] for x in e["altre"]} & {0, 100}
    al_contrario = correzione.confronta(dopo, prima, [0, 100], [0])
    assert al_contrario["comunita"]["insieme_prima"] == 0 and al_contrario["dopo"]["schede"][0]["grado"] == 5


def test_la_stessa_rete_non_cambia():
    prima, _ = due_ambienti()
    e = correzione.confronta(prima, prima.copy(), [0], [0])
    assert e["altre"] == [] and e["classifica"]["betweenness"]["tau"] == 1 and e["classifica"]["forza"]["primi"] == 1
    assert not e["comunita"]["cambiano"] and e["prima"] == e["dopo"]


def test_i_pivot_sono_gli_stessi_e_la_stima_e_giusta(monkeypatch):
    prima, dopo = due_ambienti()
    monkeypatch.setattr(correzione, "EXACT_LIMIT", 5)
    esatta = nx.betweenness_centrality(prima, weight="distanza")
    tutti = correzione._betweenness(prima, list(prima))                          # con tutti i nodi la stima è esatta
    assert tutti == pytest.approx(esatta)
    e = correzione.confronta(prima, dopo, [0], [0, 100])
    assert e["pivot"] == 12                                                      # i nodi comuni, senza quelli corretti


def test_rand_corretto():
    a = {1: 0, 2: 0, 3: 1, 4: 1}
    assert correzione.rand_corretto(a, {1: 5, 2: 5, 3: 7, 4: 7}) == 1            # contano i gruppi, non i loro nomi
    assert correzione.rand_corretto(a, {1: 0, 2: 1, 3: 0, 4: 1}) == pytest.approx(-.5)
    assert correzione.rand_corretto({1: 0}, {1: 1}) == 1


def test_rete_senza_legami():
    g = nx.Graph()
    g.add_nodes_from([1, 2], label="x")
    e = correzione.confronta(g, g.copy(), [1, 2], [1])
    assert e["comunita"]["insieme_prima"] == 0 and e["altre"] == []
