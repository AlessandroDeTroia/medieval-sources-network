"""Configurazione comune dei collaudi.

- Marcatore ``req``: ogni test dichiara i requisiti che verifica, con gli identificativi del
  catalogo ``docs/requisiti.yml``. Un identificativo sconosciuto fa fallire la raccolta.
- I test in ``tests/unit`` ricevono il marcatore ``unit`` (nessun database), quelli in
  ``tests/integration`` il marcatore ``integration``.
- A fine esecuzione si scrive ``reports/tracciabilita-backend.json``: per ogni test i requisiti
  e l'esito. Lo legge ``scripts/tracciabilita.py`` per il rapporto requisiti → test.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

BACKEND = Path(__file__).resolve().parents[1]
CATALOGUE = BACKEND.parent / "docs" / "requisiti.yml"
REPORT = BACKEND / "reports" / "tracciabilita-backend.json"
FIXTURES = Path(__file__).parent / "fixtures"


def load_catalogue() -> dict[str, dict]:
    data = yaml.safe_load(CATALOGUE.read_text(encoding="utf-8"))
    return {r["id"]: {**r, "sezione": s["titolo"]} for s in data["sezioni"] for r in s["requisiti"]}


def pytest_configure(config):
    config.addinivalue_line("markers", "req(*ids): requisiti del catalogo verificati dal test")
    config.addinivalue_line("markers", "unit: test unitario, senza database")
    config.addinivalue_line("markers", "integration: test di integrazione, con database e API")
    config._msn_results = {}


def pytest_collection_modifyitems(config, items):
    known = load_catalogue()
    for item in items:
        kind = "unit" if "/unit/" in str(item.fspath) else "integration"
        item.add_marker(getattr(pytest.mark, kind))
        for mark in item.iter_markers("req"):
            unknown = [r for r in mark.args if r not in known]
            if unknown:
                raise pytest.UsageError(f"{item.nodeid}: requisiti non presenti nel catalogo: {', '.join(unknown)}")


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    results = item.config._msn_results
    reqs = sorted({r for m in item.iter_markers("req") for r in m.args})
    entry = results.setdefault(item.nodeid, {"requisiti": reqs, "esito": "passed",
                                             "tipo": "unit" if item.get_closest_marker("unit") else "integration"})
    if rep.failed:
        entry["esito"] = "failed"
    elif rep.skipped and entry["esito"] == "passed" and rep.when in ("setup", "call"):
        entry["esito"] = "skipped"


def pytest_sessionfinish(session, exitstatus):
    results = getattr(session.config, "_msn_results", None)
    if not results or session.config.option.collectonly:
        return
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(json.dumps({"suite": "backend", "test": results}, ensure_ascii=False, indent=1),
                      encoding="utf-8")


# ------------------------------------------------------------------ fixture comuni
@pytest.fixture
def fixture_path() -> Path:
    return FIXTURES / "textor_minimo.xml"


@pytest.fixture
def catalogue() -> dict[str, dict]:
    return load_catalogue()


@pytest.fixture(autouse=True)
def _schemi_senza_rete(monkeypatch):
    """I collaudi non scaricano schemi: uno schema remoto risulta «non verificabile», salvo test che lo forniscono."""
    import rfm.schema

    def offline(url, timeout=60):
        raise OSError("rete disattivata nei collaudi")
    monkeypatch.setattr(rfm.schema, "scarica", offline)
