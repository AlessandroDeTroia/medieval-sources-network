"""Cambiare il tipo di una scheda: persona, luogo, gruppo, in ogni verso (REQ-MOD-12).

Il caso da cui nasce: un toponimo marcato come persona nella fonte («Napoli» in un persName).
Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import pytest

from apps.factoids.models import Mention
from apps.prosopography.models import DecisionePersonale, Entity, Membership, Proposta
from apps.sources.services import import_version
from tests.conftest import FIXTURES


@pytest.fixture
def napoli(db):
    principale = Entity.objects.create(kind="person", label="Napoli")
    variante = Entity.objects.create(kind="person", label="Neapolis", merged_into=principale)
    return principale, variante


def cambia(client, e, tipo, motivo="toponimo marcato come persona"):
    return client.post(f"/api/entita/{e.pk}/tipo/", {"tipo": tipo, "motivo": motivo}, format="json")


@pytest.mark.req("REQ-MOD-12")
def test_toponimo_marcato_come_persona_diventa_luogo_con_le_varianti(client_amministratore, napoli):
    principale, variante = napoli
    r = cambia(client_amministratore, principale, "place")
    assert r.status_code == 200 and r.json()["kind"] == "place"
    assert r.json()["avvisi"] == ["il luogo non ha coordinate: compare sulla mappa quando lo si georeferenzia"]
    for e in napoli:
        e.refresh_from_db()
        assert e.kind == "place"
    voce = principale.attrs["storia"][-1]
    assert voce | {"il": ""} == {"tipo": "cambia-tipo", "da_tipo": "person", "a_tipo": "place", "da": "admin",
                                 "motivo": "toponimo marcato come persona", "il": ""}
    assert variante.attrs["storia"][-1]["con_scheda"] == principale.pk
    # si torna indietro rifacendo il cambio all'inverso; la storia li tiene entrambi
    assert cambia(client_amministratore, principale, "person", "errore mio").status_code == 200
    principale.refresh_from_db()
    assert principale.kind == "person" and [v["a_tipo"] for v in principale.attrs["storia"]] == ["place", "person"]


@pytest.mark.req("REQ-MOD-12")
@pytest.mark.parametrize("da,a", [("person", "place"), ("place", "person"), ("person", "group"),
                                  ("group", "person"), ("group", "place"), ("place", "group")])
def test_ogni_verso(client_amministratore, db, da, a):
    e = Entity.objects.create(kind=da, label="Scheda")
    r = cambia(client_amministratore, e, a)
    assert r.status_code == 200 and r.json()["kind"] == a


@pytest.mark.req("REQ-MOD-12")
def test_servono_amministratore_motivo_e_scheda_principale(client_studioso, anonimo, client_amministratore, napoli):
    principale, variante = napoli
    assert cambia(client_studioso, principale, "place").status_code == 403
    assert cambia(anonimo, principale, "place").status_code in (401, 403)
    errori = {
        "serve il motivo": cambia(client_amministratore, principale, "place", "  "),
        "la scheda è già di tipo «persona»": cambia(client_amministratore, principale, "person"),
        "tipo non previsto: «istituzione» (si sceglie tra persona, luogo, gruppo)":
            cambia(client_amministratore, principale, "istituzione"),
        "la scheda è ricondotta a «Napoli»: il tipo si cambia dalla scheda principale":
            cambia(client_amministratore, variante, "place"),
    }
    for messaggio, r in errori.items():
        assert r.status_code == 400 and r.json()["errore"] == messaggio
    principale.refresh_from_db()
    assert principale.kind == "person" and "storia" not in principale.attrs        # nulla è cambiato


@pytest.mark.req("REQ-MOD-12")
def test_appartenenze_che_non_avrebbero_senso_bloccano(client_amministratore, db):
    ugo = Entity.objects.create(kind="person", label="Ugo")
    famiglia = Entity.objects.create(kind="group", label="de Matino")
    Membership.objects.create(person=ugo, group=famiglia)
    r = cambia(client_amministratore, ugo, "place")
    assert r.status_code == 400 and "è membro di 1 gruppo" in r.json()["errore"]
    r = cambia(client_amministratore, famiglia, "person")
    assert r.status_code == 400 and "ha 1 membro" in r.json()["errore"]
    assert cambia(client_amministratore, ugo, "group").status_code == 400            # un gruppo non è membro di un gruppo
    ugo.refresh_from_db(), famiglia.refresh_from_db()
    assert (ugo.kind, famiglia.kind) == ("person", "group")


@pytest.mark.req("REQ-MOD-12")
def test_avvisi_su_decisioni_proposte_e_coordinate(client_amministratore, studioso, db):
    lucera = Entity.objects.create(kind="place", label="Lucera", latitude=41.5, longitude=15.3)
    luceria = Entity.objects.create(kind="place", label="Luceria")
    DecisionePersonale.objects.create(utente=studioso, entita=luceria, tipo="unisci", bersaglio=lucera)
    Proposta.objects.create(autore=studioso, entita=luceria, tipo="unisci", bersaglio=lucera)
    r = cambia(client_amministratore, lucera, "group", "nome di una famiglia")
    assert r.status_code == 200
    avvisi = r.json()["avvisi"]
    assert len(avvisi) == 3
    assert avvisi[0].startswith("1 decisione personale riconduce la scheda a una di altro tipo")
    assert avvisi[1].startswith("1 proposta in attesa unisce la scheda a una di altro tipo")
    assert avvisi[2] == "le coordinate restano nella scheda, ma la mappa mostra solo i luoghi"
    lucera.refresh_from_db()
    assert (lucera.latitude, lucera.longitude) == (41.5, 15.3)                    # tornando luogo si ritrovano


@pytest.mark.req("REQ-MOD-12", "REQ-CON-04")
def test_menzioni_intatte_e_nuova_versione_della_fonte_non_rimette_il_tipo(client_amministratore, fonte, tmp_path):
    import_version(fonte, FIXTURES / "textor_minimo.xml")
    gervasio = Entity.objects.get(label="Gervasio de Matino")
    menzioni = list(Mention.objects.filter(entity=gervasio).values_list("pk", "surface", "start", "end"))
    assert cambia(client_amministratore, gervasio, "group", "è la famiglia de Matino").status_code == 200
    assert list(Mention.objects.filter(entity=gervasio).values_list("pk", "surface", "start", "end")) == menzioni
    # le schede delle persone non lo contano più
    persone = client_amministratore.get("/api/entita/faccette/").json()["tipi"]
    assert persone.get("group") == 1
    # una nuova versione della fonte (testo cambiato) riusa la scheda per la sua chiave e non le rimette «persona»
    nuova = tmp_path / "nuova.xml"
    nuova.write_text((FIXTURES / "textor_minimo.xml").read_text(encoding="utf-8")
                     .replace("consilium dederunt", "consilium dederant"), encoding="utf-8")
    v2 = import_version(fonte, nuova)
    assert Entity.objects.filter(label="Gervasio de Matino").count() == 1
    gervasio.refresh_from_db()
    assert gervasio.kind == "group"
    assert Mention.objects.filter(entity=gervasio, segment__document__version=v2).exists()
