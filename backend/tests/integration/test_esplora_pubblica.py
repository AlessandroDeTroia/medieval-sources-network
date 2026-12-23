"""Esplora aperta a tutti con il portale riservato (REQ-NF-14): sola lettura, nient'altro.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import re

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client
from django.urls import URLPattern, URLResolver, get_resolver

from config.accesso import LIBERI, PUBBLICABILI
from tests.conftest import FIXTURES

PUBBLICI = sorted(PUBBLICABILI["esplora"])
SCRITTURE = ("post", "put", "patch", "delete")
ALTRI = ("head", "options")             # neppure questi: si legge solo con GET


@pytest.fixture
def visitatore(db, settings):
    settings.ACCESSO_RISERVATO = True
    settings.SEZIONI_PUBBLICHE = ["esplora"]
    cache.clear()                                   # le letture senza accesso si contano nella cache
    return Client(HTTP_HOST="localhost", enforce_csrf_checks=True)


def _percorsi(patterns=None, prefisso=""):
    """Ogni indirizzo dell'API, con 1 al posto delle parti variabili (id, slug…)."""
    for p in patterns if patterns is not None else get_resolver().url_patterns:
        testo = prefisso + str(p.pattern)
        if isinstance(p, URLResolver):
            yield from _percorsi(p.url_patterns, testo)
        elif isinstance(p, URLPattern):
            if "format" in testo:                   # i doppioni con il suffisso di formato di DRF
                continue
            t = re.sub(r"\(\?P<\w+>[^)]*\)", "1", testo)
            t = re.sub(r"<(?:\w+:)?\w+>", "1", t)
            t = t.replace("^", "").replace("$", "").replace("\\", "")
            if t.startswith("api/"):
                yield "/" + t


@pytest.mark.req("REQ-NF-14", "REQ-NF-10")
def test_esplora_si_legge_senza_accesso(versione, visitatore):
    s = visitatore.get("/api/sessione/").json()
    assert s["accesso_riservato"] is True and s["autenticato"] is False and s["sezioni_pubbliche"] == ["esplora"]
    rete = visitatore.get("/api/esplora/").json()
    a, b = rete["edges"][0][:2]
    parametri = {"/api/esplora/persone/": {"q": "a"}, "/api/esplora/legame/": {"a": a, "b": b},
                 "/api/esplora/relazioni/": {"entita": a, "con": b}}
    for path in PUBBLICI:
        r = visitatore.get(path, parametri.get(path, {}))
        assert r.status_code == 200, (path, r.status_code, r.content[:200])
    assert visitatore.get("/api/esplora/legame/", {"a": a, "b": b}).json()      # i passi del legame si leggono
    # la vista personale, senza accesso, resta la base comune
    assert visitatore.get("/api/esplora/", {"vista": "personale"}).json()["vista"]["tipo"] == "comune"


@pytest.mark.req("REQ-NF-14", "REQ-NF-10")
def test_senza_accesso_nessuna_scrittura_neppure_in_esplora(visitatore):
    for path in [*PUBBLICI, "/api/esplora/salva/"]:
        for metodo in (*SCRITTURE, *ALTRI):
            r = getattr(visitatore, metodo)(path, {}, content_type="application/json") if metodo in SCRITTURE \
                else getattr(visitatore, metodo)(path)
            assert r.status_code == 401, (metodo, path, r.status_code)


@pytest.mark.req("REQ-NF-14", "REQ-NF-10")
def test_senza_accesso_tutto_il_resto_dell_api_e_chiuso(visitatore):
    percorsi = sorted(set(_percorsi()))
    assert "/api/fonti/" in percorsi and "/api/entita/" in percorsi and "/api/esplora/salva/" in percorsi
    aperti = []
    for path in percorsi:
        if path in PUBBLICI or path.startswith(LIBERI):
            continue
        for metodo in ("get", "options", *SCRITTURE):
            r = getattr(visitatore, metodo)(path, {}, content_type="application/json") if metodo in SCRITTURE \
                else getattr(visitatore, metodo)(path)
            if r.status_code != 401:
                aperti.append((metodo, path, r.status_code))
    assert aperti == []
    # le varianti di un indirizzo pubblico non aprono nient'altro
    for path in ("/api/esplora", "/api/esplora/x/", "/api/esplora//", "/api/livelli/1/", "/api/multilivello/../fonti/"):
        assert visitatore.get(path).status_code in (401, 404), path
    assert visitatore.get("/admin/").status_code == 302                     # l'amministrazione chiede il suo accesso


@pytest.mark.req("REQ-NF-14")
def test_sezioni_pubbliche_solo_se_indicate_e_note(db, settings):
    cache.clear()
    c = Client(HTTP_HOST="localhost")
    settings.ACCESSO_RISERVATO = True
    settings.SEZIONI_PUBBLICHE = []
    assert c.get("/api/esplora/").status_code == 401
    assert c.get("/api/sessione/").json()["sezioni_pubbliche"] == []
    settings.SEZIONI_PUBBLICHE = ["revisione", "amministrazione"]        # non si possono aprire: ignorate
    assert c.get("/api/anomalie/").status_code == 401 and c.get("/api/fonti/").status_code == 401
    assert c.get("/api/sessione/").json()["sezioni_pubbliche"] == []
    settings.ACCESSO_RISERVATO = False                                   # portale aperto: la variabile non conta
    settings.SEZIONI_PUBBLICHE = ["esplora"]
    assert c.get("/api/sessione/").json()["sezioni_pubbliche"] == []


@pytest.mark.req("REQ-NF-14")
def test_con_l_accesso_esplora_resta_com_era(versione, visitatore):
    get_user_model().objects.create_user("tester", password="parola-lunga-di-prova")
    c = Client(HTTP_HOST="localhost")
    assert c.login(username="tester", password="parola-lunga-di-prova")
    assert c.get("/api/fonti/").status_code == 200
    assert c.get("/api/esplora/").status_code == 200


@pytest.mark.req("REQ-NF-14")
def test_letture_senza_accesso_limitate_per_indirizzo(visitatore, settings, monkeypatch):
    from config import accesso
    monkeypatch.setattr(accesso.LetturePubbliche, "THROTTLE_RATES", {"pubblica": "3/min"})
    assert [visitatore.get("/api/livelli/").status_code for _ in range(3)] == [200, 200, 200]
    r = visitatore.get("/api/livelli/")
    assert r.status_code == 429 and int(r["Retry-After"]) >= 1
    assert visitatore.get("/api/sessione/").status_code == 200              # entrare resta possibile


@pytest.mark.req("REQ-NF-14", "REQ-ANA-17")
def test_relazioni_per_esplora_senza_dati_della_revisione(fonte, visitatore):
    """Esplora legge le relazioni di una scheda da un indirizzo suo: senza rifiutate, senza chi le ha decise e le
    note; la coda della revisione resta chiusa."""
    from apps.factoids.models import Factoid, ReviewStatus
    from apps.factoids.relazioni import applica
    from apps.prosopography.models import Entity
    from apps.sources.services import import_version

    applica(import_version(fonte, FIXTURES / "textor_relazioni.xml"))
    galvano = Entity.objects.get(label="Galvano Lancia")
    rel = Factoid.objects.filter(kind=Factoid.Kind.RELATION, subject=galvano).first() \
        or Factoid.objects.filter(kind=Factoid.Kind.RELATION, obj=galvano).first()
    altra = rel.obj if rel.subject_id == galvano.pk else rel.subject
    tutte = visitatore.get("/api/esplora/relazioni/", {"entita": galvano.pk}).json()
    assert tutte["count"] >= 1
    voce = tutte["results"][0]
    assert {"soggetto", "oggetto", "tipo_etichetta", "contesto", "versione", "documento_id", "status"} <= set(voce)
    assert not {"decisa_da", "decisa_il", "nota", "resp"} & set(voce)
    coppia = visitatore.get("/api/esplora/relazioni/", {"entita": galvano.pk, "con": altra.pk}).json()
    assert rel.pk in [x["id"] for x in coppia["results"]]
    rel.status = ReviewStatus.REJECTED
    rel.save()
    dopo = visitatore.get("/api/esplora/relazioni/", {"entita": galvano.pk}).json()
    assert rel.pk not in [x["id"] for x in dopo["results"]] and dopo["count"] == tutte["count"] - 1
    for sbagliati in ({}, {"entita": "x"}, {"entita": galvano.pk, "con": "1;2"}):
        assert visitatore.get("/api/esplora/relazioni/", sbagliati).status_code == 400
    assert visitatore.get("/api/relazioni/", {"entita": galvano.pk}).status_code == 401


@pytest.mark.req("REQ-NF-14")
def test_variabile_scritta_a_mano_spazi_virgolette_maiuscole(db, settings):
    from config.accesso import controlla_sezioni_pubbliche
    settings.ACCESSO_RISERVATO = True
    for scritta in ([" esplora"], ["esplora "], ['"esplora"'], ["Esplora"], ["ESPLORA", "esplora"]):
        settings.SEZIONI_PUBBLICHE = scritta
        cache.clear()
        c = Client(HTTP_HOST="localhost")
        assert c.get("/api/sessione/").json()["sezioni_pubbliche"] == ["esplora"], scritta
        assert c.get("/api/esplora/ambito/").status_code == 200, scritta
        assert controlla_sezioni_pubbliche() == []
    settings.SEZIONI_PUBBLICHE = ["esplora", "revisione"]
    assert [a.id for a in controlla_sezioni_pubbliche()] == ["msn.W001"]
    assert "revisione" in controlla_sezioni_pubbliche()[0].msg
    settings.SEZIONI_PUBBLICHE = ["esplora"]
    settings.ACCESSO_RISERVATO = False
    assert [a.id for a in controlla_sezioni_pubbliche()] == ["msn.W002"]
