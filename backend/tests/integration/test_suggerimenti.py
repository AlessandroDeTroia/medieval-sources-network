"""Suggerimenti di chi consulta il portale: invio aperto a tutti con la prova antispam, lettura agli amministratori (REQ-UI-67).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest
from django.core.cache import cache
from django.test import Client

from apps.feedback import antispam
from apps.feedback.models import TESTO_MAX, Suggerimento
from apps.notifications.models import Notifica

BASE = "/api/suggerimenti/"
DATI = {"nome": "Ada", "cognome": "Prova", "email": "ada@example.org", "istituto": "Università di prova",
        "testo": "Nella scheda di Manfredi manca una fonte.\nGrazie."}


@pytest.fixture(autouse=True)
def prove_facili(monkeypatch):
    monkeypatch.setattr(antispam, "MASSIMO", 50)
    cache.clear()                                   # prove usate e invii per indirizzo si contano nella cache
    yield
    cache.clear()


@pytest.fixture
def visitatore(db):
    c = Client(HTTP_HOST="localhost", enforce_csrf_checks=True)
    c.get("/api/sessione/")
    return c


def risolta(c) -> dict:
    p = c.get(BASE + "prova/").json()
    numero = next(n for n in range(p["massimo"]) if antispam.impronta(p["sale"], n) == p["impronta"])
    return {"gettone": p["gettone"], "numero": numero}


def invia(c, dati):
    return c.post(BASE + "invia/", dati, content_type="application/json", HTTP_X_CSRFTOKEN=c.cookies["csrftoken"].value)


@pytest.mark.req("REQ-UI-67")
@pytest.mark.parametrize("riservato", [False, True])
def test_chiunque_invia_e_gli_amministratori_ricevono_una_notifica_senza_dati_personali(visitatore, amministratore, studioso, settings, riservato):
    settings.ACCESSO_RISERVATO = riservato
    r = invia(visitatore, {**DATI, **risolta(visitatore)})
    assert r.status_code == 201 and r.json() == {"inviato": True}
    s = Suggerimento.objects.get()
    assert {k: getattr(s, k) for k in DATI} == DATI and s.letto_il is None
    n = Notifica.objects.get(tipo="suggerimento")
    assert n.destinatario == amministratore
    assert n.collegamento == f"/amministrazione?scheda=suggerimenti&riga=suggerimento-{s.pk}"
    assert not any(DATI[k] in n.titolo + n.testo for k in ("nome", "cognome", "email", "testo"))


@pytest.mark.req("REQ-UI-67")
def test_servono_nome_cognome_indirizzo_e_testo_l_istituto_no(visitatore):
    prova = risolta(visitatore)
    for sbagliati in ({"nome": " "}, {"cognome": ""}, {"email": "non-un-indirizzo"}, {"testo": ""}, {"testo": "x" * (TESTO_MAX + 1)}):
        r = invia(visitatore, {**DATI, **prova, **sbagliati})
        assert r.status_code == 400 and r.json()["codice"] == "dati" and list(r.json()["campi"]) == list(sbagliati)
    assert invia(visitatore, [1]).status_code == 400
    assert invia(visitatore, {**DATI, **prova, "istituto": "x" * 70_000}).status_code == 413
    # i dati sbagliati non hanno consumato la prova
    assert invia(visitatore, {**{k: v for k, v in DATI.items() if k != "istituto"}, **prova}).status_code == 201


@pytest.mark.req("REQ-UI-67")
def test_senza_la_prova_risolta_non_si_invia_e_ogni_prova_vale_una_volta(visitatore, monkeypatch):
    prova = risolta(visitatore)
    altra = risolta(visitatore)
    for falsa in ({}, {"gettone": prova["gettone"]}, {**prova, "numero": prova["numero"] + 1}, {**prova, "numero": str(prova["numero"])},
                  {**prova, "numero": True}, {**prova, "gettone": prova["gettone"] + "x"}, {**prova, "gettone": 3},
                  {**prova, "lasciare_vuoto": "https://example.org"}):
        cache.clear()                               # qui si prova la prova, non il limite per indirizzo
        r = invia(visitatore, {**DATI, **falsa})
        assert r.status_code == 400 and r.json()["codice"] == "prova", falsa
    assert invia(visitatore, {**DATI, **prova}).status_code == 201
    assert invia(visitatore, {**DATI, **prova}).status_code == 400
    monkeypatch.setattr(antispam, "VALE_SECONDI", -1)                 # scaduta
    assert invia(visitatore, {**DATI, **altra}).status_code == 400
    assert Suggerimento.objects.count() == 1


@pytest.mark.req("REQ-UI-67")
def test_senza_token_csrf_non_si_invia_e_gli_invii_sono_limitati(visitatore):
    assert visitatore.post(BASE + "invia/", {**DATI, **risolta(visitatore)}, content_type="application/json").status_code == 403
    stati = [invia(visitatore, DATI).status_code for _ in range(10)]
    assert stati == [400] * 9 + [429]                                # il primo, senza token, ha già contato


@pytest.mark.req("REQ-UI-67")
def test_li_leggono_segnano_e_cancellano_solo_gli_amministratori(visitatore, client_studioso, client_amministratore, amministratore, settings):
    invia(visitatore, {**DATI, **risolta(visitatore)})
    invia(visitatore, {**DATI, "nome": "Bice", **risolta(visitatore)})
    secondo, primo = Suggerimento.objects.all()
    uno = f"{BASE}ricevuti/{primo.pk}/"
    for riservato in (True, False):
        settings.ACCESSO_RISERVATO = riservato
        assert visitatore.get(BASE + "ricevuti/").status_code in (401, 403)
        assert client_studioso.get(BASE + "ricevuti/").status_code in (401, 403)
        assert client_studioso.delete(uno).status_code in (401, 403)
    r = client_amministratore.get(BASE + "ricevuti/").json()
    assert [x["nome"] for x in r["results"]] == ["Bice", "Ada"] and r["da_leggere"] == 2
    assert client_amministratore.patch(uno, {"letto": "sì"}, format="json").status_code == 400
    letto = client_amministratore.patch(uno, {"letto": True}, format="json").json()
    assert letto["letto_da"] == amministratore.username and letto["letto_il"]
    r = client_amministratore.get(BASE + "ricevuti/?da_leggere=1").json()
    assert [x["nome"] for x in r["results"]] == ["Bice"] and r["da_leggere"] == 1
    assert client_amministratore.patch(uno, {"letto": False}, format="json").json()["letto_il"] is None
    assert client_amministratore.delete(uno).status_code == 204
    assert Suggerimento.objects.get() == secondo
    assert Notifica.objects.get(tipo="suggerimento").chiave == f"suggerimento:{secondo.pk}"
