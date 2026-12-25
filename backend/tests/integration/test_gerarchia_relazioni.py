"""La gerarchia dei tipi di relazione in filtri, conteggi e reti (REQ-MOD-05).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest

from apps.factoids.models import Factoid, RelationType, ReviewStatus
from apps.factoids.relazioni import applica, assicura_vocabolario, tipo_del_vocabolario
from apps.networks.models import NetworkRun
from apps.networks.services import compute
from apps.prosopography.models import Entity
from apps.sources.services import import_version
from rfm import relazioni
from tests.conftest import FIXTURES
from tests.integration.test_livelli_esplora import esplora
from tests.integration.test_multilivello import dato, misura


@pytest.fixture
def base(fonte):
    v = import_version(fonte, FIXTURES / "textor_relazioni.xml")
    applica(v)
    return v


@pytest.fixture
def famiglia(base):
    """Un padre e un coniuge accettati da Wikidata: due parentele di rami diversi."""
    n = {e.label: e for e in Entity.objects.all()}
    riccardo, tommaso, galvano = n["Riccardo de Trentenaria"], n["Tommaso conte di Acerra"], n["Galvano Lancia"]
    dato(riccardo, "padre", tommaso)
    dato(galvano, "coniuge", tommaso)
    return {"figlio": {riccardo.pk, tommaso.pk}, "coniuge": {galvano.pk, tommaso.pk}, "versione": base}


def coppie(r):
    return [{a, b} for a, b, _ in r["edges"]]


@pytest.mark.req("REQ-MOD-05")
def test_il_vocabolario_nel_database_ha_i_padri(base):
    assert RelationType.objects.get(code="figlio-di").parent.parent.code == "parente-di"
    assert RelationType.objects.get(code="erede-di").parent is None
    prima = dict(RelationType.objects.values_list("code", "parent__code"))
    assicura_vocabolario(relazioni.carica())                                  # si può ripetere
    assert dict(RelationType.objects.values_list("code", "parent__code")) == prima


@pytest.mark.req("REQ-MOD-05", "REQ-ANA-15")
def test_la_rete_ristretta_a_un_tipo_generale_comprende_i_piu_specifici(famiglia, anonimo):
    tutte = esplora(anonimo, livelli="parentela", copresenza=0)
    assert len(tutte["edges"]) == 2 and tutte["livelli"]["relazioni"] == {}
    assert "relazioni" not in tutte["params"]["filtri"]["livelli"]            # le impronte di prima restano
    parenti = esplora(anonimo, livelli="parentela", copresenza=0, relazioni="parentela:parente-di")
    assert parenti["edges"] == tutte["edges"]
    sangue = esplora(anonimo, livelli="parentela", copresenza=0, relazioni="parentela:consanguineo-di")
    assert coppie(sangue) == [famiglia["figlio"]] and sangue["livelli"]["relazioni"] == {"parentela": "consanguineo-di"}
    assert "figlio-di" in sangue["params"]["filtri"]["livelli"]["relazioni"]["parentela"]["compresi"]
    assert sangue["sha256"] != tutte["sha256"]
    nozze = esplora(anonimo, livelli="parentela", copresenza=0, relazioni="parentela:unito-per-matrimonio")
    assert coppie(nozze) == [famiglia["coniuge"]]
    assert esplora(anonimo, livelli="parentela", copresenza=0, relazioni="parentela:nipote-di")["edges"] == []
    # un livello spento non restringe nulla, e la rete resta la stessa
    spento = esplora(anonimo, livelli="parentela", copresenza=0, relazioni="luoghi:autorita-su")
    assert spento["sha256"] == tutte["sha256"]


@pytest.mark.req("REQ-MOD-05")
def test_i_tipi_disponibili_si_contano_in_gerarchia(famiglia, anonimo):
    r = esplora(anonimo, livelli="parentela", relazioni="parentela:figlio-di")
    parentela = next(x for x in r["livelli"]["disponibili"] if x["codice"] == "parentela")
    # i conteggi sono dell'ambito, non della scelta: servono a cambiarla
    assert [(t["codice"], t["profondita"], t["coppie"]) for t in parentela["tipi"]] == [
        ("parente-di", 0, 2), ("consanguineo-di", 1, 1), ("figlio-di", 2, 1), ("unito-per-matrimonio", 1, 1), ("coniuge-di", 2, 1)]
    r = esplora(anonimo, inferenze=1, tipi="person,place", livelli="luoghi", copresenza=0, relazioni="luoghi:autorita-su")
    assert {t for x in r["strati"]["archi"] for t in x["tipi"]} == {"ufficio-in", "signore-di"}
    luoghi = next(x for x in r["livelli"]["disponibili"] if x["codice"] == "luoghi")["tipi"]
    assert [(t["codice"], t["coppie"]) for t in luoghi[:2]] == [("legato-al-luogo", 3), ("autorita-su", 2)]
    # sulla mappa restano i tipi attestati, senza i generali
    assert "legato-al-luogo" not in {t["codice"] for t in r["legami_luoghi"]["tipi"]}


@pytest.mark.req("REQ-MOD-05")
@pytest.mark.parametrize("errata", ["parentela:astrologo", "zodiaco:parente-di", "parentela", "parentela:autorita-su"])
def test_una_restrizione_sbagliata_si_rifiuta(base, anonimo, errata):
    assert anonimo.get("/api/esplora/", {"livelli": "parentela", "relazioni": errata}).status_code == 400


@pytest.mark.req("REQ-MOD-05", "REQ-RET-02")
def test_le_misure_per_livello_seguono_la_restrizione(famiglia, anonimo):
    m = misura(anonimo, livelli="parentela", copresenza=0)
    assert m["per"]["parentela"]["legami"] == 2 and m["per"]["parentela"]["gerarchia"][0]["coppie"] == 2
    m = misura(anonimo, livelli="parentela", copresenza=0, relazioni="parentela:consanguineo-di")
    assert m["per"]["parentela"]["legami"] == 1 and m["legami_totale"] == 1 and m["legami"][0]["tipo"] == "figlio-di"
    assert m["ambito"]["relazioni"]["parentela"]["tipo"] == "consanguineo-di" and m["dalla_cache"] is False


@pytest.mark.req("REQ-MOD-05")
def test_una_rete_salvata_tiene_la_restrizione(famiglia, client_studioso, client_amministratore):
    q = {"livelli": "parentela", "copresenza": "0", "relazioni": "parentela:consanguineo-di", "nome": "Sangue"}
    r = client_studioso.post("/api/esplora/salva/", q, format="json")
    assert r.status_code == 202, r.content
    run = NetworkRun.objects.get(pk=r.json()["run"])
    assert len(run.edges) == 1 and compute(run.spec, [famiglia["versione"].pk]).sha256 == run.sha256


@pytest.mark.req("REQ-MOD-05", "REQ-UI-36")
def test_i_filtri_della_revisione_comprendono_i_piu_specifici(base, client_amministratore):
    def tipi(url, **q):
        r = client_amministratore.get(url, q)
        assert r.status_code == 200, r.content
        return r.json()

    rel = tipi("/api/relazioni/", tipo="legato-al-luogo")
    assert {x["tipo"] for x in rel["results"]} == {"ufficio-in", "signore-di", "origine-da"}
    assert {x["tipo"] for x in tipi("/api/relazioni/", tipo="autorita-su")["results"]} == {"ufficio-in", "signore-di"}
    assert {x["tipo"] for x in tipi("/api/relazioni/", tipo="ufficio-in")["results"]} == {"ufficio-in"}
    assert tipi("/api/proposte/coda/", tipi="relazione", tipo_relazione="parente-di")["per_tipo"]["relazione"] == 1
    # anche un tipo aggiunto dagli amministratori sotto uno del vocabolario
    RelationType.objects.create(code="podesta-di", label="podestà di", core_category="politico", oggetto="luogo", livelli=["luoghi"],
                                parent=RelationType.objects.get(code="ufficio-in"))
    Factoid.objects.filter(relation_type__code="ufficio-in").update(relation_type=RelationType.objects.get(code="podesta-di"))
    assert "podesta-di" in {x["tipo"] for x in tipi("/api/relazioni/", tipo="autorita-su")["results"]}


@pytest.mark.req("REQ-MOD-05", "REQ-ARR-17")
def test_un_tipo_che_raggruppa_non_si_da_a_una_relazione(base, client_amministratore):
    f = Factoid.objects.get(relation_type__code="fratello-di")
    voce = client_amministratore.get("/api/proposte/coda/", {"tipi": "relazione", "tipo_relazione": "fratello-di"}).json()["risultati"][0]
    possibili = {t["codice"] for t in voce["dettaglio"]["tipi_possibili"]}
    assert {"parente-di", "consanguineo-di", "figlio-di"} <= possibili and "unito-per-matrimonio" not in possibili
    url = f"/api/relazioni/{f.pk}/decidi/"
    r = client_amministratore.post(url, {"esito": "corretto", "nota": "x", "tipo": "unito-per-matrimonio"}, format="json")
    assert r.status_code == 400
    r = client_amministratore.post(url, {"esito": "corretto", "nota": "il passo dice «consanguineus»", "tipo": "consanguineo-di"}, format="json")
    assert r.status_code == 200 and r.json()["tipo"] == "consanguineo-di"
    f.refresh_from_db()
    assert f.status == ReviewStatus.CORRECTED and f.tipo_proposto.code == "fratello-di"
    voc = {t["codice"]: t for t in client_amministratore.get("/api/livelli/").json()["tipi"]}
    assert voc["figlio-di"]["padre"] == "consanguineo-di" and voc["autorita-su"]["generale"] and not voc["autorita-su"]["assegnabile"]


@pytest.mark.req("REQ-MOD-05")
def test_un_tipo_nuovo_del_vocabolario_si_puo_scegliere_prima_che_giri_il_modulo(db):
    assert not RelationType.objects.exists()
    assert tipo_del_vocabolario("consanguineo-di").parent.code == "parente-di"
    assert tipo_del_vocabolario("autorita-su") is None and tipo_del_vocabolario("inventato") is None
