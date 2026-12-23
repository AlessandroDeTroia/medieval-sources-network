"""Catalogo delle edizioni e scaricamento dai portali, senza rete (REQ-CON-07, REQ-CON-08).

Le pagine dei portali sono sintetiche (tests/fixtures/portali) e riproducono la struttura di quelle vere;
gli scaricamenti restituiscono le edizioni di prova.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import hashlib
import io
import zipfile

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client

from apps.sources.catalogo import aggiorna_catalogo, aggiorna_seguite, importa_edizione
from apps.sources.models import Edizione, Source, SourceVersion
from rfm.portali import MEZZOGIORNO_BASE, OPENMGH_ELENCO, TEXTOR_BASE, ErrorePortale, Mezzogiorno, Textor

from ..conftest import FIXTURES

PORTALI = FIXTURES / "portali"
MM = FIXTURES / "mezzogiorno"


def zip_di(cartella) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for f in sorted(cartella.iterdir()):
            z.write(f, f"{cartella.name}/{f.name}")
    return buf.getvalue()


class PortaleFinto:
    """Risponde agli indirizzi dei due portali con le pagine e le edizioni di prova; registra le richieste."""

    def __init__(self):
        self.richieste = []
        self.risposte = {
            TEXTOR_BASE: (PORTALI / "textor.html").read_bytes(),
            f"{TEXTOR_BASE}sito.php?e=cronaca-di-prova&data=tei": (FIXTURES / "textor_minimo.xml").read_bytes(),
            MEZZOGIORNO_BASE: (PORTALI / "mezzogiorno.html").read_bytes(),
            f"{MEZZOGIORNO_BASE}tei_ed01.zip": zip_di(MM / "ed01"),
            f"{MEZZOGIORNO_BASE}luoghi.xml": (MM / "luoghi.xml").read_bytes(),
            f"{MEZZOGIORNO_BASE}persone.xml": (MM / "persone.xml").read_bytes(),
        }

    def __call__(self, url):
        self.richieste.append(url)
        if url not in self.risposte:
            raise ErrorePortale(f"{url}: HTTP 404")
        return self.risposte[url]


@pytest.fixture
def portale():
    return PortaleFinto()


@pytest.mark.req("REQ-CON-07")
def test_catalogo_textor(portale):
    voci = Textor().catalogo(portale)
    assert [v.codice for v in voci] == ["cronaca-di-prova", "epistole-di-prova"]     # l'esterna è ignorata
    c, e = voci
    assert c.titolo == "Cronaca di prova" and c.curatori == "Anna Rossi, Bruno Bianchi"
    assert (c.periodo, c.consistenza, c.doi) == ("sec. XIII", "3 testi", "10.5281/zenodo.1234567")
    assert c.url == f"{TEXTOR_BASE}cronaca-di-prova" and c.tipo == "narrativa"
    assert e.tipo == "epistolare" and e.doi == ""


@pytest.mark.req("REQ-CON-07")
def test_catalogo_textor_biblioteca(portale):
    """Dal rinnovo del sito (dicembre 2026) le edizioni sono in /textor/biblioteca, con autore e genere."""
    portale.risposte[f"{TEXTOR_BASE}biblioteca"] = (PORTALI / "textor_biblioteca.html").read_bytes()
    voci = Textor().catalogo(portale)
    assert portale.richieste == [f"{TEXTOR_BASE}biblioteca"]
    assert [v.codice for v in voci] == ["cronaca-di-prova", "lettere-di-pietro", "carte-di-prova"]
    c, e, d = voci
    assert c.titolo == "Anonimo di prova, Cronaca di prova" and c.tipo == "narrativa"
    assert (c.periodo, c.consistenza, c.doi) == ("sec. XIII", "3 testi", "10.5281/zenodo.1234567")
    assert e.titolo == "Pietro di prova, Liber" and e.tipo == "epistolare"
    assert d.titolo == "Carte di prova" and d.tipo == "documentaria"


@pytest.mark.req("REQ-CON-07")
def test_catalogo_textor_biblioteca_vuota_usa_la_pagina_principale(portale):
    portale.risposte[f"{TEXTOR_BASE}biblioteca"] = b"<html><body>in allestimento</body></html>"
    assert [v.codice for v in Textor().catalogo(portale)] == ["cronaca-di-prova", "epistole-di-prova"]
    assert portale.richieste == [f"{TEXTOR_BASE}biblioteca", TEXTOR_BASE]


@pytest.mark.req("REQ-CON-07")
def test_catalogo_mezzogiorno(portale):
    voci = Mezzogiorno().catalogo(portale)
    assert [v.codice for v in voci] == ["ed01", "ed02", "st01"]
    v1, v2, st = voci
    assert (v1.gruppo, v1.titolo, v1.periodo, v1.consistenza, v1.dimensione) == (
        "I Registri, un archivio per volume", "Vol. I", "1265-1269", "3 doc.", "0.1 MB")
    assert v1.url == f"{MEZZOGIORNO_BASE}tei_ed01.zip" and v1.note == "" and v1.tipo == "documentaria"
    assert v2.note == "correzioni OCR"
    assert st.gruppo == "altre edizioni" and st.tipo == "epistolare" and st.note == "note dei curatori escluse"


@pytest.mark.req("REQ-CON-07")
def test_pagina_irriconoscibile():
    with pytest.raises(ErrorePortale, match="nessuna edizione"):
        Textor().catalogo(lambda url: b"<html><body>manutenzione</body></html>")
    with pytest.raises(ErrorePortale, match="nessuna edizione"):
        Mezzogiorno().catalogo(lambda url: b"<html><body><table><tr><td>x</td></tr></table></body></html>")


@pytest.mark.req("REQ-CON-07")
def test_aggiorna_catalogo_nuove_cambiate_sparite(db, portale):
    r = aggiorna_catalogo(fetch=portale)
    assert r == {"textor": {"edizioni": 2, "nuove": 2, "cambiate": 0, "non_piu_elencate": 0},
                 "mezzogiorno-medievale": {"edizioni": 3, "nuove": 3, "cambiate": 0, "non_piu_elencate": 0},
                 # un portale che non risponde non ferma gli altri
                 "openmgh": {"errore": f"{OPENMGH_ELENCO}: HTTP 404"}}
    assert Edizione.objects.count() == 5
    # il portale toglie una riga e cambia un titolo
    pagina = portale.risposte[MEZZOGIORNO_BASE].decode()
    pagina = pagina.replace("Vol. II", "Vol. II (seconda edizione)")
    pagina = pagina.replace(pagina[pagina.index('<tr><td>Epistole'):pagina.index('<tr><td>Riga senza')], "")
    portale.risposte[MEZZOGIORNO_BASE] = pagina.encode()
    r = aggiorna_catalogo(["mezzogiorno-medievale"], fetch=portale)
    assert r["mezzogiorno-medievale"] == {"edizioni": 2, "nuove": 0, "cambiate": 1, "non_piu_elencate": 1}
    assert Edizione.objects.get(codice="ed02").titolo == "Vol. II (seconda edizione)"
    assert Edizione.objects.get(codice="st01").presente is False


@pytest.mark.req("REQ-CON-07")
def test_catalogo_ritrova_le_fonti_gia_importate(db, portale):
    fonte = Source.objects.create(slug="mm-ed01", title="Registro", portal="Mezzogiorno medievale",
                                  connector="mezzogiorno-medievale", kind="documentaria")
    aggiorna_catalogo(fetch=portale)
    assert Edizione.objects.get(codice="ed01").fonte == fonte
    assert Edizione.objects.get(codice="ed02").fonte is None


@pytest.mark.req("REQ-CON-08", "REQ-CON-01")
def test_importa_textor_dal_portale_poi_nessuna_novita(db, portale):
    aggiorna_catalogo(["textor"], fetch=portale)
    ed = Edizione.objects.get(codice="cronaca-di-prova")
    versione, nuova = importa_edizione(ed, fetch=portale)
    assert nuova and versione.documents.exists() is not None
    fonte = versione.source
    assert (fonte.slug, fonte.portal, fonte.portal_url, fonte.kind, fonte.editor) == (
        "cronaca-di-prova", "Textor", f"{TEXTOR_BASE}cronaca-di-prova", "narrativa", "Anna Rossi, Bruno Bianchi")
    ed.refresh_from_db()
    assert ed.fonte == fonte and ed.esito.startswith(f"nuova versione {versione.pk}")
    # stesso contenuto, ma rigenerato da Textor con un'altra data: nessuna versione nuova
    portale.risposte[f"{TEXTOR_BASE}sito.php?e=cronaca-di-prova&data=tei"] = (
        (FIXTURES / "textor_minimo.xml").read_text(encoding="utf-8")
        .replace("il 2026-", "il 2027-").encode("utf-8"))
    again, nuova = importa_edizione(ed, fetch=portale)
    assert not nuova and again == versione and SourceVersion.objects.count() == 1
    ed.refresh_from_db()
    assert ed.esito == f"nessuna novità: il contenuto coincide con la versione {versione.pk}"


@pytest.mark.req("REQ-CON-08", "REQ-NF-09")
def test_importa_mezzogiorno_con_authority_del_portale(db, portale, settings, tmp_path):
    vecchi = tmp_path / "autorita-locali"            # authority configurati e diversi da quelli del portale
    vecchi.mkdir()
    (vecchi / "luoghi.xml").write_text("<TEI/>")
    settings.MEZZOGIORNO_AUTHORITY_DIR = str(vecchi)
    aggiorna_catalogo(["mezzogiorno-medievale"], fetch=portale)
    ed = Edizione.objects.get(codice="ed01")
    versione, nuova = importa_edizione(ed, fetch=portale)
    assert nuova and versione.source.slug == "mm-ed01" and versione.source.kind == "documentaria"
    assert versione.documents.count() == 7          # come importando la cartella ed01 (test_mezzogiorno)
    companion = versione.stored_path.parent / f"{versione.stored_path.name}-autorita"
    assert (companion / "luoghi.xml").read_bytes() == (MM / "luoghi.xml").read_bytes()
    assert f"{MEZZOGIORNO_BASE}luoghi.xml" in portale.richieste


@pytest.mark.req("REQ-CON-08")
def test_errore_del_portale_registrato(db, portale):
    aggiorna_catalogo(["mezzogiorno-medievale"], fetch=portale)
    ed = Edizione.objects.get(codice="ed02")                # l'archivio non c'è: 404
    with pytest.raises(ErrorePortale):
        importa_edizione(ed, fetch=portale)
    ed.refresh_from_db()
    assert ed.esito.startswith("errore:") and "404" in ed.esito and ed.fonte is None
    portale.risposte[f"{MEZZOGIORNO_BASE}tei_ed02.zip"] = b"<html>non uno zip</html>"
    with pytest.raises(ErrorePortale, match="non ha restituito un archivio zip"):
        importa_edizione(ed, fetch=portale)


@pytest.mark.req("REQ-CON-08")
def test_aggiorna_seguite_continua_dopo_un_errore(db, portale):
    aggiorna_catalogo(fetch=portale)
    Edizione.objects.filter(codice__in=["ed01", "ed02", "cronaca-di-prova"]).update(segui=True)
    esiti = aggiorna_seguite(fetch=portale)
    per_codice = {Edizione.objects.get(pk=e["edizione"]).codice: e for e in esiti}
    assert per_codice["ed01"]["nuova"] and per_codice["cronaca-di-prova"]["nuova"]
    assert "404" in per_codice["ed02"]["errore"]
    assert all(not e.get("nuova") for e in aggiorna_seguite(fetch=portale) if "errore" not in e)


@pytest.mark.req("REQ-CON-07", "REQ-CON-08")
def test_comandi(db, portale, monkeypatch, capsys):
    import apps.sources.catalogo as catalogo
    monkeypatch.setattr(catalogo, "http_fetch", portale)
    call_command("aggiorna_catalogo")
    assert "mezzogiorno-medievale: 3 edizioni, 3 nuove" in capsys.readouterr().out
    call_command("aggiorna_fonte", "ed01", "--segui")
    out = capsys.readouterr().out
    assert "fonte «mm-ed01»: nuova versione" in out and Edizione.objects.get(codice="ed01").segui
    call_command("aggiorna_fonte", "--seguite")
    assert "ed01: nessuna novità" in capsys.readouterr().out
    from django.core.management.base import CommandError
    with pytest.raises(CommandError, match="non trovata"):
        call_command("aggiorna_fonte", "inesistente")
    with pytest.raises(CommandError, match="--seguite"):
        call_command("aggiorna_fonte")
    with pytest.raises(CommandError, match="404"):
        call_command("aggiorna_fonte", "ed02")


@pytest.mark.req("REQ-CON-07", "REQ-CON-08")
def test_api_del_catalogo(db, portale, monkeypatch):
    import apps.sources.catalogo as catalogo
    monkeypatch.setattr(catalogo, "http_fetch", portale)
    c = Client(HTTP_HOST="localhost")
    assert c.post("/api/catalogo/aggiorna/").status_code == 403         # solo amministratori
    admin = get_user_model().objects.create_user("admin", password="x" * 20, is_staff=True)
    c.force_login(admin)
    r = c.post("/api/catalogo/aggiorna/")
    assert r.status_code == 202 and r.json()["esito"]["textor"]["nuove"] == 2
    lista = c.get("/api/catalogo/").json()
    assert len(lista) == 5 and {e["portale"] for e in lista} == {"textor", "mezzogiorno-medievale"}
    assert [e["codice"] for e in c.get("/api/catalogo/?portale=textor&q=epistole").json()] == ["epistole-di-prova"]
    ed = Edizione.objects.get(codice="ed01")
    r = c.post(f"/api/catalogo/{ed.pk}/importa/")
    assert r.status_code == 202 and r.json()["esito"]["nuova"] is True
    assert c.get("/api/catalogo/?importata=si").json()[0]["fonte_slug"] == "mm-ed01"
    assert c.get("/api/catalogo/?importata=si").json()[0]["versioni"] == 1
    r = c.post(f"/api/catalogo/{ed.pk}/segui/", {"segui": True}, content_type="application/json")
    assert r.json()["segui"] is True
    errata = Edizione.objects.get(codice="ed02")
    r = c.post(f"/api/catalogo/{errata.pk}/importa/")
    assert r.status_code == 502 and "404" in r.json()["errore"]


@pytest.mark.req("REQ-CON-08", "REQ-AGG-01")
def test_aggiornamento_notturno(db, portale, monkeypatch, settings):
    import apps.sources.catalogo as catalogo
    from apps.sources import tasks
    monkeypatch.setattr(catalogo, "http_fetch", portale)
    controlli = []
    monkeypatch.setattr(tasks, "controlli_dopo_importazione", lambda tid: controlli.append(1) or {"controlli": 1})
    assert "aggiornamento-fonti" in settings.CELERY_BEAT_SCHEDULE
    r = tasks.aggiornamento_notturno_fonti()
    assert r["catalogo"]["textor"]["nuove"] == 2 and r["edizioni"] == [] and controlli == []
    Edizione.objects.filter(codice="ed01").update(segui=True)
    r = tasks.aggiornamento_notturno_fonti()
    assert r["edizioni"][0]["nuova"] is True and controlli == [1]        # dopo una novità, i controlli
    assert tasks.aggiornamento_notturno_fonti()["edizioni"][0]["nuova"] is False and controlli == [1]
    assert tasks.importa_edizione_dal_portale(Edizione.objects.get(codice="cronaca-di-prova").pk)["nuova"]


@pytest.mark.req("REQ-CON-09")
def test_importare_fonti_e_riservato_agli_amministratori(db, portale, monkeypatch):
    import apps.sources.catalogo as catalogo
    monkeypatch.setattr(catalogo, "http_fetch", portale)
    admin = get_user_model().objects.create_user("admin", password="x" * 20, is_staff=True)
    c = Client(HTTP_HOST="localhost")
    c.force_login(admin)
    assert c.post("/api/catalogo/aggiorna/").status_code == 202
    ed = Edizione.objects.get(codice="ed01")
    c.logout()
    studioso = get_user_model().objects.create_user("studioso", password="x" * 20)
    for chi in (None, studioso):                      # anonimo, poi studioso con l'accesso ma senza essere amministratore
        if chi:
            c.force_login(chi)
        assert c.post("/api/catalogo/aggiorna/").status_code == 403
        r = c.post(f"/api/catalogo/{ed.pk}/importa/")
        assert r.status_code == 403
        if chi:
            assert r.json()["detail"] == "serve l'accesso come amministratore"
        assert c.post(f"/api/catalogo/{ed.pk}/segui/", {"segui": True}).status_code == 403
        assert c.get("/api/catalogo/").status_code == 200            # il catalogo si consulta
    assert not Edizione.objects.get(pk=ed.pk).segui and Edizione.objects.get(pk=ed.pk).fonte is None
    # nel pannello di amministrazione entra solo chi è amministratore
    assert c.get("/admin/sources/edizione/").status_code == 302


# ------------------------------------------------------------------ indici cambiati, archivio uguale (REQ-CON-15)
LUOGHI = f"{MEZZOGIORNO_BASE}luoghi.xml"


@pytest.fixture
def ed01(db, portale):
    aggiorna_catalogo(["mezzogiorno-medievale"], fetch=portale)
    ed = Edizione.objects.get(codice="ed01")
    importa_edizione(ed, fetch=portale)
    return ed


def cambia_indice(portale, vecchio: str, nuovo: str) -> bytes:
    prima = portale.risposte[LUOGHI]
    assert vecchio.encode() in prima
    portale.risposte[LUOGHI] = prima.replace(vecchio.encode(), nuovo.encode())
    return prima


@pytest.mark.req("REQ-CON-15")
def test_indice_cambiato_rilegge_la_versione(ed01, portale):
    from apps.prosopography.models import Entity
    valle = Entity.objects.get(external_ids__value="mm-luoghi#pl_valle")
    assert valle.latitude is None
    prima = cambia_indice(portale, 'Valle di Crati</placeName>',
                          'Valle di Crati</placeName><location><geo>39.5 16.2</geo></location>')
    versione, nuova = importa_edizione(ed01, fetch=portale)
    assert not nuova and versione.riletta and SourceVersion.objects.count() == 1
    assert versione.documents.count() == 7
    valle.refresh_from_db()
    assert (valle.latitude, valle.longitude) == (39.5, 16.2)
    ed01.refresh_from_db()
    assert "riletta con gli indici aggiornati" in ed01.esito
    # in uso l'indice nuovo; quello di prima resta, con la sua impronta nel nome
    companion = versione.stored_path.parent / f"{versione.stored_path.name}-autorita"
    assert (companion / "luoghi.xml").read_bytes() == portale.risposte[LUOGHI]
    vecchia = hashlib.sha256(prima).hexdigest()
    assert (companion / f"luoghi-{vecchia[:12]}.xml").read_bytes() == prima
    versione.refresh_from_db()
    assert versione.meta["rielaborazioni"][-1]["indici"]["luoghi.xml"]["da"] == vecchia
    assert versione.meta["authority"]["luoghi"]["sha256"] == hashlib.sha256(portale.risposte[LUOGHI]).hexdigest()
    # la volta dopo non c'è più nulla da fare
    versione, nuova = importa_edizione(ed01, fetch=portale)
    assert not nuova and versione.riletta is None


@pytest.mark.req("REQ-CON-15")
def test_indice_cambiato_altrove_non_tocca_l_edizione(ed01, portale):
    prima = cambia_indice(portale, "</listPlace>", '<place xml:id="pl_nuovo"><placeName xml:lang="it">Borgo mai citato'
                          '</placeName><idno type="URI">https://cancelleria-angioina.example/id/x</idno></place></listPlace>')
    versione, nuova = importa_edizione(ed01, fetch=portale)
    assert not nuova and versione.riletta is None and "rielaborazioni" not in versione.meta
    companion = versione.stored_path.parent / f"{versione.stored_path.name}-autorita"
    assert (companion / "luoghi.xml").read_bytes() == prima
    assert sorted(f.name for f in companion.iterdir()) == ["luoghi.xml", "persone.xml"]


@pytest.mark.req("REQ-CON-15")
def test_identificativo_corretto_nell_indice_si_segnala(ed01, portale):
    cambia_indice(portale, "entity/Q9000010<", "entity/Q9000099<")             # Napoli
    versione, _ = importa_edizione(ed01, fetch=portale)
    assert versione.riletta["identificativi_cambiati"] == ["mm-luoghi#pl_napoli"]
    ed01.refresh_from_db()
    assert "da controllare nelle schede: mm-luoghi#pl_napoli" in ed01.esito


@pytest.mark.req("REQ-CON-15")
def test_rilettura_fallita_lascia_tutto_com_era(ed01, portale, monkeypatch):
    from apps.sources import services
    prima = cambia_indice(portale, "entity/Q9000010<", "entity/Q9000099<")

    def rotta(versione):
        versione.documents.all().delete()
        raise RuntimeError("interrotta")
    monkeypatch.setattr(services, "rielabora_versione", rotta)
    with pytest.raises(RuntimeError):
        importa_edizione(ed01, fetch=portale)
    versione = SourceVersion.objects.get()
    assert versione.documents.count() == 7
    companion = versione.stored_path.parent / f"{versione.stored_path.name}-autorita"
    assert (companion / "luoghi.xml").read_bytes() == prima


@pytest.mark.req("REQ-CON-15", "REQ-CON-08")
def test_comando_per_tutte_le_edizioni_importate(ed01, portale, monkeypatch, capsys):
    import apps.sources.catalogo as catalogo
    monkeypatch.setattr(catalogo, "http_fetch", portale)
    assert not ed01.segui
    cambia_indice(portale, "entity/Q9000010<", "entity/Q9000099<")
    call_command("aggiorna_fonte", "--importate", "--portale", "mezzogiorno-medievale")
    out = capsys.readouterr().out
    assert out.startswith("ed01: versione") and "riletta" in out and "ed02" not in out
    call_command("aggiorna_fonte", "--importate", "--portale", "textor")
    assert capsys.readouterr().out == ""


@pytest.mark.req("REQ-CON-15")
def test_dopo_una_rilettura_si_rifanno_i_controlli(ed01, portale, monkeypatch):
    import apps.sources.catalogo as catalogo
    from apps.sources import tasks
    monkeypatch.setattr(catalogo, "http_fetch", portale)
    controlli = []
    monkeypatch.setattr(tasks, "controlli_dopo_importazione", lambda tid: controlli.append(1) or {})
    assert tasks.importa_edizione_dal_portale(ed01.pk)["riletta"] is False and controlli == []
    cambia_indice(portale, "entity/Q9000010<", "entity/Q9000099<")
    assert tasks.importa_edizione_dal_portale(ed01.pk)["riletta"] is True and controlli == [1]
