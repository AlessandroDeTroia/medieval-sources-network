"""Rielaborazione di una versione con il connettore attuale, senza perdere le decisioni (REQ-ARR-05).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import json
import shutil

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.factoids.models import Mention, ReviewStatus
from apps.quality.models import Anomaly, ValidationRun
from apps.sources.enrichment import apply_coreference_rule
from apps.sources.services import rielabora_versione


@pytest.fixture
def regole(settings, tmp_path):
    """Configurazione con una regola di coreferenza adatta alla cronaca di prova («rex» → Davide)."""
    cfg = tmp_path / "config"
    shutil.copytree(settings.RFM_CONFIG_DIR, cfg)
    (cfg / "coref_rex.json").write_text(json.dumps({
        "description": "prova", "module": "rfm.coref.rex", "version": "0.1", "pattern": "\\brex\\b",
        "target_key": "Davide", "divisions": ["book 1"], "cert": "medium", "provenance": "prov-inference"}),
        encoding="utf-8")
    settings.RFM_CONFIG_DIR = cfg
    return cfg


@pytest.mark.req("REQ-ARR-05")
def test_rielaborazione_conserva_decisioni_stati_esito_e_coreferenza(versione, studioso, regole):
    assert apply_coreference_rule(versione, regole / "coref_rex.json") == 1
    a = Anomaly.objects.filter(version=versione).first()
    a.decision, a.decision_status, a.decided_by, a.reason = "accettare", "decisa", studioso, "verificato"
    a.save()
    m = Mention.objects.filter(segment__document__version=versione, surface="Galvanus").get()
    m.status = ReviewStatus.VALIDATED
    m.save()
    versione.outcome, versione.outcome_reason = "accettato", "decisione del comitato"
    versione.save()
    anomalie_prima = Anomaly.objects.filter(version=versione).count()
    menzioni_prima = Mention.objects.filter(segment__document__version=versione).count()

    r = rielabora_versione(versione, completa=True)

    versione.refresh_from_db()
    assert r["prima"]["menzioni"] == menzioni_prima and r["dopo"]["menzioni"] == menzioni_prima
    assert r["coreferenza"] == {"coref_rex.json": 1} and r["stati_ripristinati"] == 1
    assert r["connettore"] == "textor 0.3.0"
    a.refresh_from_db()
    assert (a.decision, a.decided_by, a.reason, a.active) == ("accettare", studioso, "verificato", True)
    assert Anomaly.objects.filter(version=versione).count() == anomalie_prima
    nuova = Mention.objects.filter(segment__document__version=versione, surface="Galvanus").get()
    assert nuova.pk != m.pk and nuova.status == ReviewStatus.VALIDATED
    assert Mention.objects.filter(segment__document__version=versione, resp="rfm.coref.rex v0.1").count() == 1
    assert versione.outcome == "accettato"
    assert versione.meta["rielaborata_il"] == r["quando"] and versione.meta["rielaborazioni"] == [r]
    assert versione.runs.filter(trigger=ValidationRun.Trigger.REPROCESS).count() == 1
    # una seconda rielaborazione si aggiunge alla storia
    rielabora_versione(versione, completa=True)
    versione.refresh_from_db()
    assert len(versione.meta["rielaborazioni"]) == 2


@pytest.mark.req("REQ-ARR-05")
def test_rielaborazione_applica_la_lettura_nuova(versione, settings, tmp_path):
    """Con una mappatura diversa la versione cambia contenuto: qui i luoghi non si leggono più."""
    cfg = tmp_path / "config2"
    shutil.copytree(settings.RFM_CONFIG_DIR, cfg)
    t = json.loads((cfg / "textor.json").read_text(encoding="utf-8"))
    t["mentions"].pop("placeName")
    (cfg / "textor.json").write_text(json.dumps(t), encoding="utf-8")
    from rfm import plugins
    info = plugins.get("connector", "textor")
    from rfm.connectors.textor import TextorConnector
    originale = info.factory
    info.factory = lambda: TextorConnector(cfg / "textor.json")
    try:
        r = rielabora_versione(versione, completa=True)
    finally:
        info.factory = originale
    assert r["dopo"]["menzioni"] == r["prima"]["menzioni"] - 2           # Luceriam, Fogia
    assert not Mention.objects.filter(segment__document__version=versione, entity__kind="place").exists()


@pytest.mark.req("REQ-ARR-05")
def test_comando(versione, capsys):
    call_command("rielabora_versione", str(versione.pk))
    assert f"cronaca-prova v{versione.pk} (textor 0.3.0): documenti 2 → 2 (0 rifatti, 2 uguali)" in capsys.readouterr().out
    call_command("rielabora_versione", str(versione.pk), "--completa")
    assert "(2 rifatti, 0 uguali)" in capsys.readouterr().out
    call_command("rielabora_versione", "--fonte", "cronaca-prova")
    call_command("rielabora_versione", "--tutte")
    with pytest.raises(CommandError, match="indicare"):
        call_command("rielabora_versione")
    with pytest.raises(CommandError, match="nessuna"):
        call_command("rielabora_versione", "--fonte", "inesistente")
