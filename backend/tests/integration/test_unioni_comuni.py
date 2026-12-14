"""Correzione delle unioni della base comune: annullare e rovesciare (REQ-MOD-11).

Il caso da cui nasce: Carlo I d'Angiò ricondotto per errore a «Karolus» invece del contrario.
Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import pytest

from apps.prosopography.models import Entity


@pytest.fixture
def unione(db):
    karolus = Entity.objects.create(kind="person", label="Karolus")
    carlo = Entity.objects.create(kind="person", label="Carlo I d'Angiò", merged_into=karolus)
    carolus = Entity.objects.create(kind="person", label="Carolus rex", merged_into=karolus)
    return carlo, karolus, carolus


@pytest.mark.req("REQ-MOD-11")
def test_rovesciare_l_unione_sbagliata(client_amministratore, unione):
    carlo, karolus, carolus = unione
    r = client_amministratore.post(f"/api/entita/{carlo.pk}/inverti/", {"motivo": "unione nel verso sbagliato"}, format="json")
    assert r.status_code == 200 and r.json()["merged_into"] is None
    for e in (carlo, karolus, carolus):
        e.refresh_from_db()
    assert karolus.merged_into_id == carlo.pk and carolus.merged_into_id == carlo.pk   # le altre varianti seguono
    assert carlo.attrs["storia"][-1]["tipo"] == "inverti" and carlo.attrs["storia"][-1]["motivo"] == "unione nel verso sbagliato"
    assert karolus.attrs["storia"][-1] | {"il": ""} == {"tipo": "inverti", "bersaglio": carlo.pk, "da": "admin",
                                                       "motivo": "unione nel verso sbagliato", "il": ""}
    assert carolus.attrs["storia"][-1]["tipo"] == "sposta"


@pytest.mark.req("REQ-MOD-11")
def test_annullare_l_unione(client_amministratore, unione):
    carlo, karolus, _ = unione
    r = client_amministratore.post(f"/api/entita/{carlo.pk}/separa/", {"motivo": "persone diverse"}, format="json")
    assert r.status_code == 200 and r.json()["merged_into"] is None
    carlo.refresh_from_db()
    assert carlo.merged_into is None and carlo.attrs["storia"][-1]["bersaglio"] == karolus.pk


@pytest.mark.req("REQ-MOD-11")
def test_servono_amministratore_motivo_e_unione(client_studioso, anonimo, client_amministratore, unione):
    carlo, karolus, _ = unione
    assert client_studioso.post(f"/api/entita/{carlo.pk}/separa/", {"motivo": "x"}, format="json").status_code == 403
    assert anonimo.post(f"/api/entita/{carlo.pk}/inverti/", {"motivo": "x"}, format="json").status_code in (401, 403)
    for azione in ("separa", "inverti"):
        r = client_amministratore.post(f"/api/entita/{carlo.pk}/{azione}/", {"motivo": "  "}, format="json")
        assert r.status_code == 400 and r.json()["errore"] == "serve il motivo"
        r = client_amministratore.post(f"/api/entita/{karolus.pk}/{azione}/", {"motivo": "x"}, format="json")
        assert r.status_code == 400 and r.json()["errore"] == "la scheda non è ricondotta a nessuna"
    carlo.refresh_from_db()
    assert carlo.merged_into_id == karolus.pk                                        # nulla è cambiato
