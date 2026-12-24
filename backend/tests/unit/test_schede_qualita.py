"""Regole delle schede di qualità: controlli FAIR, struttura di una rete, JSON-LD (REQ-QUA-09).

Edizioni e reti scritte per il test, non prese da fonti.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import networkx as nx
import pytest

from rfm import schede_qualita as sq

pytestmark = pytest.mark.req("REQ-QUA-09")


def edizione(pk=1, **altro):
    return {"id": pk, "titolo": f"Edizione {pk}", "curatori": "A. Prova", "data_edizione": "2020-01-01", "doi": "10.0000/prova",
            "indirizzo": "https://example.org/e", "licenza": "CC BY 4.0", "licenza_aperta": True, "versione": "1.0",
            "conforme": 1.0, "persone": 3, "luoghi": 2, "identificate": 4, "sha256": "a" * 64, "portale": "Prova",
            "dal": 1200, "al": 1250, **altro}


def test_controlli_fair_uno_per_uno_con_chi_manca():
    r = {x["codice"]: x for x in sq.fair([edizione(), edizione(2, doi="", licenza="", licenza_aperta=False, conforme=None),
                                          edizione(3, persone=0, luoghi=0, identificate=0, conforme=0.5)])}
    assert [x["codice"] for x in sq.fair([])] == [c for c, _ in sq.CONTROLLI]
    assert (r["doi"]["soddisfatto"], r["doi"]["totale"], r["doi"]["principio"]) == (2, 3, "F1")
    assert r["doi"]["mancano"] == [{"id": 2, "titolo": "Edizione 2"}]
    assert r["indirizzo"]["soddisfatto"] == 3                              # senza DOI resta l'indirizzo web
    assert (r["schema"]["soddisfatto"], r["schema"]["non_verificabile"], len(r["schema"]["mancano"])) == (1, 1, 1)
    assert (r["autorita"]["soddisfatto"], r["autorita"]["non_verificabile"]) == (2, 1)
    assert [m["id"] for m in r["licenza_aperta"]["mancano"]] == [2]


def test_struttura_di_una_rete_conosciuta():
    g = nx.Graph([(1, 2), (2, 3), (1, 3), (3, 4), (5, 6)])                 # un triangolo con una coda, una coppia, un nodo solo
    g.add_node(7)
    s = sq.struttura(g)
    assert (s["nodi"], s["archi"], s["componenti"], s["componente_maggiore"], s["senza_legami"]) == (7, 5, 3, 4, 1)
    assert s["grado"] == {"media": 1.43, "min": 0, "max": 3}
    assert s["diametro"] == 2 and s["coesione"] == round((1 + 1 + 1 / 3) / 7, 4)
    assert s["assortativita"] == pytest.approx(nx.degree_assortativity_coefficient(g), abs=1e-4)
    assert s["non_calcolate"] == []


def test_struttura_vuota_o_con_gradi_uguali_non_inventa_numeri():
    vuota = sq.struttura(nx.Graph())
    assert (vuota["nodi"], vuota["grado"], vuota["diametro"], vuota["assortativita"]) == (0, None, None, None)
    assert sq.struttura(nx.cycle_graph(5))["assortativita"] is None


def test_misure_costose_dichiarate_e_non_calcolate(monkeypatch):
    monkeypatch.setattr(sq, "MAX_DIAMETRO", 5)
    monkeypatch.setattr(sq, "MAX_COESIONE", 5)
    s = sq.struttura(nx.path_graph(5))
    assert s["non_calcolate"] == ["coesione", "diametro"] and s["diametro"] is None and s["coesione"] is None


def test_periodo_iso():
    assert [sq.periodo(*x) for x in ((1200, 1250), (980, None), (None, 1250), (None, None))] == \
        ["1200/1250", "0980/..", "../1250", None]
