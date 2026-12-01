"""Normalizzazione delle date TEI in intervalli e calcolo dell'indizione (rfm.dates)."""
from datetime import date

import pytest

from rfm.dates import indiction, indiction_in_text, indictions_in, interval, parse_w3c


@pytest.mark.req("REQ-ARR-15", "REQ-MOD-06")
@pytest.mark.parametrize("value, attese", [
    ("1041", (date(1041, 1, 1), date(1041, 12, 31), "anno")),
    ("1292-02", (date(1292, 2, 1), date(1292, 2, 29), "mese")),              # 1292 bisestile
    ("1291-02", (date(1291, 2, 1), date(1291, 2, 28), "mese")),
    ("1276-09-04", (date(1276, 9, 4), date(1276, 9, 4), "giorno")),
    ("0947", (date(947, 1, 1), date(947, 12, 31), "anno")),
])
def test_valore_w3c_come_intervallo(value, attese):
    assert parse_w3c(value) == attese


@pytest.mark.req("REQ-ARR-15", "REQ-VAL-21")
@pytest.mark.parametrize("value", ["", None, "1292-13", "1292-02-30", "verso il 1290", "0000", "12-05-1292"])
def test_valori_non_validi(value):
    assert parse_w3c(value) is None


@pytest.mark.req("REQ-ARR-15", "REQ-MOD-06")
def test_intervallo_dagli_attributi_tei():
    assert interval(when="1292-05") == {"not_before": "1292-05-01", "not_after": "1292-05-31",
                                        "precisione": "mese", "valido": True}
    assert interval(not_before="1290", not_after="1291-03")["not_after"] == "1291-03-31"
    assert interval(from_="1290-01-05", to="1290-01-09")["not_before"] == "1290-01-05"
    assert interval(not_before="1290")["not_after"] is None
    assert interval() == {"not_before": None, "not_after": None, "precisione": None, "valido": True}
    assert interval(when="1290-xx")["valido"] is False
    assert interval(not_before="1290", not_after="dopo")["valido"] is False


@pytest.mark.req("REQ-ARR-15")
def test_indizione_negli_stili_del_mezzogiorno():
    # bizantina: dal 1° settembre (Cappelli 1930)
    assert indiction(date(1292, 1, 15)) == 5 and indiction(date(1291, 9, 1)) == 5
    assert indiction(date(1291, 8, 31)) == 4 and indiction(date(1292, 12, 1)) == 6
    assert indiction(date(1041, 5, 1)) == 9 and indiction(date(1276, 9, 4)) == 5
    # bedana: dal 24 settembre; romana: anno civile
    assert indiction(date(1291, 9, 10), "bedana") == 4 and indiction(date(1291, 9, 30), "bedana") == 5
    assert indiction(date(1291, 12, 31), "romana") == 4
    assert indictions_in("1292-08-01", "1292-09-30") == {5, 6}
    assert indictions_in("1292-05-01", "1292-05-31") == {5}


@pytest.mark.req("REQ-ARR-15")
@pytest.mark.parametrize("text, n", [
    ("die decembris sic quinte indictionis", 5),
    ("IV septembris V ind.", 5),
    ("mense magius, nona indictione", 9),
    ("anno Domini MCCXC, indictione XIV", 14),
    ("tertiedecime indictionis", 13),
    ("quarta decima indictione", 14),
    ("prime indictionis", 1),
    ("anno Domini MCCXCII", None),
    ("", None),
    ("XX ind.", None),
])
def test_indizione_citata_nella_clausola(text, n):
    assert indiction_in_text(text) == n
