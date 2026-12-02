"""Avvio sicuro in produzione: chiave segreta robusta obbligatoria, HTTPS configurabile, check --deploy pulito.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from django.core.exceptions import ImproperlyConfigured

from config.sicurezza import controllo_chiave, problemi_chiave, verifica_avvio

BACKEND = Path(__file__).resolve().parents[2]
FORTE = "k" * 20 + "QwErTy-12345_abcdefghijklmnopqrstuvwxyz"


@pytest.mark.req("REQ-NF-08")
@pytest.mark.parametrize("chiave, motivo", [
    ("", "vuota"),
    ("solo-per-sviluppo-locale-da-cambiare", "esempio"),
    ("cambiami-con-una-stringa-lunga-e-casuale", "esempio"),
    ("breve", "caratteri"),
    ("a" * 60, "caratteri diversi"),
    ("django-insecure-" + FORTE, "django-insecure"),
])
def test_chiavi_deboli_rifiutate(chiave, motivo):
    assert any(motivo in p for p in problemi_chiave(chiave))


@pytest.mark.req("REQ-NF-08")
def test_verifica_all_avvio():
    assert problemi_chiave(FORTE) == []
    verifica_avvio(SimpleNamespace(DEBUG=False, SECRET_KEY=FORTE))
    verifica_avvio(SimpleNamespace(DEBUG=True, SECRET_KEY="breve"))          # sviluppo: nessun blocco
    with pytest.raises(ImproperlyConfigured, match="secrets.token_urlsafe"):
        verifica_avvio(SimpleNamespace(DEBUG=False, SECRET_KEY="breve"))


@pytest.mark.req("REQ-NF-08")
def test_controllo_di_django(settings):
    settings.SECRET_KEY = "breve"
    assert {e.id for e in controllo_chiave()} == {"msn.E001"}          # breve e con pochi caratteri diversi
    settings.SECRET_KEY = FORTE
    assert controllo_chiave() == []


def _esegui(args, **env):
    base = {k: v for k, v in os.environ.items() if not k.startswith(("DJANGO_", "MSN_"))}
    return subprocess.run([sys.executable, *args], cwd=BACKEND, capture_output=True, text=True,
                          env={**base, "DJANGO_SETTINGS_MODULE": "config.settings", **env}, timeout=120)


@pytest.mark.req("REQ-NF-08")
def test_check_deploy_pulito_con_https_e_chiave_robusta():
    prod = dict(DJANGO_SECRET_KEY=FORTE, DJANGO_DEBUG="False", DJANGO_ALLOWED_HOSTS="fonti.example.org",
                MSN_HTTPS="True")
    # restano solo le due scelte che dipendono dal dominio (HSTS sui sottodomini, lista di precaricamento)
    r = _esegui(["manage.py", "check", "--deploy"], **prod)
    avvisi = {w for w in ("W004", "W005", "W008", "W009", "W012", "W016", "W021", "E001") if w in r.stdout + r.stderr}
    assert r.returncode == 0 and avvisi == {"W005", "W021"}, r.stdout + r.stderr
    r = _esegui(["manage.py", "check", "--deploy", "--fail-level", "WARNING"], **prod,
                MSN_HSTS_SOTTODOMINI="True", MSN_HSTS_PRELOAD="True")
    assert r.returncode == 0, r.stdout + r.stderr


@pytest.mark.req("REQ-NF-08")
def test_check_deploy_segnala_chiave_e_https_mancanti():
    r = _esegui(["manage.py", "check", "--deploy"], DJANGO_DEBUG="False")
    assert r.returncode != 0
    out = r.stdout + r.stderr
    assert "msn.E001" in out and "security.W008" in out and "security.W004" in out


@pytest.mark.req("REQ-NF-08")
def test_gunicorn_non_parte_con_la_chiave_di_esempio():
    codice = "import config.wsgi"
    r = _esegui(["-c", codice], DJANGO_DEBUG="False", DJANGO_SECRET_KEY="cambiami-con-una-stringa-lunga-e-casuale")
    assert r.returncode != 0 and "Avvio in produzione rifiutato" in r.stderr
    assert _esegui(["-c", codice], DJANGO_DEBUG="False", DJANGO_SECRET_KEY=FORTE).returncode == 0
