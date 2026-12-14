"""Confronto tra due versioni della stessa fonte e regressioni (REQ-VAL-16).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import copy

import pytest

from rfm import confronto as cf
from rfm.model import Corpus, Entity, Mention, Segment

pytestmark = pytest.mark.req("REQ-VAL-16")


def corpus() -> Corpus:
    c = Corpus(source_id="f", meta={})
    for e in (Entity("p1", "person", "Gallicus", "f", ["Q1"]), Entity("p2", "person", "Manfredi", "f", ["Q2", "V2"]),
              Entity("l1", "place", "Lucera", "f", ["Q3"]), Entity("p3", "person", "Gervasio", "f", ["Q4"])):
        c.entities[e.id] = e
    testi = [("s1", "d1", "Manfredus venit Luceriam"), ("s2", "d1", "Gallici fugerunt"),
             ("s3", "d2", "Gervasius   dixit"), ("s4", "d2", "Finis"), ("s5", "d3", "Alia pars")]
    for i, (sid, div, t) in enumerate(testi):
        c.segments.append(Segment(sid, "f", "sentence", div, 1, i, t))
    for mid, eid, sid, a, b, forma in (("m1", "p2", "s1", 0, 9, "Manfredus"), ("m2", "l1", "s1", 16, 24, "Luceriam"),
                                       ("m3", "p1", "s2", 0, 7, "Gallici"), ("m4", "p3", "s3", 0, 9, "Gervasius"),
                                       ("m5", "p2", "s5", 0, 4, "Alia")):
        c.mentions.append(Mention(mid, eid, sid, a, b, forma, "prov-edition", "curatore"))
    return c


def test_versioni_identiche():
    r = cf.confronta(corpus(), corpus())
    assert r["stesso_testo"] and r["menzioni"]["uguali"] == 5
    assert cf.segnalazioni(r, "v1") == []


def test_cambiamenti_e_segnalazioni():
    a, b = corpus(), corpus()
    # Gallicus diventa il luogo Francia (etnonimo → luogo); Manfredi perde un identificativo
    del b.entities["p1"]
    b.entities["l2"] = Entity("l2", "place", "Francia", "f", [])
    b.mentions[2].entity_id = "l2"
    b.entities["p2"].external_ids = ["Q2"]
    # Gervasio rinominato con altro id (stessa voce): perde Q4
    del b.entities["p3"]
    b.entities["p9"] = Entity("p9", "person", "Gervasio", "f", [])
    b.mentions[3].entity_id = "p9"
    # s3 cambia id ma non testo (spazi a parte); s4 cambia testo; d3 sparisce; un segmento nuovo
    b.segments[2] = Segment("s3bis", "f", "sentence", "d2", 1, 2, "Gervasius dixit")
    b.mentions[3].segment_id = "s3bis"
    b.segments[3] = Segment("s4", "f", "sentence", "d2", 1, 3, "Finis libri")
    b.segments = [s for s in b.segments if s.div != "d3"] + [Segment("s6", "f", "sentence", "d4", 1, 5, "Nova")]
    b.mentions = [m for m in b.mentions if m.id != "m5"] + [Mention("m6", "l1", "s6", 0, 4, "Nova", "prov-edition", "c")]
    r = cf.confronta(a, b)
    s = r["segmenti"]
    assert (s["uguali"], s["testo_cambiato"], s["spostati"], s["rimossi"], s["aggiunti"]) == (2, 1, 1, 1, 1)
    assert r["documenti"]["rimossi"] == ["d3"] and r["documenti"]["aggiunti"] == ["d4"]
    m = r["menzioni"]
    assert (m["cambio_tipo"], m["cambio_entita"], m["rimosse"], m["aggiunte"]) == (1, 1, 1, 1)
    assert m["passaggi_di_tipo"] == {"person→place": 1}
    assert m["gruppi_cambio_tipo"][0]["a"]["etichetta"] == "Francia"
    persi = {x["entita"]["id"]: x for x in r["entita"]["identificativi_persi"]}
    assert persi["p2"]["persi"] == ["V2"] and persi["p3"]["persi"] == ["Q4"] and persi["p3"]["ora"]["id"] == "p9"
    regole = sorted(x["rule"] for x in cf.segnalazioni(r, "v1"))
    assert regole == ["cambio_tipo_menzioni", "cambio_voce_menzioni", "regressione_documento_rimosso",
                      "regressione_identificativi", "regressione_identificativi", "regressione_identificativi",
                      "regressione_testo_cambiato"]
    assert persi["p1"]["ora"]["id"] == "l2"           # l'etnonimo diventato luogo perde il suo identificativo
    assert not r["stesso_testo"]


def test_menzioni_ritrovate_quando_il_testo_cambia():
    a, b = corpus(), corpus()
    b.segments[0] = Segment("s1", "f", "sentence", "d1", 1, 0, "Tunc Manfredus venit Luceriam")
    for m in b.mentions[:2]:
        m.start += 5
        m.end += 5
    r = cf.confronta(a, b)
    assert r["menzioni"]["uguali"] == 5 and r["menzioni"]["rimosse"] == 0
    assert r["segmenti"]["testo_cambiato"] == 1
    # un segmento rimosso solo in parte del documento: segmenti e menzioni rimossi diventano anomalie
    c = copy.deepcopy(a)
    c.segments = [x for x in c.segments if x.id != "s2"]
    c.mentions = [x for x in c.mentions if x.segment_id != "s2"]
    regole = {x["rule"] for x in cf.segnalazioni(cf.confronta(a, c), "v1")}
    assert regole == {"regressione_segmenti_rimossi", "regressione_menzioni_rimosse"}


def test_fonti_documentarie_e_segnalazioni_vuote():
    a, b = corpus(), corpus()
    a.documents = {"d1": {}, "d2": {}, "d3": {}}
    b.documents = {"d1": {}, "d2": {}}
    assert cf.confronta(a, b)["documenti"] == {"prima": 3, "dopo": 2, "rimossi": ["d3"], "aggiunti": []}
    assert cf.segnalazioni({}, "x") == [] and cf.segnalazioni({"errore": "x"}, "x") == []
    assert cf._breve("a " * 200).endswith("…")


def test_regressioni_indicatori():
    soglie = [{"code": "luoghi", "label": "Luoghi", "unit": "ratio", "direction": "min"},
              {"code": "anomalie", "label": "Anomalie", "unit": "number", "direction": "max"},
              {"code": "ritardo_giorni", "unit": "number", "direction": "max"},
              {"code": "info", "informative": True}, {"code": "pub", "direction": "min", "publication_only": True},
              {"code": "assente", "unit": "ratio", "direction": "min"}]
    prima = {"luoghi": 0.9, "anomalie": 2.0, "ritardo_giorni": 1, "info": 1, "pub": 1, "assente": None}
    dopo = {"luoghi": 0.85, "anomalie": 3.5, "ritardo_giorni": 400, "info": 0, "pub": 0, "assente": 0.1}
    r = cf.regressioni_indicatori(prima, dopo, soglie)
    assert [x["codice"] for x in r] == ["luoghi", "anomalie"]
    assert r[1]["tolleranza"] == 1.0
    assert cf.regressioni_indicatori(prima, {"luoghi": 0.895}, soglie) == []      # entro la tolleranza
    assert cf.segnalazioni_indicatori(r, "v1")[0]["target"] == "indicatore:luoghi"
