"""Livelli semantici sovrapposti in Esplora e prove dei legami (REQ-ANA-15, REQ-ANA-17).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest

from apps.factoids.relazioni import applica
from apps.networks.models import NetworkRun
from apps.networks.services import compute
from apps.prosopography.models import DatoEsterno, Entity
from apps.sources.services import import_version
from tests.conftest import FIXTURES
from tests.integration.test_multilivello import dato


@pytest.fixture
def base(fonte):
    v = import_version(fonte, FIXTURES / "textor_relazioni.xml")
    applica(v)
    return v


def esplora(client, **q):
    r = client.get("/api/esplora/", q)
    assert r.status_code == 200, r.content
    return r.json()


def nomi():
    return {e.label: e.pk for e in Entity.objects.all()}


def peso(rete, a, b):
    return next(w for x, y, w in rete["edges"] if {x, y} == {a, b})


@pytest.mark.req("REQ-ANA-15")
def test_livelli_disponibili_e_motivi_dei_livelli_spenti(base, anonimo):
    r = esplora(anonimo)
    assert "strati" not in r and r["livelli"]["accesi"] == [] and r["livelli"]["copresenza"] is True
    per = {x["codice"]: x for x in r["livelli"]["disponibili"]}
    assert "copresenza" not in per and list(per)[0] == "parentela"            # nell'ordine del vocabolario
    # il fratello letto dalle formule non è ancora rivisto: senza menzioni inferite resta fuori
    assert per["parentela"]["coppie"] == 0 and "Nessuna relazione" in per["parentela"]["motivo"]
    assert "aggiungendo i luoghi" in per["luoghi"]["motivo"]                                # tutti i tipi legano a luoghi
    # questi livelli hanno anche tipi tra persone e gruppi, ma qui le relazioni trovate vanno verso luoghi
    assert "tipi di nodo" in per["politico"]["motivo"] and "tipi di nodo" in per["feudale"]["motivo"]
    assert "Nessuna relazione" in per["militare"]["motivo"]
    assert "vocabolario" in per["ecclesiastico"]["motivo"]                                 # nessun tipo ancora
    per = {x["codice"]: x for x in esplora(anonimo, inferenze=1, tipi="person,place")["livelli"]["disponibili"]}
    assert per["parentela"]["coppie"] == 1 and per["parentela"]["motivo"] is None
    assert per["politico"]["coppie"] == 1 and per["luoghi"]["coppie"] == 3


@pytest.mark.req("REQ-ANA-15")
def test_i_livelli_accesi_cambiano_rete_misure_e_impronta(base, anonimo):
    n = nomi()
    galvano, manfredi = n["Galvano Lancia"], n["Manfredi di Svevia"]
    solo_testo = esplora(anonimo, inferenze=1)
    assert peso(solo_testo, galvano, manfredi) == 1

    con = esplora(anonimo, inferenze=1, livelli="parentela")
    assert con["livelli"]["accesi"] == ["parentela"] and con["filtri"]["livelli"] == ["parentela"]
    assert peso(con, galvano, manfredi) == 2                                   # co-presenza 1 + fratello 1
    assert con["sha256"] != solo_testo["sha256"] and con["params"]["filtri"]["livelli"]["accesi"] == ["parentela"]
    arco = con["strati"]["archi"][0]
    assert con["strati"]["totale"] == 1 and {arco["a"], arco["b"]} == {galvano, manfredi}
    assert arco["strati"] == {"copresenza": 1, "parentela": 1} and arco["tipi"] == ["fratello-di"]
    assert arco["origini"] == {"modulo": 1} and arco["validato"] is False and arco["certezze"]
    assert "può nascondere" in con["livelli"]["avvertenze"][0]                 # co-presenza accesa con altri livelli

    pesata = esplora(anonimo, inferenze=1, livelli="parentela", pesi="parentela:3,feudale:2,copresenza:1")
    assert pesata["livelli"]["pesi"] == {"parentela": 3.0}                    # solo i pesi che contano
    assert peso(pesata, galvano, manfredi) == 4
    assert pesata["measures"][str(galvano)]["forza"] == 4

    sole = esplora(anonimo, inferenze=1, livelli="parentela", copresenza=0)
    assert sorted(x[0] for x in sole["nodes"]) == sorted([galvano, manfredi]) and sole["livelli"]["avvertenze"] == []
    assert sole["edges"] == [[min(galvano, manfredi), max(galvano, manfredi), 1]]
    assert sole["measures"][str(galvano)]["grado"] == 1
    # senza livelli «copresenza=0» non spegne nulla: la rete resta quella del testo
    assert esplora(anonimo, inferenze=1, copresenza=0)["sha256"] == solo_testo["sha256"]

    for errato in ({"livelli": "astrologico"}, {"livelli": "parentela", "pesi": "parentela:0"},
                   {"livelli": "parentela", "pesi": "parentela:11"}, {"livelli": "parentela", "pesi": "parentela:molto"},
                   {"livelli": "parentela", "pesi": "zodiaco:2"}):
        assert anonimo.get("/api/esplora/", errato).status_code == 400, errato


@pytest.mark.req("REQ-ANA-15")
def test_relazione_senza_co_presenza_e_rete_salvata(base, anonimo, client_studioso):
    n = nomi()
    riccardo, tommaso = Entity.objects.get(pk=n["Riccardo de Trentenaria"]), Entity.objects.get(pk=n["Tommaso conte di Acerra"])
    dato(riccardo, "padre", tommaso)                                           # parentela accettata da Wikidata
    dato(tommaso, "coniuge", riccardo, DatoEsterno.Stato.PROPOSTA)            # non decisa: resta fuori
    r = esplora(anonimo, livelli="parentela")
    assert peso(r, riccardo.pk, tommaso.pk) == 1                               # mai citati insieme: legati dalla relazione
    arco = r["strati"]["archi"][0]
    assert arco["strati"] == {"parentela": 1} and arco["origini"] == {"wikidata": 1} and arco["validato"] is True
    assert {x[0]: x[1] for x in r["nodes"]}[tommaso.pk] == "Tommaso conte di Acerra"

    q = {"livelli": "parentela", "copresenza": "0", "nome": "Parentele"}
    risposta = client_studioso.post("/api/esplora/salva/", q, format="json")
    assert risposta.status_code == 202
    run = NetworkRun.objects.get(pk=risposta.json()["run"])
    assert run.spec.filters["livelli"] == {"accesi": ["parentela"], "copresenza": False, "pesi": {}}
    live = esplora(anonimo, livelli="parentela", copresenza="0")
    assert run.sha256 == live["sha256"] and run.edges == live["edges"] == [[min(riccardo.pk, tommaso.pk), max(riccardo.pk, tommaso.pk), 1]]
    assert compute(run.spec, [base.pk]).sha256 == run.sha256                   # riproducibile


@pytest.mark.req("REQ-ANA-17")
def test_prove_di_un_legame_passi_e_relazioni(base, anonimo):
    n = nomi()
    galvano, manfredi = n["Galvano Lancia"], n["Manfredi di Svevia"]
    r = anonimo.get("/api/esplora/legame/", {"a": galvano, "b": manfredi})
    assert r.status_code == 200, r.content
    prove = r.json()
    assert prove["totale"] == 1 and prove["unita"] == "sentence" and "frater" in prove["passi"][0]["testo"]
    assert prove["passi"][0]["versione"] == base.pk and prove["passi"][0]["documento_id"]
    assert anonimo.get("/api/esplora/legame/", {"a": galvano, "b": n["Iacopo"]}).json()["totale"] == 0
    assert anonimo.get("/api/esplora/legame/", {"a": galvano, "b": n["Gervasio de Matino"], "unita": "paragraph"}).json()["totale"] == 1
    assert anonimo.get("/api/esplora/legame/", {"a": "x"}).status_code == 400
    assert anonimo.get("/api/esplora/legame/", {"a": galvano, "b": manfredi, "dal": 1300}).json()["totale"] == 0

    rel = anonimo.get("/api/relazioni/", {"entita": galvano, "con": manfredi}).json()
    assert rel["count"] == 1 and rel["results"][0]["tipo"] == "fratello-di"
    assert rel["results"][0]["versione"] == base.pk and rel["results"][0]["documento_id"]
    assert anonimo.get("/api/relazioni/", {"entita": galvano, "con": n["Iacopo"]}).json()["count"] == 0
    assert anonimo.get("/api/relazioni/", {"entita": "x"}).json()["count"] == 0
