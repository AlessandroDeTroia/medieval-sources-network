"""Accesso dall'interfaccia e accesso riservato per le installazioni di prova (REQ-NF-10).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import re

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.test import Client


@pytest.fixture
def client():
    cache.clear()                                   # i tentativi di accesso si contano nella cache
    return Client(HTTP_HOST="localhost", enforce_csrf_checks=True)


@pytest.fixture
def tester(db):
    return get_user_model().objects.create_user("tester", password="parola-lunga-di-prova")


def _csrf(client):
    r = client.get("/api/sessione/")
    return r, r.cookies["csrftoken"].value


def _accedi(client, utente, password, token):
    return client.post("/api/sessione/accedi/", {"utente": utente, "password": password},
                       content_type="application/json", HTTP_X_CSRFTOKEN=token)


@pytest.mark.req("REQ-NF-10")
def test_portale_aperto_per_impostazione(client, db, settings):
    settings.ACCESSO_RISERVATO = False
    assert client.get("/api/fonti/").status_code == 200
    r, _ = _csrf(client)
    assert r.json() == {"autenticato": False, "utente": None, "amministratore": False, "accesso_riservato": False,
                        "sezioni_pubbliche": []}


@pytest.mark.req("REQ-NF-10")
def test_accesso_riservato_blocca_l_api_ma_non_salute_e_sessione(client, db, settings):
    settings.ACCESSO_RISERVATO = True
    for path in ("/api/fonti/", "/api/esplora/", "/api/reti/", "/api/schede/"):
        r = client.get(path)
        assert r.status_code == 401 and r.json()["accesso_riservato"] is True, path
    for path in ("/api/salute/", "/api/progetto/", "/api/sessione/"):
        assert client.get(path).status_code == 200, path
    assert client.get("/admin/login/").status_code == 200           # l'amministrazione ha la sua pagina


@pytest.mark.req("REQ-NF-10")
def test_accesso_e_uscita(client, tester, settings):
    settings.ACCESSO_RISERVATO = True
    _, token = _csrf(client)
    r = _accedi(client, "tester", "sbagliata", token)
    assert r.status_code == 400 and "non corretti" in r.json()["errore"]
    assert client.get("/api/fonti/").status_code == 401
    r = _accedi(client, "tester", "parola-lunga-di-prova", token)
    assert r.status_code == 200 and r.json()["autenticato"] and r.json()["utente"] == "tester"
    assert r.json()["amministratore"] is False
    assert client.get("/api/fonti/").status_code == 200
    token = client.cookies["csrftoken"].value                       # il token cambia all'accesso
    r = client.post("/api/sessione/esci/", HTTP_X_CSRFTOKEN=token)
    assert r.status_code == 200 and r.json()["autenticato"] is False
    assert client.get("/api/fonti/").status_code == 401


@pytest.mark.req("REQ-NF-10")
def test_accesso_senza_token_csrf_rifiutato(client, tester):
    client.get("/api/sessione/")
    r = client.post("/api/sessione/accedi/", {"utente": "tester", "password": "parola-lunga-di-prova"},
                    content_type="application/json")
    assert r.status_code == 403


@pytest.mark.req("REQ-NF-10")
def test_account_disattivato_non_entra(client, tester):
    tester.is_active = False
    tester.save()
    _, token = _csrf(client)
    assert _accedi(client, "tester", "parola-lunga-di-prova", token).status_code == 400


@pytest.mark.req("REQ-NF-10")
def test_tentativi_di_accesso_limitati(client, tester, monkeypatch):
    from config.accesso import TentativiDiAccesso
    monkeypatch.setattr(TentativiDiAccesso, "THROTTLE_RATES", {"accesso": "3/min"})
    _, token = _csrf(client)
    codici = [_accedi(client, "tester", "sbagliata", token).status_code for _ in range(4)]
    assert codici == [400, 400, 400, 429]
    assert _accedi(client, "tester", "parola-lunga-di-prova", token).status_code == 429


@pytest.mark.req("REQ-NF-10")
def test_crea_tester(db, capsys):
    call_command("crea_tester", "mario", "--email", "mario@example.org")
    out = capsys.readouterr().out
    password = re.search(r"Password \(si vede solo ora\): (\S+)", out).group(1)
    user = get_user_model().objects.get(username="mario")
    assert user.check_password(password) and not user.is_staff and user.email == "mario@example.org"
    call_command("crea_tester", "mario")                            # nuova password, stesso account
    nuova = re.search(r": (\S+)$", capsys.readouterr().out.strip()).group(1)
    user.refresh_from_db()
    assert nuova != password and user.check_password(nuova)
    assert get_user_model().objects.filter(username="mario").count() == 1


@pytest.mark.req("REQ-NF-10")
def test_tentativi_contati_per_indirizzo_dietro_il_proxy(client, tester, monkeypatch):
    """Dietro l'nginx dell'interfaccia (un proxy) l'indirizzo è l'ultimo di X-Forwarded-For."""
    from config.accesso import TentativiDiAccesso
    monkeypatch.setattr(TentativiDiAccesso, "THROTTLE_RATES", {"accesso": "2/min"})
    _, token = _csrf(client)

    def prova(ip):
        return client.post("/api/sessione/accedi/", {"utente": "tester", "password": "no"},
                           content_type="application/json", HTTP_X_CSRFTOKEN=token, HTTP_X_FORWARDED_FOR=ip).status_code

    assert [prova("203.0.113.7") for _ in range(3)] == [400, 400, 429]
    assert prova("198.51.100.9") == 400                             # un altro indirizzo non è bloccato
