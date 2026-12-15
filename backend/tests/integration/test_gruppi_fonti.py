"""Fonti in elenco con stato della revisione, gruppi di fonti e nomi scelti (REQ-UI-27).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import pytest

from apps.quality.models import Anomaly
from apps.sources import catalogo
from apps.sources.models import Edizione, GruppoFonti, Source
from apps.sources.services import import_version
from rfm.portali import VoceCatalogo
from tests.conftest import FIXTURES


@pytest.fixture
def tre_fonti(fonte):
    import_version(fonte, FIXTURES / "textor_relazioni.xml")
    altre = []
    for n in ("IV", "II"):
        s = Source.objects.create(slug=f"reg-{n}", title=f"Registri angioini {n}", portal="Mezzogiorno medievale",
                                  connector="mezzogiorno-medievale", kind="documentaria")
        import_version(s, FIXTURES / "textor_relazioni.xml")
        altre.append(s)
    return fonte, *altre


@pytest.mark.req("REQ-UI-27")
def test_panoramica_per_tutti_con_revisione_e_contenuto(anonimo, tre_fonti):
    fonte, iv, ii = tre_fonti
    v = fonte.versions.get()
    totale = Anomaly.objects.filter(version=v, active=True).count()
    a = Anomaly.objects.filter(version=v, active=True).first()
    if a:
        a.decision_status = "rivista"
        a.save(update_fields=["decision_status"])
    r = anonimo.get("/api/fonti/panoramica/")
    assert r.status_code == 200
    d = r.json()
    riga = next(f for f in d["fonti"] if f["id"] == fonte.pk)
    assert riga["nome"] == "Cronaca di prova" and riga["titolo_portale"] == "Cronaca di prova" and not riga["nome_scelto"]
    assert riga["in_uso"]["id"] == v.pk and riga["versioni"] == 1 and riga["gruppo"] is None
    assert riga["revisione"]["totale"] == totale
    assert riga["revisione"]["riviste"] == (1 if a else 0)
    assert riga["revisione"]["da_rivedere"] == totale - riga["revisione"]["riviste"]
    assert riga["contenuto"]["documenti"] > 0 and riga["contenuto"]["menzioni"] > 0 and riga["contenuto"]["persone"] > 0
    vuota = Source.objects.create(slug="vuota", title="Senza versioni", portal="Textor", connector="textor", kind="narrativa")
    riga = next(f for f in anonimo.get("/api/fonti/panoramica/").json()["fonti"] if f["id"] == vuota.pk)
    assert riga["in_uso"] is None and riga["revisione"]["totale"] == 0 and riga["contenuto"]["menzioni"] == 0


@pytest.mark.req("REQ-UI-27")
def test_gruppi_solo_amministratori_ordine_e_scioglimento(client_amministratore, client_studioso, anonimo, tre_fonti):
    fonte, iv, ii = tre_fonti
    dati = {"nome": "Registri della cancelleria angioina", "descrizione": "Un volume per fonte", "fonti": [ii.pk, iv.pk]}
    assert client_studioso.post("/api/gruppi/", dati, format="json").status_code == 403
    assert anonimo.post("/api/gruppi/", dati, format="json").status_code in (401, 403)
    assert client_amministratore.post("/api/gruppi/", {"nome": " "}, format="json").json()["errore"] == "serve il nome del gruppo"
    assert client_amministratore.post("/api/gruppi/", {"nome": "x", "fonti": "1"}, format="json").status_code == 400
    assert client_amministratore.post("/api/gruppi/", {"nome": "x", "fonti": [999999]}, format="json").json()["errore"] == \
        "una o più fonti non esistono"
    r = client_amministratore.post("/api/gruppi/", dati, format="json")
    assert r.status_code == 201
    g = r.json()
    assert g["slug"] == "registri-della-cancelleria-angioina" and g["fonti"] == [ii.pk, iv.pk]
    ii.refresh_from_db()
    assert ii.ordine_nel_gruppo == 1
    assert anonimo.get("/api/gruppi/").json()["results"][0]["nome"] == "Registri della cancelleria angioina"
    # stesso nome: slug libero
    altro = client_amministratore.post("/api/gruppi/", {"nome": "Registri della cancelleria angioina", "fonti": [fonte.pk]},
                                       format="json").json()
    assert altro["slug"] == "registri-della-cancelleria-angioina-2"
    # una fonte sta in un solo gruppo: entrando nel primo, lascia il secondo
    r = client_amministratore.patch(f"/api/gruppi/{g['id']}/", {"fonti": [ii.pk, iv.pk, fonte.pk]}, format="json")
    assert r.status_code == 200 and r.json()["nome"] == "Registri della cancelleria angioina"
    assert client_amministratore.get(f"/api/gruppi/{altro['id']}/").json()["fonti"] == []
    r = client_amministratore.patch(f"/api/gruppi/{g['id']}/", {"nome": "Registri angioini", "fonti": [iv.pk]}, format="json")
    assert r.json()["fonti"] == [iv.pk] and r.json()["descrizione"] == "Un volume per fonte"
    ii.refresh_from_db()
    assert ii.gruppo is None and ii.ordine_nel_gruppo is None
    ambito = anonimo.get("/api/esplora/ambito/").json()
    assert [x["nome"] for x in ambito["gruppi"]] == ["Registri angioini"] and ambito["gruppi"][0]["edizioni"] == [iv.pk]
    assert client_amministratore.delete(f"/api/gruppi/{g['id']}/").status_code == 204
    iv.refresh_from_db()
    assert iv.gruppo is None and Source.objects.filter(pk=iv.pk).exists()
    assert not GruppoFonti.objects.filter(pk=g["id"]).exists()


@pytest.mark.req("REQ-UI-27")
def test_proposte_dal_catalogo(client_amministratore, tre_fonti):
    fonte, iv, ii = tre_fonti
    for s, c in ((iv, "iv"), (ii, "ii")):
        Edizione.objects.create(portale="mezzogiorno-medievale", codice=c, titolo=s.title, url=f"https://example.org/{c}",
                                gruppo="I Registri, un archivio per volume", fonte=s)
    p = client_amministratore.get("/api/gruppi/proposte/").json()
    assert p == [{"portale": "mezzogiorno-medievale", "gruppo_catalogo": "I Registri, un archivio per volume",
                  "fonti": [ii.pk, iv.pk]}]


@pytest.mark.req("REQ-UI-27")
def test_nome_scelto_e_ritorno_al_predefinito(client_amministratore, client_studioso, tre_fonti, monkeypatch):
    fonte, iv, ii = tre_fonti
    url = f"/api/fonti/{iv.pk}/nome/"
    assert client_studioso.post(url, {"nome": "Reg. Ang. IV"}, format="json").status_code == 403
    assert client_amministratore.post(url, {"nome": "x" * 301}, format="json").status_code == 400
    r = client_amministratore.post(url, {"nome": "  Reg. Ang. IV  "}, format="json").json()
    assert r == {"id": iv.pk, "nome": "Reg. Ang. IV", "titolo_portale": "Registri angioini IV", "nome_scelto": True}
    iv.refresh_from_db()
    assert iv.nome_scelto_da.get_username() == "admin" and iv.nome_scelto_il is not None
    assert str(iv) == "Reg. Ang. IV"
    # il portale cambia il titolo: si registra, ma il nome scelto resta
    ed = Edizione.objects.create(portale="mezzogiorno-medievale", codice="iv", titolo="Registri angioini IV",
                                 url="https://example.org/iv", fonte=iv)
    nuova = VoceCatalogo(portale="mezzogiorno-medievale", codice="iv", titolo="I Registri della cancelleria angioina, IV",
                         url="https://example.org/iv")
    monkeypatch.setattr(catalogo.PORTALI["mezzogiorno-medievale"], "catalogo", lambda fetch: [nuova])
    catalogo.aggiorna_catalogo(["mezzogiorno-medievale"], fetch=lambda u: b"")
    iv.refresh_from_db()
    ed.refresh_from_db()
    assert iv.title == "Reg. Ang. IV" and iv.titolo_portale == "I Registri della cancelleria angioina, IV"
    # tornare al predefinito: il titolo del catalogo
    r = client_amministratore.post(url, {"nome": ""}, format="json").json()
    assert r["nome"] == "I Registri della cancelleria angioina, IV" and r["nome_scelto"] is False
    # senza nome scelto, il nome segue il portale
    nuova.titolo = "Registri angioini, vol. IV"
    catalogo.aggiorna_catalogo(["mezzogiorno-medievale"], fetch=lambda u: b"")
    iv.refresh_from_db()
    assert iv.title == "Registri angioini, vol. IV"
    # scegliere lo stesso nome del portale equivale a non sceglierne
    assert client_amministratore.post(url, {"nome": "Registri angioini, vol. IV"}, format="json").json()["nome_scelto"] is False


@pytest.mark.req("REQ-UI-27")
def test_spostare_una_fonte(client_amministratore, client_studioso, tre_fonti):
    fonte, iv, ii = tre_fonti
    g = client_amministratore.post("/api/gruppi/", {"nome": "Registri", "fonti": [ii.pk]}, format="json").json()
    assert client_studioso.post(f"/api/fonti/{iv.pk}/gruppo/", {"gruppo": g["id"]}, format="json").status_code == 403
    assert client_amministratore.post(f"/api/fonti/{iv.pk}/gruppo/", {"gruppo": 999999}, format="json").status_code == 400
    r = client_amministratore.post(f"/api/fonti/{iv.pk}/gruppo/", {"gruppo": g["id"]}, format="json").json()
    assert r == {"id": iv.pk, "gruppo": g["id"], "ordine": 2}
    assert client_amministratore.post(f"/api/fonti/{iv.pk}/gruppo/", {"gruppo": g["id"]}, format="json").json()["ordine"] == 2
    r = client_amministratore.post(f"/api/fonti/{iv.pk}/gruppo/", {"gruppo": None}, format="json").json()
    assert r == {"id": iv.pk, "gruppo": None, "ordine": None}
