"""API REST: lettura pubblica, scrittura autenticata, filtri, lettore, decisioni, esportazione."""
import pytest

from apps.networks.models import NetworkSpec
from apps.networks.services import compute
from apps.quality.models import Anomaly


@pytest.mark.req("REQ-NF-04")
@pytest.mark.parametrize("path", ["corpora/", "fonti/", "versioni/", "entita/", "anomalie/",
                                  "specifiche-rete/", "reti/", "progetto/"])
def test_lettura_pubblica(anonimo, versione, path):
    assert anonimo.get(f"/api/{path}").status_code == 200


@pytest.mark.req("REQ-NF-04")
def test_scrittura_solo_per_autenticati(anonimo, client_studioso, versione):
    spec = {"name": "p", "kinds": ["person"]}
    assert anonimo.post("/api/specifiche-rete/", spec, format="json").status_code in (401, 403)
    assert client_studioso.post("/api/specifiche-rete/", spec, format="json").status_code == 201
    sid = NetworkSpec.objects.get().pk
    assert anonimo.post(f"/api/specifiche-rete/{sid}/calcola/", {"versions": [versione.pk]},
                        format="json").status_code in (401, 403)


@pytest.mark.req("REQ-UI-04")
def test_calcolo_con_versioni_inesistenti_rifiutato(client_studioso, versione):
    sid = client_studioso.post("/api/specifiche-rete/", {"name": "p", "kinds": ["person"]}, format="json").json()["id"]
    for body in ({"versions": []}, {"versions": [versione.pk, 999999]}):
        assert client_studioso.post(f"/api/specifiche-rete/{sid}/calcola/", body, format="json").status_code == 400


@pytest.mark.req("REQ-UI-03")
def test_filtri_delle_entita(anonimo, versione):
    luoghi = anonimo.get("/api/entita/", {"kind": "place"}).json()
    assert luoghi["count"] == 2
    trovate = anonimo.get("/api/entita/", {"q": "manfr"}).json()["results"]
    assert [e["label"] for e in trovate] == ["Manfredi di Svevia"]
    assert trovate[0]["external_ids"][0]["scheme"] in {"source", "wikidata"}


@pytest.mark.req("REQ-VAL-D6")
def test_filtri_della_coda_di_revisione(anonimo, versione):
    tutte = anonimo.get("/api/anomalie/").json()["count"]
    medie = anonimo.get("/api/anomalie/", {"severity": "media"}).json()
    assert 0 < medie["count"] < tutte
    assert {a["severity"] for a in medie["results"]} == {"media"}
    rinvio = anonimo.get("/api/anomalie/", {"rule": "voce_di_rinvio", "version": versione.pk}).json()
    assert rinvio["count"] == 1
    assert anonimo.get("/api/anomalie/", {"decision_status": "rivista"}).json()["count"] == 0


@pytest.mark.req("REQ-VAL-D1", "REQ-VAL-D4")
def test_decisione_non_valida_rifiutata(client_amministratore, versione):
    a = Anomaly.objects.first()
    r = client_amministratore.post(f"/api/anomalie/{a.pk}/decide/", {"decision": "cancellare", "reason": "x"})
    assert r.status_code == 400 and "non valida" in r.json()["errore"]


@pytest.mark.req("REQ-VAL-D4", "REQ-NF-03")
def test_decisione_registra_autore_data_e_motivo(client_amministratore, amministratore, versione):
    a = Anomaly.objects.first()
    client_amministratore.post(f"/api/anomalie/{a.pk}/decide/", {"decision": "accettare", "reason": "Due letture"})
    a.refresh_from_db()
    assert (a.decision, a.reason, a.decided_by, a.decision_status) == ("accettare", "Due letture", amministratore, "rivista")
    assert a.decided_at is not None


@pytest.mark.req("REQ-UI-02", "REQ-ANA-08")
def test_lettore_apre_la_pagina_del_documento(anonimo, versione):
    doc = versione.documents.order_by("pk").last()
    data = anonimo.get(f"/api/versioni/{versione.pk}/testo/", {"documento": doc.pk}).json()
    assert doc.pk in [d["id"] for d in data["documents"]] and data["pagina"] == data["pagine"] == 1
    assert all("provenance" in m for d in data["documents"] for s in d["segments"] for m in s["mentions"])
    assert anonimo.get(f"/api/versioni/{versione.pk}/testo/", {"documento": 999999}).status_code == 404


@pytest.mark.req("REQ-UI-02")
def test_lettore_per_pagine_e_indice(anonimo, versione, monkeypatch):
    from config.api import SourceVersionViewSet
    monkeypatch.setattr(SourceVersionViewSet, "TEXT_PAGE", 1)
    ids = list(versione.documents.order_by("pk").values_list("pk", flat=True))
    pagine = len(ids)
    assert pagine >= 2
    url = f"/api/versioni/{versione.pk}/testo/"
    prima = anonimo.get(url).json()
    assert [d["id"] for d in prima["documents"]] == ids[:1] and (prima["pagina"], prima["pagine"]) == (1, pagine)
    assert [d["id"] for d in anonimo.get(url, {"pagina": 2}).json()["documents"]] == ids[1:2]
    assert anonimo.get(url, {"pagina": 99}).json()["pagina"] == pagine          # oltre l'ultima: l'ultima
    assert anonimo.get(url, {"pagina": 0}).json()["pagina"] == 1
    assert anonimo.get(url, {"documento": ids[-1]}).json()["pagina"] == pagine
    assert anonimo.get(url, {"pagina": "due"}).status_code == 400
    indice = anonimo.get(f"/api/versioni/{versione.pk}/indice/").json()["documents"]
    assert [d["id"] for d in indice] == ids and [d["pagina"] for d in indice] == list(range(1, pagine + 1))
    assert set(indice[0]) == {"id", "xml_id", "title", "date_not_before", "date_not_after", "pagina"}


@pytest.mark.req("REQ-ESP-02", "REQ-RET-06")
def test_elenco_e_dettaglio_delle_reti(anonimo, versione):
    run = compute(NetworkSpec.objects.create(name="Persone", kinds=["person"]), [versione.pk])
    elenco = anonimo.get("/api/reti/").json()["results"]
    assert elenco[0]["spec_name"] == "Persone" and "nodes" not in elenco[0]
    dettaglio = anonimo.get(f"/api/reti/{run.pk}/").json()
    assert dettaglio["sha256"] == run.sha256 and dettaglio["nodes"] and dettaglio["measures"]


@pytest.mark.req("REQ-ESP-01")
def test_esportazione_dall_api_solo_con_un_account(anonimo, client_studioso, versione):
    run = compute(NetworkSpec.objects.create(name="Persone", kinds=["person"]), [versione.pk])
    r = client_studioso.get(f"/api/reti/{run.pk}/esporta/", {"formato": "gexf"})
    assert r.status_code == 200 and r["Content-Disposition"].endswith('.gexf"')
    assert client_studioso.get(f"/api/reti/{run.pk}/esporta/", {"formato": "xls"}).status_code == 400
    for formato in ("graphml", "gexf", "csv-nodi", "csv-archi", "xls"):
        assert anonimo.get(f"/api/reti/{run.pk}/esporta/", {"formato": formato}).status_code == 403, formato


@pytest.mark.req("REQ-NF-01")
def test_attribuzione_nell_api_e_nell_amministrazione(anonimo):
    data = anonimo.get("/api/progetto/").json()
    assert (data["author"], data["email"]) == ("Alessandro De Troia", "alessandrodetroia@gmail.com")
    assert data["license"] == "AGPL-3.0-or-later"
    from django.contrib import admin
    assert "Alessandro De Troia" in admin.site.index_title


@pytest.mark.req("REQ-NF-12")
def test_crediti_con_collaborazione_e_progetto(anonimo):
    data = anonimo.get("/api/progetto/").json()
    assert data["collaborazione"] == {"nome": "prof. Fulvio Delle Donne", "url": "https://www.fulviodelledonne.it"}
    assert data["progetto"] == {"nome": "CESURA", "url": "https://www.cesura.info"}
    for parte in ("Alessandro De Troia", "alessandrodetroia@gmail.com", "0009-0004-0661-6516",
                  "Fulvio Delle Donne", "CESURA"):
        assert parte in data["crediti"]
    from django.contrib import admin
    assert ") e da Fulvio Delle Donne" in data["crediti"]
    assert "Fulvio Delle Donne" in admin.site.index_title and "CESURA" in admin.site.index_title


@pytest.mark.req("REQ-NF-07", "REQ-NF-08")
def test_verifica_di_salute(db):
    from django.test import Client
    r = Client(HTTP_HOST="localhost").get("/api/salute/")
    assert r.status_code == 200 and r.json() == {"stato": "ok", "database": True}
