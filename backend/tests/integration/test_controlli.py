"""Controlli rieseguibili: registro delle esecuzioni, anomalie non più rilevate, decisioni conservate,
controlli sull'intera base di dati e sulle reti, avvio dopo l'importazione, su richiesta e ogni notte."""
import io
import json
import shutil

import pytest
from django.conf import settings as django_settings
from django.core.management import call_command

from apps.networks.models import NetworkSpec
from apps.networks.services import compute
from apps.prosopography.models import Entity, ExternalId
from apps.quality.controls import (
    Finding,
    revalidate_version,
    run_all,
    start_run,
    sync,
    validate_portal,
)
from apps.quality.models import Anomaly, ValidationRun
from apps.sources.models import Source
from apps.sources.services import import_version
from tests.conftest import FIXTURES


@pytest.fixture
def politica_modificabile(settings, tmp_path):
    """Copia della configurazione dei plugin, per cambiare la politica in un test."""
    cfg = tmp_path / "config"
    shutil.copytree(django_settings.RFM_CONFIG_DIR, cfg)
    settings.RFM_CONFIG_DIR = cfg

    def cambia(fn):
        p = cfg / "policy.json"
        policy = json.loads(p.read_text(encoding="utf-8"))
        fn(policy)
        p.write_text(json.dumps(policy), encoding="utf-8")
    return cambia


def seconda_fonte(tmp_path, slug="seconda", titolo="Seconda cronaca", sostituzioni=()):
    xml = (FIXTURES / "textor_minimo.xml").read_text(encoding="utf-8")
    for old, new in sostituzioni:
        xml = xml.replace(old, new)
    file = tmp_path / f"{slug}.xml"
    file.write_text(xml + f"\n<!-- {slug} -->\n", encoding="utf-8")
    fonte = Source.objects.create(slug=slug, title=titolo, portal="Textor", connector="textor",
                                  kind=Source.Kind.NARRATIVA)
    return import_version(fonte, file)


@pytest.mark.req("REQ-VAL-G1", "REQ-VAL-D2")
def test_l_importazione_registra_il_primo_controllo(versione):
    run = ValidationRun.objects.get(version=versione)
    assert (run.scope, run.trigger) == ("versione", "importazione")
    assert run.stats["nuove"] == versione.anomalies.count() and run.stats["non_piu_rilevate"] == 0
    assert len(run.policy_sha256) == 64 and run.finished_at
    a = versione.anomalies.first()
    assert a.active and a.first_run == run == a.last_run and a.key == f"{a.rule}|{a.target}"


@pytest.mark.req("REQ-VAL-G1", "REQ-VAL-G2", "REQ-VAL-D4")
def test_riesecuzione_senza_cambiamenti_conserva_anomalie_e_decisioni(versione, studioso):
    a = versione.anomalies.get(rule="voce_di_rinvio")
    a.decision, a.decision_status, a.reason, a.decided_by = "rifiutare", "rivista", "verificato", studioso
    a.save()
    run = revalidate_version(versione)
    assert run.stats["nuove"] == 0 and run.stats["non_piu_rilevate"] == 0
    assert run.stats["ancora_presenti"] == versione.anomalies.count()
    a.refresh_from_db()
    assert (a.decision, a.decision_status, a.reason, a.last_run) == ("rifiutare", "rivista", "verificato", run)


@pytest.mark.django_db
@pytest.mark.req("REQ-VAL-G1", "REQ-VAL-G2")
def test_riesecuzione_aggiorna_in_blocco_solo_le_anomalie_cambiate(django_assert_max_num_queries):
    """Le anomalie ancora presenti si riscrivono in blocco (non una scrittura ciascuna): quelle uguali cambiano solo
    l'ultimo controllo, quelle cambiate anche testo e prove; quelle chiuse riaprono."""
    def trovate(testo_3="Anomalia 3"):
        return [Finding(rule="prova", level="base dati", target=f"entita-{i}",
                        message=testo_3 if i == 3 else f"Anomalia {i}", evidence={"i": i}) for i in range(50)]
    primo = start_run(ValidationRun.Scope.PORTAL, ValidationRun.Trigger.REQUEST)
    sync(None, trovate(), primo)
    Anomaly.objects.filter(target="entita-7").update(active=False)
    secondo = start_run(ValidationRun.Scope.PORTAL, ValidationRun.Trigger.REQUEST)
    with django_assert_max_num_queries(12):
        stats = sync(None, trovate("Anomalia 3, con un testo nuovo"), secondo)
    assert (stats["nuove"], stats["ancora_presenti"], stats["riapparse"]) == (0, 50, 1)
    tre, sette, otto = (Anomaly.objects.get(target=f"entita-{i}") for i in (3, 7, 8))
    assert tre.message == "Anomalia 3, con un testo nuovo" and tre.first_run == primo and tre.last_run == secondo
    assert sette.active and sette.resolved_at is None and sette.last_run == secondo
    assert otto.last_run == secondo and otto.message == "Anomalia 8" and otto.first_run == primo


@pytest.mark.req("REQ-VAL-G1", "REQ-VAL-G2")
def test_regole_cambiate_chiudono_e_riaprono_le_anomalie(versione, studioso, politica_modificabile):
    davide = versione.anomalies.get(rule="figura_non_storica")
    davide.decision_status, davide.decided_by, davide.reason = "rivista", studioso, "Figura biblica"
    davide.save()
    politica_modificabile(lambda p: p["non_historical"].update(external_ids=[]))
    run = revalidate_version(versione)
    davide.refresh_from_db()
    assert run.stats["non_piu_rilevate"] == 1
    assert not davide.active and davide.resolved_at and davide.decision_status == "rivista"
    politica_modificabile(lambda p: p["non_historical"].update(external_ids=["https://www.wikidata.org/wiki/Q41370"]))
    run = revalidate_version(versione)
    davide.refresh_from_db()
    assert davide.active and davide.resolved_at is None and run.stats["riapparse"] == 1
    assert Anomaly.objects.filter(rule="figura_non_storica").count() == 1      # nessun doppione


@pytest.mark.req("REQ-VAL-G1", "REQ-VAL-D3")
def test_file_conservato_mancante_registrato_senza_bloccare(versione):
    versione.stored_path.unlink()
    run = revalidate_version(versione)
    assert "FileNotFoundError" in run.error or "OSError" in run.error or run.error
    assert versione.anomalies.filter(active=True).count() == versione.anomalies.count()


@pytest.mark.req("REQ-VAL-51", "REQ-VAL-31")
def test_duplicati_candidati_tra_fonti_diverse(versione, tmp_path):
    seconda_fonte(tmp_path, sostituzioni=[("Gervasio de Matino", "Gervasius de Matino"),
                                          ("Rinaldo di Ostia vd. Alessandro IV papa", "Rinaldo vd. Alessandro IV papa")])
    run = validate_portal()
    dup = Anomaly.objects.filter(version__isnull=True, rule="duplicato_candidato", active=True)
    etichette = {tuple(sorted(a.evidence["etichette"])) for a in dup}
    assert ("Foggia", "Foggia") in etichette                      # nessun identificativo: non riconciliati
    assert ("Gervasio de Matino", "Gervasius de Matino") in etichette
    assert not any("Manfredi" in e[0] for e in etichette)         # stesso Wikidata: già un solo nodo
    assert all(a.decision == "tenere entrambi" and a.severity == "bassa" for a in dup)
    assert run.scope == "portale" and run.stats["per_regola"]["duplicato_candidato"] == dup.count()


@pytest.mark.req("REQ-VAL-51")
def test_duplicati_con_evidenza_campo_per_campo_e_distanza_dei_luoghi(versione, tmp_path):
    seconda_fonte(tmp_path, sostituzioni=[("Gervasio de Matino", "Gervasius de Matino")])
    validate_portal()
    dup = {tuple(sorted(a.evidence["etichette"])): a for a in
           Anomaly.objects.filter(version__isnull=True, rule="duplicato_candidato", active=True)}
    gervasio = dup[("Gervasio de Matino", "Gervasius de Matino")]
    ev = gervasio.evidence
    assert ev["modulo"].startswith("rfm.abbinamento ") and ev["esito"] in ("probabile", "possibile")
    assert 0.5 <= ev["probabilita"] <= 1 and ev["a_priori"] > 0
    assert [c["campo"] for c in ev["campi"]][:2] == ["nome", "aggiunta"]
    assert "nome di battesimo uguale" in gervasio.message and "Forse la stessa persona" in gervasio.message
    assert "distanza_km" not in dup[("Foggia", "Foggia")].evidence
    # due Foggia con coordinate: vicine restano candidate, lontane no
    a, b = Entity.objects.filter(label="Foggia", merged_into__isnull=True).order_by("pk")
    Entity.objects.filter(pk=a.pk).update(latitude=41.46, longitude=15.55)
    Entity.objects.filter(pk=b.pk).update(latitude=41.50, longitude=15.60)
    validate_portal()
    foggia = Anomaly.objects.get(rule="duplicato_candidato", active=True, message__contains="Foggia")
    assert foggia.evidence["distanza_km"] < 10 and "a 6 km" in foggia.message
    Entity.objects.filter(pk=b.pk).update(latitude=45.07, longitude=7.69)
    validate_portal()
    assert not Anomaly.objects.filter(rule="duplicato_candidato", active=True, message__contains="Foggia").exists()


@pytest.mark.req("REQ-VAL-51")
def test_duplicato_probabile_ha_gravita_media(versione, tmp_path):
    from apps.prosopography.models import Entity as E
    from apps.quality import portal
    seconda_fonte(tmp_path, sostituzioni=[("Gervasio de Matino", "Gervasius de Matino")])
    # nella politica: soglie basse, così la coppia diventa «probabile» con nome e cognome che concordano
    risultati = portal.duplicates({"soglia_probabile": 0.6, "soglia_possibile": 0.3})
    g = next(f for f in risultati if "Gervasius" in f.message)
    assert g.severity == "media" and g.evidence["esito"] == "probabile"
    assert E.objects.filter(label__startswith="Gervas").count() == 2


@pytest.mark.req("REQ-VAL-51")
def test_identificativi_diversi_non_sono_duplicati(versione, tmp_path):
    seconda_fonte(tmp_path, sostituzioni=[
        ('<place xml:id="luogo-2"><placeName>Foggia</placeName></place>',
         '<place xml:id="luogo-2"><placeName>Foggia</placeName><idno type="URI">https://www.wikidata.org/wiki/Q9000099</idno></place>')])
    foggia = Entity.objects.filter(label="Foggia")
    ExternalId.objects.create(entity=foggia.first(), scheme="wikidata", value="https://www.wikidata.org/wiki/Q9000098")
    validate_portal()
    assert not Anomaly.objects.filter(rule="duplicato_candidato", message__contains="Foggia").exists()


@pytest.mark.req("REQ-VAL-51", "REQ-VAL-13")
def test_identificativo_condiviso_nel_portale(versione):
    a, b = Entity.objects.filter(kind="person", merged_into__isnull=True).order_by("pk")[:2]
    for e in (a, b):
        ExternalId.objects.create(entity=e, scheme="viaf", value="http://viaf.org/viaf/1")
    validate_portal()
    x = Anomaly.objects.get(rule="identificativo_condiviso_portale")
    assert x.target == f"entita-{a.pk}, entita-{b.pk}" and x.decision == "rinviare" and x.severity == "alta"


@pytest.mark.req("REQ-VAL-51", "REQ-MOD-02")
def test_riconduzioni_a_catena_e_cicliche(versione):
    a, b, c = Entity.objects.filter(kind="person", merged_into__isnull=True).order_by("pk")[:3]
    a.merged_into, b.merged_into = b, c
    a.save(), b.save()
    p1, p2 = Entity.objects.filter(kind="place").order_by("pk")[:2]
    p1.merged_into, p2.merged_into = p2, p1
    p1.save(), p2.save()
    validate_portal()
    catena = Anomaly.objects.get(rule="riconduzione_a_catena")
    assert catena.target == f"entita-{a.pk}" and catena.evidence["canonica"] == c.pk
    ciclo = Anomaly.objects.get(rule="riconduzione_ciclica")
    assert sorted(ciclo.evidence["entita"]) == sorted([p1.pk, p2.pk])


@pytest.mark.req("REQ-VAL-51")
def test_entita_senza_menzioni_nel_portale(versione):
    Entity.objects.create(kind="person", label="Persona solo nell'indice")
    validate_portal()
    assert Anomaly.objects.filter(rule="entita_senza_menzioni_portale",
                                  message__contains="Persona solo nell'indice").count() == 1


@pytest.mark.req("REQ-VAL-51", "REQ-AGG-06")
def test_rete_su_versione_superata_e_chiusura_quando_ricalcolata(fonte, versione, tmp_path):
    spec = NetworkSpec.objects.create(name="Persone", kinds=["person"])
    vecchia = compute(spec, [versione.pk])
    copia = tmp_path / "v2.xml"
    copia.write_text((FIXTURES / "textor_minimo.xml").read_text(encoding="utf-8") + "\n<!-- v2 -->\n", encoding="utf-8")
    v2 = import_version(fonte, copia)
    validate_portal()
    x = Anomaly.objects.get(rule="rete_su_versione_superata")
    assert x.target == f"rete-{vecchia.pk}" and x.evidence["versioni_correnti"] == [v2.pk]
    vecchia.delete()
    compute(spec, [v2.pk])
    run = validate_portal()
    x.refresh_from_db()
    assert not x.active and run.stats["non_piu_rilevate"] >= 1


@pytest.mark.req("REQ-VAL-G1")
def test_tutti_i_controlli_sulle_versioni_piu_recenti(fonte, versione, tmp_path):
    copia = tmp_path / "v2.xml"
    copia.write_text((FIXTURES / "textor_minimo.xml").read_text(encoding="utf-8") + "\n<!-- v2 -->\n", encoding="utf-8")
    v2 = import_version(fonte, copia)
    runs = run_all(ValidationRun.Trigger.SCHEDULED)
    assert [r.version_id for r in runs] == [v2.pk, None]
    assert {r.trigger for r in runs} == {"pianificata"}
    assert str(runs[0]).startswith("controlli pianificata – versione")


@pytest.mark.req("REQ-VAL-G1", "REQ-VAL-G3", "REQ-NF-04", "REQ-VAL-G5")
def test_api_controlli_e_filtri_della_coda(anonimo, client_studioso, client_amministratore, versione):
    assert anonimo.post("/api/controlli/", {"ambito": "tutto"}, format="json").status_code == 403
    r = client_studioso.post("/api/controlli/", {"ambito": "tutto"}, format="json")    # REQ-VAL-G5
    assert r.status_code == 403 and "amministratore" in r.json()["errore"]
    assert client_amministratore.post("/api/controlli/", {"ambito": "altro"}, format="json").status_code == 400
    r = client_amministratore.post("/api/controlli/", {"ambito": "portale"}, format="json")
    assert r.status_code == 202 and len(r.json()["controlli"]) == 1
    elenco = anonimo.get("/api/controlli/").json()["results"]
    assert elenco[0]["scope"] == "portale" and elenco[0]["trigger"] == "richiesta"
    Entity.objects.create(kind="person", label="Senza menzioni")
    client_amministratore.post("/api/controlli/", {"ambito": "portale"}, format="json")
    portale = anonimo.get("/api/anomalie/", {"ambito": "portale"}).json()
    assert portale["count"] == 1 and portale["results"][0]["ambito"] == "portale"
    assert anonimo.get("/api/anomalie/", {"ambito": "versione", "attiva": "true"}).json()["count"] == versione.anomalies.count()
    assert anonimo.get("/api/anomalie/", {"attiva": "false"}).json()["count"] == 0
    assert anonimo.get("/api/anomalie/", {"level": "base dati"}).json()["count"] == 1


@pytest.mark.req("REQ-VAL-G1", "REQ-VAL-G3")
def test_comandi_e_pianificazione_notturna(fonte, fixture_path, settings):
    out = io.StringIO()
    call_command("importa_fonte", "cronaca-comando", str(fixture_path), stdout=out)
    assert "Controlli sull'intera base" in out.getvalue()
    assert ValidationRun.objects.filter(scope="portale", trigger="importazione").count() == 1
    out = io.StringIO()
    call_command("esegui_controlli", "--pianificata", stdout=out)
    assert "portale:" in out.getvalue() and ValidationRun.objects.filter(trigger="pianificata").count() == 2
    call_command("esegui_controlli", "--solo-portale", stdout=io.StringIO())
    assert ValidationRun.objects.filter(trigger="richiesta", scope="portale").count() == 1
    beat = django_settings.CELERY_BEAT_SCHEDULE["controlli-notturni"]
    assert beat["task"] == "apps.quality.tasks.run_checks" and beat["kwargs"] == {"trigger": "pianificata"}


@pytest.mark.req("REQ-VAL-G1")
def test_errore_di_lettura_mostrato_dal_comando(versione):
    versione.stored_path.unlink()
    err = io.StringIO()
    call_command("esegui_controlli", "--solo-versioni", stdout=io.StringIO(), stderr=err)
    assert "errore" in err.getvalue()


@pytest.mark.req("REQ-VAL-G1")
def test_importazione_in_coda_avvia_i_controlli_globali(fonte, fixture_path):
    from apps.sources.tasks import import_source_version
    import_source_version(fonte.pk, str(fixture_path))
    assert ValidationRun.objects.filter(scope="portale", trigger="importazione").exists()


@pytest.mark.req("REQ-VAL-G1", "REQ-NF-19")
def test_controlli_a_blocchi_e_versioni_una_alla_volta(versione, monkeypatch):
    """L'esito non dipende da quante anomalie si confrontano insieme, e chi raccoglie le esecuzioni non trattiene le
    versioni, che portano diagnosi e metadati pesanti."""
    from apps.quality import controls, deposito
    monkeypatch.setattr(controls, "BLOCCO", 2)
    monkeypatch.setattr(deposito, "BLOCCO", 2)
    schede = [Entity.objects.create(kind="person", label=f"Senza menzioni {i}") for i in range(7)]
    prima = validate_portal().stats
    assert prima["per_regola"]["entita_senza_menzioni_portale"] == prima["nuove"] == 7
    decisa = Anomaly.objects.get(target=f"entita-{schede[0].pk}")
    decisa.decision_status, decisa.reason = Anomaly.DecisionStatus.REVIEWED, "vista"
    decisa.save()
    schede[1].delete()
    Entity.objects.filter(pk=schede[2].pk).update(label="Altro nome")
    run = validate_portal()
    assert (run.stats["nuove"], run.stats["ancora_presenti"], run.stats["non_piu_rilevate"]) == (0, 6, 1)
    decisa.refresh_from_db()
    assert decisa.active and decisa.reason == "vista" and decisa.last_run == run
    assert "Altro nome" in Anomaly.objects.get(target=f"entita-{schede[2].pk}").message
    trovate = deposito.Deposito(range(5))
    trovate.aggiungi([5])
    assert len(trovate) == 6 and list(trovate) == list(trovate) == [0, 1, 2, 3, 4, 5]
    assert all(not r._state.fields_cache.get("version") for r in run_all(portal=False))
