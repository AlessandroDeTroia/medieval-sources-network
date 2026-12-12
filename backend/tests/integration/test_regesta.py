"""Presenze dai Regesta Imperii nelle schede (REQ-CON-06, REQ-ARR-23, REQ-ANA-24): importazione, GeoNames, API.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from datetime import date

import pytest
from django.core.management import call_command

from apps.prosopography import regesta
from apps.prosopography.models import DatoEsterno, Entity, ExternalId, NameVariant
from rfm import regesta as ri

pytestmark = [pytest.mark.req("REQ-CON-06", "REQ-ARR-23"), pytest.mark.django_db]


def persona(label, qid):
    e = Entity.objects.create(kind="person", label=label)
    ExternalId.objects.create(entity=e, scheme="wikidata", value=f"https://www.wikidata.org/wiki/{qid}")
    return e


def luogo(label, lat=None, lon=None, qid=None, geonames=None, varianti=()):
    e = Entity.objects.create(kind="place", label=label, latitude=lat, longitude=lon)
    if qid:
        ExternalId.objects.create(entity=e, scheme="wikidata", value=qid)
    if geonames:
        ExternalId.objects.create(entity=e, scheme="geonames", value=geonames)
    for v in varianti:
        NameVariant.objects.create(entity=e, form=v)
    return e


def r(uri, da, a=None, luogo="Foggia", lat=41.4622, lon=15.5446, geonames="", sovrano="Friedrich II"):
    return ri.Regesto(uri, sovrano, "p", da, a or da, luogo, lat, lon, geonames)


@pytest.fixture
def portale():
    return {"federico": persona("Federico II imperatore", "Q130221"),
            "foggia": luogo("Foggia", 41.46, 15.545, varianti=["Fogia"]),
            "napoli": luogo("Napoli", 40.8358, 14.2486, qid="Q2634", geonames="https://sws.geonames.org/3172394/")}


REGESTI = [r("1240-03-05_1", date(1240, 3, 5)),
           r("1240-03-07_1", date(1240, 3, 7), luogo="Fogia", geonames=""),
           r("1240-03-05_2", date(1240, 3, 5), luogo="Neapel", lat=40.8333, lon=14.25, geonames="3172395"),
           r("1240-04-00_1", date(1240, 4, 1), date(1240, 4, 30), luogo="Hagenau", lat=48.8, lon=7.78),
           r("1240-03-05_1", date(1240, 3, 5)),                                      # stesso regesto due volte
           r("1100-01-01_1", date(1100, 1, 1)),                                      # fuori dagli anni chiesti
           r("1200-01-01_1", date(1200, 1, 1), sovrano="Otto IV")]                   # sovrano senza scheda


def test_importazione_collegamenti_e_conflitti(portale):
    fetch = lambda ids: {"entities": {"Q2634": {"claims": {"P1566": [
        {"rank": "normal", "mainsnak": {"datavalue": {"value": "3172394"}}},
        {"rank": "normal", "mainsnak": {"datavalue": {"value": "3172395"}}}]}}}}
    assert regesta.collega_geonames(fetch=fetch, pause=0, today=date(2026, 12, 12)) == {
        "candidati": 1, "collegati": 1}
    napoli = portale["napoli"]
    napoli.refresh_from_db()
    assert napoli.attrs["geonames"]["aggiunti"] == ["3172395"]                 # quello della fonte resta com'è
    assert set(napoli.external_ids.filter(scheme="geonames").values_list("value", flat=True)) == {
        "https://sws.geonames.org/3172394/", "3172395"}

    esito = regesta.importa(REGESTI, da=1190, a=1270)
    assert esito == {"presenze": 4, "doppi": 1, "sovrano_senza_scheda": 1, "schede": 1, "incompatibili": 2,
                     "luogo_collegato_nome_e_distanza": 2, "luogo_collegato_geonames": 1, "luogo_non_collegato": 1}
    d = DatoEsterno.objects.get(elemento="1240-03-05_2")
    assert (d.entita, d.oggetto, d.tipo, d.archivio, d.stato, d.oggetto_qid) == (
        portale["federico"], napoli, "presenza", "regesta-imperii", "informativo", "geonames:3172395")
    assert d.tempo["collegamento"] == {"metodo": "geonames", "distanza_km": 0.3}
    assert d.tempo["incompatibile_con"] == ["1240-03-05_1"] and d.tempo["url"].endswith("/id/1240-03-05_2")
    assert DatoEsterno.objects.get(elemento="1240-03-07_1").oggetto == portale["foggia"]     # variante del nome
    hagenau = DatoEsterno.objects.get(elemento="1240-04-00_1")
    assert hagenau.oggetto is None and hagenau.tempo["precisione"] == "mese" and hagenau.etichetta == "Hagenau"

    # una nuova lettura toglie solo gli identificativi aggiunti dal modulo
    assert regesta.collega_geonames(fetch=lambda ids: {"entities": {"Q2634": {}}}, pause=0) == {
        "candidati": 1, "senza_P1566": 1}
    napoli.refresh_from_db()
    assert "geonames" not in napoli.attrs and napoli.external_ids.filter(scheme="geonames").count() == 1
    assert regesta.collega_geonames(fetch=lambda ids: {"entities": {"Q2634": {}}}, pause=0) == {
        "candidati": 1, "senza_P1566": 1}


@pytest.mark.req("REQ-ANA-24", "REQ-ARR-20")
def test_rileggere_conserva_le_decisioni(portale, client_amministratore, client_studioso, anonimo):
    regesta.importa(REGESTI)
    d = DatoEsterno.objects.get(elemento="1240-04-00_1")
    url = f"/api/dati-esterni/{d.pk}/decidi/"
    assert client_studioso.post(url, {"esito": "rifiutato", "motivazione": "x"}).status_code == 403
    risposta = client_amministratore.post(url, {"esito": "rifiutato", "motivazione": "Hagenau: data di azione"},
                                          format="json")
    assert risposta.status_code == 200 and risposta.json()["stato"] == "rifiutato"
    esito = regesta.importa(REGESTI)
    assert esito["gia_decisi"] == 1 and esito["presenze"] == 4
    assert DatoEsterno.objects.filter(elemento="1240-04-00_1").count() == 1

    federico = portale["federico"]
    assert all(x["tipo"] != "presenza" for x in anonimo.get(f"/api/entita/{federico.pk}/esterni/").json())
    p = anonimo.get(f"/api/entita/{federico.pk}/presenze/").json()
    assert p["archivio"] == "regesta-imperii"
    assert [v["regesto"] for v in p["presenze"]] == ["1100-01-01_1", "1240-03-05_1", "1240-03-05_2", "1240-03-07_1"]
    assert p["presenze"][2]["scheda_luogo_nome"] == "Napoli" and p["presenze"][2]["precisione"] == "giorno"
    assert [(t["luogo"], t["da"], t["a"], t["scheda_luogo_nome"]) for t in p["tappe"]] == [
        ("Foggia", "1100-01-01", "1100-01-01", "Foggia"), ("Foggia", "1240-03-05", "1240-03-05", "Foggia"),
        ("Neapel", "1240-03-05", "1240-03-05", "Napoli"), ("Fogia", "1240-03-07", "1240-03-07", "Foggia")]


def test_tappe_saltano_le_voci_senza_coordinate():
    voci = [{"regesto": "a", "da": "1240-01-01", "a": None, "luogo": "X", "lat": 1.0, "lon": 1.0},
            {"regesto": "b", "da": None, "luogo": "Y", "lat": 1.0, "lon": 1.0},
            {"regesto": "c", "da": "1240-01-02", "luogo": "Z", "lat": None, "lon": 1.0}]
    assert [t["regesti"] for t in regesta.tappe_da_presenze(voci)] == [["a"]]


def test_geonames_gia_presenti_e_modulo_registrato(portale):
    fetch = lambda ids: {"entities": {"Q2634": {"claims": {"P1566": [
        {"rank": "normal", "mainsnak": {"datavalue": {"value": "3172394"}}}]}}}}
    assert regesta.collega_geonames(fetch=fetch, pause=0) == {"candidati": 1, "gia_presenti": 1}
    from rfm import plugins
    info = plugins.get("enricher", "regesta-imperii")
    assert info.factory() is regesta.importa and "Westrich e Weber 2018" in info.references


def test_comando(portale, tmp_path, capsys, monkeypatch):
    f = tmp_path / "regesti.csv"
    e = date(1970, 1, 1).toordinal()
    giorno = date(1240, 3, 5).toordinal() - e
    f.write_text("issuer_clean,Person.ID,uri,year,date_min,date_max,locnorm,lon,lat,geonamesid\n"
                 f"Friedrich II,p,1240-03-05_1,1240,{giorno},{giorno},Foggia,15.5446,41.4622,\n"
                 f"Friedrich II,p,senza,1240,{giorno},{giorno},,,,\n", encoding="utf-8")
    monkeypatch.setattr(regesta, "collega_geonames", lambda: {"candidati": 0})
    call_command("importa_regesta", str(f), "--da", "1200", "--geonames")
    out = capsys.readouterr().out
    assert "GeoNames dei luoghi: {'candidati': 0}" in out
    assert "'righe': 2" in out and "'senza_luogo': 1" in out and "'presenze': 1" in out
    with pytest.raises(Exception):
        call_command("importa_regesta", str(tmp_path / "manca.csv"))
