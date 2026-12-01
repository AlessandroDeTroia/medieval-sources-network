"""Verifiche delle reti calcolate: robustezza, modello nullo, API e comando."""
import pytest
from django.core.management import call_command

from apps.networks.checks import null_check, robustness, verify
from apps.networks.models import NetworkCheck, NetworkSpec
from apps.networks.services import collect_units, compute


@pytest.fixture
def rete(versione):
    return compute(NetworkSpec.objects.create(name="Persone", kinds=["person"]), [versione.pk])


@pytest.mark.req("REQ-VAL-51", "REQ-RET-07")
def test_robustezza_confronta_varianti_e_sezioni(rete):
    r = robustness(rete).result
    varianti = [v["variante"] for v in r["varianti"]]
    assert varianti == ["unità paragrafo invece di frase"]       # nessuna menzione inferita nella fixture
    assert [s["sezione"] for s in r["senza_una_sezione"]] == ["book 1", "book 2"]
    assert r["sezione_piu_influente"] in {"book 1", "book 2"}
    assert "Borgatti, Carley e Krackhardt 2006" in r["riferimenti"]


@pytest.mark.req("REQ-VAL-51", "REQ-ARR-03")
def test_robustezza_con_inferenze(versione, tmp_path):
    import json
    from apps.sources.enrichment import apply_coreference_rule
    regola = tmp_path / "r.json"
    regola.write_text(json.dumps({"module": "t", "version": "1", "pattern": r"\b(cum|dixit)\b",
                                  "target_key": "Galvano Lancia", "divisions": ["book 1", "book 2"],
                                  "cert": "low", "provenance": "prov-inference"}))
    apply_coreference_rule(versione, regola)
    run = compute(NetworkSpec.objects.create(name="Con", kinds=["person"], include_inferred=True), [versione.pk])
    assert robustness(run).result["varianti"][0]["variante"] == "senza le menzioni inferite"


@pytest.mark.req("REQ-VAL-51")
def test_modello_nullo_sulla_rete_importata(rete):
    c = null_check(rete, samples=20, seed=1)
    assert c.kind == NetworkCheck.Kind.NULL_MODEL and c.params == {"campioni": 20, "seme": 1}
    nodi = {str(n[0]) for n in rete.nodes}
    assert set(c.result["per_nodo"]) == nodi
    assert c.result["unita"] == len(collect_units([rete.versions.get()], ["person"]).units)


@pytest.mark.req("REQ-VAL-51")
def test_una_sola_verifica_per_tipo_e_sezione_senza_unita(rete):
    verify(rete, samples=10)
    verify(rete, samples=10)
    assert sorted(rete.checks.values_list("kind", flat=True)) == ["modello nullo", "robustezza"]
    u = collect_units([rete.versions.get()], ["person"])
    assert u.without_section("book 1").section and not u.without_section("book 1").without_section("book 2").units
    assert str(rete.checks.first()).endswith(f"rete {rete.pk}")


@pytest.mark.req("REQ-VAL-51", "REQ-NF-04", "REQ-ESP-02")
def test_api_verifica_e_dettaglio(anonimo, client_studioso, rete):
    url = f"/api/reti/{rete.pk}/verifica/"
    assert anonimo.post(url, {"campioni": 10}, format="json").status_code in (401, 403)
    assert client_studioso.post(url, {"campioni": 5}, format="json").status_code == 400
    r = client_studioso.post(url, {"campioni": 10}, format="json")
    assert r.status_code == 202 and len(r.json()["verifiche"]) == 2
    checks = anonimo.get(f"/api/reti/{rete.pk}/").json()["checks"]
    assert {c["kind"] for c in checks} == {"robustezza", "modello nullo"}


@pytest.mark.req("REQ-VAL-51")
def test_comando_verifica_rete(rete):
    import io
    buf = io.StringIO()
    call_command("verifica_rete", str(rete.pk), "--campioni", "10", "--seme", "3", stdout=buf)
    out = buf.getvalue()
    assert "modularità" in out and "sezioni confrontate" in out
    assert rete.checks.get(kind="modello nullo").params["seme"] == 3


@pytest.mark.req("REQ-VAL-51", "REQ-RET-01", "REQ-ANA-09")
def test_unita_documento_e_una_fonte_alla_volta(versione, fonte, tmp_path, settings):
    from apps.sources.models import Source
    from apps.sources.services import import_version
    from tests.conftest import FIXTURES
    copia = tmp_path / "seconda.xml"
    copia.write_text((FIXTURES / "textor_minimo.xml").read_text(encoding="utf-8") + "\n<!-- seconda -->\n", encoding="utf-8")
    altra = Source.objects.create(slug="seconda", title="Seconda cronaca", portal="Textor", connector="textor",
                                  kind=Source.Kind.NARRATIVA)
    seconda = import_version(altra, copia)
    run = compute(NetworkSpec.objects.create(name="Atti", kinds=["person"], unit="document"), [versione.pk, seconda.pk])
    r = robustness(run).result
    assert r["varianti"][-1]["variante"] == "unità paragrafo invece di documento"
    assert r["tolta"] == "fonte" and r["fonti"] == 2
    assert {s["sezione"] for s in r["senza_una_sezione"]} == {"Cronaca di prova stato del 2026-12-01", "Seconda cronaca stato del 2026-12-01"}


@pytest.mark.req("REQ-VAL-51")
def test_troppe_sezioni_nessun_confronto_sezione_per_sezione(rete, monkeypatch):
    import apps.networks.checks as checks
    monkeypatch.setattr(checks, "MAX_SECTIONS", 1)
    r = robustness(rete).result
    assert r["senza_una_sezione"] == [] and r["sezioni"] == 2 and r["sezione_piu_influente"] is None
