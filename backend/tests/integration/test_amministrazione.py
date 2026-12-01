"""Amministrazione: esito del corpus motivato, storico delle soglie, revisione in blocco."""
import pytest
from django.contrib import admin
from django.test import RequestFactory

from apps.quality.admin import AnomalyAdmin, ThresholdAdmin
from apps.quality.models import Anomaly, Threshold, ThresholdChange, ThresholdProfile
from apps.sources.admin import SourceVersionAdmin, SourceVersionForm
from apps.sources.models import SourceVersion


def richiesta(user):
    r = RequestFactory().post("/admin/")
    r.user = user
    r._messages = type("M", (), {"add": lambda *a, **k: None})()
    return r


@pytest.mark.req("REQ-QUA-03")
def test_cambiare_l_esito_richiede_una_motivazione(amministratore, versione):
    Form = SourceVersionAdmin(SourceVersion, admin.site).get_form(richiesta(amministratore), versione)
    assert issubclass(Form, SourceVersionForm)
    dati = {"source": versione.source.pk, "label": versione.label, "doi": "", "outcome": SourceVersion.Outcome.RIFIUTATO,
            "outcome_reason": ""}
    form = Form(dati, instance=versione)
    assert not form.is_valid() and "outcome_reason" in form.errors
    form = Form({**dati, "outcome_reason": "Marcatura inaffidabile"}, instance=versione)
    assert form.is_valid(), form.errors


@pytest.mark.req("REQ-QUA-05", "REQ-QUA-02")
def test_modifica_di_soglia_registrata_nello_storico(amministratore):
    profilo = ThresholdProfile.objects.create(name="pubblicazione")
    t = Threshold.objects.create(profile=profilo, indicator="integrita", attention=0.9, critical=0.8)
    t.attention, t.reason = 0.95, "Più severi per la pubblicazione"
    form = type("F", (), {"changed_data": ["attention"]})()
    ThresholdAdmin(Threshold, admin.site).save_model(richiesta(amministratore), t, form, change=True)
    change = ThresholdChange.objects.get()
    assert change.previous["attention"] == 0.9 and change.changed_by == amministratore
    assert change.reason == "Più severi per la pubblicazione"
    profilo.refresh_from_db()
    assert profilo.version == 2 and str(profilo) == "pubblicazione v2"


@pytest.mark.req("REQ-VAL-D5", "REQ-VAL-D4")
def test_conferma_in_blocco_delle_decisioni_predefinite(amministratore, versione):
    qs = Anomaly.objects.filter(version=versione)
    AnomalyAdmin(Anomaly, admin.site).conferma_decisione(richiesta(amministratore), qs)
    assert set(qs.values_list("decision_status", flat=True)) == {"rivista"}
    assert set(qs.values_list("decided_by", flat=True)) == {amministratore.pk}


@pytest.mark.req("REQ-VAL-D4")
def test_decisione_cambiata_dal_pannello_diventa_rivista(amministratore, versione):
    a = Anomaly.objects.first()
    a.decision = "rifiutare"
    form = type("F", (), {"changed_data": ["decision"]})()
    AnomalyAdmin(Anomaly, admin.site).save_model(richiesta(amministratore), a, form, change=True)
    a.refresh_from_db()
    assert a.decision_status == "rivista" and a.decided_by == amministratore


@pytest.mark.req("REQ-UI-07")
@pytest.mark.parametrize("url", ["/admin/", "/admin/quality/anomaly/", "/admin/quality/threshold/",
                                 "/admin/sources/sourceversion/", "/admin/prosopography/entity/",
                                 "/admin/networks/networkrun/"])
def test_pagine_del_pannello(client, amministratore, versione, url):
    client.force_login(amministratore)
    assert client.get(url).status_code == 200
