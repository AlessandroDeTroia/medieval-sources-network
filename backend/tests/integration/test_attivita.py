"""Attività in corso: ogni lavoro in coda si registra da sé, con chi l'ha avviato e com'è finito (REQ-UI-29).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.notifications import attivita as att
from apps.notifications.models import Attivita
from apps.sources.models import Edizione


@pytest.fixture
def edizione(fonte):
    return Edizione.objects.create(portale="textor", codice="cronaca", titolo="Cronaca di prova", url="https://example.org/c",
                                   fonte=fonte)


@pytest.mark.req("REQ-UI-29")
def test_importazione_registrata_con_esito_e_chi_l_ha_avviata(client_amministratore, edizione, monkeypatch):
    from apps.sources import catalogo

    class V:
        pk = 41
    monkeypatch.setattr(catalogo, "importa_edizione", lambda ed: (V(), True))
    monkeypatch.setattr("apps.sources.tasks.controlli_dopo_importazione", lambda tid: {"controlli": 3})
    r = client_amministratore.post(f"/api/catalogo/{edizione.pk}/importa/", {}, format="json")
    assert r.status_code == 202
    a = Attivita.objects.get(task_id=r.json()["task"])
    assert a.tipo == "importazione" and a.titolo == "Importazione di «Cronaca di prova»" and a.oggetto == f"edizione:{edizione.pk}"
    assert a.stato == "finita" and a.esito == "Nuova versione 41 · controlli sull'intera base fatti" and a.avviata_da.get_username() == "admin"
    assert a.iniziata_il and a.finita_il and a.collegamento == "/amministrazione?scheda=edizioni"
    d = client_amministratore.get("/api/attivita/", {"task": a.task_id}).json()["attivita"][0]
    assert d["stato"] == "finita" and d["avviata_da"] == "admin" and d["senza_notizie"] is False
    assert client_amministratore.get("/api/attivita/", {"task": "sconosciuto"}).json() == {"attivita": []}


@pytest.mark.req("REQ-UI-29")
def test_errore_registrato(client_amministratore, edizione, monkeypatch):
    from apps.sources import catalogo

    def rotta(ed):
        raise OSError("portale irraggiungibile")
    monkeypatch.setattr(catalogo, "importa_edizione", rotta)
    r = client_amministratore.post(f"/api/catalogo/{edizione.pk}/importa/", {}, format="json")
    assert r.status_code == 502
    a = Attivita.objects.get(task_id=r.json()["task"])
    assert a.stato == "errore" and a.esito == "OSError: portale irraggiungibile"


@pytest.mark.req("REQ-UI-29")
def test_elenco_solo_amministratori_e_lavori_senza_notizie(client_amministratore, client_studioso, anonimo):
    assert client_studioso.get("/api/attivita/").status_code == 403
    assert anonimo.get("/api/attivita/").status_code in (401, 403)
    adesso = timezone.now()
    viva = Attivita.objects.create(tipo="controlli", compito="x", titolo="Controlli", stato="in corso", iniziata_il=adesso)
    vecchia = Attivita.objects.create(tipo="importazione", compito="y", titolo="Vecchia", stato="in corso",
                                      iniziata_il=adesso - timedelta(hours=att.ORE_SENZA_NOTIZIE + 1))
    finita = Attivita.objects.create(tipo="catalogo", compito="z", titolo="Catalogo", stato="finita", finita_il=adesso)
    d = client_amministratore.get("/api/attivita/").json()
    assert d["in_corso"] == 1
    assert [x["id"] for x in d["attivita"]] == [viva.pk, vecchia.pk, finita.pk]
    assert [x["senza_notizie"] for x in d["attivita"]] == [False, True, False]


@pytest.mark.django_db
@pytest.mark.req("REQ-UI-29")
def test_descrizioni_riassunti_e_messa_in_coda():
    assert att.descrivi("apps.quality.tasks.run_checks", [])["titolo"] == "Controlli su tutta la base"
    assert att.descrivi("apps.qualcosa.tasks.lavoro_nuovo", [1])["titolo"] == "lavoro nuovo"
    assert att.descrivi("apps.sources.tasks.importa_edizione_dal_portale", [])["titolo"] == "importa edizione dal portale"
    assert att.descrivi("apps.sources.tasks.import_source_version", [999999, "x"])["titolo"] == "Importazione di una versione di «fonte 999999»"
    assert att.descrivi("apps.prosopography.tasks.esegui_arricchimento", [999999])["titolo"] == "Arricchimento: lavoro 999999"
    assert att.riassumi("apps.sources.tasks.importa_edizione_dal_portale", {"versione": 3, "nuova": False}) == \
        "Nessuna novità: il contenuto coincide con la versione 3"
    assert att.riassumi("apps.sources.tasks.aggiorna_catalogo_dei_portali",
                        {"textor": {"edizioni": 10, "nuove": 1, "cambiate": 0}}) == "textor: 10 edizioni, 1 nuove, 0 cambiate"
    assert att.riassumi("apps.prosopography.tasks.esegui_arricchimento", {"stato": "finito", "esito": "", "errore": ""}) == "finito"
    assert att.riassumi("x", None) == ""
    assert att.riassumi("x", [1, 2]) == "[1, 2]"
    assert att.riassumi("x", {1}) == '"{1}"'                         # quello che JSON non sa scrivere diventa testo
    # messa in coda con un broker vero: la voce nasce «in coda», una volta sola
    att._in_coda(sender="apps.quality.tasks.run_checks", headers={"id": "t-1"}, body=([], {}, {}))
    att._in_coda(sender="apps.quality.tasks.run_checks", headers={"id": "t-1"}, body=([], {}, {}))
    att._in_coda(headers={}, body=None)
    a = Attivita.objects.get(task_id="t-1")
    assert a.stato == "in coda" and a.titolo == "Controlli su tutta la base"
    assert Attivita.objects.count() == 1
    att.avviata_da("t-1", None)
    assert Attivita.objects.get(task_id="t-1").avviata_da is None
