"""Test del percorso completo: importazione, validazione, esito, rete, API."""
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.factoids.models import Mention
from apps.networks.models import NetworkSpec
from apps.networks.services import compute
from apps.prosopography.models import Entity, ExternalId
from apps.quality.models import Anomaly
from apps.sources.models import Corpus, Source, SourceVersion
from apps.sources.services import import_version

FIXTURE = Path(__file__).parent / "fixtures" / "textor_minimo.xml"


@pytest.fixture
def source(settings, tmp_path):
    settings.SOURCE_STORE = tmp_path / "store"
    corpus = Corpus.objects.create(slug="mezzogiorno", name="Mezzogiorno")
    s = Source.objects.create(slug="cronaca-prova", title="Cronaca di prova", portal="Textor",
                              connector="textor", kind=Source.Kind.NARRATIVA)
    s.corpora.add(corpus)
    return s


@pytest.mark.django_db
def test_import_creates_entities_mentions_and_anomalies(source):
    v = import_version(source, FIXTURE)
    assert v.outcome in {SourceVersion.Outcome.RISERVA, SourceVersion.Outcome.QUARANTENA, SourceVersion.Outcome.ACCETTATO}
    assert Entity.objects.filter(kind="person").count() == 6
    assert Mention.objects.count() == 11
    rules = set(Anomaly.objects.values_list("rule", flat=True))
    assert {"voce_di_rinvio", "figura_non_storica"} <= rules
    # la fonte originale è conservata con la sua impronta
    assert Path(v.file_path).exists() and Path(v.file_path).name.startswith(v.sha256)
    # Davide è escluso dalle reti, Rinaldo è ricondotto ad Alessandro IV
    assert Entity.objects.get(label="Davide").attrs.get("escluso_dalle_reti") is True
    rinaldo = Entity.objects.get(label__startswith="Rinaldo")
    assert rinaldo.merged_into.label == "Alessandro IV papa"


@pytest.mark.django_db
def test_reimport_same_file_is_idempotent(source):
    v1 = import_version(source, FIXTURE)
    v2 = import_version(source, FIXTURE)
    assert v1.pk == v2.pk
    assert SourceVersion.objects.count() == 1


@pytest.mark.django_db
def test_second_source_reuses_entities_by_wikidata(source, settings):
    import_version(source, FIXTURE)
    other = Source.objects.create(slug="altra-edizione", title="Altra", portal="Textor",
                                  connector="textor", kind=Source.Kind.NARRATIVA)
    # stesso contenuto con un'impronta diversa: un'altra edizione che cita le stesse persone
    copy = Path(settings.SOURCE_STORE).parent / "altra.xml"
    copy.write_text(FIXTURE.read_text(encoding="utf-8") + "\n<!-- altra -->\n", encoding="utf-8")
    import_version(other, copy)
    manfredi = ExternalId.objects.filter(value__endswith="Q9000001").values_list("entity_id", flat=True)
    assert len(set(manfredi)) == 1          # adattare al portale: un solo nodo per Manfredi


@pytest.mark.django_db
def test_network_is_reproducible_and_excludes_non_actors(source):
    v = import_version(source, FIXTURE)
    spec = NetworkSpec.objects.create(name="prova", kinds=["person"])
    r1 = compute(spec, [v.pk])
    r2 = compute(spec, [v.pk])
    assert r1.sha256 == r2.sha256
    labels = {m.get("comunita") is not None for m in r1.measures.values()}
    assert labels == {True}
    davide = Entity.objects.get(label="Davide").pk
    assert str(davide) not in r1.measures


@pytest.mark.django_db
def test_api_project_attribution_and_decision_requires_reason(source):
    import_version(source, FIXTURE)
    client = APIClient()
    data = client.get("/api/progetto/").json()
    assert data["author"] == "Alessandro De Troia"
    assert data["orcid"].endswith("0009-0004-0661-6516")
    assert any(p["nome"] == "textor" for p in data["plugins"])

    anomaly = Anomaly.objects.first()
    assert client.post(f"/api/anomalie/{anomaly.pk}/decide/", {"decision": "adattare"}).status_code in (401, 403)
    user = get_user_model().objects.create_user("studiosa", password="x")
    client.force_authenticate(user)
    assert client.post(f"/api/anomalie/{anomaly.pk}/decide/", {"decision": "adattare"}).status_code == 400
    ok = client.post(f"/api/anomalie/{anomaly.pk}/decide/", {"decision": "adattare", "reason": "verificato"})
    assert ok.status_code == 200 and ok.json()["decision_status"] == "rivista"


@pytest.mark.django_db
def test_api_compute_network(source, settings):
    settings.CELERY_TASK_ALWAYS_EAGER = True
    from config.celery import app
    app.conf.task_always_eager = True
    v = import_version(source, FIXTURE)
    user = get_user_model().objects.create_user("studioso", password="x")
    client = APIClient()
    client.force_authenticate(user)
    spec = client.post("/api/specifiche-rete/", {"name": "persone", "kinds": ["person"]}, format="json").json()
    resp = client.post(f"/api/specifiche-rete/{spec['id']}/calcola/", {"versions": [v.pk]}, format="json")
    assert resp.status_code == 202
    run = client.get(f"/api/reti/{resp.json()['run']}/").json()
    assert run["nodes"] and run["edges"]
    labels = {n[1] for n in run["nodes"]}
    assert "Manfredi di Svevia" in labels and "Davide" not in labels


@pytest.mark.django_db
def test_api_text_reader_and_entity_mentions(source):
    v = import_version(source, FIXTURE)
    client = APIClient()
    text = client.get(f"/api/versioni/{v.pk}/testo/").json()
    assert text["totale_documenti"] == 2
    mentions = [m for d in text["documents"] for s in d["segments"] for m in s["mentions"]]
    assert len(mentions) == 11
    seg = next(s for d in text["documents"] for s in d["segments"] if s["mentions"])
    m = seg["mentions"][0]
    assert seg["text"][m["start"]:m["end"]] == m["surface"]
    alessandro = Entity.objects.get(label="Alessandro IV papa")
    data = client.get(f"/api/entita/{alessandro.pk}/menzioni/").json()
    assert data["count"] == 2                 # comprende Rinaldo di Ostia, ricondotto ad Alessandro IV
