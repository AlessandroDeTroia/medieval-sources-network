"""Relazioni già marcate dalla fonte: lettura del TEI, vocabolario e passo a cui si agganciano (REQ-ARR-17).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest
from lxml import etree

from rfm import plugins
from rfm import relazioni_fonte as rf
from rfm.model import Corpus, Entity, Mention, Segment
from rfm.validation import Validator

from ..conftest import FIXTURES

SCHEDE = {"a": "person", "b": "person", "c": "person", "g": "group", "l": "place"}


def tei(relazioni: str, persone: str = "", testo: str = ""):
    return etree.fromstring(f'''<TEI xmlns="http://www.tei-c.org/ns/1.0"><standOff><listPerson>{persone}
        <listRelation>{relazioni}</listRelation></listPerson></standOff><text><body>{testo}</body></text></TEI>''')


def corpus(*passi: str) -> Corpus:
    """Un passo per argomento; ogni lettera è una menzione della scheda con quel nome."""
    c = Corpus("f", {"statistiche": {}}, {k: Entity(k, kind, k, "f") for k, kind in SCHEDE.items()})
    for i, t in enumerate(passi):
        c.segments.append(Segment(f"s{i}", "f", "sentence", "d", 1, i, t))
        c.mentions += [Mention(f"m{i}{x}", x, f"s{i}", 0, 1, x, "prov-editorial", "") for x in t.split()]
    return c


def riporta(c: Corpus, root, **altro):
    rf.riporta(c, rf.leggi(root), lambda x: x.lstrip("#"), resp="curatore", **altro)
    return [(x.type, x.subject_id, x.object_id, x.segment_id) for x in c.relations]


@pytest.mark.req("REQ-ARR-17")
@pytest.mark.parametrize("attributi,atteso", [
    ('name="parent" active="#a" passive="#b"', [("figlio-di", "b", "a", "s0")]),
    ('name="child" active="#a" passive="#b #c"', [("figlio-di", "a", "b", "s0"), ("figlio-di", "a", "c", "s0")]),
    ('name="spouse" mutual="#a #b"', [("coniuge-di", "a", "b", "s0")]),
    ('type="personal" ref="http://data.snapdrgn.net/ontology/snap#FatherOf" active="#a" passive="#b"', [("figlio-di", "b", "a", "s0")]),
    ('name="filius" active="#a" passive="#b"', [("figlio-di", "a", "b", "s0")]),
    ('name="figlio di" active="#a" passive="#b"', [("figlio-di", "a", "b", "s0")]),
    ('name="a-capo-di" active="#a" passive="#g"', [("a-capo-di", "a", "g", "s0")]),
    ('name="ufficio-in" active="#a" passive="#l"', [("ufficio-in", "a", "l", "s0")]),
])
def test_i_nomi_della_fonte_nel_vocabolario_del_portale(attributi, atteso):
    c = corpus("a b c g l")
    assert riporta(c, tei(f"<relation {attributi}/>")) == atteso
    assert c.issues == []
    assert c.relations[0].provenance == "prov-editorial" and c.relations[0].cert == "high" and c.relations[0].resp == "curatore"


@pytest.mark.req("REQ-ARR-17")
def test_affiliazione_certezza_e_provenienza():
    persone = '<person xml:id="a"><persName>A</persName><affiliation ref="#g" cert="low">dei G</affiliation></person>'
    c = corpus("a g")
    assert riporta(c, tei('<relation name="child" active="#a" passive="#b" ana="#prov-inference" resp="#chi"/>', persone)) == [
        ("figlio-di", "a", "b", "s0"), ("membro-di", "a", "g", "s0")]
    assert [(x.provenance, x.resp, x.cert) for x in c.relations] == [
        ("prov-inference", "#chi", "medium"), ("prov-editorial", "curatore", "low")]


@pytest.mark.req("REQ-ARR-17")
def test_il_passo_indicato_poi_quello_che_cita_entrambi_poi_uno_solo():
    c = corpus("a", "a b", "b a", "c")
    x = tei('<relation name="child" active="#a" passive="#b" source="#p"/><relation name="sibling" mutual="#a #b"/>'
            '<relation name="heir" active="#b" passive="#c"/>', testo='<p xml:id="p">b a</p>')
    assert riporta(c, x) == [("figlio-di", "a", "b", "s2"), ("fratello-di", "a", "b", "s1"), ("erede-di", "b", "c", "s1")]


@pytest.mark.req("REQ-ARR-17")
def test_una_relazione_scritta_due_volte_si_importa_una_volta():
    c = corpus("a b")
    assert len(riporta(c, tei('<relation name="parent" active="#b" passive="#a"/><relation name="child" active="#a" passive="#b"/>'
                              '<relation name="sibling" mutual="#a #b"/><relation name="brother" active="#b" passive="#a"/>'))) == 2


@pytest.mark.req("REQ-ARR-17", "REQ-CON-03")
def test_cio_che_non_si_importa_e_segnalato():
    c = corpus("a b l")
    x = tei('<relation name="friend" mutual="#a #b"/><relation name="child" active="#a" passive="#nessuno"/>'
            '<relation name="child" active="#a"/><relation name="child" active="#a" passive="#l"/>'
            '<relation name="child" mutual="#a #b"/><relation name="member" active="#c" passive="#g"/>')
    assert riporta(c, x) == []
    assert {i["rule"]: i["evidence"]["quante"] for i in c.issues} == {
        "relazione_tipo_ignoto": 1, "relazione_scheda_ignota": 1, "relazione_incompleta": 3, "relazione_senza_passo": 1}
    assert c.meta["statistiche"] == {"relazioni_marcate": 6, "relazioni_importate": 0}
    # la politica ha una decisione per ognuna
    v = Validator(plugins.CONFIG_DIR / "policy.json")
    assert {i["rule"] for i in c.issues} <= set(v.policy["rules"])


@pytest.mark.req("REQ-ARR-17")
def test_in_un_indice_comune_le_schede_di_altre_edizioni_non_sono_un_errore():
    c = corpus("a b")
    assert riporta(c, tei('<relation name="child" active="#a" passive="#altrove"/>'), indice="persone.xml") == []
    assert c.issues == []


@pytest.mark.req("REQ-ARR-17", "REQ-CON-02")
def test_mezzogiorno_legge_le_relazioni_di_persone_xml_e_dei_documenti(tmp_path):
    import shutil
    cartella = tmp_path / "m"
    shutil.copytree(FIXTURES / "mezzogiorno", cartella)
    f = cartella / "persone.xml"
    con = plugins.get("connector", "mezzogiorno-medievale").factory()
    prima = con.load(cartella / "ed01", "prova")
    assert prima.relations == [] and prima.meta["statistiche"].get("relazioni_marcate", 0) == 0
    persona = next(e for e in prima.entities if e.startswith("mm-persone#"))
    luogo = next(m.entity_id for m in prima.mentions if (m.entity_id or "").startswith("mm-luoghi#"))
    f.write_text(f.read_text(encoding="utf-8").replace("</listPerson>", f'<listRelation><relation name="origine-da" '
                 f'active="#{persona.split("#")[1]}" passive="luoghi.xml#{luogo.split("#")[1]}"/>'
                 '<relation name="child" active="#p_assente" passive="#p_carlo2"/></listRelation></listPerson>'), encoding="utf-8")
    c = con.load(cartella / "ed01", "prova")
    assert [(r.type, r.subject_id, r.object_id) for r in c.relations] == [("origine-da", persona, luogo)]
    assert not [i for i in c.issues if i["rule"].startswith("relazione_")]
    riga = next(x for x in con.diagnose(c) if x["elemento"] == "Ruoli e relazioni")
    assert riga["stato"] == "parziale" and "1 importate" in riga["dettaglio"]
