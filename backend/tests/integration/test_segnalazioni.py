"""Revisione aperta a tutti: segnalazioni degli studiosi, decisione dell'amministratore (REQ-VAL-G5), e statistiche
di qualità di un'edizione (REQ-VAL-G6).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache

from apps.quality.models import Anomaly, Segnalazione


@pytest.mark.req("REQ-VAL-G5")
def test_tutti_vedono_chi_ha_un_account_segnala(anonimo, client_studioso, studioso, versione):
    a = Anomaly.objects.filter(version=versione).first()
    url = f"/api/anomalie/{a.pk}/segnala/"
    assert anonimo.get("/api/anomalie/").status_code == 200                       # lettura aperta
    assert anonimo.get("/api/versioni/revisione/").status_code == 200
    assert anonimo.post(url, {"decision": "rifiutare", "reason": "x"}).status_code in (401, 403)
    r = client_studioso.post(url, {"decision": "cancellare", "reason": "x"})
    assert r.status_code == 400 and "non valida" in r.json()["errore"]
    r = client_studioso.post(url, {"decision": "rifiutare", "reason": "  "})
    assert r.status_code == 400 and "obbligatoria" in r.json()["errore"]
    r = client_studioso.post(url, {"decision": "rifiutare", "reason": "è un rinvio corretto"})
    assert r.status_code == 200
    s, = r.json()["segnalazioni"]
    assert (s["autore"], s["decision"], s["reason"]) == ("studioso", "rifiutare", "è un rinvio corretto")
    a.refresh_from_db()
    assert a.decision_status == Anomaly.DecisionStatus.AUTO                      # la segnalazione non decide
    # una sola per persona: la nuova sostituisce la vecchia; si può ritirare
    client_studioso.post(url, {"decision": "accettare", "reason": "da vedere sul manoscritto"})
    assert list(Segnalazione.objects.values_list("decision", flat=True)) == ["accettare"]
    assert str(Segnalazione.objects.get()) == f"studioso → accettare ({a.pk})"
    r = client_studioso.post(url, {"ritira": True}, format="json")
    assert r.status_code == 200 and r.json()["segnalazioni"] == [] and not Segnalazione.objects.exists()


@pytest.mark.req("REQ-VAL-G5")
def test_solo_l_amministratore_decide_e_vede_le_segnalate(anonimo, client_studioso, client_amministratore, versione):
    a, b = Anomaly.objects.filter(version=versione).order_by("pk")[:2]
    assert client_studioso.post(f"/api/anomalie/{a.pk}/decide/", {"decision": "rifiutare", "reason": "x"}).status_code == 403
    altra = get_user_model().objects.create_user("altra", password="x")
    Segnalazione.objects.create(anomaly=a, autore=altra, decision="rifiutare", reason="rinvio corretto")
    client_studioso.post(f"/api/anomalie/{a.pk}/segnala/", {"decision": "rifiutare", "reason": "concordo"})
    segnalate = anonimo.get("/api/anomalie/", {"segnalate": "true"}).json()
    assert segnalate["count"] == 1 and segnalate["results"][0]["id"] == a.pk            # una volta, con due segnalazioni
    assert len(segnalate["results"][0]["segnalazioni"]) == 2
    edizione = next(e for e in anonimo.get("/api/versioni/revisione/").json()["results"] if e["id"] == versione.pk)
    assert edizione["anomalie"]["segnalate"] == 1
    assert isinstance(edizione["indicatori"], list)
    r = client_amministratore.post(f"/api/anomalie/{a.pk}/decide/", {"decision": "rifiutare", "reason": "come segnalato"})
    assert r.status_code == 200 and r.json()["decisa_da"] == "admin"
    assert len(r.json()["segnalazioni"]) == 2                                          # restano come storia
    assert anonimo.get("/api/anomalie/", {"segnalate": "true"}).json()["count"] == 0    # decisa: esce dalla coda
    assert b.segnalazioni.count() == 0


@pytest.mark.req("REQ-VAL-G6")
def test_statistiche_di_qualita_dell_edizione(anonimo, versione):
    cache.clear()
    s = anonimo.get(f"/api/versioni/{versione.pk}/statistiche/").json()
    assert s["versione"] == versione.pk
    d, m = s["documenti"], s["menzioni"]
    assert d["totale"] == versione.documents.count() == 2 and d["segmenti"] > 0
    assert 0 <= d["datati"] <= d["totale"]
    assert m["totale"] == sum(m["per_tipo"].values()) == sum(m["per_provenienza"].values())
    assert m["per_documento"] == round(m["totale"] / d["totale"], 2)
    assert 0 <= m["inferite"] <= 1 and m["dal_testo"] + m["inferite"] <= 1
    assert abs(sum(v or 0 for v in m["certezza"].values()) - 1) < 0.01
    p = s["persone"]
    assert p["schede"] > 0 and p["menzioni"] == m["per_tipo"]["person"]
    assert 0 <= p["identificate"] <= 1 and 0 <= p["citate_una_volta"] <= 1
    assert p["piu_citate"][0]["menzioni"] >= p["piu_citate"][-1]["menzioni"]
    assert "con_coordinate" in s["luoghi"] and "con_coordinate" not in p
    assert "source" not in s["archivi_di_autorita"]                                    # chiavi della fonte escluse
    rete = s["relazioni"]["rete_persone"]
    assert 0 < rete["persone"] <= p["schede"] and rete["componenti"] >= 1             # le ricondotte si uniscono
    assert 0 < rete["quota_componente_principale"] <= 1
    assert rete["persone_senza_legami"] <= rete["persone"]
    assert isinstance(s["dal_connettore"], dict)
    # in cache finché l'edizione non si rielabora
    from apps.sources import statistiche as modulo
    chiamate = []
    originale = modulo.calcola
    modulo.calcola = lambda v: chiamate.append(v) or originale(v)
    try:
        anonimo.get(f"/api/versioni/{versione.pk}/statistiche/")
        assert chiamate == []
        versione.meta = {**(versione.meta or {}), "rielaborata_il": "2026-12-06"}
        versione.save(update_fields=["meta"])
        anonimo.get(f"/api/versioni/{versione.pk}/statistiche/")
        assert len(chiamate) == 1
    finally:
        modulo.calcola = originale


@pytest.mark.req("REQ-VAL-G6")
def test_statistiche_di_un_edizione_vuota(db):
    from apps.sources.models import Source, SourceVersion
    from apps.sources.statistiche import calcola
    fonte = Source.objects.create(slug="vuota", title="Vuota", portal="Textor", connector="textor", kind="cronaca")
    v = SourceVersion.objects.create(source=fonte, label="vuota", sha256="0" * 64)
    s = calcola(v)
    assert s["documenti"]["quota_datati"] is None and s["menzioni"]["per_documento"] is None
    assert s["persone"]["identificate"] is None and s["relazioni"]["rete_persone"]["componenti"] == 0
    assert s["relazioni"]["rete_persone"]["densita"] == 0 and s["documenti"]["dal"] is None
