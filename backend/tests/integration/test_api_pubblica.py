"""API pubblica delle schede: solo lettura, solo con una chiave rilasciata a un responsabile, con limiti (REQ-NF-15).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import json
from datetime import timedelta

import pytest
from django.core.cache import cache
from django.db import IntegrityError, connection, transaction
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from apps.factoids.models import Factoid, Mention, RelationType, ReviewStatus
from apps.prosopography.models import Entity, ExternalId
from apps.publicapi import chiavi
from apps.publicapi.models import ChiaveApi

V1 = "/api/pubblica/v1/"
GESTIONE = "/api/chiavi-api/"
DATI = {"responsabile": "Ada Prova", "indirizzo": "ada@example.org", "uso": "Tesi di prova"}


@pytest.fixture(autouse=True)
def cache_vuota():
    cache.clear()
    yield
    cache.clear()


def con(chiave):
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {chiave}")
    return c


@pytest.fixture
def rilasciata(amministratore):
    return chiavi.rilascia(amministratore, **DATI)


@pytest.fixture
def esterno(rilasciata):
    return con(rilasciata[1])


# ------------------------------------------------------------------ chiavi
@pytest.mark.req("REQ-NF-15")
def test_le_chiavi_le_rilasciano_solo_gli_amministratori_con_nome_e_indirizzo(client_studioso, anonimo,
                                                                              client_amministratore):
    for c in (anonimo, client_studioso):
        assert c.get(GESTIONE).status_code in (401, 403)
        assert c.post(GESTIONE, DATI, format="json").status_code in (401, 403)
    for manca in ("responsabile", "indirizzo"):
        for d in ({**DATI, manca: "  "}, {k: v for k, v in DATI.items() if k != manca}):
            r = client_amministratore.post(GESTIONE, d, format="json")
            assert r.status_code == 400 and manca in r.json()["errore"]
    assert client_amministratore.post(GESTIONE, {**DATI, "indirizzo": "non-un-indirizzo"}, format="json").status_code == 400
    ieri = (timezone.localdate() - timedelta(days=1)).isoformat()
    assert client_amministratore.post(GESTIONE, {**DATI, "scade_il": ieri}, format="json").status_code == 400
    assert not ChiaveApi.objects.exists()
    with pytest.raises(IntegrityError), transaction.atomic():            # lo impone anche il database
        ChiaveApi.objects.create(impronta="x", indizio="x", responsabile="", indirizzo="a@example.org")


@pytest.mark.req("REQ-NF-15")
def test_la_chiave_si_vede_una_volta_sola_e_nel_database_c_e_l_impronta(client_amministratore):
    r = client_amministratore.post(GESTIONE, DATI, format="json")
    assert r.status_code == 201 and r["Cache-Control"] == "no-store"
    chiave = r.json()["chiave"]
    assert chiave.startswith("msn_") and len(chiave) == 47
    assert r.json()["creata_da"] == "admin" and r.json()["stato"] == "attiva"
    riga = ChiaveApi.objects.get()
    assert chiave not in json.dumps({k: str(v) for k, v in vars(riga).items()})
    elenco = client_amministratore.get(GESTIONE)
    assert chiave not in elenco.content.decode() and riga.impronta not in elenco.content.decode()
    assert elenco.json()["chiavi"][0]["indizio"] == f"msn_…{chiave[-4:]}"
    assert elenco.json()["predefiniti"] == {"al_minuto": 60, "al_giorno": 5000}
    assert con(chiave).get(V1).status_code == 200


@pytest.mark.req("REQ-NF-15")
@pytest.mark.parametrize("riservato", [True, False])
def test_senza_chiave_valida_non_si_legge_nulla(versione, anonimo, client_amministratore, rilasciata, settings, riservato):
    settings.ACCESSO_RISERVATO = riservato
    pk = Entity.objects.first().pk
    for percorso in ("", "fonti/", "schede/", f"schede/{pk}/", f"schede/{pk}/menzioni/"):
        r = anonimo.get(V1 + percorso)
        assert r.status_code == 401 and r["WWW-Authenticate"].startswith("Bearer")
        assert client_amministratore.get(f"{V1}{percorso}?chiave={rilasciata[1]}").status_code in (401, 403)
        assert con("msn_sbagliata").get(V1 + percorso).status_code == 401
        assert con(rilasciata[1]).get(V1 + percorso).status_code == 200
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Basic {rilasciata[1]}")
    assert c.get(V1).status_code == 401


@pytest.mark.req("REQ-NF-15")
def test_la_chiave_apre_solo_l_api_pubblica_e_solo_in_lettura(versione, esterno, settings):
    settings.ACCESSO_RISERVATO = True
    pk = Entity.objects.first().pk
    for metodo in ("post", "put", "patch", "delete"):
        assert getattr(esterno, metodo)(f"{V1}schede/{pk}/").status_code == 405
    for altro in ("/api/entita/", "/api/fonti/", "/api/esplora/", GESTIONE):
        assert esterno.get(altro).status_code in (401, 403)


@pytest.mark.req("REQ-NF-15")
def test_revoca_scadenza_e_cancellazione(client_amministratore, client_studioso, rilasciata, esterno):
    riga, _ = rilasciata
    assert esterno.get(V1).status_code == 200
    riga.scade_il = timezone.localdate()
    riga.save()
    assert esterno.get(V1).status_code == 200                            # l'ultimo giorno vale ancora
    riga.scade_il -= timedelta(days=1)
    riga.save()
    assert "scaduta" in esterno.get(V1).json()["detail"]
    riga.scade_il = None
    riga.save()

    assert client_studioso.post(f"{GESTIONE}{riga.pk}/revoca/").status_code == 403
    assert client_studioso.delete(f"{GESTIONE}{riga.pk}/").status_code == 403
    assert client_amministratore.delete(f"{GESTIONE}{riga.pk}/").status_code == 409     # attiva: prima si revoca
    r = client_amministratore.post(f"{GESTIONE}{riga.pk}/revoca/").json()
    assert r["stato"] == "revocata" and r["revocata_da"] == "admin"
    assert client_amministratore.post(f"{GESTIONE}{riga.pk}/revoca/").json()["revocata_il"] == r["revocata_il"]
    r = esterno.get(V1)
    assert r.status_code == 401 and "revocata" in r.json()["detail"]     # vale dalla richiesta successiva
    assert client_amministratore.delete(f"{GESTIONE}{riga.pk}/").status_code == 204
    assert not ChiaveApi.objects.exists()


# ------------------------------------------------------------------ limiti
@pytest.mark.req("REQ-NF-15")
def test_limite_al_minuto_e_al_giorno_per_chiave(amministratore, client_amministratore, rilasciata, monkeypatch):
    adesso = timezone.localtime().replace(hour=12, minute=0, second=10, microsecond=0)
    monkeypatch.setattr(chiavi.timezone, "localtime", lambda *a: adesso)
    riga, chiave = chiavi.rilascia(amministratore, **DATI, limite_minuto=2, limite_giorno=3)
    c = con(chiave)
    r = c.get(V1)
    assert (r["X-RateLimit-Limit"], r["X-RateLimit-Remaining"], r["X-RateLimit-Remaining-Day"]) == ("2", "1", "2")
    assert r.json()["limiti"]["al_minuto"] == 2
    assert c.get(V1).status_code == 200
    r = c.get(V1)
    assert r.status_code == 429 and r["Retry-After"] == "50"
    assert con(rilasciata[1]).get(V1).status_code == 200                 # le altre chiavi non ne risentono
    assert chiavi.richieste_di_oggi(riga) == 2                           # la rifiutata non consuma il giorno
    adesso += timedelta(minutes=1)
    assert c.get(V1).status_code == 200
    r = c.get(V1)
    assert r.status_code == 429 and int(r["Retry-After"]) > 11 * 3600    # fino a mezzanotte
    oggi = {k["id"]: k["oggi"] for k in client_amministratore.get(GESTIONE).json()["chiavi"]}
    assert oggi[riga.pk] == 4


@pytest.mark.req("REQ-NF-15")
def test_ogni_richiesta_costa_poco_al_database(versione, esterno, rilasciata):
    """A cache piena: la chiave, le versioni in uso e le sole schede della pagina; nessuna scrittura, nessun conto."""
    esterno.get(V1 + "schede/")
    primo_uso = ChiaveApi.objects.get().ultimo_uso
    assert primo_uso
    with CaptureQueriesContext(connection) as q:
        assert esterno.get(V1 + "schede/").status_code == 200
    assert len(q) <= 6, [x["sql"][:100] for x in q]
    assert all(x["sql"].startswith("SELECT") for x in q)
    assert ChiaveApi.objects.get().ultimo_uso == primo_uso               # al più una scrittura all'ora


# ------------------------------------------------------------------ dati
@pytest.mark.req("REQ-NF-15")
def test_elenco_filtri_e_pagine(versione, fonte, esterno):
    r = esterno.get(V1 + "schede/").json()
    assert r["totale"] == len(r["risultati"]) > 1 and r["pagine"] == 1
    per = [x["menzioni"] for x in r["risultati"]]
    assert per == sorted(per, reverse=True) and per[-1] >= 1
    prima = r["risultati"][0]
    assert prima["fonti"][0]["id"] == fonte.pk and prima["url"].endswith(f"/schede/{prima['id']}/")
    persone = esterno.get(V1 + "schede/?tipo=persona&ordine=nome").json()["risultati"]
    assert persone and {x["tipo"] for x in persone} == {"persona"}
    a, b = (esterno.get(f"{V1}schede/?per_pagina=1&pagina={n}").json() for n in (1, 2))
    assert [a["risultati"][0]["id"], b["risultati"][0]["id"]] == [x["id"] for x in r["risultati"][:2]]
    assert esterno.get(V1 + "schede/?pagina=9999").json()["risultati"] == []
    trovate = esterno.get(V1 + "schede/", {"q": prima["nome"]}).json()["risultati"]
    assert prima["id"] in [x["id"] for x in trovate]
    assert esterno.get(V1 + "schede/", {"fonte": fonte.pk + 1}).json()["totale"] == 0
    for sbagliato in ("tipo=x", "per_pagina=101", "pagina=0", "pagina=²", "fonte=a", "q=a", "ordine=x", "identificata=x",
                      "q=" + "a" * 101, "pagina=99999999999"):
        assert esterno.get(f"{V1}schede/?{sbagliato}").status_code == 400, sbagliato


@pytest.mark.req("REQ-NF-15")
def test_la_scheda_non_mostra_i_campi_di_lavoro_ne_le_relazioni_rifiutate(versione, fonte, esterno):
    fonte.licence, fonte.editor = "CC BY-NC-SA 4.0", "Curatore di prova"
    fonte.save()
    m = Mention.objects.filter(entity__kind="person").select_related("segment").first()
    e = m.entity
    e.attrs = {**e.attrs, "storia": [{"motivo": "segreto di redazione", "da": "admin"}]}
    e.save()
    altra = Entity.objects.exclude(pk=e.pk).first()
    ExternalId.objects.create(entity=e, scheme="wikidata", value="Q1")
    ExternalId.objects.create(entity=e, scheme="viaf", value="messo-da-parte", ignored=True)
    ExternalId.objects.create(entity=e, scheme="source", value="chiave-interna")
    tipo = RelationType.objects.create(code="prova-figlio", label="figlio di", inverse_label="genitore di",
                                       core_category="parentela")
    for stato in (ReviewStatus.VALIDATED, ReviewStatus.REJECTED):
        Factoid.objects.create(kind=Factoid.Kind.RELATION, subject=e, obj=altra, relation_type=tipo, segment=m.segment,
                               provenance="prov-inference", resp="modulo-interno", status=stato)
    r = esterno.get(f"{V1}schede/{e.pk}/")
    d = r.json()
    assert d["nome"] == e.label and d["menzioni"] == Mention.objects.filter(entity=e).count()
    assert {"archivio": "wikidata", "valore": "Q1", "certezza": "high"} in d["identificativi"]
    assert d["fonti"][0]["licenza"] == "CC BY-NC-SA 4.0" and d["fonti"][0]["curatore"] == "Curatore di prova"
    assert d["relazioni_totale"] == 1 and d["relazioni"][0]["stato"] == "convalidato"
    assert d["relazioni"][0]["con"]["id"] == altra.pk and d["relazioni"][0]["lettura"] == "figlio di"
    assert esterno.get(f"{V1}schede/{altra.pk}/").json()["relazioni"][0]["lettura"] == "genitore di"
    for riservato in ("segreto di redazione", "modulo-interno", "messo-da-parte", "chiave-interna"):
        assert riservato not in r.content.decode()

    r = esterno.get(f"{V1}schede/{e.pk}/menzioni/")
    assert r.json()["totale"] == d["menzioni"] and r.json()["risultati"][0]["documento"]["codice"]
    assert m.segment.text not in r.content.decode()                      # il testo appartiene all'edizione
    assert esterno.get(f"{V1}schede/{e.pk}/menzioni/?fonte={fonte.pk + 1}").json()["risultati"] == []


@pytest.mark.req("REQ-NF-15")
def test_varianti_e_fonti_disattivate(versione, fonte, esterno):
    a, b = Entity.objects.filter(mentions__isnull=False).order_by("pk").distinct()[:2]
    prima = esterno.get(f"{V1}schede/{a.pk}/").json()["menzioni"]
    b.merged_into = a
    b.save()
    d = esterno.get(f"{V1}schede/{a.pk}/").json()
    assert d["menzioni"] > prima and d["varianti"] == [{"id": b.pk, "nome": b.label}]
    assert esterno.get(f"{V1}schede/{b.pk}/").json()["ricondotta_a"] == a.pk
    assert esterno.get(f"{V1}schede/{a.pk}/menzioni/").json()["totale"] == d["menzioni"]
    assert b.pk not in [x["id"] for x in esterno.get(V1 + "schede/").json()["risultati"]]
    assert esterno.get(V1 + "fonti/").json()["risultati"][0]["id"] == fonte.pk
    fonte.attiva = False
    fonte.save()
    assert esterno.get(f"{V1}schede/{a.pk}/").status_code == 404
    assert esterno.get(f"{V1}schede/{a.pk}/menzioni/").status_code == 404
    assert esterno.get(V1 + "schede/").json()["totale"] == 0
    assert esterno.get(V1 + "fonti/").json()["risultati"] == []
    assert esterno.get(f"{V1}schede/{10**30}/").status_code == 404
