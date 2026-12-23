"""Copia notturna fuori dal server (REQ-NF-18): cosa si carica, cosa si toglie, cosa succede se qualcosa va storto.

docker, rclone e crontab sono sostituiti da finti; «Drive» è una cartella. La copia e il ripristino veri si provano
in scripts/prova_installazione.sh.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import os
import re
import subprocess
from datetime import date, timedelta
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "copia_notturna.sh"
FINTI = {
    "docker": """case "$*" in
  *pg_dump*) [ -z "$GUASTO_DB" ] || exit 1; echo contenuto ;;
  *pg_restore*) grep -q contenuto ;;
  *"find ."*) echo "${ORIGINALI:-uno.xml 10}" ;;
  *"tar -czf"*) echo originali | gzip ;;
esac""",
    "rclone": """a="${@: -1}"; f="$DRIVE/${a#*:}"
case "$1" in
  listremotes) echo "msn-drive:" ;;
  copyto) [ -z "$GUASTO_DRIVE" ] || exit 1; cp "$2" "$f" ;;
  lsf) ls "$DRIVE" ;;
  deletefile) rm "$f" ;;
  config) [ "$2" != show ] || printf 'token = {}\\nroot_folder_id = abc\\n' ;;
esac""",
    "crontab": """if [ "$1" = -l ]; then cat "$CRON" 2>/dev/null; else cat > "$CRON"; fi""",
}


@pytest.fixture
def server(tmp_path):
    (tmp_path / "bin").mkdir()
    (tmp_path / "drive").mkdir()
    for nome, corpo in FINTI.items():
        f = tmp_path / "bin" / nome
        f.write_text(f"#!/usr/bin/env bash\n{corpo}\n")
        f.chmod(0o755)

    def lancia(*argomenti, **ambiente):
        env = {**os.environ, "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}", "DRIVE": str(tmp_path / "drive"),
               "CRON": str(tmp_path / "cron"), "MSN_COPIA_LOCALE": str(tmp_path / "copie"), **ambiente}
        return subprocess.run(["bash", str(SCRIPT), *argomenti], capture_output=True, text=True, env=env,
                              input=ambiente.get("INGRESSO", ""))
    lancia.dir = tmp_path
    lancia.drive = lambda: sorted(f.name for f in (tmp_path / "drive").iterdir())
    return lancia


@pytest.mark.req("REQ-NF-18")
def test_carica_la_base_e_gli_originali_solo_se_cambiati(server):
    r = server()
    assert r.returncode == 0 and "COPIA RIUSCITA" in r.stdout, r.stderr
    db, originali = server.drive()
    assert re.fullmatch(r"msn-db-\d{4}-\d\d-\d\d-\d{4}\.dump", db)
    assert re.fullmatch(r"msn-originali-.*-[0-9a-f]{12}\.tar\.gz", originali)
    assert (server.dir / "copie" / db).stat().st_mode & 0o077 == 0      # contiene gli account: solo per il proprietario
    assert "senza novità" in server().stdout
    server(ORIGINALI="due.xml 20")
    assert len([n for n in server.drive() if n.startswith("msn-originali-")]) == 2


@pytest.mark.req("REQ-NF-18")
def test_restano_quattordici_giorni_e_la_prima_del_mese(server):
    oggi = date(2026, 12, 23)
    nomi = [f"msn-db-{oggi - timedelta(days=i)}-0045.dump" for i in range(500)] + ["altro.txt", "msn-db-vecchia.dump"]
    r = server("da-togliere", INGRESSO="\n".join(nomi) + "\n")
    restano = sorted(set(nomi) - set(r.stdout.split()))
    attese = {f"msn-db-{oggi - timedelta(days=i)}-0045.dump" for i in range(14)}
    attese |= {f"msn-db-2026-{m:02}-01-0045.dump" for m in range(1, 13)}
    assert set(restano) == attese | {"altro.txt", "msn-db-vecchia.dump"}       # i file di altri non si toccano


@pytest.mark.req("REQ-NF-18")
@pytest.mark.parametrize("guasto", ["GUASTO_DB", "GUASTO_DRIVE"])
def test_se_la_copia_fallisce_non_si_toglie_nulla(server, guasto):
    vecchie = [f"msn-db-2020-01-{g:02}-0045.dump" for g in range(1, 29)]
    for n in vecchie:
        (server.dir / "drive" / n).touch()
    r = server(**{guasto: "1"})
    assert r.returncode != 0 and "COPIA NON RIUSCITA" in r.stderr
    assert server.drive() == vecchie and not list((server.dir / "copie").glob("*.parziale"))


@pytest.mark.req("REQ-NF-18")
def test_configura_attiva_cron_una_volta_sola(server):
    (server.dir / "cron").write_text("0 5 * * * altro-lavoro\n")
    for _ in range(2):
        r = server("configura")
        assert r.returncode == 0, r.stderr
    righe = (server.dir / "cron").read_text().splitlines()
    assert righe[0] == "0 5 * * * altro-lavoro" and len(righe) == 2
    assert righe[1].startswith("45 0 * * * ") and "copia_notturna.sh" in righe[1]
