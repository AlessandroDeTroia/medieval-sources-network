"""Presenze dei sovrani dai Regesta Imperii (REQ-CON-06, REQ-ARR-23, REQ-ANA-24): date, luoghi, tappe.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from datetime import date

import pytest

from rfm import geo
from rfm import regesta as ri

pytestmark = pytest.mark.req("REQ-CON-06", "REQ-ARR-23")
_E = date(1970, 1, 1).toordinal()


def giorni(d: date) -> float:
    """Come la classe Date di R: giorni dal 1970-01-01."""
    return float(d.toordinal() - _E)


def riga(uri, giorno, fine=None, luogo="Foggia", lat=41.4622, lon=15.5446, geo_id=3176885, sovrano="Friedrich II"):
    return {"issuer_clean": sovrano, "Person.ID": "phohenstauf.8", "uri": uri, "year": giorno.year,
            "date_min": giorni(giorno), "date_max": giorni(fine or giorno), "locnorm": luogo,
            "lon": lon, "lat": lat, "geonamesid": geo_id}


def regesto(uri, da, a=None, luogo="Foggia", lat=41.4622, lon=15.5446, geonames="3176885"):
    return ri.Regesto(uri, "Friedrich II", "p", da, a or da, luogo, lat, lon, geonames)


def test_date_come_nel_regesto():
    assert ri.da_giorni(-247504) == date(1292, 5, 10)          # la stessa etichetta del codice del regesto
    assert ri.da_giorni(giorni(date(876, 1, 1))) == date(876, 1, 1)
    assert ri.da_giorni(None) is None and ri.da_giorni(float("nan")) is None
    assert ri.precisione(date(1240, 3, 5), date(1240, 3, 5)) == "giorno"
    assert ri.precisione(date(1240, 3, 1), date(1240, 3, 31)) == "mese"
    assert ri.precisione(date(1240, 2, 1), date(1240, 2, 29)) == "mese"           # bisestile
    assert ri.precisione(date(1240, 1, 1), date(1240, 12, 31)) == "anno"
    assert ri.precisione(date(1240, 3, 1), date(1240, 4, 30)) == "intervallo"
    assert ri.precisione(date(1240, 3, 2), date(1240, 3, 31)) == "intervallo"


def test_lettura_delle_righe():
    conti: dict = {}
    righe = [riga("1240-03-05_1", date(1240, 3, 5)),
             riga("1240-03-00_2", date(1240, 3, 1), date(1240, 3, 31), geo_id=None),
             riga("senza-luogo", date(1240, 4, 1), luogo="", lat=float("nan"), lon=float("nan")),
             {**riga("senza-data", date(1240, 4, 1)), "date_min": float("nan")},
             {**riga("rovescio", date(1240, 5, 9)), "date_max": giorni(date(1240, 5, 1)), "geonamesid": "123.0"},
             {**riga("coordinate-illeggibili", date(1240, 6, 1)), "lat": "n.d.", "lon": ""}]
    out = list(ri.leggi_righe(righe, conti))
    assert conti == {"righe": 6, "senza_luogo": 2, "senza_data": 1}
    a, b, c = out
    assert (a.uri, a.da, a.precisione, a.geonames, a.url) == (
        "1240-03-05_1", date(1240, 3, 5), "giorno", "3176885", "https://www.regesta-imperii.de/id/1240-03-05_1")
    assert b.precisione == "mese" and b.geonames == "" and b.tempo()["calendario"] == "come nel regesto"
    assert (c.da, c.a, c.geonames) == (date(1240, 5, 1), date(1240, 5, 9), "123")
    assert list(ri.leggi_righe([riga("x", date(1240, 1, 1))])) and ri.configurazione()["sovrani"]["Friedrich II"] == "Q130221"


@pytest.mark.req("REQ-ANA-24")
def test_tappe_e_incompatibili():
    lucera = dict(luogo="Lucera", lat=41.5056, lon=15.3372, geonames="3174379")
    rs = [regesto("a", date(1240, 3, 5)), regesto("b", date(1240, 3, 7)),
          regesto("m", date(1240, 3, 1), date(1240, 3, 31)),             # solo il mese: nella tappa, che diventa incerta
          regesto("c", date(1240, 3, 10), **lucera),
          regesto("d", date(1240, 3, 12), luogo="Foggia", lat=41.46, lon=15.54, geonames="")]   # senza GeoNames: il nome
    t = ri.tappe(rs)
    assert [(x.luogo, x.da, x.a, x.regesti, x.incerta) for x in t] == [
        ("Foggia", date(1240, 3, 1), date(1240, 3, 31), ["m", "a", "b"], True),
        ("Lucera", date(1240, 3, 10), date(1240, 3, 10), ["c"], False),
        ("Foggia", date(1240, 3, 12), date(1240, 3, 12), ["d"], False)]
    assert t[0].come_dict()["da"] == "1240-03-01"
    lontano = regesto("p", date(1240, 3, 5), luogo="Palermo", lat=38.1157, lon=13.3615, geonames="2523920")
    assert ri.incompatibili(rs + [lontano]) == [("a", "p", 416.2)]
    assert ri.incompatibili(rs + [regesto("l", date(1240, 3, 5), **lucera)]) == []       # 20 km: possibile in un giorno


def test_collegamento_ai_luoghi():
    luoghi = [ri.Luogo(1, frozenset({"foggia"}), 41.46, 15.545),
              ri.Luogo(2, frozenset({"napoli"}), 40.8358, 14.2486, frozenset({"3172394", "3172395"})),
              ri.Luogo(3, frozenset({"campania"}), 41.0, 14.6),
              ri.Luogo(4, frozenset({"lucera"}), None, None),
              ri.Luogo(5, frozenset({"torre a"}), 45.0, 10.0), ri.Luogo(6, frozenset({"torre b"}), 45.001, 10.001)]
    ix = ri.Indice(luoghi)
    c = ix.trova(regesto("1", date(1240, 1, 1), luogo="Neapel", lat=40.8333, lon=14.25, geonames="3172395"))
    assert (c.luogo, c.metodo, c.distanza_km) == (2, "geonames", 0.3)
    c = ix.trova(regesto("2", date(1240, 1, 1), geonames=""))
    assert (c.luogo, c.metodo) == (1, "nome e distanza")
    assert ix.trova(regesto("3", date(1240, 1, 1), lat=40.0, lon=15.5, geonames="")) is None        # Foggia a 160 km
    assert ix.trova(regesto("4", date(1240, 1, 1), luogo="Lucera", lat=41.5, lon=15.3, geonames="")) is None
    c = ix.trova(regesto("5", date(1240, 1, 1), luogo="Napel", lat=40.84, lon=14.25, geonames=""))
    assert (c.luogo, c.metodo) == (2, "vicinanza")                                               # nome tedesco
    assert ix.trova(regesto("6", date(1240, 1, 1), luogo="Kampanien", lat=40.9, lon=14.9, geonames="")) is None
    assert ix.trova(regesto("7", date(1240, 1, 1), luogo="Torre", lat=45.0005, lon=10.0005, geonames="")) is None  # due vicini


def test_identificativi_e_nomi():
    assert ri.geonames_id("https://sws.geonames.org/3172394/") == "3172394"
    assert ri.geonames_id("geonames:6542286") == ri.geonames_id("6542286") == "6542286"
    assert ri.geonames_id("") == ri.geonames_id(None) == ""
    assert ri.normalizza("Città di Castello") == "citta di castello"
    assert round(ri.distanza_km(41.4622, 15.5446, 41.5056, 15.3372), 1) == 17.9   # stesso valore con la legge dei coseni


def test_geonames_da_wikidata():
    def claim(v, rank="normal"):
        return {"rank": rank, "mainsnak": {"datavalue": {"value": v}}}
    ent = {"claims": {"P1566": [claim("3172394"), claim("3172395", "preferred"), claim("1", "deprecated"),
                                claim("x"), claim("3172394")]}}
    assert geo.geonames(ent) == ["3172395", "3172394"]
    assert geo.geonames({}) == []
    fetch = lambda ids: {"entities": {"Q1": ent, "Q2": {"missing": ""}}}
    assert geo.lookup(["Q1", "Q2"], fetch, pause=0, estrai=geo.geonames) == {"Q1": ["3172395", "3172394"], "Q2": None}


@pytest.mark.req("REQ-ANA-24")
def test_tappe_interrotte_dal_silenzio_e_chiave_del_luogo():
    rs = [regesto("a", date(1240, 3, 5)), regesto("b", date(1240, 4, 4)), regesto("c", date(1240, 5, 10)),
          regesto("d", date(1240, 5, 11), luogo="Fogia", geonames="")]
    assert [x.regesti for x in ri.tappe(rs)] == [["a", "b"], ["c"], ["d"]]          # 36 giorni di silenzio
    assert [x.regesti for x in ri.tappe(rs, giorni_max=60)] == [["a", "b", "c"], ["d"]]
    assert [x.regesti for x in ri.tappe(rs, chiave=lambda r: "foggia")] == [["a", "b"], ["c", "d"]]
