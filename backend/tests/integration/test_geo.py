"""Arricchimento geografico delle entità luogo da Wikidata (REQ-ARR-16, REQ-ARR-02, REQ-ARR-03)."""
from datetime import date
from io import StringIO

import pytest
from django.core.management import call_command

from apps.prosopography import geo as enrichment
from apps.prosopography.models import Entity, ExternalId
from rfm import geo, plugins

pytestmark = [pytest.mark.django_db, pytest.mark.req("REQ-ARR-16")]


def luogo(label, qid=None, lat=None, lon=None, ignored=False, **kw):
    e = Entity.objects.create(kind="place", label=label, latitude=lat, longitude=lon, **kw)
    if qid:
        ExternalId.objects.create(entity=e, scheme="wikidata", value=f"https://www.wikidata.org/wiki/{qid}", ignored=ignored)
    return e


def fake(table):
    def fetch(ids):
        return {"entities": {q: ({"claims": {"P625": [{"rank": "normal", "mainsnak": {"datavalue": {"value": {
            "latitude": table[q][0], "longitude": table[q][1], "globe": geo.EARTH, "precision": 0.01}}}}]}}
            if q in table else {"claims": {}}) for q in ids}}
    return fetch


@pytest.mark.req("REQ-ARR-02", "REQ-ARR-03")
def test_riempie_solo_i_luoghi_senza_coordinate_e_dichiara_la_provenienza():
    lucera = luogo("Lucera", "Q51300")
    napoli = luogo("Napoli", "Q2634", lat=40.8, lon=14.2)           # coordinate della fonte: non si toccano
    regione = luogo("Capitanata", "Q1034")                            # su Wikidata senza P625
    senza = luogo("Moline")                                          # nessun QID
    stats = enrichment.enrich(fake({"Q51300": (41.5, 15.33), "Q2634": (0, 0)}), today=date(2026, 12, 2), pause=0)
    assert stats == {"candidati": 2, "con_coordinate": 1, "senza_P625": 1}
    lucera.refresh_from_db(); napoli.refresh_from_db(); regione.refresh_from_db(); senza.refresh_from_db()
    assert (lucera.latitude, lucera.longitude) == (41.5, 15.33)
    assert lucera.attrs["coordinate"] == {"modulo": "geo-wikidata v0.1.0", "fonte": "wikidata", "qid": "Q51300",
                                          "proprieta": "P625", "precisione": 0.01, "data": "2026-12-02",
                                          "certezza": "medium", "provenienza": "prov-inference"}
    assert (napoli.latitude, napoli.longitude) == (40.8, 14.2) and "coordinate" not in napoli.attrs
    assert regione.latitude is None and senza.latitude is None


@pytest.mark.req("REQ-ARR-05")
def test_rieseguire_aggiorna_e_toglie_solo_le_coordinate_del_modulo():
    lucera = luogo("Lucera", "Q51300")
    enrichment.enrich(fake({"Q51300": (41.5, 15.33)}), pause=0)
    enrichment.enrich(fake({"Q51300": (41.46, 15.54)}), pause=0)
    lucera.refresh_from_db()
    assert (lucera.latitude, lucera.longitude) == (41.46, 15.54)
    enrichment.enrich(fake({}), pause=0)                              # Wikidata non le ha più
    lucera.refresh_from_db()
    assert lucera.latitude is None and "coordinate" not in lucera.attrs


def test_identificativi_ignorati_restano_fuori_e_quello_di_una_scheda_unita_vale():
    luogo("Luceria", "Q51300", ignored=True)
    madre = luogo("Lucera")
    variante = luogo("Lucera (variante)", "Q51300", merged_into=madre)
    persona = Entity.objects.create(kind="person", label="Q-persona")
    ExternalId.objects.create(entity=persona, scheme="wikidata", value="Q5")
    assert enrichment.enrich(fake({"Q51300": (41.5, 15.33), "Q5": (1, 1)}), pause=0)["candidati"] == 1
    madre.refresh_from_db(), variante.refresh_from_db()
    assert madre.latitude == 41.5 and variante.latitude is None            # va alla scheda principale (REQ-ARR-38)
    ExternalId.objects.filter(entity=variante).update(ignored=True)
    Entity.objects.filter(pk=madre.pk).update(latitude=None, longitude=None)
    assert enrichment.enrich(fake({"Q51300": (1, 1)}), pause=0)["candidati"] == 0


def test_comando_e_plugin(monkeypatch):
    luogo("Lucera", "Q51300")
    info = plugins.get("enricher", "geo-wikidata")
    assert info.version == "0.1.0" and "Vrandečić e Krötzsch 2014" in info.references
    assert info.factory() is enrichment.enrich
    monkeypatch.setattr(info, "factory", lambda: lambda: enrichment.enrich(fake({"Q51300": (41.5, 15.33)}), pause=0))
    out = StringIO()
    call_command("arricchisci_luoghi", stdout=out)
    assert "Luoghi candidati: 1; con coordinate: 1; senza P625 su Wikidata: 0" in out.getvalue()
