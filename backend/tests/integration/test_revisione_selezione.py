"""Revisione di molte cose insieme (REQ-UI-35): gruppi per regola, selezione con anteprima, decisione o segnalazione
su tutte le scelte, esito di più versioni.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import pytest

from apps.prosopography.models import Entity
from apps.quality.models import Anomaly, Segnalazione
from apps.sources.models import GruppoFonti, SourceVersion


def _anomalia(version, target, rule="prova", severity="media", message="da guardare"):
    return Anomaly.objects.create(version=version, code=f"S{Anomaly.objects.count() + 1}", level="edizione", rule=rule,
                                  severity=severity, target=target, message=message, decision="accettare")


@pytest.fixture
def scelte(versione):
    """Tre anomalie su schede (regola «omonimi»), una coppia («doppioni»), una senza oggetto («schema»)."""
    Anomaly.objects.filter(version=versione).delete()
    persone = list(Entity.objects.filter(mentions__segment__document__version=versione).distinct().order_by("pk")[:3])
    schede = [_anomalia(versione, f"entita-{e.pk}", rule="omonimi", message=f"omonimo {e.label}") for e in persone]
    coppia = _anomalia(versione, f"entita-{persone[0].pk}, entita-{persone[1].pk}", rule="doppioni", severity="bassa")
    nulla = _anomalia(versione, "schema:tei_all", rule="schema", severity="alta")
    return schede, coppia, nulla


@pytest.mark.req("REQ-UI-35")
def test_gruppi_per_regola_con_esempio(scelte, anonimo, versione):
    r = anonimo.get("/api/anomalie/gruppi/", {"version": versione.pk}).json()
    assert r["count"] == 5
    primo = r["results"][0]
    assert (primo["rule"], primo["n"], primo["da_rivedere"], primo["edizioni"]) == ("omonimi", 3, 3, 1)
    assert primo["esempio"].startswith("omonimo ")
    assert {g["rule"] for g in r["results"]} == {"omonimi", "doppioni", "schema"}
    solo = anonimo.get("/api/anomalie/gruppi/", {"version": versione.pk, "severity": "alta"}).json()
    assert [g["rule"] for g in solo["results"]] == ["schema"]
    assert anonimo.get("/api/anomalie/", {"regole": "omonimi,schema"}).json()["count"] == 4


@pytest.mark.req("REQ-UI-35", "REQ-VAL-G9")
def test_anteprima_poi_decisione_su_gruppi_interi_e_righe_scelte(scelte, client_amministratore, versione):
    schede, coppia, nulla = scelte
    corpo = {"filtri": {"version": versione.pk, "regole": ["omonimi", "schema"]}, "ids": [coppia.pk],
             "decision": "rifiutare"}
    prova = client_amministratore.post("/api/anomalie/selezione/", {**corpo, "prova": True}, format="json").json()
    assert prova["totale"] == 5 and prova["prova"] is True and prova["fatte"] == 0 and prova["stima"] is False
    assert prova["per_tipo"] == [{"tipo": "scheda", "n": 3, "effetto": prova["per_tipo"][0]["effetto"]}]
    assert "non conta più" in prova["per_tipo"][0]["effetto"]
    assert prova["saltate"] == 2 and {x["tipo"] for x in prova["saltate_per_tipo"]} == {"coppia", "nessuno"}
    assert Anomaly.objects.filter(decision_status=Anomaly.DecisionStatus.REVIEWED).count() == 0   # nulla cambiato
    assert client_amministratore.post("/api/anomalie/selezione/", corpo, format="json").status_code == 400  # motivazione
    fatto = client_amministratore.post("/api/anomalie/selezione/", {**corpo, "reason": "omonimi veri"}, format="json").json()
    assert fatto["fatte"] == 3 and fatto["saltate"] == 2 and fatto["azione"] == "decide"
    for a in schede:
        a.refresh_from_db()
        assert a.decision == "rifiutare" and a.reason == "omonimi veri"
        assert Entity.objects.get(pk=int(a.target.split("-")[1])).attrs.get("escluso_dalle_reti") is True
    coppia.refresh_from_db()
    assert coppia.decision_status == Anomaly.DecisionStatus.AUTO               # saltata: non si esclude una coppia


@pytest.mark.req("REQ-UI-35", "REQ-VAL-G5")
def test_chi_ha_un_account_segnala_in_blocco(scelte, client_studioso, studioso):
    schede, coppia, nulla = scelte
    r = client_studioso.post("/api/anomalie/selezione/", {"ids": [a.pk for a in schede] + [nulla.pk],
                                                           "decision": "accettare", "reason": "vanno bene"}, format="json")
    assert r.json()["azione"] == "segnala" and r.json()["fatte"] == 4
    assert Segnalazione.objects.filter(autore=studioso, decision="accettare").count() == 4
    assert all(a.decision_status == Anomaly.DecisionStatus.AUTO for a in Anomaly.objects.filter(pk__in=[x.pk for x in schede]))


@pytest.mark.req("REQ-UI-35")
def test_selezione_controlli(scelte, client_amministratore, anonimo, monkeypatch):
    schede, *_ = scelte
    url = "/api/anomalie/selezione/"
    assert anonimo.post(url, {"ids": [schede[0].pk], "decision": "accettare", "reason": "x"}, format="json").status_code in (401, 403)
    assert client_amministratore.post(url, {"decision": "accettare", "reason": "x"}, format="json").status_code == 400
    assert client_amministratore.post(url, {"ids": [schede[0].pk], "decision": "tenere entrambi", "reason": "x"},
                                      format="json").status_code == 400
    from config.api import AnomalyViewSet
    monkeypatch.setattr(AnomalyViewSet, "MASSIMO_SELEZIONE", 2)
    r = client_amministratore.post(url, {"filtri": {"rule": "omonimi"}, "decision": "accettare", "reason": "x"}, format="json")
    assert r.status_code == 400 and "troppe" in r.json()["errore"]


@pytest.mark.req("REQ-UI-35", "REQ-UI-31")
def test_tante_vanno_in_coda_e_l_anteprima_stima(scelte, client_amministratore, versione, monkeypatch):
    from apps.notifications.models import Attivita
    from config.api import AnomalyViewSet
    monkeypatch.setattr(AnomalyViewSet, "SINCRONE", 1)
    monkeypatch.setattr(AnomalyViewSet, "CAMPIONE_PROVA", 2)
    corpo = {"filtri": {"rule": "omonimi"}, "decision": "accettare"}
    prova = client_amministratore.post("/api/anomalie/selezione/", {**corpo, "prova": True}, format="json").json()
    assert prova["stima"] is True and prova["per_tipo"][0]["n"] == 3        # due guardate, tre stimate
    r = client_amministratore.post("/api/anomalie/selezione/", {**corpo, "reason": "in coda"}, format="json")
    assert r.status_code == 202 and r.json()["in_coda"] is True and r.json()["totale"] == 3
    assert r.json()["fatte"] == 3                                            # collaudo: eseguita subito
    assert Anomaly.objects.filter(rule="omonimi", reason="in coda").count() == 3
    a = Attivita.objects.filter(task_id=r.json()["task"]).first()
    if a is not None:
        assert a.tipo == "decisioni"


@pytest.mark.req("REQ-UI-35", "REQ-AGG-10")
def test_anomalie_di_un_gruppo_di_fonti(scelte, anonimo, versione):
    g = GruppoFonti.objects.create(nome="Cronache")
    versione.source.gruppo = g
    versione.source.save()
    assert anonimo.get("/api/anomalie/", {"gruppo": g.pk}).json()["count"] == 5
    assert anonimo.get("/api/anomalie/", {"gruppo": g.pk + 1}).json()["count"] == 0


@pytest.mark.req("REQ-UI-35", "REQ-VAL-G8")
def test_esito_di_piu_versioni_insieme(versione, client_amministratore, anonimo):
    url = "/api/versioni/esito-in-blocco/"
    assert anonimo.post(url, {"ids": [versione.pk], "esito": "accettato", "motivazione": "x"}, format="json").status_code in (401, 403)
    assert client_amministratore.post(url, {"ids": [versione.pk], "esito": "boh", "motivazione": "x"}, format="json").status_code == 400
    assert client_amministratore.post(url, {"ids": [versione.pk], "esito": "accettato"}, format="json").status_code == 400
    assert client_amministratore.post(url, {"ids": [], "esito": "accettato", "motivazione": "x"}, format="json").status_code == 400
    r = client_amministratore.post(url, {"ids": [versione.pk], "esito": "accettato con riserva", "motivazione": "serie"},
                                   format="json").json()
    assert r == {"edizioni_decise": 1, "esito": "accettato con riserva"}
    versione.refresh_from_db()
    assert versione.outcome == SourceVersion.Outcome.RISERVA and versione.outcome_reason == "serie"
