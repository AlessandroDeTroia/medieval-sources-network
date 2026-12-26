"""Schede e fonti aperte a tutti con il portale riservato (REQ-NF-23): si legge, senza comandi e senza dati di lavoro.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import json
import re

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client
from django.utils import timezone

from apps.factoids.models import Factoid, Mention, Provenance, ReviewStatus
from apps.prosopography.models import DatoEsterno, Entity, ExternalId
from apps.sources.models import GruppoFonti, Source
from apps.sources.services import import_version
from config import pubblico
from config.accesso import LIBERI, PUBBLICABILI, controlla_sezioni_pubbliche
from tests.conftest import FIXTURES
from tests.integration.test_esplora_pubblica import ALTRI, SCRITTURE, _percorsi

CC = "https://creativecommons.org/licenses/by-nc-sa/4.0/"


@pytest.fixture
def ospite(db, settings):
    settings.ACCESSO_RISERVATO = True
    settings.SEZIONI_PUBBLICHE = ["esplora", "schede", "fonti"]
    settings.ALLOWED_HOSTS = ["localhost", "testserver"]
    cache.clear()
    return Client(HTTP_HOST="localhost", enforce_csrf_checks=True)


@pytest.fixture
def studioso(db):
    u = get_user_model().objects.create_user("mariarossi", password="parola-lunga-di-prova")
    c = Client(HTTP_HOST="localhost")
    c.force_login(u)
    return c


def _licenza(v, licenza):
    v.meta = {**(v.meta or {}), "licence": licenza}
    v.save()


def _citata():
    return Entity.objects.filter(mentions__isnull=False, merged_into__isnull=True, kind="person").distinct().order_by("pk").first()


def _letture(e, v):
    return ["/api/entita/", "/api/entita/faccette/", *(f"/api/entita/{e.pk}/{x}" for x in ("", "profilo/", "menzioni/", "esterni/", "presenze/", "linea/")),
            "/api/fonti/panoramica/", f"/api/versioni/{v.pk}/testo/", f"/api/versioni/{v.pk}/indice/"]


@pytest.mark.req("REQ-NF-23", "REQ-NF-10")
def test_si_leggono_solo_gli_indirizzi_di_schede_e_fonti_e_solo_con_get(versione, ospite, settings):
    _licenza(versione, CC)
    e = _citata()
    letture = [*_letture(e, versione), "/api/atti/", "/api/qualita/scheda/"]
    assert len(letture) == len(PUBBLICABILI["schede"]) + len(PUBBLICABILI["fonti"])
    for path in letture:
        assert ospite.get(path).status_code == 200, path
        for metodo in (*SCRITTURE, *ALTRI):
            r = getattr(ospite, metodo)(path, {}, content_type="application/json") if metodo in SCRITTURE else getattr(ospite, metodo)(path)
            assert r.status_code == 401, (metodo, path)
    pubblici = {p.replace("<id>", "1") for s in PUBBLICABILI.values() for p in s}
    chiusi = [p for p in sorted(set(_percorsi())) if p not in pubblici and not p.startswith(LIBERI)]
    assert {"/api/fonti/", "/api/versioni/1/", "/api/entita/1/separa/", "/api/anomalie/"} <= set(chiusi)
    assert [p for p in chiusi if ospite.get(p).status_code != 401] == []
    for path in (f"/api/entita/{e.pk}", f"/api/entita/{e.pk}/profilo/x/", "/api/entita/1;2/", f"/api/entita/{e.pk}/%0a"):
        assert ospite.get(path).status_code in (401, 404), path
    assert controlla_sezioni_pubbliche() == []
    settings.SEZIONI_PUBBLICHE = ["schede"]                                  # ogni sezione si apre da sola
    assert ospite.get("/api/entita/").status_code == 200
    assert ospite.get("/api/fonti/panoramica/").status_code == 401 and ospite.get("/api/esplora/").status_code == 401


@pytest.mark.req("REQ-NF-23")
def test_schede_senza_note_nomi_dei_revisori_e_identificativi_messi_da_parte(versione, ospite, studioso):
    e = _citata()
    e.attrs = {"titolo": "comes", "storia": [{"da": "mariarossi"}], "motivo_esclusione": "nota riservata", "note": "nota riservata",
               "attributo_futuro": "nota riservata"}
    e.save()
    ExternalId.objects.create(entity=e, scheme="wikidata", value="Q1")
    ExternalId.objects.create(entity=e, scheme="wikidata", value="Q2", ignored=True)
    ExternalId.objects.create(entity=e, scheme="source", value="#chiave-interna")
    d = ospite.get(f"/api/entita/{e.pk}/").json()
    assert d["attrs"] == {"titolo": "comes"} and "Q1" in [x["value"] for x in d["external_ids"]]
    assert not {"Q2", "#chiave-interna"} & {x["value"] for x in d["external_ids"]}
    elenco = ospite.get("/api/entita/").content.decode()
    assert "riservata" not in elenco and "mariarossi" not in elenco and "Q2" not in elenco and "chiave-interna" not in elenco
    assert "nota riservata" in studioso.get(f"/api/entita/{e.pk}/").content.decode()     # con l'accesso resta tutto


@pytest.mark.req("REQ-NF-23")
def test_schede_senza_menzioni_o_di_fonti_disattivate_non_esistono_per_chi_visita(versione, ospite, studioso):
    sola = Entity.objects.create(label="Senza menzioni", kind="person")
    e = _citata()
    assert "menzioni" not in ospite.get("/api/entita/faccette/").json()
    for domanda in ({}, {"menzioni": "senza"}, {"q": "Senza menzioni"}, {"stato": "tutte"}):
        assert sola.pk not in [x["id"] for x in ospite.get("/api/entita/", domanda).json()["results"]], domanda
    for coda in ("", "profilo/", "menzioni/", "esterni/", "presenze/"):
        assert ospite.get(f"/api/entita/{sola.pk}/{coda}").status_code == 404
        assert studioso.get(f"/api/entita/{sola.pk}/{coda}").status_code == 200
    variante = Entity.objects.create(label="Variante", kind="person", merged_into=e)
    assert ospite.get(f"/api/entita/{variante.pk}/").json()["merged_into"] == e.pk       # i vecchi indirizzi restano validi
    s = versione.source
    s.attiva = False
    s.save()
    assert ospite.get(f"/api/entita/{e.pk}/").status_code == 404
    assert ospite.get("/api/entita/").json()["count"] == 0


@pytest.mark.req("REQ-NF-23", "REQ-VAL-D7")
def test_relazioni_rifiutate_o_rinviate_e_vista_personale_non_escono(fonte, ospite, studioso):
    from apps.factoids.relazioni import applica
    applica(import_version(fonte, FIXTURES / "textor_relazioni.xml"))
    rel = Factoid.objects.filter(kind=Factoid.Kind.RELATION, subject__isnull=False).first()
    path = f"/api/entita/{rel.subject_id}/profilo/"
    prima = ospite.get(path).json()
    assert rel.pk in [r["id"] for r in prima["relazioni"]]
    rel.status = ReviewStatus.REJECTED
    rel.save()
    dopo = ospite.get(path).json()
    assert rel.pk not in [r["id"] for r in dopo["relazioni"]] and dopo["relazioni_totale"] == prima["relazioni_totale"] - 1
    assert rel.pk in [r["id"] for r in studioso.get(path).json()["relazioni"]]
    menzioni = f"/api/entita/{rel.subject_id}/menzioni/"
    n = ospite.get(menzioni).json()["count"]
    assert ospite.get(menzioni, {"vista": "personale", "versioni": "tutte"}).json()["count"] == n
    assert ospite.get(menzioni, {"fonte": fonte.pk}).json()["count"] == n
    assert ospite.get(menzioni, {"fonte": "x"}).status_code == 400


@pytest.mark.req("REQ-NF-23")
def test_dati_esterni_solo_letti_o_accettati_e_senza_chi_ha_deciso(versione, ospite, studioso):
    e = _citata()
    nascosta = Entity.objects.create(label="Scheda mai citata", kind="person")
    u = get_user_model().objects.get(username="mariarossi")
    base = {"entita": e, "archivio": "wikidata", "elemento": "Q1", "letto_il": timezone.now(), "tempo": {}}
    for i, stato in enumerate(DatoEsterno.Stato.values):
        DatoEsterno.objects.create(**base, tipo="carica", etichetta=f"carica {stato}", oggetto_qid=f"Q{i + 10}", stato=stato,
                                   motivazione="nota riservata", decisa_da=u)
    DatoEsterno.objects.create(**base, tipo="parentela", rapporto="padre", etichetta="", oggetto_qid="Q99", oggetto=nascosta, stato="informativo")
    path = f"/api/entita/{e.pk}/esterni/"
    r = ospite.get(path)
    assert {d["stato"] for d in r.json()} == {"informativo", "accettato"}
    assert "riservata" not in r.content.decode() and "mariarossi" not in r.content.decode()
    padre = next(d for d in r.json() if d["tipo"] == "parentela")
    assert padre["oggetto"] is None and padre["oggetto_scheda"] is None and "mai citata" not in r.content.decode()
    assert {d["stato"] for d in studioso.get(path).json()} >= {"proposta", "rifiutato"}


@pytest.mark.req("REQ-NF-23", "REQ-UI-27")
def test_elenco_delle_fonti_senza_revisione_ne_fonti_spente(versione, ospite, studioso):
    _licenza(versione, CC)
    Source.objects.create(slug="spenta", title="Fonte spenta", attiva=False, disattivata_motivo="nota riservata")
    Source.objects.create(slug="vuota", title="Mai importata")
    g = GruppoFonti.objects.create(nome="Serie", slug="serie")
    GruppoFonti.objects.create(nome="Gruppo vuoto", slug="vuoto")
    Source.objects.filter(pk=versione.source_id).update(gruppo=g)
    d = ospite.get("/api/fonti/panoramica/").json()
    assert [f["id"] for f in d["fonti"]] == [versione.source_id] and [x["nome"] for x in d["gruppi"]] == ["Serie"]
    f = d["fonti"][0]
    assert not {"revisione", "disattivata_motivo", "versioni"} & set(f) and set(f["in_uso"]) == {"id", "etichetta", "importata"}
    assert f["licenza"] == CC and f["testo_aperto"] is True and f["contenuto"]["menzioni"] > 0
    Source.objects.filter(pk=versione.source_id).update(gruppo=None)         # cambiare i gruppi si vede subito
    dopo = ospite.get("/api/fonti/panoramica/").json()
    assert dopo["fonti"][0]["gruppo"] is None and dopo["gruppi"] == []
    completo = studioso.get("/api/fonti/panoramica/").json()
    assert len(completo["fonti"]) == 3 and "revisione" in completo["fonti"][0]


@pytest.mark.req("REQ-NF-23")
def test_testo_intero_solo_con_una_licenza_che_lo_permette_e_nella_versione_in_uso(fonte, fixture_path, ospite, studioso):
    vecchia, nuova = import_version(fonte, FIXTURES / "textor_relazioni.xml"), import_version(fonte, fixture_path)
    for v in (vecchia, nuova):
        _licenza(v, CC)
    r = ospite.get(f"/api/versioni/{nuova.pk}/testo/").json()
    assert r["fonte"]["titolo"] == fonte.title and r["fonte"]["licenza"] == CC and r["documents"][0]["segments"]
    assert "attrs" not in r["documents"][0]
    assert ospite.get(f"/api/versioni/{nuova.pk}/testo/", {"documento": "1;2"}).status_code == 404
    assert ospite.get(f"/api/versioni/{vecchia.pk}/testo/").status_code == 404
    assert studioso.get(f"/api/versioni/{vecchia.pk}/testo/").status_code == 200
    for licenza, aperto in (("", False), ("Tutti i diritti riservati", False), ("https://example.org/licenza", False),
                            ("https://creativecommons.org/publicdomain/zero/1.0/", True), ("CC BY 4.0", True)):
        _licenza(nuova, licenza)
        for coda in ("testo", "indice"):
            r = ospite.get(f"/api/versioni/{nuova.pk}/{coda}/")
            assert r.status_code == (200 if aperto else 404), (licenza, coda)
            if not aperto:
                assert "non è aperto a tutti" in r.json()["errore"]
        assert ospite.get("/api/fonti/panoramica/").json()["fonti"][0]["testo_aperto"] is aperto
        assert studioso.get(f"/api/versioni/{nuova.pk}/testo/").status_code == 200


@pytest.mark.req("REQ-NF-23")
def test_nel_testo_non_escono_i_nomi_di_chi_ha_marcato_ne_le_menzioni_rifiutate(versione, ospite, studioso):
    _licenza(versione, CC)
    a, b = Mention.objects.filter(segment__document__version=versione).order_by("pk")[:2]
    Mention.objects.filter(pk=a.pk).update(provenance=Provenance.INTERPRETATION, resp="proposta 7 di mariarossi")
    Mention.objects.filter(pk=b.pk).update(resp="Curatrice dell'edizione")
    testo = f"/api/versioni/{versione.pk}/testo/"
    r = ospite.get(testo).content.decode()
    assert "mariarossi" not in r and "Curatrice" in r
    assert "mariarossi" not in ospite.get(f"/api/entita/{a.entity_id}/menzioni/").content.decode()
    assert "mariarossi" in studioso.get(testo).content.decode()


@pytest.mark.req("REQ-NF-23", "REQ-NF-13")
def test_motori_di_ricerca_trovano_schede_e_fonti_aperte(versione, ospite, settings):
    settings.MSN_URL_PUBBLICO = "https://network.cesura.info"
    settings.INDICE_MENZIONI = 1
    _licenza(versione, CC)
    e = _citata()
    robots = ospite.get("/robots.txt").content.decode()
    for riga in ("Allow: /schede$", "Allow: /schede/", "Disallow: /schede/*?", "Allow: /lettore/", "Allow: /api/entita/*/$",
                 "Allow: /api/fonti/panoramica/$", "Allow: /assets/", "Allow: /accedi$", "Allow: /privacy$",
                 "Allow: /anteprima.png$", "Crawl-delay: 5"):
        assert f"\n{riga}\n" in robots, riga
    assert "Allow: /revisione" not in robots and "Allow: /api/versioni/*/$" not in robots
    pagine = ospite.get("/sitemap-pagine.xml").content.decode()
    for p in ("/", "/fonti", "/schede", "/esplora", f"/lettore/{versione.pk}"):
        assert f"<loc>https://network.cesura.info{p}</loc>" in pagine
    assert "/bibliografia" not in pagine
    assert "sitemap-schede-1.xml" in ospite.get("/sitemap.xml").content.decode()
    assert f"/schede/{e.pk}</loc>" in ospite.get("/sitemap-schede-1.xml").content.decode()

    def testa(p, **k):
        return ospite.get("/api/seo/testa/", {"percorso": p, **k}).content.decode()
    for p in ("/fonti", "/schede", f"/schede/{e.pk}", f"/lettore/{versione.pk}"):
        assert "noindex" not in testa(p) and "canonical" in testa(p), p
    assert e.label in testa(f"/schede/{e.pk}")
    assert "noindex" in testa("/bibliografia") and "noindex" in testa("/revisione")
    corpo = testa("/", parte="corpo")
    assert all(f'href="{p}"' in corpo for p in ("/schede", "/fonti", "/esplora"))
    _licenza(versione, "")                                                    # testo chiuso: fuori anche dagli indici
    assert "noindex" in testa(f"/lettore/{versione.pk}") and "/lettore/" not in ospite.get("/sitemap-pagine.xml").content.decode()
    sola = Entity.objects.create(label="Mai citata da nessuno", kind="person")
    assert "noindex" in testa(f"/schede/{sola.pk}") and "Mai citata" not in testa(f"/schede/{sola.pk}")


@pytest.mark.req("REQ-NF-23", "REQ-NF-13")
def test_schede_quasi_vuote_fuori_dagli_indici(versione, ospite, settings):
    from config import seo
    settings.INDICE_MENZIONI = 1000
    e = _citata()
    ExternalId.objects.filter(entity=e).exclude(scheme="source").delete()
    Entity.objects.filter(pk=e.pk).update(provisional=True)
    path = f"/schede/{e.pk}"

    def negli_indici() -> bool:
        cache.clear()
        si = e.pk in seo._schede_indicizzabili()
        assert seo.scheda_da_indicizzare(Entity.objects.get(pk=e.pk)) is si           # lo stesso criterio nelle due forme
        assert ospite.get(f"/api/entita/{e.pk}/").json()["da_indicizzare"] is si
        html = ospite.get("/api/seo/testa/", {"percorso": path}).content.decode()
        assert ("noindex" not in html) is si and e.label in html                       # si legge comunque
        return si
    assert negli_indici() is False
    Entity.objects.filter(pk=e.pk).update(provisional=False)
    assert negli_indici() is True                                                      # rivista
    Entity.objects.filter(pk=e.pk).update(provisional=True)
    x = ExternalId.objects.create(entity=e, scheme="wikidata", value="Q1")
    assert negli_indici() is True                                                      # identificata
    x.ignored = True
    x.save()
    assert negli_indici() is False
    settings.INDICE_MENZIONI = Mention.objects.filter(entity=e).count()
    assert negli_indici() is True
    Entity.objects.filter(pk=e.pk).update(attrs={"escluso_dalle_reti": True})
    assert negli_indici() is False


@pytest.mark.req("REQ-NF-23")
def test_un_attributo_nuovo_resta_interno_finche_non_lo_si_apre():
    dati = {"attrs": {"nuovo": 1, "ruolo": "teste"}, "external_ids": []}
    assert pubblico.scheda(dati)["attrs"] == {"ruolo": "teste"}
    assert not re.search("storia|nota|motivo", json.dumps(pubblico.ATTRIBUTI))
