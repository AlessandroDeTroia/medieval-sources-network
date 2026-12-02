"""Coordinate da Wikidata: lettura di P625 e richieste a gruppi (REQ-ARR-16)."""
import pytest

from rfm import geo

pytestmark = pytest.mark.req("REQ-ARR-16")


def p625(lat, lon, rank="normal", globe=geo.EARTH, precision=0.0001):
    return {"rank": rank, "mainsnak": {"datavalue": {"value": {"latitude": lat, "longitude": lon, "globe": globe,
                                                                "precision": precision}}}}


@pytest.mark.parametrize("value,expected", [
    ("https://www.wikidata.org/wiki/Q1775978", "Q1775978"), ("http://www.wikidata.org/entity/Q2634/", "Q2634"),
    ("Q42", "Q42"), (" Q42 ", "Q42"), ("https://example.org/Q42x", None), ("", None), (None, None),
])
def test_qid(value, expected):
    assert geo.qid(value) == expected


def test_coordinate_preferita_terrestre_e_arrotondata():
    ent = {"claims": {"P625": [p625(1, 2), p625(41.4612345678, 15.5434567, rank="preferred"),
                               p625(5, 6, rank="deprecated")]}}
    assert geo.coordinates(ent) == {"lat": 41.461235, "lon": 15.543457, "precisione": 0.0001}


def test_rango_normale_se_non_ci_sono_preferite_e_mai_deprecate_o_lunari():
    assert geo.coordinates({"claims": {"P625": [p625(5, 6, rank="deprecated"), p625(1, 2)]}})["lat"] == 1
    luna = "http://www.wikidata.org/entity/Q405"
    assert geo.coordinates({"claims": {"P625": [p625(1, 2, globe=luna)]}}) is None
    assert geo.coordinates({"claims": {"P625": [p625(5, 6, rank="deprecated")]}}) is None
    assert geo.coordinates({"claims": {}}) is None
    assert geo.coordinates({"claims": {"P625": [{"rank": "normal", "mainsnak": {"snaktype": "novalue"}}]}}) is None


def test_richieste_a_gruppi_di_cinquanta_e_mancanti():
    calls = []

    def fetch(ids):
        calls.append(list(ids))
        return {"entities": {q: ({"missing": ""} if q == "Q7" else {"claims": {"P625": [p625(int(q[1:]), 0)]}})
                             for q in ids}}
    qids = [f"Q{i}" for i in range(1, 121)] + ["Q1", None, ""]
    out = geo.lookup(qids, fetch, pause=0)
    assert [len(c) for c in calls] == [50, 50, 20]
    assert out["Q7"] is None and out["Q12"]["lat"] == 12 and len(out) == 120


def test_user_agent_dichiara_progetto_e_contatto_facoltativo(monkeypatch):
    monkeypatch.delenv("MSN_CONTATTO", raising=False)
    assert geo.user_agent() == f"MedievalSourcesNetwork/0.1 ({geo.PROJECT})"
    monkeypatch.setenv("MSN_CONTATTO", "studio@example.org")
    assert geo.user_agent().endswith("; studio@example.org)")
