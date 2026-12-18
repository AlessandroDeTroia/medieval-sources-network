"""Schede veloci su basi grandi: conteggi, ordine, faccette e profilo dalla cache finché i dati non cambiano
(REQ-UI-24, REQ-UI-25, REQ-NF-06).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import json

import pytest
from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext

from apps.factoids.models import Mention
from apps.networks.cache import generazione, invalida
from apps.prosopography.models import Entity, ExternalId
from apps.sources.enrichment import apply_coreference_rule
from apps.sources.models import Source
from apps.sources.services import import_version
from tests.conftest import FIXTURES


@pytest.fixture
def v1(fonte):
    return import_version(fonte, FIXTURES / "textor_relazioni.xml")


def nomi(r):
    return [e["label"] for e in r.json()["results"]]


def query(client, url, params=None):
    with CaptureQueriesContext(connection) as q:
        r = client.get(url, params or {})
    assert r.status_code == 200
    return r, len(q.captured_queries)


@pytest.mark.req("REQ-UI-24", "REQ-NF-06")
def test_ordine_e_conteggi_dalla_cache_finche_i_dati_non_cambiano(anonimo, v1):
    prima, n_prima = query(anonimo, "/api/entita/", {"kind": "person"})
    dopo, n_dopo = query(anonimo, "/api/entita/", {"kind": "person"})
    assert dopo.json() == prima.json() and n_dopo < n_prima           # né conteggi né ordine si ricalcolano
    ultima = Entity.objects.get(pk=prima.json()["results"][-1]["id"])
    for m in Mention.objects.filter(entity__label="Gervasio de Matino"):   # l'ultima diventa la più citata
        Mention.objects.create(segment=m.segment, entity=ultima, start=0, end=1, surface="x")
        Mention.objects.create(segment=m.segment, entity=ultima, start=1, end=2, surface="x")
    r = anonimo.get("/api/entita/", {"kind": "person"}).json()["results"]
    assert r[0]["id"] == ultima.pk and r[0]["mention_count"] == prima.json()["results"][-1]["mention_count"] + 6
    assert nomi(anonimo.get("/api/entita/", {"kind": "person", "ordine": "nome"}))[:2] == ["Corradino", "Corrado Capece"]


@pytest.mark.req("REQ-UI-24")
def test_a_parita_di_menzioni_l_ordine_e_per_nome_e_le_pagine_non_si_sovrappongono(anonimo, v1):
    righe = []
    url = "/api/entita/"
    pagina = 1
    while url:
        r = anonimo.get("/api/entita/", {"page": pagina} if pagina > 1 else {}).json()
        righe += r["results"]
        url = r["next"]
        pagina += 1
    assert len(righe) == len({e["id"] for e in righe}) == r["count"]
    chiavi = [(-e["mention_count"], e["label"]) for e in righe]
    assert chiavi == sorted(chiavi)


@pytest.mark.req("REQ-UI-24", "REQ-NF-06")
def test_faccette_in_cache_e_rifatte_quando_cambia_un_identificativo(anonimo, v1):
    f = anonimo.get("/api/entita/faccette/", {"kind": "place"}).json()
    assert f["identificata"] == {"si": 0, "no": 4}
    _, n = query(anonimo, "/api/entita/faccette/", {"kind": "place"})
    assert n <= 3                                                     # sessione e versioni, poi la cache
    ExternalId.objects.create(entity=Entity.objects.get(label="Foggia"), scheme="geonames", value="3176885")
    assert anonimo.get("/api/entita/faccette/", {"kind": "place"}).json()["identificata"] == {"si": 1, "no": 3}
    assert anonimo.get("/api/entita/", {"identificata": "si"}).json()["count"] == 1


@pytest.mark.req("REQ-UI-25", "REQ-NF-06")
def test_profilo_menzioni_dalla_cache_relazioni_sempre_lette(anonimo, v1):
    from apps.factoids.relazioni import applica
    gervasio = Entity.objects.get(label="Gervasio de Matino")
    url = f"/api/entita/{gervasio.pk}/profilo/"
    p, n_prima = query(anonimo, url)
    _, n_dopo = query(anonimo, url)
    assert n_dopo < n_prima                                           # le menzioni non si rileggono
    assert p.json()["relazioni_totale"] == 0
    applica(v1)                                                       # relazioni nuove: si vedono subito
    p2 = anonimo.get(url).json()
    assert p2["relazioni_totale"] == 2 and p2["menzioni"] == p.json()["menzioni"]
    m = Mention.objects.filter(entity=gervasio).first()
    Mention.objects.create(segment=m.segment, entity=gervasio, start=0, end=1, surface="Gervasius miles")
    p3 = anonimo.get(url).json()
    assert p3["menzioni"]["totale"] == 4 and {"forma": "Gervasius miles", "n": 1} in p3["forme"]


@pytest.mark.req("REQ-NF-06")
def test_le_scritture_in_blocco_rifanno_le_cache(anonimo, v1, fonte):
    persone = anonimo.get("/api/entita/", {"kind": "person"}).json()["count"]
    g = generazione()
    altra = Source.objects.create(slug="seconda", title="Seconda cronaca", connector="textor", kind=fonte.kind)
    import_version(altra, FIXTURES / "textor_relazioni.xml")          # le menzioni entrano con bulk_create
    assert generazione() > g
    f = anonimo.get("/api/entita/faccette/").json()
    assert {x["titolo"] for x in f["fonti"]} == {"Cronaca di prova", "Seconda cronaca"}
    assert anonimo.get("/api/entita/", {"kind": "person"}).json()["count"] >= persone


@pytest.mark.req("REQ-NF-06", "REQ-ARR-03")
def test_una_regola_di_coreferenza_rifa_il_profilo(anonimo, v1, tmp_path):
    gervasio = Entity.objects.get(label="Gervasio de Matino")
    url = f"/api/entita/{gervasio.pk}/profilo/"
    assert anonimo.get(url).json()["menzioni"]["inferite"] == 0         # ora è in cache
    divisioni = list(v1.documents.values_list("xml_id", flat=True))
    regola = tmp_path / "r.json"
    regola.write_text(json.dumps({"module": "t", "version": "1", "pattern": r"\b(venit|dixit)\b", "target_key": "Gervasio de Matino",
                                  "divisions": divisioni, "cert": "low"}))
    nuove = apply_coreference_rule(v1, regola)                          # menzioni con bulk_create, senza segnali
    assert nuove > 0
    assert anonimo.get(url).json()["menzioni"]["inferite"] == nuove


@pytest.mark.req("REQ-NF-06")
def test_dentro_una_transazione_la_generazione_sale_anche_al_commit(db, django_capture_on_commit_callbacks):
    g = generazione()
    with django_capture_on_commit_callbacks(execute=True) as richiami:
        with transaction.atomic():
            invalida()
            assert generazione() == g + 1                              # subito
    assert len(richiami) == 1 and generazione() == g + 2              # e di nuovo al commit
