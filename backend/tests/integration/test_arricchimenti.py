"""Moduli di arricchimento avviati dal pannello (REQ-ARR-25): elenco, avvio in coda, file, registro, errori.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from datetime import date

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.prosopography import arricchimenti as ar
from apps.prosopography.models import Arricchimento, DatoEsterno, Entity, ExternalId
from rfm import plugins

pytestmark = [pytest.mark.req("REQ-ARR-25"), pytest.mark.django_db]


def csv_regesti() -> bytes:
    giorno = date(1240, 3, 5).toordinal() - date(1970, 1, 1).toordinal()
    return ("issuer_clean,Person.ID,uri,year,date_min,date_max,locnorm,lon,lat,geonamesid\n"
            f"Friedrich II,p,1240-03-05_1,1240,{giorno},{giorno},Foggia,15.5446,41.4622,\n"
            f"Friedrich II,p,1100-01-01_1,1100,{giorno - 51000},{giorno - 51000},Foggia,15.5446,41.4622,\n").encode()


@pytest.fixture
def federico(db):
    e = Entity.objects.create(kind="person", label="Federico II imperatore")
    ExternalId.objects.create(entity=e, scheme="wikidata", value="Q130221")
    return e


def test_moduli_solo_per_amministratori(anonimo, client_studioso, client_amministratore):
    assert anonimo.get("/api/arricchimenti/moduli/").status_code in (401, 403)
    assert client_studioso.get("/api/arricchimenti/").status_code == 403
    moduli = {m["nome"]: m for m in client_amministratore.get("/api/arricchimenti/moduli/").json()}
    assert set(moduli) == {"relazioni-formule", "wikidata-biografie", "geo-wikidata", "geonames-wikidata",
                           "concordanze-documenti", "regesta-imperii", "confronto-fonte-schede", "non-marcati",
                           "disambiguazione", "tipo-citazioni", "norman-sicily", "geo-geonames"}
    r = moduli["regesta-imperii"]
    assert "licenza" in r["avviso"] and "permesso" in r["avviso"] and r["file"].startswith("regesta_raw.rds")
    assert [p["nome"] for p in r["parametri"]] == ["da", "a", "geonames"] and r["versione"] == "0.1.0"
    assert "Westrich e Weber 2018" in r["riferimenti"] and r["documentazione"] == "docs/regesta-imperii.md"
    assert "CC BY 4.0" in moduli["norman-sicily"]["avviso"]
    assert all(m["avviso"] == "" for n, m in moduli.items() if n not in ("regesta-imperii", "norman-sicily", "geo-geonames"))
    assert "MSN_GEONAMES_UTENTE" in moduli["geo-geonames"]["avviso"] and "CC BY 4.0" in moduli["geo-geonames"]["avviso"]
    assert {p.name for p in plugins.available() if p.kind == "enricher"} >= set(moduli)


def test_regesta_dal_pannello(federico, client_amministratore, client_studioso, settings):
    url = "/api/arricchimenti/"
    f = SimpleUploadedFile("regesta_raw.csv", csv_regesti(), content_type="text/csv")
    assert client_studioso.post(url, {"modulo": "regesta-imperii", "file": f}, format="multipart").status_code == 403
    f = SimpleUploadedFile("regesta_raw.csv", csv_regesti(), content_type="text/csv")
    r = client_amministratore.post(url, {"modulo": "regesta-imperii", "da": "1200", "a": "1270", "geonames": "false",
                                         "file": f}, format="multipart")
    assert r.status_code == 202
    lavoro = r.json()
    assert (lavoro["stato"], lavoro["avviato_da"], lavoro["nome_file"]) == ("finito", "admin", "regesta_raw.csv")
    assert lavoro["parametri"] == {"da": 1200, "a": 1270, "geonames": False}
    assert lavoro["esito"]["righe"] == {"righe": 2} and lavoro["esito"]["presenze"]["presenze"] == 1
    assert "geonames" not in lavoro["esito"] and lavoro["iniziato_il"] and lavoro["finito_il"]
    assert DatoEsterno.objects.filter(archivio="regesta-imperii", entita=federico).count() == 1
    salvato = Arricchimento.objects.get().file
    assert salvato.startswith("_archivi-esterni/regesta-imperii/") and salvato.endswith(".csv")
    assert (settings.SOURCE_STORE / salvato).read_bytes() == csv_regesti()
    elenco = client_amministratore.get(url).json()["results"]
    assert [x["id"] for x in elenco] == [lavoro["id"]]
    f = SimpleUploadedFile("di_nuovo.csv", csv_regesti(), content_type="text/csv")     # stesso file: stessa copia
    assert client_amministratore.post(url, {"modulo": "regesta-imperii", "file": f}, format="multipart").status_code == 202
    assert len({a.file for a in Arricchimento.objects.all()}) == 1


@pytest.mark.parametrize("dati, messaggio", [
    ({"modulo": "inventato"}, "modulo sconosciuto"),
    ({"modulo": "regesta-imperii"}, "serve il file"),
    ({"modulo": "regesta-imperii", "da": "mille"}, "Dal: serve un anno"),
    ({"modulo": "regesta-imperii", "a": "3000"}, "anno fuori misura"),
    ({"modulo": "regesta-imperii", "da": "1270", "a": "1200"}, "il primo anno viene dopo l'ultimo"),
])
def test_parametri_non_validi(client_amministratore, dati, messaggio):
    r = client_amministratore.post("/api/arricchimenti/", dati, format="multipart")
    assert r.status_code == 400 and messaggio in r.json()["errore"]


def test_file_di_tipo_sbagliato(client_amministratore):
    f = SimpleUploadedFile("regesti.xlsx", b"x")
    r = client_amministratore.post("/api/arricchimenti/", {"modulo": "regesta-imperii", "file": f}, format="multipart")
    assert r.status_code == 400 and ".rds o .csv" in r.json()["errore"]


def test_errore_registrato(client_amministratore):
    f = SimpleUploadedFile("rotto.rds", b"non e' un file R")
    r = client_amministratore.post("/api/arricchimenti/", {"modulo": "regesta-imperii", "da": "", "file": f},
                                   format="multipart")
    assert r.status_code == 202
    lavoro = r.json()
    assert lavoro["stato"] == "errore" and "FormatoNonSupportato" in lavoro["errore"] and lavoro["parametri"]["da"] is None


def test_moduli_senza_file(versione, client_amministratore, monkeypatch):
    monkeypatch.setattr(plugins.get("enricher", "wikidata-biografie"), "factory",
                        lambda: (lambda: {"schede_lette": 0}))
    for nome in ("relazioni-formule", "concordanze-documenti", "wikidata-biografie"):
        r = client_amministratore.post("/api/arricchimenti/", {"modulo": nome}, format="json")
        assert r.status_code == 202 and r.json()["stato"] == "finito", r.json()
    relazioni, concordanze, wikidata = (Arricchimento.objects.get(modulo=n).esito for n in (
        "relazioni-formule", "concordanze-documenti", "wikidata-biografie"))
    assert list(relazioni) == [f"versione {versione.pk}"] and "nuove" in concordanze
    assert wikidata == {"schede_lette": 0}


def test_esecuzione_diretta_dei_moduli_geografici(monkeypatch):
    from rfm import geo
    monkeypatch.setattr(geo, "http_fetch", lambda ids: {"entities": {}})
    for nome in ("geo-wikidata", "geonames-wikidata"):
        lavoro = ar.esegui(Arricchimento.objects.create(modulo=nome))
        assert lavoro.stato == "finito" and lavoro.esito["candidati"] == 0


@pytest.mark.req("REQ-UI-45")
def test_registro_con_filtri_e_moduli_con_l_ultima_esecuzione(client_amministratore):
    from apps.prosopography.arricchimenti import MODULI
    crea = Arricchimento.objects.create
    vecchio = crea(modulo="geo-wikidata", stato="errore", errore="rete")
    nuovo = crea(modulo="geo-wikidata", stato="finito")
    vivo = crea(modulo="disambiguazione", stato="in corso")

    def ids(**p):
        r = client_amministratore.get("/api/arricchimenti/", p).json()
        assert r["count"] == len(r["results"])
        return [a["id"] for a in r["results"]]
    assert ids() == [vivo.pk, nuovo.pk, vecchio.pk]
    assert ids(stato="attivi") == [vivo.pk] and ids(stato="conclusi") == [nuovo.pk, vecchio.pk]
    assert ids(stato="errore") == [vecchio.pk] and ids(modulo="disambiguazione") == [vivo.pk]
    assert client_amministratore.get("/api/arricchimenti/", {"stato": "boh"}).status_code == 400
    moduli = {m["nome"]: m for m in client_amministratore.get("/api/arricchimenti/moduli/").json()}
    assert moduli["geo-wikidata"]["ultimo"]["id"] == nuovo.pk and moduli["regesta-imperii"]["ultimo"] is None
    assert all(m.gruppo and m.breve and m.produce for m in MODULI.values())
