"""Distribuzione: la stessa configurazione Docker per tutte le fasi."""
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.req("REQ-NF-07")
def test_compose_definisce_tutti_i_servizi():
    compose = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
    servizi = compose["services"]
    assert set(servizi) == {"db", "valkey", "migrate", "web", "worker", "beat", "frontend"}
    # postgis/postgis su x86_64; su ARM si sceglie postgres:16 con MSN_DB_IMAGE (stessa versione principale)
    assert servizi["db"]["image"] == "${MSN_DB_IMAGE:-postgis/postgis:16-3.5}"
    # web, worker, beat e migrate usano la stessa immagine del backend, costruita una volta sola (da migrate)
    immagine = "${MSN_BACKEND_IMAGE:-${COMPOSE_PROJECT_NAME:-medieval-sources-network}-backend}"
    assert {servizi[s]["image"] for s in ("web", "worker", "beat", "migrate")} == {immagine}
    assert [s for s in servizi if "build" in servizi[s]] == ["migrate", "frontend"]
    # senza attestazione di provenienza: con BuildKit recente la costruzione resta ferma su «resolving provenance»
    assert servizi["migrate"]["build"] == {"context": "./backend", "provenance": False}
    assert servizi["frontend"]["build"] == {"context": "./frontend", "provenance": False}
    assert "--preload" in servizi["web"]["command"] and "--max-requests" in servizi["web"]["command"]
    for s in ("web", "worker", "beat"):
        assert servizi[s]["depends_on"]["migrate"]["condition"] == "service_completed_successfully"


@pytest.mark.req("REQ-NF-07", "REQ-NF-05")
def test_configurazione_di_esempio_senza_segreti_reali():
    env = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert "POSTGRES_PASSWORD=cambiami" in env and "DJANGO_DEBUG=False" in env
    for f in ("backend/Dockerfile", "frontend/Dockerfile"):
        assert "AGPL-3.0-or-later" in (ROOT / f).read_text(encoding="utf-8")


@pytest.mark.req("REQ-NF-07", "REQ-NF-08")
def test_interfaccia_attende_la_verifica_di_salute():
    servizi = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))["services"]
    assert "/api/salute/" in " ".join(servizi["web"]["healthcheck"]["test"])
    assert servizi["frontend"]["depends_on"]["web"]["condition"] == "service_healthy"
    nginx = (ROOT / "frontend" / "nginx.conf").read_text(encoding="utf-8")
    assert "X-Forwarded-Proto $msn_proto" in nginx          # il protocollo del proxy esterno arriva a Django


@pytest.mark.req("REQ-NF-07", "REQ-NF-09")
def test_prova_dell_installazione_nel_collaudo():
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    script = (ROOT / "scripts" / "prova_installazione.sh").read_text(encoding="utf-8")
    assert "bash scripts/prova_installazione.sh" in ci
    for passo in ("carica_dati_di_prova", "pg_dump", "pg_restore", "down -v", "esegui_controlli --solo-versioni"):
        assert passo in script
    assert "COMPOSE_PROJECT_NAME=msn-prova" in script                    # non tocca un'installazione esistente


@pytest.mark.req("REQ-NF-07", "REQ-NF-08")
def test_il_portale_non_si_include_in_pagine_di_altri_siti():
    """Protezione dal clickjacking: le pagine dell'interfaccia vietano l'inclusione in un frame."""
    nginx = (ROOT / "frontend" / "nginx.conf").read_text(encoding="utf-8")
    pagine = nginx[nginx.index("location / {"):]
    pagine = pagine[:pagine.index("}")]
    assert 'add_header X-Frame-Options "DENY" always;' in pagine
    assert "add_header Content-Security-Policy \"frame-ancestors 'none'\" always;" in pagine


@pytest.mark.req("REQ-NF-15")
def test_l_api_pubblica_non_puo_occupare_tutti_i_processi_del_portale():
    """Il tetto alle richieste contemporanee sta in nginx ed è sotto il numero predefinito di processi di gunicorn."""
    servizi = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))["services"]
    contemporanee = re.fullmatch(r"\$\{MSN_API_CONTEMPORANEE:-(\d+)\}",
                                 servizi["frontend"]["environment"]["MSN_API_CONTEMPORANEE"])
    processi = re.search(r"MSN_WEB_PROCESSI:-(\d+)", servizi["web"]["command"])
    assert 1 <= int(contemporanee[1]) < int(processi[1])
    nginx = (ROOT / "frontend" / "nginx.conf").read_text(encoding="utf-8")
    api = nginx[nginx.index("location ^~ /api/pubblica/ {"):nginx.index("location @msn_api_piena")]
    assert "limit_conn api_contemporanee ${MSN_API_CONTEMPORANEE};" in api and api.count("limit_req zone=") == 2
    # nginx scrive nel modello solo le variabili MSN_…: le sue ($host, $scheme…) restano com'erano
    dockerfile = (ROOT / "frontend" / "Dockerfile").read_text(encoding="utf-8")
    assert "NGINX_ENVSUBST_FILTER=^MSN_" in dockerfile and "/etc/nginx/templates/default.conf.template" in dockerfile


@pytest.mark.req("REQ-NF-21")
def test_registro_delle_richieste_senza_indirizzi_ip():
    nginx = (ROOT / "frontend" / "nginx.conf").read_text(encoding="utf-8")
    formato = re.search(r"log_format senza_indirizzi (.*?);\n", nginx, re.S).group(1)
    assert "$request" in formato and "$status" in formato
    for variabile in ("addr", "forwarded", "msn_indirizzo", "realip"):
        assert variabile not in formato
    assert re.findall(r"^\s*access_log (.*);", nginx, re.M) == ["/var/log/nginx/access.log senza_indirizzi"]
