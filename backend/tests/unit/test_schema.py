"""Validità rispetto agli schemi dichiarati dalla fonte (REQ-VAL-11).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import json
import zipfile

import pytest

from rfm import schema as sc

pytestmark = pytest.mark.req("REQ-VAL-11")

RNG = """<grammar xmlns="http://relaxng.org/ns/structure/1.0"><start>
<element name="doc"><zeroOrMore><element name="p"><text/></element></zeroOrMore></element></start></grammar>"""
XSD = """<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"><xs:element name="doc"><xs:complexType><xs:sequence>
<xs:element name="p" type="xs:string" maxOccurs="unbounded"/></xs:sequence></xs:complexType></xs:element></xs:schema>"""
SCH1 = """<schema xmlns="http://purl.oclc.org/dsdl/schematron"><pattern><rule context="p">
<assert test="string-length(.) &gt; 0">paragrafo vuoto</assert></rule></pattern></schema>"""
SCH2 = SCH1.replace("<schema ", '<schema queryBinding="xslt2" ')
PI = '<?xml-model href="{h}" type="application/xml" schematypens="{ns}"?>'


def xml(corpo: str, *schemi: tuple[str, str]) -> bytes:
    return ("<?xml version='1.0'?>" + "".join(PI.format(h=h, ns=ns) for h, ns in schemi) + corpo).encode()


VALIDO, NON_VALIDO = "<doc><p>a</p></doc>", "<doc><q/></doc>"


def test_dichiarazioni_e_tipi():
    from lxml import etree
    doc = etree.fromstring(xml(VALIDO, ("a.rng", sc.NS_RELAXNG), ("b.sch", sc.NS_SCHEMATRON),
                               ("c.xsd", sc.NS_XSD), ("d.dtd", "x"))).getroottree()
    assert [(d.href, d.tipo) for d in sc.dichiarati(doc)] == [
        ("a.rng", "relaxng"), ("b.sch", "schematron"), ("c.xsd", "xsd"), ("d.dtd", "sconosciuto")]
    assert sc._tipo({"href": "x.rng"}) == "relaxng" and sc._tipo({"href": "x.sch"}) == "schematron"
    assert sc._tipo({"href": "x.xsd"}) == "xsd"


def test_cartella_con_schemi_relativi(tmp_path):
    (tmp_path / "schema").mkdir()
    (tmp_path / "schema" / "s.rng").write_text(RNG)
    (tmp_path / "testi").mkdir()
    (tmp_path / "testi" / "a.xml").write_bytes(xml(VALIDO, ("../schema/s.rng", sc.NS_RELAXNG)))
    (tmp_path / "testi" / "b.xml").write_bytes(xml(NON_VALIDO, ("../schema/s.rng", sc.NS_RELAXNG)))
    (tmp_path / "testi" / "c.xml").write_bytes(xml(VALIDO))
    (tmp_path / "testi" / "d.xml").write_bytes(b"<doc><p>")
    (tmp_path / "testi" / "e.xml").write_bytes(xml(VALIDO, ("../../fuori.rng", sc.NS_RELAXNG)))
    e = sc.verifica(tmp_path)
    assert (e["file_controllati"], e["file_validi"], e["file_senza_schema"], e["file_non_leggibili"]) == (3, 1, 1, 1)
    assert e["conformita"] == round(1 / 3, 4)
    assert e["file_non_validi"] == ["testi/b.xml", "testi/d.xml"]
    s = {x["href"]: x for x in e["schemi"]}
    assert s["../schema/s.rng"]["stato"] == "verificato" and s["../schema/s.rng"]["non_validi"] == 1
    assert s["../schema/s.rng"]["origine"] == "pacchetto della fonte"
    assert s["../../fuori.rng"]["stato"] == "non verificabile"        # fuori dalla cartella: non si legge
    regole = [x["rule"] for x in sc.segnalazioni(e)]
    assert regole.count("schema_non_valido") == 2 and "schema_non_verificabile" in regole


def test_archivio_zip_xsd_e_schematron(tmp_path):
    z = tmp_path / "fonte.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("s/s.xsd", XSD)
        f.writestr("s/s.sch", SCH1)
        f.writestr("s/s2.sch", SCH2)
        f.writestr("t/a.xml", xml(VALIDO, ("../s/s.xsd", sc.NS_XSD), ("../s/s.sch", sc.NS_SCHEMATRON)))
        f.writestr("t/b.xml", xml("<doc><p></p></doc>", ("../s/s.xsd", sc.NS_XSD), ("../s/s.sch", sc.NS_SCHEMATRON),
                                  ("../s/s2.sch", sc.NS_SCHEMATRON), ("../s/x.dtd", "urn:x")))
        f.writestr("__MACOSX/t/._a.xml", "x")
    e = sc.verifica(z)
    assert (e["file_controllati"], e["file_validi"]) == (2, 1)
    s = {x["href"]: x for x in e["schemi"]}
    assert s["../s/s.sch"]["non_validi"] == 1
    assert any(x["messaggio"] == "paragrafo vuoto" for x in e["errori"])
    assert "XSLT 2" in s["../s/s2.sch"]["motivo"] and s["../s/s2.sch"]["stato"] == "non verificabile"
    assert s["../s/x.dtd"]["stato"] == "non verificabile"


def test_schema_remoto_conservato_e_sostituto(tmp_path):
    chiamate = []

    def rete(url):
        chiamate.append(url)
        return RNG.encode()
    f = tmp_path / "a.xml"
    f.write_bytes(xml(VALIDO, ("https://esempio.org/s.rng", sc.NS_RELAXNG)))
    cartella = tmp_path / "schemi"
    e = sc.verifica(f, sc.Schemi(cartella=cartella, scaricatore=rete))
    assert e["conformita"] == 1.0 and chiamate == ["https://esempio.org/s.rng"]
    nota = json.loads(next(cartella.glob("*.json")).read_text())
    assert nota["url"] == "https://esempio.org/s.rng" and len(nota["sha256"]) == 64
    sc.verifica(f, sc.Schemi(cartella=cartella, scaricatore=rete))         # dalla copia conservata
    assert len(chiamate) == 1
    # percorso relativo assente dal pacchetto: sostituto dalla tavola, dichiarato
    g = tmp_path / "b.xml"
    g.write_bytes(xml(NON_VALIDO, ("../../schema/tei_all.rng", sc.NS_RELAXNG)))
    e = sc.verifica(g, sc.Schemi(scaricatore=rete, tavola={"tei_all.rng": {"url": "https://tei/x.rng", "nota": "n"}}))
    assert e["schemi"][0]["sostituto"] is True and e["conformita"] == 0.0
    assert {x["rule"] for x in sc.segnalazioni(e)} == {"schema_non_valido", "schema_sostituito"}
    with pytest.raises(ValueError):
        sc.Schemi()._remoto("file:///etc/passwd")


def test_senza_rete_e_senza_schemi(tmp_path):
    f = tmp_path / "a.xml"
    f.write_bytes(xml(VALIDO, ("https://esempio.org/s.rng", sc.NS_RELAXNG)))
    e = sc.verifica(f)                                   # la rete è disattivata nei collaudi
    assert e["conformita"] is None and e["file_controllati"] == 0
    assert e["schemi"][0]["stato"] == "non verificabile"
    g = tmp_path / "b.xml"
    g.write_bytes(xml(VALIDO))
    assert sc.verifica(g)["conformita"] is None and sc.segnalazioni(sc.verifica(g)) == []


def test_tavola_dei_sostituti_ufficiali():
    t = json.loads(sc.TAVOLA.read_text(encoding="utf-8"))
    assert t["tei_all.rng"]["url"].startswith("https://www.tei-c.org/")


def test_scarica_ritenta_le_connessioni_interrotte(monkeypatch):
    import importlib
    import urllib.error
    import urllib.request
    vero = importlib.reload(sc)                    # la funzione vera, non quella senza rete dei collaudi
    chiamate = []

    class Risposta:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return b"<x/>"

    def apri(req, timeout):
        chiamate.append(req.full_url)
        if len(chiamate) < 2:
            raise urllib.error.URLError(ConnectionResetError(104, "reset"))
        return Risposta()
    monkeypatch.setattr(urllib.request, "urlopen", apri)
    monkeypatch.setattr(vero.time, "sleep", lambda s: None)
    assert vero.scarica("https://esempio.org/s.rng") == b"<x/>" and len(chiamate) == 2
    chiamate.clear()

    def sempre(req, timeout):
        chiamate.append(1)
        raise urllib.error.URLError("giù")
    monkeypatch.setattr(urllib.request, "urlopen", sempre)
    with pytest.raises(urllib.error.URLError):
        vero.scarica("https://esempio.org/s.rng", tentativi=2)
    assert len(chiamate) == 2
