"""Periodo coperto e redazione inferiti dai connettori (REQ-ARR-30).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
from datetime import date
from pathlib import Path

import pytest
from lxml import etree

from rfm import datazione_fonte as dzf
from rfm import plugins

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
T = "http://www.tei-c.org/ns/1.0"
LIM = (500, 1600)


def el(xml: str):
    return etree.fromstring(f'<x xmlns="{T}">{xml}</x>')[0]


@pytest.mark.req("REQ-ARR-30")
@pytest.mark.parametrize("xml,atteso", [
    ('<date when="1266"/>', (date(1266, 1, 1), date(1266, 12, 31))),
    ('<date when="1266-02"/>', (date(1266, 2, 1), date(1266, 2, 28))),
    ('<date when-iso="1266-02-26"/>', (date(1266, 2, 26), date(1266, 2, 26))),
    ('<date from="1250" to="1285-03-29"/>', (date(1250, 1, 1), date(1285, 3, 29))),
    ('<date notBefore="1270"/>', (date(1270, 1, 1), date(1270, 12, 31))),
    ('<date notAfter="1270-06"/>', (date(1270, 6, 1), date(1270, 6, 30))),
    ('<date from="1285" to="1250"/>', (date(1250, 1, 1), date(1285, 12, 31))),
    ('<date>aa. 1266–1270</date>', (date(1266, 1, 1), date(1270, 12, 31))),
    ('<date>senza anno</date>', None),
    ('<date when="1266-02-30"/>', None),
    ('<date when="ignota"/>', None),
])
def test_date_tei(xml, atteso):
    assert dzf.intervallo_di(el(xml)) == atteso


INTESTAZIONE = f'''<teiHeader xmlns="{T}">
 <fileDesc><titleStmt><title>Prova</title></titleStmt>
  <editionStmt><edition><date when="1999"/></edition></editionStmt>
  <publicationStmt><date when="2026-12-01"/><date type="coverage" when="2020"/></publicationStmt>
  <sourceDesc><msDesc><history><origin><origDate notBefore="1290" notAfter="1310"/></origin></history></msDesc></sourceDesc>
 </fileDesc>
 <profileDesc>
  <creation><date when="1285-03-29">29 marzo 1285</date></creation>
  <settingDesc><setting><date from="1250" to="1266"/></setting></settingDesc>
  <textClass><keywords><term type="period">1266-1285</term></keywords></textClass>
 </profileDesc>
 <encodingDesc><p><date type="coverage" when="1890"/></p></encodingDesc>
 <revisionDesc><change><date when="2026-12-06"/></change></revisionDesc>
</teiHeader>'''


@pytest.mark.req("REQ-ARR-30")
def test_intestazione_tei():
    h = etree.fromstring(INTESTAZIONE)
    out, scartate = dzf.dalle_intestazioni([h], LIM)
    assert out["copertura"]["da"] == "1250-01-01" and out["copertura"]["a"] == "1285-12-31"
    assert out["copertura"]["origine"] == "tei" and out["copertura"]["elementi"] == 2
    assert "settingDesc" in out["copertura"]["nota"] and "textClass" in out["copertura"]["nota"]
    assert out["redazione"] == {"da": "1285-03-29", "a": "1285-03-29", "origine": "tei", "elementi": 1,
                                "nota": "data di creazione dell'opera (creation) nell'intestazione TEI", "certezza": ""}
    assert scartate == []                     # pubblicazione, edizione, codifica e revisioni non si guardano nemmeno
    senza_creazione = etree.fromstring(INTESTAZIONE.replace('<creation><date when="1285-03-29">29 marzo 1285</date></creation>', ""))
    r = dzf.dalle_intestazioni([senza_creazione], LIM)[0]["redazione"]
    assert (r["da"], r["a"]) == ("1290-01-01", "1310-12-31") and "testimone manoscritto" in r["nota"]
    assert r["certezza"] == "low"             # il manoscritto dice solo che l'opera non è posteriore
    moderna = etree.fromstring(f'<teiHeader xmlns="{T}"><profileDesc><settingDesc><date when="1965"/></settingDesc>'
                               f'<creation><date when="1999"/></creation></profileDesc></teiHeader>')
    out, scartate = dzf.dalle_intestazioni([moderna], LIM)
    assert out == {} and [s["campo"] for s in scartate] == ["copertura", "redazione"]


@pytest.mark.req("REQ-MOD-06")
@pytest.mark.parametrize("date,attesa", [
    ('<date when="1285" cert="high"/>', "high"), ('<date when="1285"/>', ""), ('<date when="1285" cert="unknown"/>', "low"),
    ('<date when="1285" cert="0.8"/>', ""), ('<date when="1280" cert="high"/><date when="1285" cert="medium"/>', "medium")])
def test_certezza_della_redazione(date, attesa):
    h = etree.fromstring(f'<teiHeader xmlns="{T}"><profileDesc><creation>{date}</creation></profileDesc></teiHeader>')
    assert dzf.dalle_intestazioni([h], LIM)[0]["redazione"]["certezza"] == attesa


@pytest.mark.req("REQ-ARR-30")
def test_ordine_tei_edizione_documenti_testo(tmp_path):
    h = etree.fromstring(INTESTAZIONE)
    docs = {"a": {"not_before": "1268-03-01", "not_after": "1268-03-01"}, "b": {"not_before": None, "not_after": "1269-05"},
            "c": {"not_before": "1955", "not_after": "1955"}, "d": {"not_before": None, "not_after": None},
            "e": {"not_before": "1270-02-01", "not_after": "1267-01-01"}}
    testo = etree.fromstring(f'<body xmlns="{T}"><p><date when="1254-05-21">21 maggio</date> e <date>più tardi</date> '
                             f'e <origDate notBefore="1258"/> e <date when="1890"/></p></body>')
    assert dzf.inferisci([h], docs, [testo], [1266, 1270], limiti=LIM)["copertura"]["origine"] == "tei"
    e = dzf.inferisci([], docs, [testo], [1266, 1270], "anni del volume IV", limiti=LIM)
    assert e["copertura"] == {"da": "1266-01-01", "a": "1270-12-31", "origine": "tei", "nota": "anni del volume IV", "elementi": 1}
    e = dzf.inferisci([], docs, [testo], [1270, 1266], limiti=LIM)                  # anni rovesciati: non si usano
    assert e["copertura"]["origine"] == "documenti" and (e["copertura"]["da"], e["copertura"]["a"]) == ("1267-01-01", "1270-02-01")
    assert e["copertura"]["elementi"] == 3 and e["documenti_scartati"] == 1 and e["redazione"] is None
    e = dzf.inferisci([], {}, [testo], None, limiti=LIM)
    assert e["copertura"]["origine"] == "testo" and (e["copertura"]["da"], e["copertura"]["a"]) == ("1254-05-21", "1258-12-31")
    assert e["date_nel_testo_scartate"] == 1
    assert dzf.inferisci(documenti=[{"not_before": "1300"}], limiti=LIM)["copertura"]["a"] == "1300-12-31"
    assert dzf.inferisci()["copertura"] is None
    assert dzf.limiti_della_politica() == (500, 1600)
    assert dzf.limiti_della_politica(tmp_path / "manca.json") == (500, 1600)
    (tmp_path / "p.json").write_text('{"date_bounds": {"min_year": 300, "max_year": 1700}}')
    assert dzf.limiti_della_politica(tmp_path / "p.json") == (300, 1700)


@pytest.mark.req("REQ-ARR-30")
def test_connettore_textor(tmp_path):
    c = plugins.get("connector", "textor").factory()
    assert c.load(FIXTURES / "textor_minimo.xml", "x").meta["datazione"]["copertura"] is None
    s = (FIXTURES / "textor_minimo.xml").read_text(encoding="utf-8")
    s = s.replace("<sourceDesc><p/></sourceDesc></fileDesc></teiHeader>",
                  "<sourceDesc><p/></sourceDesc></fileDesc><profileDesc><creation><date when=\"1285\"/></creation>"
                  "<settingDesc><setting><date from=\"1258\" to=\"1266\"/></setting></settingDesc></profileDesc></teiHeader>", 1)
    (tmp_path / "t.xml").write_text(s, encoding="utf-8")
    d = c.load(tmp_path / "t.xml", "x").meta["datazione"]
    assert (d["copertura"]["da"], d["copertura"]["a"], d["copertura"]["origine"]) == ("1258-01-01", "1266-12-31", "tei")
    assert d["redazione"]["da"] == "1285-01-01"
    # raccolta: più testi, ciascuno con la sua data di creazione → valgono come date di documenti
    r = (FIXTURES / "textor_raccolta.xml").read_text(encoding="utf-8")
    for n, anno in (("liber01", 1240), ("liber02", 1247)):
        r = r.replace(f'<TEI xml:id="{n}-testo" n="{n}">\n  <teiHeader><fileDesc><titleStmt><title>Testo critico</title></titleStmt>'
                      f'<publicationStmt><p/></publicationStmt><sourceDesc><p/></sourceDesc></fileDesc></teiHeader>',
                      f'<TEI xml:id="{n}-testo" n="{n}">\n  <teiHeader><fileDesc><titleStmt><title>Testo critico</title></titleStmt>'
                      f'<publicationStmt><p/></publicationStmt><sourceDesc><p/></sourceDesc></fileDesc>'
                      f'<profileDesc><creation><date when="{anno}"/><date/></creation></profileDesc></teiHeader>')
    (tmp_path / "r.xml").write_text(r, encoding="utf-8")
    d = c.load(tmp_path / "r.xml", "x").meta["datazione"]
    assert (d["copertura"]["da"], d["copertura"]["a"], d["copertura"]["origine"]) == ("1240-01-01", "1247-12-31", "documenti")
    assert d["redazione"] is None


@pytest.mark.req("REQ-ARR-30")
def test_connettore_mezzogiorno():
    c = plugins.get("connector", "mezzogiorno-medievale").factory()
    d = c.load(FIXTURES / "mezzogiorno" / "ed01", "mm").meta
    cop = d["datazione"]["copertura"]
    assert cop is not None and cop["origine"] in ("tei", "documenti")
    if d.get("arco_cronologico"):
        assert cop["da"] == f"{d['arco_cronologico'][0]}-01-01" and "anni del volume" in cop["nota"]
