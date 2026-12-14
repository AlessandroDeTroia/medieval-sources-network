"""Elenco delle schede con faccette e profilo della scheda (REQ-UI-03, REQ-UI-24, REQ-UI-25).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import datetime

import pytest

from apps.factoids.models import Mention
from apps.factoids.relazioni import applica
from apps.prosopography.models import Entity, ExternalId
from apps.sources.models import Document
from apps.sources.services import import_version
from apps.sources.versioni import fissa
from tests.conftest import FIXTURES


@pytest.fixture
def v1(fonte):
    v = import_version(fonte, FIXTURES / "textor_relazioni.xml")
    applica(v)
    return v


def nomi(r):
    return [e["label"] for e in r.json()["results"]]


@pytest.mark.req("REQ-UI-24", "REQ-UI-03")
def test_elenco_ordinato_per_menzioni_con_fonti_e_anni(anonimo, v1):
    Document.objects.filter(version=v1).update(date_not_before=datetime.date(1258, 8, 10), date_not_after=datetime.date(1259, 1, 1))
    r = anonimo.get("/api/entita/", {"kind": "person"}).json()["results"]
    assert r[0]["label"] == "Gervasio de Matino" and r[0]["mention_count"] == 3        # i più citati prima
    assert r[0]["fonti"] == [{"id": v1.source_id, "titolo": "Cronaca di prova", "n": 3}]
    assert r[0]["anni"] == {"da": 1258, "a": 1259}
    assert nomi(anonimo.get("/api/entita/", {"kind": "person", "ordine": "nome"}))[:2] == ["Corradino", "Corrado Capece"]
    dettaglio = anonimo.get(f"/api/entita/{r[0]['id']}/").json()
    assert dettaglio["mention_count"] == 3 and dettaglio["fonti"] is None


@pytest.mark.req("REQ-UI-24")
def test_ricerca_per_forma_stato_identificazione_e_fonte(anonimo, v1, fonte):
    manfredi = Entity.objects.get(label="Manfredi di Svevia")
    manfredi.attrs = {"forme": ["Manfredus", "Maynfredus"]}
    manfredi.provisional = False
    manfredi.save()
    ExternalId.objects.create(entity=manfredi, scheme="wikidata", value="Q298423")
    assert nomi(anonimo.get("/api/entita/", {"q": "maynfr"})) == ["Manfredi di Svevia"]        # forma letta nelle fonti
    assert nomi(anonimo.get("/api/entita/", {"stato": "rivista"})) == ["Manfredi di Svevia"]
    assert len(nomi(anonimo.get("/api/entita/", {"stato": "non-rivista"}))) == 11
    assert nomi(anonimo.get("/api/entita/", {"identificata": "si"})) == ["Manfredi di Svevia"]
    assert "Manfredi di Svevia" not in nomi(anonimo.get("/api/entita/", {"identificata": "no"}))
    assert len(nomi(anonimo.get("/api/entita/", {"fonte": fonte.pk}))) == 12
    assert nomi(anonimo.get("/api/entita/", {"fonte": 999999})) == []
    galvano = Entity.objects.get(label="Galvano Lancia")
    galvano.attrs = {"escluso_dalle_reti": True}
    galvano.save()
    assert nomi(anonimo.get("/api/entita/", {"stato": "esclusa"})) == ["Galvano Lancia"]


@pytest.mark.req("REQ-UI-24")
def test_faccette_con_gli_altri_filtri(anonimo, v1, fonte):
    ExternalId.objects.create(entity=Entity.objects.get(label="Foggia"), scheme="geonames", value="3176885")
    ExternalId.objects.create(entity=Entity.objects.get(label="Lucera"), scheme="source", value="interna")  # non conta
    f = anonimo.get("/api/entita/faccette/", {"kind": "place"}).json()
    assert f["tipi"] == {"person": 8, "place": 4}                    # il tipo si conta senza il proprio filtro
    assert f["identificata"] == {"si": 1, "no": 3}
    assert f["stati"] == {"rivista": 0, "non-rivista": 4, "esclusa": 0, "ricondotta": 0}
    assert f["fonti"] == [{"id": fonte.pk, "titolo": "Cronaca di prova", "n": 4}]
    f = anonimo.get("/api/entita/faccette/", {"identificata": "si"}).json()
    assert f["tipi"] == {"place": 1}


@pytest.mark.req("REQ-UI-24", "REQ-UI-25")
def test_le_ricondotte_contano_con_la_scheda_principale(anonimo, v1):
    manfredi = Entity.objects.get(label="Manfredi di Svevia")
    variante = Entity.objects.create(kind="person", label="Manfredus princeps", merged_into=manfredi)
    m = Mention.objects.filter(entity=manfredi).first()
    m.entity = variante
    m.save()
    assert "Manfredus princeps" not in nomi(anonimo.get("/api/entita/"))
    assert nomi(anonimo.get("/api/entita/", {"stato": "ricondotta"})) == ["Manfredus princeps"]
    assert "Manfredus princeps" in nomi(anonimo.get("/api/entita/", {"stato": "tutte"}))
    stati = anonimo.get("/api/entita/faccette/").json()["stati"]
    assert stati["ricondotta"] == 1 and stati["non-rivista"] == 12                  # la variante non conta due volte
    riga = next(e for e in anonimo.get("/api/entita/", {"q": "Manfredi"}).json()["results"])
    assert riga["fonti"][0]["n"] == 2                                # la menzione della variante conta qui
    p = anonimo.get(f"/api/entita/{manfredi.pk}/profilo/").json()
    assert p["ricondotte"] == [{"id": variante.pk, "label": "Manfredus princeps"}] and p["menzioni"]["totale"] == 2
    assert anonimo.get(f"/api/entita/{variante.pk}/").status_code == 200   # la variante si apre ancora
    galvano = anonimo.get(f"/api/entita/{Entity.objects.get(label='Galvano Lancia').pk}/profilo/").json()
    assert galvano["persone"][0] == {"id": manfredi.pk, "label": "Manfredi di Svevia", "n": 1}


@pytest.mark.req("REQ-UI-25")
def test_profilo_forme_fonti_anni_vicini_relazioni(anonimo, v1):
    docs = list(Document.objects.filter(version=v1).order_by("pk"))
    docs[0].date_not_before, docs[0].date_not_after = datetime.date(1258, 1, 1), datetime.date(1259, 12, 31)
    docs[0].save()
    gervasio = Entity.objects.get(label="Gervasio de Matino")
    p = anonimo.get(f"/api/entita/{gervasio.pk}/profilo/").json()
    assert p["menzioni"]["totale"] == 3 and p["menzioni"]["inferite"] == 0
    assert sum(f["n"] for f in p["forme"]) == 3
    assert p["fonti"] == [{"id": v1.source_id, "titolo": "Cronaca di prova", "versione": v1.pk, "n": 3}]
    assert {x["label"] for x in p["luoghi"]} >= {"Foggia", "Lucera"}
    letture = {(r["lettura"], r["altro"]["label"]) for r in p["relazioni"]}
    assert ("origine da", "Foggia") in letture or any(a == "Foggia" for _, a in letture)
    assert p["relazioni_totale"] == len(p["relazioni"]) == 2
    datate = sum(x["menzioni"] for x in p["anni"]["serie"])
    assert datate + p["anni"]["senza_data"] == pytest.approx(3)
    if p["anni"]["serie"]:                                           # un atto di due anni pesa metà per anno
        assert p["anni"]["da"] == 1258 and p["anni"]["a"] == 1259
        assert {x["anno"]: x["menzioni"] for x in p["anni"]["serie"]}[1258] in (0.5, 1.0, 1.5)
    lucera = anonimo.get(f"/api/entita/{Entity.objects.get(label='Lucera').pk}/profilo/").json()
    assert any(r["altro"]["label"] == "Gervasio de Matino" for r in lucera["relazioni"])   # letta dal lato dell'oggetto


@pytest.mark.req("REQ-UI-25", "REQ-AGG-08")
def test_contano_solo_le_versioni_in_uso(anonimo, fonte, v1, fixture_path, amministratore):
    v2 = import_version(fonte, fixture_path)
    manfredi = Entity.objects.get(label="Manfredi di Svevia")
    con_v2 = Mention.objects.filter(entity=manfredi, segment__document__version=v2).count()
    assert anonimo.get(f"/api/entita/{manfredi.pk}/profilo/").json()["menzioni"]["totale"] == con_v2
    tutte = anonimo.get(f"/api/entita/{manfredi.pk}/menzioni/", {"versioni": "tutte"}).json()["count"]
    assert tutte == con_v2 + 2
    fissa(fonte, v1, "prova", amministratore)
    assert anonimo.get(f"/api/entita/{manfredi.pk}/profilo/").json()["menzioni"]["totale"] == 2
    m = anonimo.get(f"/api/entita/{manfredi.pk}/menzioni/").json()
    assert m["count"] == 2 and {"fonte_id", "titolo", "data"} <= set(m["results"][0])
    forma = m["results"][0]["surface"]
    assert anonimo.get(f"/api/entita/{manfredi.pk}/menzioni/", {"forma": forma}).json()["count"] == 1
    assert anonimo.get(f"/api/entita/{manfredi.pk}/menzioni/", {"fonte": fonte.pk + 1}).json()["count"] == 0
