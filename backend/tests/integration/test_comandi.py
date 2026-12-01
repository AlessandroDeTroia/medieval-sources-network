"""Comandi di gestione: importazione, coreferenza, calcolo delle reti, esportazione dimostrativa."""
import json

import pytest
from django.core.management import call_command

from apps.networks.models import NetworkRun, NetworkSpec
from apps.sources.models import SourceVersion


@pytest.mark.req("REQ-CON-01", "REQ-MOD-07")
def test_importa_fonte(db, fixture_path, capsys):
    call_command("importa_fonte", "cronaca", str(fixture_path), "--titolo", "Cronaca", "--corpus", "comuni")
    v = SourceVersion.objects.get()
    assert v.source.title == "Cronaca" and v.source.corpora.get().slug == "comuni"
    assert "esito" in capsys.readouterr().out


@pytest.mark.req("REQ-ARR-10", "REQ-RET-01", "REQ-RET-05")
def test_coreferenza_e_reti_da_riga_di_comando(versione, settings, tmp_path, capsys):
    regola = tmp_path / "regola.json"
    regola.write_text(json.dumps({"module": "t", "version": "1", "pattern": r"\b(cum)\b",
                                  "target_key": "Manfredi di Svevia", "divisions": ["book 1"],
                                  "cert": "low", "provenance": "prov-inference"}))
    settings.RFM_CONFIG_DIR = tmp_path
    call_command("applica_coreferenza", str(versione.pk), "regola.json")
    call_command("calcola_rete", "Con inferenze", str(versione.pk), "--inferenze", "--unita", "paragraph",
                 "--tipi", "person", "place")
    spec = NetworkSpec.objects.get()
    assert (spec.include_inferred, spec.unit, spec.kinds) == (True, "paragraph", ["person", "place"])
    call_command("calcola_rete", "Con inferenze", str(versione.pk))          # parametri diversi: si avvisa
    out = capsys.readouterr()
    assert "1 menzioni inferite" in out.out and "esiste già" in out.err
    assert NetworkRun.objects.count() == 2


@pytest.mark.req("REQ-ESP-05")
def test_esportazione_per_la_versione_dimostrativa(versione, settings, tmp_path):
    from apps.networks.services import compute
    compute(NetworkSpec.objects.create(name="Persone", kinds=["person"]), [versione.pk])
    settings.REST_FRAMEWORK = {**settings.REST_FRAMEWORK, "PAGE_SIZE": 2}     # più pagine da unire
    call_command("esporta_demo", str(tmp_path / "demo"))
    files = {p.name for p in (tmp_path / "demo").iterdir()}
    assert {"progetto.json", "entita.json", "menzioni.json", f"testo-{versione.pk}.json", "reti.json"} <= files
    entita = json.loads((tmp_path / "demo" / "entita.json").read_text())
    assert isinstance(entita, list) and len(entita) == 8
    menzioni = json.loads((tmp_path / "demo" / "menzioni.json").read_text())
    alessandro = next(e["id"] for e in entita if e["label"] == "Alessandro IV papa")
    assert len(menzioni[str(alessandro)]) == 2                    # comprese quelle di Rinaldo, ricondotto
