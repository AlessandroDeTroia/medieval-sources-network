"""Le tre date di un'affermazione: del fatto, del documento che lo attesta, della redazione dell'opera, ciascuna con
intervallo e certezza (REQ-MOD-06).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later
"""
from collections import Counter
from datetime import date as D
from importlib import import_module

import pytest
from django.apps import apps as registro

from apps.factoids import date_dei_fatti as dd
from apps.factoids import multilivello as ml
from apps.factoids.models import Factoid, ReviewStatus
from apps.factoids.relazioni import applica
from apps.sources.conflitti import _togli
from apps.sources.models import DataNelTesto, LavoroNonRitrovato, Segment, Source
from apps.sources.non_marcate import decidi_data
from apps.sources.services import import_version, rielabora_versione
from rfm.errori import DatiNonValidi
from tests.conftest import FIXTURES

FILE = FIXTURES / "textor_relazioni.xml"
DOCUMENTO = (D(1270, 1, 1), D(1270, 12, 31))
ANNO_1254 = (D(1254, 1, 1), D(1254, 12, 31))
pytestmark = pytest.mark.req("REQ-MOD-06")


@pytest.fixture
def v(fonte):
    versione = import_version(fonte, FILE)
    versione.documents.update(date_not_before=DOCUMENTO[0], date_not_after=DOCUMENTO[1], date_cert="high")
    applica(versione)
    return versione


def relazione(versione, tipo="fratello-di") -> Factoid:
    return Factoid.objects.select_related("segment__document__version__source").get(
        segment__document__version=versione, relation_type__code=tipo)


def del_fatto(f) -> tuple:
    f.refresh_from_db()
    return (f.not_before, f.not_after), f.date_cert, f.date_origine


def proponi(seg, da=ANNO_1254[0], a=ANNO_1254[1], certezza="low") -> DataNelTesto:
    return DataNelTesto.objects.create(segmento=seg, start=0, end=5, testo=seg.text[:5], not_before=da, not_after=a,
                                       precisione="anno", certezza=certezza, resp="prova")


def test_senza_data_nel_passo_vale_quella_del_documento_e_si_dice(v):
    f = relazione(v)
    assert del_fatto(f) == (DOCUMENTO, "high", "documento")
    t = dd.tre_date(f)
    assert t["fatto"] == {"da": DOCUMENTO[0], "a": DOCUMENTO[1], "certezza": "high", "origine": "documento"}
    # se il documento cambia data, il fatto che non ne ha una propria la segue senza rifare nulla
    f.segment.document.date_not_before = f.segment.document.date_not_after = None
    assert dd.tre_date(f)["fatto"]["da"] is None and dd.tre_date(f)["avvisi"] == []


def test_la_data_accettata_nel_passo_e_quella_dei_suoi_fatti(v, studioso):
    f = relazione(v)
    altra = relazione(v, "signore-di")
    d = decidi_data(proponi(f.segment), studioso, True, "lo dice il passo")
    assert del_fatto(f) == (ANNO_1254, "low", "passo")
    assert del_fatto(altra) == (DOCUMENTO, "high", "documento")             # un altro passo
    numero = f.pk
    applica(v)                                                              # il modulo, riapplicato, la ritrova
    assert relazione(v).pk == numero and del_fatto(f) == (ANNO_1254, "low", "passo")
    # tolta la data al passo, il fatto torna a quella del documento
    from types import SimpleNamespace
    _togli(SimpleNamespace(tipo="data", data=d), studioso, "errata")
    assert del_fatto(f) == (DOCUMENTO, "high", "documento")


def test_un_passo_che_parla_al_passato_da_solo_un_termine(v):
    f = relazione(v)
    f.not_before = None                                                     # così lo dice il modulo che lo legge
    dd.assegna(f, {})
    f.save()
    assert del_fatto(f) == ((None, DOCUMENTO[1]), "high", "prima")
    assert dd.vale(f.date_origine, f.not_before, f.not_after, *DOCUMENTO) == (None, DOCUMENTO[1])
    Segment.objects.filter(pk=f.segment_id).update(date_not_before=ANNO_1254[0], date_not_after=ANNO_1254[1])
    dd.ridata(segment=f.segment_id)
    assert del_fatto(f) == ((None, ANNO_1254[1]), "", "prima")


def test_il_periodo_di_esplora_usa_la_data_del_fatto(v, amministratore, anonimo):
    f = relazione(v)
    dd.data_a_mano(f, amministratore, "1254", "1254", "high", "lo dice il passo")

    def legami(dal, al):
        r = anonimo.get("/api/multilivello/", {"dal": dal, "al": al, "copresenza": 0}).json()
        return r["legami_totale"], r["fuori"]
    assert legami(1250, 1260)[0] == 1
    n, fuori = legami(1265, 1275)
    assert n == 0 and fuori["fuori_periodo"] == 1


def test_data_a_mano_dall_api(v, client_amministratore, client_studioso, amministratore):
    f = relazione(v)
    url = f"/api/relazioni/{f.pk}/data/"
    corpo = {"da": "1254", "a": "1256-02", "certezza": "medium", "nota": "Del Giudice, p. 12"}
    assert client_studioso.post(url, corpo, format="json").status_code == 403
    for sbagliata, parola in (({"da": "ieri"}, "non valida"), ({"a": "1250"}, "prima dell'inizio"), ({"nota": " "}, "nota"),
                              ({"certezza": "boh"}, "certezza"), ({"togli": True}, "scritta a mano")):
        r = client_amministratore.post(url, {**corpo, **sbagliata}, format="json")
        assert r.status_code == 400 and parola in r.json()["errore"], sbagliata
    r = client_amministratore.post(url, corpo, format="json")
    assert r.status_code == 200, r.content
    x = r.json()
    assert (x["not_before"], x["not_after"]) == ("1254-01-01", "1256-02-29")
    assert x["date"]["fatto"] == {"da": "1254-01-01", "a": "1256-02-29", "certezza": "medium", "origine": "studioso"}
    assert x["date"]["documento"] == {"da": "1270-01-01", "a": "1270-12-31", "certezza": "high"}
    assert (x["status"], x["date_nota"], x["date_da"]) == ("convalidato", "Del Giudice, p. 12", amministratore.username)
    # ciò che viene dopo non tocca la data scritta a mano
    applica(v)
    decidi_data(proponi(f.segment, D(1260, 1, 1), D(1260, 12, 31)), amministratore, True, "x")
    assert del_fatto(f) == ((D(1254, 1, 1), D(1256, 2, 29)), "medium", "studioso")
    x = client_amministratore.post(url, {"togli": True}, format="json").json()
    assert x["date"]["fatto"]["origine"] == "passo" and x["date_nota"] == "" and x["status"] == "convalidato"
    Factoid.objects.filter(pk=f.pk).update(status=ReviewStatus.REJECTED)
    r = client_amministratore.post(url, corpo, format="json")
    assert r.status_code == 400 and "rifiutata" in r.json()["errore"]


def test_relazione_aggiunta_con_la_sua_data(v, client_amministratore):
    f = relazione(v)
    corpo = {"segmento": f.segment_id, "soggetto": f.subject_id, "oggetto": f.obj_id, "tipo": "erede-di",
             "certezza": "high", "nota": "la formula"}
    x = client_amministratore.post("/api/relazioni/", corpo, format="json").json()
    assert x["date"]["fatto"]["origine"] == "documento" and x["not_before"] == "1270-01-01"
    x = client_amministratore.post("/api/relazioni/", {**corpo, "tipo": "nipote-di", "data": {"da": "1254", "certezza": "low"}},
                                   format="json").json()
    assert x["date"]["fatto"] == {"da": "1254-01-01", "a": "1254-12-31", "certezza": "low", "origine": "studioso"}
    assert x["date_nota"] == "la formula"
    n = Factoid.objects.count()
    r = client_amministratore.post("/api/relazioni/", {**corpo, "data": {"da": "1256", "a": "1254"}}, format="json")
    assert r.status_code == 400 and Factoid.objects.count() == n


def test_un_fatto_posteriore_al_suo_testo_si_segnala(v, amministratore):
    f = relazione(v)
    Source.objects.filter(pk=v.source_id).update(redazione_da=D(1272, 1, 1), redazione_a=D(1272, 12, 31), redazione_cert="medium",
                                                 redazione_origine="manuale")
    dd.data_a_mano(f, amministratore, "1271", nota="x")
    f = relazione(v)
    t = dd.tre_date(f)
    assert t["avvisi"] == ["dopo_il_documento"]
    assert t["redazione"] == {"da": D(1272, 1, 1), "a": D(1272, 12, 31), "certezza": "medium", "origine": "manuale"}
    dd.data_a_mano(f, amministratore, "1273", nota="x")
    assert dd.tre_date(f)["avvisi"] == ["dopo_il_documento", "dopo_la_redazione"]


def test_le_date_restano_dopo_una_rilettura_e_in_una_versione_nuova(v, fonte, amministratore, tmp_path):
    a_mano, dal_passo = relazione(v), relazione(v, "signore-di")
    dd.data_a_mano(a_mano, amministratore, "1254", certezza="low", nota="mia")
    decidi_data(proponi(dal_passo.segment, certezza="medium"), amministratore, True, "x")
    rielabora_versione(v, completa=True)
    assert del_fatto(relazione(v)) == (ANNO_1254, "low", "studioso")
    assert del_fatto(relazione(v, "signore-di")) == (ANNO_1254, "medium", "passo")

    p = tmp_path / "nuova.xml"
    p.write_text(FILE.read_text(encoding="utf-8").replace("</teiCorpus>", "<!-- x --></teiCorpus>"), encoding="utf-8")
    w = import_version(fonte, p)
    f = relazione(w)
    assert del_fatto(f) == (ANNO_1254, "low", "studioso") and (f.date_nota, f.date_da) == ("mia", amministratore)
    applica(w)
    assert del_fatto(relazione(w, "signore-di")) == (ANNO_1254, "medium", "passo")
    # se il passo sparisce, la data scritta resta tra le decisioni da rifare
    p.write_text(FILE.read_text(encoding="utf-8").replace("frater", "cum multis aliis equitibus et peditibus atque sociis suis"
                                                          " longe lateque per totam provinciam"), encoding="utf-8")
    import_version(fonte, p)
    persi = [x.dati.get("data_del_fatto") for x in LavoroNonRitrovato.objects.filter(tipo="relazione")]
    assert persi and all(x == ["1254-01-01", "1254-12-31", "low", "mia"] for x in persi)


def test_le_tre_date_si_leggono_insieme(v, amministratore, anonimo):
    f = relazione(v)
    Source.objects.filter(pk=v.source_id).update(redazione_da=D(1285, 3, 29), redazione_a=D(1285, 3, 29), redazione_cert="high")
    decidi_data(proponi(f.segment), amministratore, True, "x")
    attese = {"fatto": "1254-01-01", "documento": "1270-01-01", "redazione": "1285-03-29"}

    def lette(date):
        return {k: date[k]["da"] for k in attese}
    r = anonimo.get("/api/esplora/relazioni/", {"entita": f.subject_id}).json()["results"]
    assert lette(next(x for x in r if x["id"] == f.pk)["date"]) == attese and "date_nota" not in r[0]
    r = anonimo.get(f"/api/entita/{f.subject_id}/profilo/").json()["relazioni"]
    assert lette(next(x for x in r if x["id"] == f.pk)["date"]) == attese
    r = anonimo.get(f"/api/versioni/{v.pk}/testo/").json()
    passi = {s["id"]: s for d in r["documents"] for s in d["segments"]}
    assert passi[f.segment_id]["data"] == {"da": "1254-01-01", "a": "1254-12-31", "certezza": "low"}
    assert sum("data" in s for s in passi.values()) == 1
    assert r["fonte"]["redazione"]["certezza"] == "high" and r["documents"][0]["date_cert"] == "high"


def test_le_partecipazioni_hanno_la_data_dell_atto(v, studioso):
    p = Factoid.objects.get(kind="partecipazione", segment__document__version=v)
    decidi_data(proponi(p.segment), studioso, True, "x")
    assert del_fatto(p) == (DOCUMENTO, "high", "documento")
    with pytest.raises(DatiNonValidi):
        dd.data_a_mano(p, studioso, "1254", nota="x")


def test_la_migrazione_ridata_cio_che_c_era(v):
    f, passato, uguale = relazione(v), relazione(v, "signore-di"), relazione(v, "ufficio-in")
    d = proponi(f.segment, certezza="medium")
    DataNelTesto.objects.filter(pk=d.pk).update(stato="accettata")
    Segment.objects.filter(pk=f.segment_id).update(date_not_before=ANNO_1254[0], date_not_after=ANNO_1254[1])
    Factoid.objects.filter(pk=passato.pk).update(not_before=None)
    import_module("apps.factoids.migrations.0009_date_dei_fatti").date_che_ci_sono_gia(registro, None)
    assert del_fatto(f) == (ANNO_1254, "medium", "passo")
    assert del_fatto(passato) == ((None, DOCUMENTO[1]), "high", "prima")
    assert del_fatto(uguale)[2] == ("passo" if uguale.segment_id == f.segment_id else "documento")
    assert Counter(Factoid.objects.filter(kind="partecipazione").values_list("date_origine", flat=True)).keys() == {"documento"}


def test_aggiungi_accetta_la_data_vuota(v, amministratore):
    f = relazione(v)
    x = ml.aggiungi(amministratore, f.segment_id, f.subject_id, f.obj_id, "nipote-di", "low", "", {"da": "", "a": ""})
    assert x.date_origine == "documento" and x.date_cert == "high"
