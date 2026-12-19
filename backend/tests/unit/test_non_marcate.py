"""Nomi noti al portale ma non marcati in un passo (REQ-ARR-10).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import pytest

from rfm.non_marcate import Dizionario


@pytest.fixture
def diz():
    return Dizionario([
        (1, "person", ["Gervasius de Matino", "Gervasio de Matino", "Gervasius"]),   # «Gervasius» da solo è nudo
        (2, "place", ["Lucera", "Lucerie"]),
        (3, "place", ["Troia"]), (4, "place", ["Troia"]),                            # ambigua: due schede
        (5, "group", ["milites Lucerie", "Milites Lucerie"]),
        (6, "place", ["Bari", "terra"]),                                              # corta e parola comune
        (7, "person", ["Riccardus de Rebursa"]),
    ])


@pytest.mark.req("REQ-ARR-10")
def test_solo_forme_sicure(diz):
    assert diz.scartate["ambigue"] == 1 and diz.scartate["nomi_nudi"] == 1
    assert diz.scartate["corte"] >= 2                     # «Bari» ha quattro lettere ma «terra» è minuscola
    testo = "Gervasius de Matino venit Lucerie cum Milites Lucerie; Troia; Gervasius solus; lucerie"
    trovati = [(t.forma, t.scheda, t.tipo, t.cert) for t in diz.trova(testo)]
    assert trovati == [("Gervasius de Matino", 1, "person", "medium"), ("Lucerie", 2, "place", "low"),
                       ("Milites Lucerie", 5, "group", "medium")]


@pytest.mark.req("REQ-ARR-10")
def test_niente_sovrapposizioni_e_grafie_equivalenti(diz):
    testo = "Ibi Gervasio de Mattino et Riccardo de Rebursa"
    assert [t.forma for t in diz.trova(testo)] == ["Gervasio de Mattino"]    # doppie scempie: stessa forma
    assert diz.trova(testo, occupati=[(4, 12)]) == []                         # già marcato in parte
    t = diz.trova("Lucera.")[0]
    assert (t.start, t.end) == (0, 6)
