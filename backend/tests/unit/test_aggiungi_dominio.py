"""Aggiungere un nome di dominio al portale installato: Caddy, .env, riavvio e verifica (REQ-NF-11).

I comandi del server (caddy, systemctl, docker, curl, getent) sono sostituiti da finti che registrano le chiamate.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "aggiungi_dominio.sh"
CADDY = """# portale
network.genscapitanatae.it {
    reverse_proxy localhost:8080
}

altro.example.org {
    respond "altro"
}
"""
ENV = "DJANGO_SECRET_KEY=segreta\nDJANGO_ALLOWED_HOSTS=network.genscapitanatae.it,web\n" \
      "DJANGO_CSRF_TRUSTED_ORIGINS=https://network.genscapitanatae.it\n"


@pytest.fixture
def server(tmp_path):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    log = tmp_path / "chiamate.log"
    finti = {
        "caddy": 'echo "caddy $*" >> "$LOG"; grep -q ROTTO "$3" && { echo "errore di sintassi"; exit 1; }; exit 0',
        "systemctl": 'echo "systemctl $*" >> "$LOG"',
        "docker": 'echo "docker $* in $(pwd)" >> "$LOG"',
        "curl": 'echo "curl $*" >> "$LOG"; printf "${CODICE:-200}"',
        "getent": 'case "$2" in *.cesura.info|*.example.org) echo "80.211.93.156   $2" ;; *) exit 2 ;; esac',
        "sleep": "true",
    }
    for nome, corpo in finti.items():
        f = bin_ / nome
        f.write_text(f"#!/usr/bin/env bash\n{corpo}\n")
        f.chmod(0o755)
    (tmp_path / "Caddyfile").write_text(CADDY)
    (tmp_path / ".env").write_text(ENV)

    def lancia(*argomenti, **ambiente):
        env = {**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "LOG": str(log), **ambiente}
        r = subprocess.run(["bash", str(SCRIPT), *argomenti, "--caddyfile", str(tmp_path / "Caddyfile"),
                            "--env", str(tmp_path / ".env")], capture_output=True, text=True, env=env, cwd=tmp_path)
        return r
    lancia.dir, lancia.log = tmp_path, log
    return lancia


@pytest.mark.req("REQ-NF-11")
def test_aggiunge_il_nome_a_caddy_e_a_django(server):
    r = server("Network.Cesura.info")
    assert r.returncode == 0, r.stderr
    caddy = (server.dir / "Caddyfile").read_text()
    assert "network.genscapitanatae.it, network.cesura.info {" in caddy and "altro.example.org {" in caddy
    env = (server.dir / ".env").read_text()
    assert "DJANGO_ALLOWED_HOSTS=network.genscapitanatae.it,web,network.cesura.info" in env
    assert "DJANGO_CSRF_TRUSTED_ORIGINS=https://network.genscapitanatae.it,https://network.cesura.info" in env
    assert "DJANGO_SECRET_KEY=segreta" in env
    chiamate = server.log.read_text()
    assert "systemctl reload caddy" in chiamate and "docker compose up -d" in chiamate
    assert "curl -s -o /dev/null -w %{http_code} https://network.cesura.info/" in chiamate
    assert "Fatto: https://network.cesura.info risponde (200)" in r.stdout
    assert len(list(server.dir.glob("Caddyfile.bak-*"))) == 1 and len(list(server.dir.glob(".env.bak-*"))) == 1
    # di nuovo: nulla cambia, niente riavvii né copie in più
    server.log.write_text("")
    r = server("network.cesura.info")
    assert r.returncode == 0 and "c'è già" in r.stdout and "contiene già" in r.stdout
    assert "reload" not in server.log.read_text() and "docker" not in server.log.read_text()
    assert len(list(server.dir.glob(".env.bak-*"))) == 1 and (server.dir / "Caddyfile").read_text() == caddy


@pytest.mark.req("REQ-NF-11")
def test_errori_e_prudenza(server):
    assert server().returncode == 2
    r = server("https://network.cesura.info")
    assert r.returncode == 2 and "non è un nome di dominio valido" in r.stderr
    r = server("nessuno.invalid")
    assert r.returncode == 1 and "non risolve" in r.stderr
    assert server("--boh", "x.cesura.info").returncode == 2
    assert "Uso" in server("--help").stdout
    # Caddy rifiuta: si rimette la copia e .env non si tocca
    (server.dir / "Caddyfile").write_text(CADDY + "\nROTTO\n")
    r = server("rotto.cesura.info")
    assert r.returncode == 1 and "ho rimesso la copia" in r.stderr
    assert "rotto.cesura.info" not in (server.dir / "Caddyfile").read_text()
    assert (server.dir / ".env").read_text() == ENV
    # nessun blocco con reverse_proxy: si dice di farlo a mano
    (server.dir / "Caddyfile").write_text('solo.example.org {\n    respond "x"\n}\n')
    r = server("nuovo.cesura.info")
    assert r.returncode == 1 and "aggiungi il nome a mano" in r.stderr
    # file mancante
    (server.dir / "Caddyfile").unlink()
    assert "Non trovo" in server("nuovo.cesura.info").stderr


@pytest.mark.req("REQ-NF-11")
def test_senza_riavvio_verifica_che_non_risponde_e_variabili_assenti(server):
    (server.dir / ".env").write_text("DJANGO_SECRET_KEY=segreta\n")
    r = server("nuovo.cesura.info", "--senza-riavvio", CODICE="502")
    assert r.returncode == 1 and "non risponde ancora (ultimo codice: 502)" in r.stderr
    env = (server.dir / ".env").read_text()
    assert "DJANGO_ALLOWED_HOSTS=nuovo.cesura.info" in env and "DJANGO_CSRF_TRUSTED_ORIGINS=https://nuovo.cesura.info" in env
    assert "docker" not in server.log.read_text()
    r = server("terzo.cesura.info", "--senza-riavvio", "--senza-verifica")
    assert r.returncode == 0 and r.stdout.rstrip().endswith("Fatto.")
