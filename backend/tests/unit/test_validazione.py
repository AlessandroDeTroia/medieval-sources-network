"""Validazione: regole sull'edizione e sui dati estratti, con decisioni predefinite."""
import json
import re

import pytest

from rfm.model import Corpus, Entity, Mention, Segment
from rfm.plugins import CONFIG_DIR
from rfm.validation import Validator

WD = "https://www.wikidata.org/wiki/"
COMPLETI = {"doi": "10.1/x", "licence": "cc", "version": "v1", "data_edizione": "2026-12-01"}


def corpus(entities, mentions=None, meta=None, divs=("book 1",)):
    c = Corpus("t", meta if meta is not None else dict(COMPLETI))
    c.entities = {e.id: e for e in entities}
    c.segments = [Segment(f"s{i}", "t", "sentence", d, 1, i, "testo") for i, d in enumerate(divs)]
    used = mentions if mentions is not None else [
        Mention(f"m{i}", e.id, "s0", 0, 1, "x", "prov-editorial", "cur") for i, e in enumerate(entities)]
    c.mentions = used
    return c


def person(eid, label, *ids, **attrs):
    return Entity(eid, "person", label, "t", [WD + q for q in ids], attrs)


def place(eid, label, *ids):
    return Entity(eid, "place", label, "t", [WD + q for q in ids])


def run(c):
    return Validator(CONFIG_DIR / "policy.json").run(c)


def rules(v):
    return [a.rule for a in v.anomalies]


@pytest.mark.req("REQ-VAL-13", "REQ-VAL-D2")
def test_stesso_identificativo_per_persone_diverse_rinviato(  ):
    v = run(corpus([person("a", "Clemente IV papa", "Q1"), person("b", "Urbano IV papa", "Q1")]))
    a = next(a for a in v.anomalies if a.rule == "identificativo_condiviso_persone")
    assert a.severity == "alta" and a.decision == "rinviare"
    assert a.decision_status == "automatica, non rivista"
    assert v.ignored_ids == {"a": {WD + "Q1"}, "b": {WD + "Q1"}}
    assert v.canonical == {}                         # le due persone restano distinte


@pytest.mark.req("REQ-VAL-13", "REQ-MOD-02")
def test_voce_di_rinvio_ricondotta_alla_voce_indicata():
    v = run(corpus([person("a", "Alessandro IV papa", "Q2"), person("b", "Rinaldo vd. Alessandro IV papa", "Q2")]))
    assert "voce_di_rinvio" in rules(v)
    assert v.canonical_id("b") == "a"
    assert "identificativo_condiviso_persone" not in rules(v)   # già risolto dal rinvio


@pytest.mark.req("REQ-VAL-13")
def test_luogo_variante_ricondotto_luoghi_diversi_no():
    v = run(corpus([place("a", "Etna", "Q3"), place("b", "Gibello, oggi Etna", "Q3"),
                    place("c", "Scaletta", "Q4"), place("d", "Scappello", "Q4")]))
    assert v.canonical_id("b") == "a"
    assert v.canonical_id("d") == "d" and WD + "Q4" in v.ignored_ids["c"]


@pytest.mark.req("REQ-VAL-14", "REQ-VAL-D7")
def test_figura_non_storica_esclusa_dalle_reti():
    v = run(corpus([person("a", "Davide", "Q41370"), person("b", "Manfredi", "Q5")]))
    assert v.excluded == {"a"}
    assert next(a for a in v.anomalies if a.rule == "figura_non_storica").decision == "rinviare"


@pytest.mark.req("REQ-VAL-14", "REQ-RET-08")
def test_figure_bibliche_e_antiche_solo_citate_escluse_dalle_reti():
    """Mosè e Aristotele restano come schede ma non come attori; un medievale solo citato resta (criterio: l'epoca)."""
    v = run(corpus([person("a", "Mosè", "Q9077"), person("b", "Aristotele", "Q868"), person("c", "Dante", "Q1067")]))
    assert v.excluded == {"a", "b"}
    # una scelta del portale già applicata non deve trattenere la versione
    assert {a.severity for a in v.anomalies if a.rule == "figura_non_storica"} == {"bassa"}


@pytest.mark.req("REQ-VAL-14")
def test_ogni_figura_non_storica_ha_forma_canonica_e_nome():
    nh = json.loads((CONFIG_DIR / "policy.json").read_text(encoding="utf-8"))["non_historical"]
    assert len(set(nh["external_ids"])) == len(nh["external_ids"])
    assert all(re.fullmatch(r"https://www\.wikidata\.org/wiki/Q\d+", x) for x in nh["external_ids"])
    assert set(nh["nomi"]) <= {x.rsplit("/", 1)[1] for x in nh["external_ids"]}


@pytest.mark.req("REQ-VAL-12")
def test_riferimento_rotto_e_voce_senza_menzioni():
    a, b = person("a", "A"), person("b", "B")
    broken = Mention("m1", "inesistente", "s0", 0, 1, "x", "prov-editorial", "cur")
    ok = Mention("m2", "a", "s0", 0, 1, "x", "prov-editorial", "cur")
    v = run(corpus([a, b], mentions=[broken, ok]))
    found = {x.rule: x for x in v.anomalies}
    assert found["riferimento_rotto"].decision == "rifiutare"
    assert found["entita_senza_menzioni"].target == "b"


@pytest.mark.req("REQ-VAL-12")
def test_menzione_senza_sameas_contata_per_voce():
    a = person("a", "A", "Q7")
    ms = [Mention(f"m{i}", "a", "s0", 0, 1, "x", "prov-editorial", "cur", same_as=None) for i in range(3)]
    v = run(corpus([a], mentions=ms))
    x = next(x for x in v.anomalies if x.rule == "menzione_senza_sameAs")
    assert x.evidence["menzioni"] == 3 and "3 menzioni" in x.message


@pytest.mark.req("REQ-VAL-15")
def test_metadati_mancanti_e_sezioni_incoerenti():
    v = run(corpus([person("a", "A")], meta={}, divs=("book 1", "chapter 2")))
    found = {x.rule: x for x in v.anomalies}
    assert found["metadati_mancanti"].evidence["mancanti"] == ["doi", "licence", "version", "date"]
    assert found["metadati_mancanti"].message == "Metadati assenti nel file: DOI, licenza, versione, data"
    assert found["tipi_sezione_incoerenti"].evidence["tipi"] == ["book", "chapter"]


@pytest.mark.req("REQ-VAL-15")
@pytest.mark.parametrize("tolti, mancanti, nomi", [
    ((), None, None),
    (("version",), ["version"], "versione"),
    (("data_edizione",), ["date"], "data"),
    (("licence", "version", "data_edizione"), ["licence", "version", "date"], "licenza, versione, data"),
])
def test_versione_e_data_mancanti(tolti, mancanti, nomi):
    meta = {k: v for k, v in COMPLETI.items() if k not in tolti}
    trovate = [x for x in run(corpus([person("a", "A")], meta=meta)).anomalies if x.rule == "metadati_mancanti"]
    if mancanti is None:
        assert trovate == []
        return
    (x,) = trovate
    assert x.evidence["mancanti"] == mancanti and x.message == f"Metadati assenti nel file: {nomi}"
    assert x.decision == "accettare" and not x.tiene_fuori      # si segnala, il dato resta


@pytest.mark.req("REQ-VAL-D3")
def test_regola_non_prevista_dalla_politica_non_blocca(tmp_path):
    """Una regola senza voce nella politica riceve comunque una decisione: rinviare."""
    import json
    policy = json.loads((CONFIG_DIR / "policy.json").read_text(encoding="utf-8"))
    del policy["rules"]["voce_di_rinvio"]
    path = tmp_path / "politica.json"
    path.write_text(json.dumps(policy), encoding="utf-8")
    v = Validator(path).run(corpus([person("a", "A"), person("b", "B vd. A")]))
    a = next(a for a in v.anomalies if a.rule == "voce_di_rinvio")
    assert a.decision == "rinviare" and v.canonical == {}


def test_catena_di_rinvii_senza_cicli():
    v = Validator(CONFIG_DIR / "policy.json")
    v.canonical = {"a": "b", "b": "a"}
    assert v.canonical_id("a") in {"a", "b"}
