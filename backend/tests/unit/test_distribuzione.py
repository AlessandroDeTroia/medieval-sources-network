"""Distribuzione: la stessa configurazione Docker per tutte le fasi."""
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.req("REQ-NF-07")
def test_compose_definisce_tutti_i_servizi():
    compose = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
    servizi = compose["services"]
    assert set(servizi) == {"db", "valkey", "migrate", "web", "worker", "beat", "frontend"}
    assert servizi["db"]["image"].startswith("postgis/postgis:")
    # web, worker, beat e migrate usano la stessa immagine del backend
    assert {servizi[s]["build"] for s in ("web", "worker", "beat", "migrate")} == {"./backend"}
    for s in ("web", "worker", "beat"):
        assert servizi[s]["depends_on"]["migrate"]["condition"] == "service_completed_successfully"


@pytest.mark.req("REQ-NF-07", "REQ-NF-05")
def test_configurazione_di_esempio_senza_segreti_reali():
    env = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert "POSTGRES_PASSWORD=cambiami" in env and "DJANGO_DEBUG=False" in env
    for f in ("backend/Dockerfile", "frontend/Dockerfile"):
        assert "AGPL-3.0-or-later" in (ROOT / f).read_text(encoding="utf-8")
