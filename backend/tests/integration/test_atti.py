"""Gli atti con i partecipanti per ruolo: il modulo, l'API, il Lettore e ciò che vede un visitatore (REQ-ARR-12, REQ-ARR-14).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest
from django.core.cache import cache

from apps.factoids.models import Event, Factoid, Provenance, ReviewStatus
from apps.factoids.relazioni import MODULO, applica, e_attuale
from apps.prosopography.models import Entity
from apps.prosopography.unioni import unisci
from apps.sources.models import Source
from apps.sources.services import import_version, rielabora_versione
from tests.conftest import FIXTURES

PARTI = {"Roberto Franco": "autore", "Paolo presbitero": "beneficiario", "Leone giudice": "giudice", "Giovanni notaio": "scrittore",
         "Tommaso Franco": "testimone", "Maraldo": "testimone"}
CORREGGI = "/api/proposte/coda/decidi/"


@pytest.fixture
def atti(fonte):
    fonte.kind = Source.Kind.DOCUMENTARIA
    fonte.save()
    v = import_version(fonte, FIXTURES / "textor_atti.xml")
    applica(v)
    return v


def ruoli_di(v, titolo="act 1"):
    qs = Factoid.objects.filter(kind=Factoid.Kind.PARTICIPATION, segment__document__version=v, segment__document__title__contains=titolo)
    return sorted((f.subject.label, f.role, f.value) for f in qs.select_related("subject"))


def chi(nome):
    return Entity.objects.get(label=nome)


def cerchia(client, f, quale):
    return client.post(f"/api/atti/partecipazioni/{f.pk}/cerchia/", {"cerchia": quale}, format="json")


@pytest.mark.req("REQ-ARR-12", "REQ-ARR-14", "REQ-ARR-03")
def test_il_modulo_scrive_i_partecipanti_come_inferenze(atti):
    attesi = sorted((n, r, "autore" if n == "Tommaso Franco" else "") for n, r in PARTI.items())       # «frater Robberti»
    assert ruoli_di(atti) == attesi
    ff = Factoid.objects.filter(kind=Factoid.Kind.PARTICIPATION)
    assert {f.provenance for f in ff} == {Provenance.INFERENCE} and all(f.resp.startswith(MODULO) and f.resp.endswith("ruoli v0.1") for f in ff)
    assert Event.objects.filter(document__version=atti).count() == 2
    prima = set(ff.values_list("pk", flat=True))
    applica(atti)                                                 # rilanciato, sono gli stessi fattoidi
    assert set(ff.values_list("pk", flat=True)) == prima and ruoli_di(atti) == attesi
    atti.refresh_from_db()
    assert e_attuale(atti.meta["relazioni"]) and not e_attuale({**atti.meta["relazioni"], "modulo_ruoli": None})


@pytest.mark.req("REQ-ARR-12")
def test_in_un_racconto_le_stesse_parole_non_danno_ruoli(fonte):
    v = import_version(fonte, FIXTURES / "textor_atti.xml")       # la stessa edizione, dichiarata narrativa
    applica(v)
    assert ruoli_di(v) == [] and not Event.objects.exists()


@pytest.mark.req("REQ-ARR-14")
def test_api_degli_atti_con_partecipanti_e_nominati(atti, anonimo):
    d = anonimo.get("/api/atti/").json()
    assert (d["totale"], d["pagine"]) == (2, 1)
    a = next(x for x in d["atti"] if "act 1" in x["titolo"])
    assert [p["ruolo"] for p in a["partecipanti"]] == ["autore", "beneficiario", "giudice", "scrittore", "testimone", "testimone"]
    assert {p["scheda"]["label"]: p["ruolo"] for p in a["partecipanti"]} == PARTI
    assert {p["scheda"]["label"]: p["cerchia_etichetta"] for p in a["partecipanti"] if p["ruolo"] == "testimone"} == {
        "Tommaso Franco": "della cerchia dell'autore", "Maraldo": "cerchia non nota"}
    assert {n["label"] for n in a["nominati"]} == {"Guglielmo II", "Pasquale"}          # il re della datazione, il confinante

    def quanti(**q):
        return anonimo.get("/api/atti/", q).json()
    maraldo, paolo = chi("Maraldo").pk, chi("Paolo presbitero").pk
    assert quanti(scheda=maraldo)["totale"] == 2 and quanti(scheda=chi("Pasquale").pk)["totale"] == 0
    assert quanti(scheda=paolo)["per_ruolo"] == [{"ruolo": "autore", "etichetta": "autore", "atti": 1},
                                                 {"ruolo": "beneficiario", "etichetta": "beneficiario", "atti": 1}]
    assert [x["titolo"] for x in quanti(scheda=paolo, ruolo="autore")["atti"]] == [
        next(x for x in d["atti"] if "act 2" in x["titolo"])["titolo"]]
    assert quanti(q="ACT 2")["totale"] == 1 and quanti(versione=atti.pk)["totale"] == 2 and quanti(versione=999999)["totale"] == 0
    for sbagliato in ({"ruolo": "papa"}, {"scheda": "x"}, {"pagina": "due"}):
        assert anonimo.get("/api/atti/", sbagliato).status_code == 400


@pytest.mark.req("REQ-ARR-14", "REQ-UI-04")
def test_il_lettore_ha_l_atto_di_ogni_documento(atti, anonimo):
    dd = anonimo.get(f"/api/versioni/{atti.pk}/testo/").json()["documents"]
    assert [len(d["atto"]["partecipanti"]) for d in dd] == [6, 3]
    assert dd[0]["atto"]["documento"] == dd[0]["id"]


@pytest.mark.req("REQ-ARR-12", "REQ-MOD-10")
def test_la_cerchia_la_scrive_un_amministratore_e_il_modulo_la_conserva(atti, client_amministratore, client_studioso, amministratore):
    f = Factoid.objects.get(subject=chi("Maraldo"), segment__document__title__contains="act 1")
    assert cerchia(client_studioso, f, "autore").status_code == 403
    r = cerchia(client_amministratore, f, "beneficiario")
    assert r.status_code == 200
    assert next(p for p in r.json()["partecipanti"] if p["id"] == f.pk)["cerchia"] == "beneficiario"
    f.refresh_from_db()
    assert (f.value, f.status, f.decisa_da) == ("beneficiario", ReviewStatus.VALIDATED, amministratore)
    applica(atti)
    rielabora_versione(atti)
    assert ("Maraldo", "testimone", "beneficiario") in ruoli_di(atti) and len(ruoli_di(atti)) == len(PARTI)

    f = Factoid.objects.get(subject=chi("Maraldo"), segment__document__title__contains="act 1")
    assert cerchia(client_amministratore, f, "").json()["partecipanti"][-1]["cerchia_etichetta"] == "cerchia non nota"
    giudice = Factoid.objects.get(role="giudice")
    for g, quale in ((giudice, "autore"), (f, "del re"), (f, None)):
        assert cerchia(client_amministratore, g, quale).status_code == 400
    Factoid.objects.filter(pk=f.pk).update(status=ReviewStatus.REJECTED)
    assert cerchia(client_amministratore, f, "autore").status_code == 400


@pytest.mark.req("REQ-ARR-12", "REQ-VAL-D7")
def test_un_ruolo_rifiutato_esce_dall_atto_e_non_torna_da_un_altro_passo(atti, client_amministratore, anonimo):
    f = Factoid.objects.get(role="giudice")
    r = client_amministratore.post(CORREGGI, {"voci": [f"partecipazione:{f.pk}"], "esito": "rifiuta", "motivazione": "è un omonimo"}, format="json")
    assert r.json()["decise"]
    applica(atti)                                                 # «Ego qui supra Leo iudex» lo ridirebbe
    assert Factoid.objects.filter(subject=f.subject, role="giudice").count() == 1
    a = anonimo.get("/api/atti/", {"q": "act 1"}).json()["atti"][0]
    assert "Leone giudice" in {n["label"] for n in a["nominati"]} - {p["scheda"]["label"] for p in a["partecipanti"]}


@pytest.mark.req("REQ-ARR-12", "REQ-MOD-11")
def test_due_schede_unite_partecipano_una_volta(atti, amministratore, anonimo):
    principale, _, _ = unisci(chi("Bisanzio"), chi("Maraldo"), amministratore.get_username(), "la stessa persona")
    applica(atti)
    assert [r for _, r, _ in ruoli_di(atti, "act 2")].count("testimone") == 1
    a = anonimo.get("/api/atti/", {"q": "act 2"}).json()["atti"][0]
    assert [p["scheda"]["label"] for p in a["partecipanti"]] == ["Paolo presbitero", principale.label]


@pytest.mark.req("REQ-ARR-14", "REQ-NF-23")
def test_un_visitatore_non_vede_lo_stato_della_revisione(atti, anonimo, settings):
    settings.ACCESSO_RISERVATO, settings.SEZIONI_PUBBLICHE = True, ["schede"]
    cache.clear()
    a = anonimo.get("/api/atti/", {"scheda": chi("Maraldo").pk}).json()["atti"][0]
    assert a["partecipanti"] and all("stato" not in p for p in a["partecipanti"])
    assert anonimo.post("/api/atti/partecipazioni/1/cerchia/", {"cerchia": "autore"}, format="json").status_code == 401
    settings.SEZIONI_PUBBLICHE = ["fonti"]
    assert anonimo.get("/api/atti/").status_code == 401
