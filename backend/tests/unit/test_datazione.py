"""Datazione ereditata (REQ-ARR-26): catena dei livelli, estremi, unione delle raccolte, periodi dei cataloghi.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from datetime import date

import pytest

from rfm import datazione as dz

pytestmark = pytest.mark.req("REQ-ARR-26")
D = date


def test_catena_dei_livelli():
    livelli = [("segmento", None, None, ""), ("documento", None, None, ""),
               ("fonte", D(1250, 1, 1), D(1285, 12, 31), "GND 1250-1285"), ("raccolta", D(1000, 1, 1), D(1500, 12, 31), "x")]
    x = dz.eredita(livelli)
    assert (x.da, x.a, x.origine, x.nota, x.ereditata) == (D(1250, 1, 1), D(1285, 12, 31), "fonte", "GND 1250-1285", True)
    assert round(x.anni, 1) == 36.0
    assert x.come_dict() == {"da": "1250-01-01", "a": "1285-12-31", "origine": "fonte", "ereditata": True, "nota": "GND 1250-1285"}
    propria = dz.eredita([("documento", D(1270, 4, 15), None, "nota ignorata"), *livelli[2:]])
    assert (propria.da, propria.a, propria.origine, propria.ereditata, propria.nota) == (
        D(1270, 4, 15), D(1270, 4, 15), "documento", False, "")
    assert dz.eredita([("segmento", D(1266, 3, 1), D(1266, 2, 1), "")]).da == D(1266, 2, 1)   # estremi rovesciati
    assert dz.eredita([("documento", None, None, ""), ("fonte", None, None, "")]) is None


def test_intervallo_e_unione():
    assert dz.intervallo(None, None) is None
    assert dz.intervallo(None, D(1270, 1, 1)) == (D(1270, 1, 1), D(1270, 1, 1))
    assert dz.unione([]) is None
    assert dz.unione([(D(1266, 1, 1), D(1270, 12, 31)), (D(1250, 1, 1), D(1268, 1, 1))]) == (D(1250, 1, 1), D(1270, 12, 31))


@pytest.mark.parametrize("testo, atteso", [
    ("1266-1270", (D(1266, 1, 1), D(1270, 12, 31))),
    ("aa. 1266–1270", (D(1266, 1, 1), D(1270, 12, 31))),
    ("1268", (D(1268, 1, 1), D(1268, 12, 31))),
    ("1270, 1266-1268", (D(1266, 1, 1), D(1270, 12, 31))),
    ("sec. XIII", None),                         # un secolo intero: non si indovina
    ("", None),
    ("1266-1950", None),                         # un anno di pubblicazione dentro il periodo
    ("pp. 12-140", None),
])
def test_periodo_dei_cataloghi(testo, atteso):
    assert dz.periodo(testo) == atteso
