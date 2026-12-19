"""Fonti disattivate: restano nella base ma non contano da nessuna parte e non si aggiornano di notte (REQ-AGG-09).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import pytest

from apps.notifications.models import Notifica
from apps.prosopography import schede
from apps.prosopography.models import Entity
from apps.sources.catalogo import aggiorna_seguite
from apps.sources.models import Edizione, Source
from apps.sources.services import import_version
from apps.sources.versioni import versioni_in_uso
from tests.conftest import FIXTURES


@pytest.fixture
def due_fonti(fonte):
    import_version(fonte, FIXTURES / "textor_relazioni.xml")
    altra = Source.objects.create(slug="altra", title="Altra cronaca", portal="Textor", connector="textor", kind="narrativa")
    import_version(altra, FIXTURES / "textor_relazioni.xml")
    return fonte, altra


def disattiva(client, fonte, motivo="edizione da rivedere"):
    return client.post(f"/api/fonti/{fonte.pk}/attiva/", {"attiva": False, "motivo": motivo}, format="json")


@pytest.mark.req("REQ-AGG-09")
def test_disattivare_e_riattivare(client_amministratore, client_studioso, anonimo, due_fonti, django_user_model):
    fonte, altra = due_fonti
    collega = django_user_model.objects.create_user("collega", password="x", is_staff=True)
    assert client_studioso.post(f"/api/fonti/{fonte.pk}/attiva/", {"attiva": False, "motivo": "x"}, format="json").status_code == 403
    assert anonimo.post(f"/api/fonti/{fonte.pk}/attiva/", {"attiva": False, "motivo": "x"}, format="json").status_code in (401, 403)
    r = disattiva(client_amministratore, fonte, "  ")
    assert r.status_code == 400 and r.json()["errore"] == "serve il motivo per disattivare una fonte"
    r = client_amministratore.post(f"/api/fonti/{fonte.pk}/attiva/", {"attiva": "no"}, format="json")
    assert r.status_code == 400
    r = disattiva(client_amministratore, fonte)
    assert r.status_code == 200
    stato = r.json()
    assert stato["attiva"] is False and stato["disattivata_motivo"] == "edizione da rivedere" and stato["disattivata_da"] == "admin"
    assert Notifica.objects.filter(destinatario=collega, titolo="Disattivata «Cronaca di prova»").exists()
    assert anonimo.get(f"/api/fonti/{fonte.pk}/").json()["attiva"] is False
    assert {v.source_id for v in versioni_in_uso()} == {altra.pk}
    assert {v.source_id for v in versioni_in_uso(anche_disattivate=True)} == {fonte.pk, altra.pk}
    r = client_amministratore.post(f"/api/fonti/{fonte.pk}/attiva/", {"attiva": True}, format="json")
    assert r.json()["attiva"] is True and r.json()["disattivata_motivo"] == "" and r.json()["disattivata_da"] is None
    assert {v.source_id for v in versioni_in_uso()} == {fonte.pk, altra.pk}


@pytest.mark.req("REQ-AGG-09", "REQ-UI-24")
def test_una_fonte_spenta_non_conta_nelle_schede_ne_in_esplora(client_amministratore, anonimo, due_fonti):
    fonte, altra = due_fonti
    manfredi = Entity.objects.filter(label="Manfredi di Svevia").order_by("pk")
    solo_altra = manfredi.last()                                       # la scheda creata dall'importazione dell'altra fonte
    prima = anonimo.get(f"/api/entita/{manfredi.first().pk}/profilo/").json()["menzioni"]["totale"]
    disattiva(client_amministratore, altra)
    nomi = [e["id"] for e in anonimo.get("/api/entita/", {"stato": "tutte"}).json()["results"]]
    if solo_altra.pk != manfredi.first().pk:
        assert solo_altra.pk not in nomi                               # compare solo nella fonte spenta
    assert manfredi.first().pk in nomi
    assert anonimo.get(f"/api/entita/{manfredi.first().pk}/profilo/").json()["menzioni"]["totale"] <= prima
    assert [f["id"] for f in anonimo.get("/api/entita/faccette/").json()["fonti"]] == [fonte.pk]
    ambito = anonimo.get("/api/esplora/ambito/").json()
    assert [e["id"] for p in ambito["portali"] for e in p["edizioni"]] == [fonte.pk]
    # le schede da nascondere si calcolano una volta: le faccette contano le stesse schede dell'elenco
    nascoste = set(schede.solo_in_fonti_spente(schede.id_versioni_in_uso()))
    assert nascoste and nascoste.isdisjoint(nomi)
    assert sum(anonimo.get("/api/entita/faccette/").json()["tipi"].values()) == anonimo.get("/api/entita/").json()["count"]
    client_amministratore.post(f"/api/fonti/{altra.pk}/attiva/", {"attiva": True}, format="json")
    assert schede.solo_in_fonti_spente(schede.id_versioni_in_uso()) == []             # riaccesa: nessuna nascosta
    assert nascoste <= {e["id"] for e in anonimo.get("/api/entita/", {"stato": "tutte"}).json()["results"]}


@pytest.mark.req("REQ-AGG-09")
def test_una_fonte_spenta_non_si_aggiorna_di_notte(amministratore, due_fonti):
    fonte, altra = due_fonti
    for f, codice in ((fonte, "a"), (altra, "b")):
        Edizione.objects.create(portale="Textor", codice=codice, titolo=f.title, url="https://example.org/x", fonte=f, segui=True, presente=True)
    chiamate = []

    def fetch(url):
        chiamate.append(url)
        raise OSError("rete assente nella prova")
    from apps.sources.versioni import attiva
    attiva(altra, False, "edizione sbagliata", amministratore)
    esiti = aggiorna_seguite(fetch)
    assert [e["edizione"] for e in esiti] == [Edizione.objects.get(codice="a").pk]   # «b» è sospesa
    assert Edizione.objects.get(codice="b").segui is True                          # e riprende quando si riattiva
    attiva(altra, True, "", amministratore)
    assert len(aggiorna_seguite(fetch)) == 2
