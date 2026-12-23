"""Le risposte dell'API non portano i messaggi interni delle eccezioni (REQ-NF-17)."""
import pytest

from rfm.errori import GENERICO


@pytest.mark.django_db
@pytest.mark.req("REQ-NF-17")
def test_un_numero_sbagliato_non_mostra_l_errore_di_python(client_amministratore):
    r = client_amministratore.get("/api/textor/candidate/", {"inizio": "abc"})
    assert r.status_code == 400 and r.json()["detail"] == GENERICO
    r = client_amministratore.post("/api/gruppi/", {"nome": "Prova", "fonti": ["abc"]}, format="json")
    assert r.status_code == 400 and r.json()["errore"] == GENERICO


@pytest.mark.django_db
@pytest.mark.req("REQ-NF-17")
def test_i_messaggi_scritti_per_l_utente_restano(client_amministratore, anonimo):
    r = client_amministratore.post("/api/gruppi/", {"nome": " "}, format="json")
    assert r.status_code == 400 and r.json()["errore"] == "serve il nome del gruppo"
    r = anonimo.get("/api/moduli/rule/inesistente/")
    assert r.status_code == 404 and "inesistente" in r.json()["errore"]
