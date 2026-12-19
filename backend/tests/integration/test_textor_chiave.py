"""La chiave di Textor cifrata nel database, gestita solo dagli amministratori, mai mostrata (REQ-CON-12).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import io
import json
import urllib.error

import pytest
from cryptography.fernet import Fernet
from django.contrib import admin
from django.utils import timezone

from apps.sources import chiavi, textor_proposte
from apps.sources.models import ChiaveServizio

CHIAVE = "txp_4b7e1c9d2a6f8e03b5c1d7a9e2f4f3a9"
URL = "/api/textor/chiave/"


class Finta:
    """Al posto della rete: registra le richieste e risponde come Textor."""

    def __init__(self, codice=200, corpo=None, errore=None):
        self.codice, self.corpo, self.errore, self.richieste = codice, corpo, errore, []

    def __call__(self, req, timeout=None):
        self.richieste.append(req)
        if self.errore:
            raise self.errore
        dati = json.dumps(self.corpo if self.corpo is not None else []).encode()
        if self.codice >= 400:
            raise urllib.error.HTTPError(req.full_url, self.codice, "", {}, io.BytesIO(dati))
        r = io.BytesIO(dati)
        r.status = self.codice
        return r


@pytest.fixture
def rete(monkeypatch):
    def installa(**kw):
        finta = Finta(**kw)
        monkeypatch.setattr(textor_proposte, "_apri", finta)
        return finta
    return installa


def senza_chiave_in(risposta):
    testo = json.dumps(risposta.json()) if hasattr(risposta, "json") else json.dumps(risposta, default=str)
    return CHIAVE not in testo and CHIAVE[4:] not in testo and CHIAVE[-12:] not in testo


@pytest.mark.req("REQ-CON-12")
def test_solo_gli_amministratori_vedono_e_cambiano_la_chiave(client, client_studioso, client_amministratore):
    for c in (client, client_studioso):
        assert c.get(URL).status_code in (401, 403)
        assert c.post(URL, {"chiave": CHIAVE}, format="json").status_code in (401, 403)
        assert c.delete(URL).status_code in (401, 403)
        assert c.post(URL + "verifica/").status_code in (401, 403)
    assert not ChiaveServizio.objects.exists()
    r = client_amministratore.get(URL)
    assert r.status_code == 200
    assert r.json() == {"servizio": "textor", "cifratura": "derivata", "configurata": False}


@pytest.mark.req("REQ-CON-12")
def test_la_chiave_si_salva_cifrata_e_non_si_rilegge(client_amministratore, amministratore):
    r = client_amministratore.post(URL, {"chiave": f"  Bearer {CHIAVE}\n"}, format="json")
    assert r.status_code == 200, r.json()
    assert r.json()["configurata"] and r.json()["leggibile"]
    assert r.json()["indizio"] == "txp_…f3a9"
    assert r.json()["salvata_da"] == amministratore.get_username()
    assert r.json()["avvisi"] == []
    assert senza_chiave_in(r)
    assert senza_chiave_in(client_amministratore.get(URL))
    riga = ChiaveServizio.objects.get()
    assert CHIAVE.encode() not in bytes(riga.cifrata)                         # nel database solo il cifrato
    assert CHIAVE not in repr(riga) and CHIAVE not in str(riga)
    assert chiavi.leggi("textor") == CHIAVE                                   # solo per inviarla a Textor
    assert ChiaveServizio not in admin.site._registry                         # né nell'amministrazione di Django

    r = client_amministratore.post(URL, {"chiave": "chiave-di-altro-tipo-1234"}, format="json")
    assert r.json()["indizio"] == "…1234"
    assert "txp_" in r.json()["avvisi"][0]
    assert ChiaveServizio.objects.count() == 1                                # sostituita, non aggiunta
    for sbagliata, motivo in (("", "vuota"), ("txp_ con spazi dentro", "spazi"), ("txp_àèìòù12345", "spazi"), ("txp_1", "lunga")):
        r = client_amministratore.post(URL, {"chiave": sbagliata}, format="json")
        assert r.status_code == 400 and motivo in r.json()["detail"], sbagliata
    assert client_amministratore.post(URL, {}, format="json").status_code == 400
    assert chiavi.leggi("textor") == "chiave-di-altro-tipo-1234"              # gli errori non toccano la chiave salvata

    r = client_amministratore.delete(URL)
    assert r.json()["configurata"] is False
    assert not ChiaveServizio.objects.exists() and chiavi.leggi("textor") is None


@pytest.mark.req("REQ-CON-12")
def test_la_verifica_spiega_401_e_403_con_le_parole_di_textor(client_amministratore, rete, settings):
    settings.MSN_TEXTOR_API = "https://textor.example/textor/api/v1"
    assert client_amministratore.post(URL + "verifica/").status_code == 404   # senza chiave non c'è nulla da provare
    client_amministratore.post(URL, {"chiave": CHIAVE}, format="json")

    finta = rete(codice=200, corpo=[])
    r = client_amministratore.post(URL + "verifica/")
    assert r.status_code == 200
    assert r.json()["esito_verifica"] == "valida"
    assert "sola consultazione" in r.json()["messaggio_verifica"]
    assert r.json()["verificata_il"]
    req = finta.richieste[0]
    assert req.get_method() == "GET"
    assert req.full_url == f"https://textor.example/textor/api/v1/proposals?since={timezone.localdate().isoformat()}"
    assert req.get_header("Authorization") == f"Bearer {CHIAVE}"
    assert "@" not in req.get_header("User-agent")                            # nessun recapito personale
    assert senza_chiave_in(r)

    rete(codice=401, corpo={"error": "Chiave mancante o non valida.", "status": 401})
    r = client_amministratore.post(URL + "verifica/").json()
    assert r["esito_verifica"] == "rifiutata"
    assert "401" in r["messaggio_verifica"] and "«Chiave mancante o non valida.»" in r["messaggio_verifica"]

    finta = rete(codice=403, corpo={"error": "Chiave scaduta il 2026-11-30.", "status": 403})
    r = client_amministratore.post(URL + "verifica/").json()
    assert r["esito_verifica"] == "non abilitata"
    assert "Chiave scaduta il 2026-11-30." in r["messaggio_verifica"]
    assert len(finta.richieste) == 1                                          # nessun nuovo tentativo da solo

    rete(codice=502, corpo=None)
    assert client_amministratore.post(URL + "verifica/").json()["esito_verifica"] == "errore"
    rete(errore=urllib.error.URLError("nome non risolto"))
    r = client_amministratore.post(URL + "verifica/").json()
    assert r["esito_verifica"] == "irraggiungibile"

    r = client_amministratore.post(URL, {"chiave": CHIAVE + "x"}, format="json").json()
    assert r["verificata_il"] is None and r["esito_verifica"] == ""          # una chiave nuova va verificata di nuovo


@pytest.mark.req("REQ-CON-12")
def test_la_chiave_di_cifratura_dedicata_si_cambia_senza_perdere_la_chiave(client_amministratore, settings, amministratore):
    chiavi.salva("textor", CHIAVE, amministratore)                            # salvata con la chiave derivata
    vecchia, nuova = Fernet.generate_key().decode(), Fernet.generate_key().decode()
    settings.MSN_CHIAVE_CIFRATURA = vecchia
    assert chiavi.cifratura() == "dedicata"
    assert chiavi.leggi("textor") == CHIAVE                                   # la derivata decifra ancora
    chiavi.salva("textor", CHIAVE, amministratore)                            # ora cifrata con la dedicata
    settings.MSN_CHIAVE_CIFRATURA = f"{nuova}, {vecchia}"
    assert chiavi.leggi("textor") == CHIAVE                                   # la nuova cifra, la vecchia decifra

    settings.MSN_CHIAVE_CIFRATURA = nuova                                     # la vecchia tolta troppo presto
    with pytest.raises(chiavi.ChiaveIllegibile):
        chiavi.leggi("textor")
    stato = client_amministratore.get(URL).json()
    assert stato["configurata"] and stato["leggibile"] is False
    r = client_amministratore.post(URL + "verifica/").json()
    assert r["esito_verifica"] == "illeggibile" and "inserita di nuovo" in r["messaggio_verifica"]


@pytest.mark.req("REQ-CON-12")
def test_la_chiave_non_segue_i_reindirizzamenti():
    gestore = textor_proposte._NessunReindirizzamento()
    assert gestore.redirect_request(None, None, 302, "Found", {}, "https://altrove.example/") is None
