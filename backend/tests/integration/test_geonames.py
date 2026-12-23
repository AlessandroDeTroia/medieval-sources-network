"""Modulo «geo-geonames» (REQ-ARR-16): coordinate dagli identificativi, proposte dai nomi, decisioni, limiti."""
from datetime import date
from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from apps.factoids.models import Mention
from apps.prosopography import geonames as modulo
from apps.prosopography.models import Arricchimento, DatoEsterno, Entity, ExternalId
from apps.sources.models import Segment
from rfm import geonames as gn

pytestmark = [pytest.mark.django_db, pytest.mark.req("REQ-ARR-16")]
OGGI = date(2026, 12, 23)


def luogo(label, lat=None, lon=None, **schemi):
    e = Entity.objects.create(kind="place", label=label, latitude=lat, longitude=lon)
    for s, v in schemi.items():
        ExternalId.objects.create(entity=e, scheme=s, value=v)
    return e


def cita(segmento, *schede):
    for e in schede:
        Mention.objects.create(segment=segmento, entity=e, surface=e.label, start=0, end=1)


def riga(i, nome, lat, lon, fcl="P"):
    return {"geonameId": i, "name": nome, "lat": str(lat), "lng": str(lon), "fcl": fcl, "fcode": "PPL",
            "countryName": "Italia"}


class Finto:
    """GeoNames in memoria: per identificativo e per nome; ``limite`` è il numero di risposte prima del limite orario."""
    def __init__(self, *righe, limite=10**6):
        self.righe, self.limite, self.chiamate = righe, limite, []

    def __call__(self, servizio, p):
        if len(self.chiamate) >= self.limite:
            return {"status": {"value": 19, "message": "hourly limit"}}
        self.chiamate.append((servizio, p.get("geonameId") or p.get("name_equals")))
        if servizio == "getJSON":
            return next((r for r in self.righe if str(r["geonameId"]) == p["geonameId"]), {"status": {"value": 11}})
        return {"geonames": [r for r in self.righe if r["name"] == p["name_equals"]]}


def lancia(finto, **kw):
    return modulo.localizza(fetch=finto, pause=0, oggi=OGGI, **kw)


@pytest.fixture
def scena(versione):
    """Troia senza identificativo, citata nello stesso passo di Foggia e Lucera."""
    s = Segment.objects.filter(document__version=versione).first()
    x = {"troia": luogo("Troia"), "foggia": luogo("Foggia", 41.46, 15.54), "lucera": luogo("Lucera", 41.51, 15.33)}
    cita(s, *x.values())
    return {**x, "passo": s}


TROIA = riga(3165071, "Troia", 41.36, 15.31)


@pytest.mark.req("REQ-ARR-02", "REQ-ARR-03")
def test_coordinate_dall_identificativo():
    bari = luogo("Bari", geonames="https://sws.geonames.org/3182351/")
    napoli = luogo("Napoli", 40.8, 14.2, geonames="3172394")                 # coordinate della fonte
    sparito = luogo("Sparito", geonames="99")
    f = Finto(riga(3182351, "Bari", 41.117, 16.872), riga(3172394, "Napoli", 1, 1))
    esito = lancia(f)
    assert (esito["con_coordinate"], esito["identificativo_non_trovato"], esito["richieste"]) == (1, 1, 2)
    for e in (bari, napoli, sparito):
        e.refresh_from_db()
    assert (bari.latitude, bari.longitude) == (41.117, 16.872)
    assert bari.attrs["coordinate"] == {"modulo": "geo-geonames v0.1.0", "fonte": "geonames", "geonames": "3182351",
                                        "tipo": "PPL", "data": "2026-12-23", "certezza": "medium",
                                        "provenienza": "prov-inference"}
    assert napoli.latitude == 40.8 and "coordinate" not in napoli.attrs and sparito.latitude is None
    assert lancia(Finto())["con_identificativo"] == 1                         # Bari non si rilegge…
    lancia(Finto(riga(3182351, "Bari", 41.2, 16.9)), rileggi=True)            # …se non lo si chiede
    bari.refresh_from_db()
    assert bari.latitude == 41.2


def test_il_nome_da_solo_una_proposta_con_le_prove(scena):
    esito = lancia(Finto(TROIA))
    assert esito["proposte"] == 1
    troia = scena["troia"]
    troia.refresh_from_db()
    assert troia.latitude is None and not troia.external_ids.exists()         # nulla cambia finché non si decide
    d = DatoEsterno.objects.get()
    assert (d.entita, d.archivio, d.elemento, d.tipo, d.stato) == (troia, "geonames", "3165071", "luogo", "proposta")
    assert d.etichetta == "Troia (Italia)" and d.tempo["vicini"] == ["Foggia", "Lucera"]
    assert (d.tempo["certezza"], d.tempo["contesto"], d.tempo["nome_cercato"]) == ("medium", "passo", "Troia")
    f = Finto(TROIA)
    assert lancia(f)["proposte"] == 0 and f.chiamate == []                    # già cercato: non costa richieste
    lancia(f, rileggi=True)
    assert DatoEsterno.objects.count() == 1


def test_senza_contesto_ambigui_e_identificati_non_si_propongono(scena, versione):
    altrove = Segment.objects.filter(document__version=versione).exclude(document=scena["passo"].document).first()
    if altrove:
        cita(altrove, luogo("Isolata"))
    cita(scena["passo"], luogo("San Lorenzo"), luogo("Siponto", wikidata="Q1"), luogo("castrum"))
    luogo("Mai citata")
    f = Finto(TROIA, riga(1, "San Lorenzo", 41.5, 15.6), riga(2, "San Lorenzo", 41.3, 15.3), riga(3, "Siponto", 41.6, 15.9))
    esito = lancia(f)
    assert esito["nomi_ambigui"] == 1 and esito["nome_non_adatto"] == 1 and esito["proposte"] == 1
    assert {n for _, n in f.chiamate} == {"Troia", "San Lorenzo"}


def test_limite_orario_conserva_e_riprende(scena):
    luogo("Bari", geonames="3182351")
    f = Finto(riga(3182351, "Bari", 41.117, 16.872), TROIA, limite=1)
    esito = lancia(f)
    assert "limite orario" in esito["fermato"] and esito["con_coordinate"] == 1
    assert Entity.objects.get(label="Bari").latitude == 41.117
    f.limite = 9
    esito = lancia(f)
    assert esito["proposte"] == 1 and "fermato" not in esito


def test_numero_massimo_di_richieste(scena):
    from apps.sources.opzioni import salva
    salva("enricher", "geo-geonames", {"massimo_richieste": 1})
    luogo("Bari", geonames="3182351")
    esito = lancia(Finto(riga(3182351, "Bari", 41.117, 16.872), TROIA))
    assert esito["richieste"] == 1 and "numero massimo" in esito["fermato"] and esito["proposte"] == 0


@pytest.mark.req("REQ-ARR-21", "REQ-UI-36")
def test_accettare_dalla_coda_localizza_la_scheda(scena, client_amministratore):
    lancia(Finto(TROIA))
    r = client_amministratore.get("/api/proposte/coda/?tipi=wikidata").json()
    voce = r["risultati"][0]
    assert voce["autore"] == "GeoNames" and voce["dettaglio"]["tempo"]["lat"] == 41.36
    assert client_amministratore.get("/api/proposte/da-decidere/").json()["wikidata"] == 1
    d = DatoEsterno.objects.get()
    r = client_amministratore.post(f"/api/dati-esterni/{d.pk}/decidi/", {"esito": "accettato", "motivazione": "sede vescovile"},
                                   format="json")
    assert r.status_code == 200 and r.json()["stato"] == "accettato"
    troia = Entity.objects.get(label="Troia")
    assert (troia.latitude, troia.longitude) == (41.36, 15.31)
    x = troia.external_ids.get()
    assert (x.scheme, x.value, x.cert) == ("geonames", "https://sws.geonames.org/3165071/", "high")
    c = troia.attrs["coordinate"]
    assert (c["provenienza"], c["convalidate_da"]) == ("prov-interpretation", "admin")
    lancia(Finto(), rileggi=True)                                             # una convalida non si annulla rileggendo
    troia.refresh_from_db()
    assert troia.latitude == 41.36 and DatoEsterno.objects.get().stato == "accettato"


def test_rifiutare_non_ripropone_e_l_unione_segue_la_scheda(scena, amministratore):
    from apps.prosopography.wikidata import decidi
    lancia(Finto(TROIA))
    decidi(DatoEsterno.objects.get(), amministratore, False, "è Troia in Asia Minore")
    lancia(Finto(TROIA), rileggi=True)
    assert DatoEsterno.objects.get().stato == "rifiutato"
    troia = Entity.objects.get(label="Troia")
    assert troia.latitude is None and not troia.external_ids.exists()
    DatoEsterno.objects.all().delete()
    lancia(Finto(TROIA), rileggi=True)
    madre = luogo("Troia di Capitanata", 41.0, 15.0, geonames="3165071")
    Entity.objects.filter(pk=troia.pk).update(merged_into=madre)
    decidi(DatoEsterno.objects.get(), amministratore, True, "ok")
    madre.refresh_from_db()
    assert madre.latitude == 41.0 and madre.external_ids.count() == 1         # coordinate e identificativo c'erano già


@pytest.mark.req("REQ-ARR-25")
def test_dal_pannello_e_dal_terminale(client_amministratore, monkeypatch, settings):
    monkeypatch.delenv(gn.VARIABILE, raising=False)
    r = client_amministratore.post("/api/arricchimenti/", {"modulo": "geo-geonames"}, format="json")
    assert r.status_code == 202 and r.json()["stato"] == "errore" and gn.VARIABILE in r.json()["errore"]
    with pytest.raises(CommandError, match=gn.VARIABILE):
        call_command("leggi_geonames")
    monkeypatch.setenv(gn.VARIABILE, "prova")
    monkeypatch.setattr(gn, "http_fetch", Finto(riga(3182351, "Bari", 41.117, 16.872)))
    luogo("Bari", geonames="3182351")
    r = client_amministratore.post("/api/arricchimenti/", {"modulo": "geo-geonames", "cerca_nomi": "false"}, format="multipart")
    assert r.json()["stato"] == "finito" and r.json()["esito"]["con_coordinate"] == 1
    assert Arricchimento.objects.first().parametri == {"cerca_nomi": False, "rileggi": False}
    out = StringIO()
    call_command("leggi_geonames", "--senza-nomi", stdout=out)
    assert "con_coordinate 0" in out.getvalue()


@pytest.mark.req("REQ-ARR-31")
def test_uri_e_codice_nudo_sono_lo_stesso_identificativo(versione, amministratore):
    from apps.prosopography.confronto import confronta
    from apps.prosopography.models import Proposta
    s = Segment.objects.filter(document__version=versione).first()
    a, b = luogo("Luceria", geonames="3174530"), luogo("Lucera", geonames="https://sws.geonames.org/3174530/")
    cita(s, a, b)
    confronta(Arricchimento.objects.create(modulo="confronto-fonte-schede", avviato_da=amministratore,
                                           parametri={"fonte": versione.source_id}))
    assert Proposta.objects.filter(tipo="unisci", entita__in=[a, b], bersaglio__in=[a, b]).count() == 1
