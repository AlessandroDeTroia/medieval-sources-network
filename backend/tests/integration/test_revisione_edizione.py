"""Revisione di una singola edizione: stato, ricontrollo, decisioni in blocco, esito (REQ-VAL-G4).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest
from rest_framework.test import APIClient

from apps.quality.models import Anomaly, ValidationRun
from apps.sources.services import import_version

from ..conftest import FIXTURES


@pytest.fixture
def due_edizioni(versione, fonte):
    from apps.sources.models import Source
    altra = Source.objects.create(slug="raccolta", title="Raccolta", portal="Textor", connector="textor", kind="epistolare")
    return versione, import_version(altra, FIXTURES / "textor_raccolta.xml")


def _client(user=None):
    c = APIClient(HTTP_HOST="localhost")
    if user:
        c.force_authenticate(user)
    return c


@pytest.mark.req("REQ-VAL-G4")
def test_stato_di_revisione_per_edizione(due_edizioni):
    v1, v2 = due_edizioni
    r = _client().get("/api/versioni/revisione/").json()["results"]
    assert {e["id"] for e in r} == {v1.pk, v2.pk}
    e = next(x for x in r if x["id"] == v1.pk)
    aperte = Anomaly.objects.filter(version=v1, active=True)
    assert e["anomalie"]["aperte"] == aperte.count() and e["anomalie"]["da_rivedere"] == aperte.count()
    assert e["anomalie"]["alta"] + e["anomalie"]["media"] + e["anomalie"]["bassa"] == aperte.count()
    assert e["esito"] == e["esito_proposto"] == v1.outcome and e["esito_deciso_da"] is None
    assert e["documenti"] == 2 and e["ultimo_controllo"] is not None


@pytest.mark.req("REQ-VAL-G4", "REQ-VAL-G2", "REQ-VAL-G5")
def test_ricontrolla_solo_l_edizione(due_edizioni, studioso, amministratore):
    v1, v2 = due_edizioni
    prima = ValidationRun.objects.filter(version=v2).count()
    assert _client().post(f"/api/versioni/{v1.pk}/ricontrolla/").status_code in (401, 403)
    assert _client(studioso).post(f"/api/versioni/{v1.pk}/ricontrolla/").status_code == 403
    r = _client(amministratore).post(f"/api/versioni/{v1.pk}/ricontrolla/")
    assert r.status_code == 200 and r.json()["stats"]["nuove"] == 0
    assert ValidationRun.objects.filter(version=v2).count() == prima        # l'altra edizione non si tocca
    assert r.json()["edizione"]["id"] == v1.pk


@pytest.mark.req("REQ-VAL-G4", "REQ-VAL-G5")
def test_decisioni_in_blocco_sull_edizione(due_edizioni, studioso, amministratore):
    v1, v2 = due_edizioni
    blocco = {"version": v1.pk, "decision": "conferma", "reason": "x"}
    assert _client(studioso).post("/api/anomalie/decidi-in-blocco/", blocco).status_code == 403
    c = _client(amministratore)
    assert c.post("/api/anomalie/decidi-in-blocco/", {"version": v1.pk, "decision": "conferma"}).status_code == 400
    assert c.post("/api/anomalie/decidi-in-blocco/", {"decision": "conferma", "reason": "x"}).status_code == 400
    assert c.post("/api/anomalie/decidi-in-blocco/", {"version": v1.pk, "decision": "boh", "reason": "x"}).status_code == 400
    sev = Anomaly.objects.filter(version=v1, active=True).values_list("severity", flat=True).first()
    quante = Anomaly.objects.filter(version=v1, active=True, severity=sev).count()
    predefinite = dict(Anomaly.objects.filter(version=v1, severity=sev).values_list("pk", "decision"))
    r = c.post("/api/anomalie/decidi-in-blocco/", {"version": v1.pk, "severity": sev, "decision": "conferma",
                                                   "reason": "riviste una per una sul testo"})
    assert r.json() == {"decise": quante, "saltate": 0, "edizioni": 1}
    for a in Anomaly.objects.filter(version=v1, severity=sev):
        assert (a.decision_status, a.decided_by, a.reason) == ("rivista", amministratore, "riviste una per una sul testo")
        assert a.decision == predefinite[a.pk]                          # «conferma» tiene la predefinita
    assert not Anomaly.objects.filter(version=v2, decision_status="rivista").exists()
    # le altre gravità con una decisione esplicita; quelle già riviste non si toccano
    assert c.post("/api/anomalie/decidi-in-blocco/", {"version": v1.pk, "decision": "tenere entrambi", "reason": "x"}).status_code == 400
    r = c.post("/api/anomalie/decidi-in-blocco/", {"version": v1.pk, "decision": "accettare", "reason": "vanno bene"})
    assert r.json()["decise"] == Anomaly.objects.filter(version=v1, active=True).exclude(severity=sev).count()
    assert set(Anomaly.objects.filter(version=v1).exclude(severity=sev).values_list("decision", flat=True)) <= {"accettare"}


@pytest.mark.req("REQ-VAL-G4")
def test_esito_dell_edizione_solo_amministratori_con_motivazione(due_edizioni, studioso, amministratore):
    v1, _ = due_edizioni
    dati = {"esito": "accettato", "motivazione": "revisione completata"}
    assert _client(studioso).post(f"/api/versioni/{v1.pk}/esito/", dati).status_code == 403
    c = _client(amministratore)
    assert c.post(f"/api/versioni/{v1.pk}/esito/", {"esito": "accettato"}).status_code == 400
    assert c.post(f"/api/versioni/{v1.pk}/esito/", {"esito": "boh", "motivazione": "x"}).status_code == 400
    r = c.post(f"/api/versioni/{v1.pk}/esito/", dati).json()
    assert (r["esito"], r["motivazione"], r["esito_deciso_da"]) == ("accettato", "revisione completata", "admin")
    v1.refresh_from_db()
    assert v1.outcome == "accettato" and v1.outcome_decided_at is not None
    # la rielaborazione non cambia un esito deciso con motivazione
    from apps.sources.services import rielabora_versione
    rielabora_versione(v1, completa=True)
    v1.refresh_from_db()
    assert v1.outcome == "accettato"
