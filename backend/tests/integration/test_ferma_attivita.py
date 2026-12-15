"""Registro delle attività, interruzione di qualsiasi lavoro, «Ferma tutto», controlli dentro l'importazione
(REQ-UI-31).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
from datetime import timedelta

import pytest
from celery import current_app
from django.core.cache import cache
from django.utils import timezone

from apps.notifications import attivita as att
from apps.notifications import avanzamento as av
from apps.notifications import lavori
from apps.notifications.models import Attivita, Notifica
from apps.prosopography.models import Arricchimento, Entity
from apps.quality import tasks as qt
from apps.quality.models import ValidationRun
from rfm import avanzamento


@pytest.fixture(autouse=True)
def cache_vuota():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def worker(monkeypatch):
    """Un worker finto: registra i comandi invece di mandarli."""
    comandi = []

    class Controllo:
        def revoke(self, *a, **k):
            comandi.append(("revoke", a, k))

        def purge(self):
            comandi.append(("purge", (), {}))
            return 7
    monkeypatch.setattr(lavori, "_eager", lambda: False)
    monkeypatch.setattr(current_app, "control", Controllo())
    return comandi


def _voce(**k):
    base = {"tipo": "importazione", "compito": "apps.sources.tasks.importa_edizione_dal_portale", "titolo": "Importazione",
            "stato": "in corso", "iniziata_il": timezone.now()}
    return Attivita.objects.create(**{**base, **k})


@pytest.mark.req("REQ-UI-31")
def test_ogni_compito_si_ferma_e_annulla(db, monkeypatch):
    from apps.networks.tasks import compute_network
    from apps.quality.tasks import run_checks
    from apps.sources.tasks import elimina_fonti, importa_edizione_dal_portale
    assert run_checks.atomico and compute_network.atomico and not importa_edizione_dal_portale.atomico
    assert not elimina_fonti.atomico and isinstance(run_checks, lavori.Compito)
    monkeypatch.setattr(avanzamento, "OGNI_SECONDI", 0)

    @current_app.task(atomico=True, name="prova.scrive")
    def scrive(n):
        for i in avanzamento.ciclo(range(n)):
            Entity.objects.create(kind="person", label=f"Prova {i}")
            if i == 1:
                av.chiedi_interruzione("t-scrive")
        return {"scritte": n}
    r = scrive.apply(args=[3], task_id="t-scrive").get()
    assert r == {"stato": "interrotto"} and not Entity.objects.filter(label__startswith="Prova").exists()
    assert scrive.apply(args=[3], task_id="t-scrive").get() == {"stato": "interrotto"}      # chiesto prima di partire
    tardi = []

    @current_app.task(atomico=True, name="prova.tardi")
    def tardivo():
        Entity.objects.create(kind="person", label="Prova tardi")
        av.chiedi_interruzione("t-tardi")              # dopo l'ultima segnalazione: il controllo finale lo ferma
        tardi.append(1)
        return 1
    assert tardivo.apply(task_id="t-tardi").get() == {"stato": "interrotto"} and tardi == [1]
    assert not Entity.objects.filter(label="Prova tardi").exists()
    assert scrive.apply(args=[1], task_id="t-buono").get() == {"scritte": 1}

    @current_app.task(name="prova.libero")
    def libero():
        Entity.objects.create(kind="person", label="Prova libera")
        av.chiedi_interruzione("t-libero")
        avanzamento.passo("x")
    assert libero.apply(task_id="t-libero").get() == {"stato": "interrotto"}
    assert Entity.objects.filter(label="Prova libera").exists()      # non atomico: le sue transazioni sono sue
    assert libero() is None                                          # chiamato come funzione: nessun lavoro da seguire


@pytest.mark.req("REQ-UI-31")
def test_interrompere_ogni_tipo(db, worker):
    coda = _voce(stato="in coda", task_id="t1", iniziata_il=None)
    assert lavori.interrompi(coda) == "in coda" and worker[-1] == ("revoke", ("t1",), {})
    coda.refresh_from_db()
    assert coda.stato == "interrotta" and coda.esito == "Annullata prima di partire" and av.interruzione_chiesta("t1")
    corso = _voce(task_id="t2")
    assert lavori.interrompi(corso) == "terminata"
    assert worker[-1] == ("revoke", ("t2",), {"terminate": True, "signal": "SIGTERM"})
    corso.refresh_from_db()
    assert corso.stato == "interrotta" and "annullate" in corso.esito
    assert lavori.interrompi(corso) == "già finita"
    vecchia = _voce(task_id="t3", iniziata_il=timezone.now() - timedelta(hours=att.ORE_SENZA_NOTIZIE + 1))
    n = len(worker)
    assert lavori.interrompi(vecchia) == "chiusa" and len(worker) == n          # nessun lavoro da terminare
    vecchia.refresh_from_db()
    assert "riavvio del worker" in vecchia.esito
    lav = Arricchimento.objects.create(modulo="confronto-fonte-schede", stato="in corso", task_id="t4")
    arr = _voce(tipo="arricchimento", oggetto=f"arricchimento:{lav.pk}", task_id="t4")
    assert lavori.interrompi(arr) == "richiesta"                                 # si ferma da sé, poco dopo
    arr.refresh_from_db()
    assert arr.stato == "in corso" and av.interruzione_chiesta("t4")
    assert lavori.interrompi(arr, forza=True) == "terminata"
    senza = _voce(tipo="arricchimento", oggetto="arricchimento:999999", task_id="")
    assert lavori.interrompi(senza, forza=True) == "terminata"


@pytest.mark.req("REQ-UI-31")
def test_comandi_al_worker(db, monkeypatch):
    assert lavori._al_worker("purge") is None                                   # in collaudo non c'è un worker
    monkeypatch.setattr(lavori, "_eager", lambda: False)

    class Rotto:
        def purge(self):
            raise ConnectionError("broker giù")
    monkeypatch.setattr(current_app, "control", Rotto())
    assert lavori._al_worker("purge") is None
    a = _voce(stato="in coda", task_id="t9")
    assert lavori.interrompi(a) == "in coda"                                    # la voce si chiude comunque


@pytest.mark.req("REQ-UI-31")
def test_ferma_tutto(client_amministratore, client_studioso, amministratore, worker):
    from django.contrib.auth import get_user_model
    altro = get_user_model().objects.create_superuser("admin2", "b@example.org", "x")
    _voce(stato="in coda", task_id="a", iniziata_il=None)
    _voce(task_id="b")
    _voce(task_id="c", iniziata_il=timezone.now() - timedelta(hours=att.ORE_SENZA_NOTIZIE + 2))
    _voce(stato="finita", task_id="d")
    Arricchimento.objects.create(modulo="relazioni-formule", stato="in corso")       # rimasto aperto, senza attività
    assert client_studioso.post("/api/attivita/ferma-tutto/").status_code == 403
    r = client_amministratore.post("/api/attivita/ferma-tutto/")
    assert r.status_code == 202 and r.json() == {"annullate_in_coda": 1, "interrotte_in_corso": 1, "chiuse_senza_notizie": 1,
                                                 "arricchimenti_chiusi": 1, "messaggi_tolti_dalla_coda": 7}
    assert worker[0] == ("purge", (), {})
    assert not Attivita.objects.filter(stato__in=["in coda", "in corso"]).exists()
    assert Attivita.objects.get(task_id="d").stato == "finita"
    assert Arricchimento.objects.get().stato == "interrotto"
    n = Notifica.objects.get(destinatario=altro)
    assert n.tipo == "attivita" and "1 in coda annullate, 1 in corso interrotte, 1 senza notizie chiuse" in n.testo
    assert not Notifica.objects.filter(destinatario=amministratore).exists()
    assert lavori.ferma_tutto()["annullate_in_coda"] == 0 and Notifica.objects.count() == 1    # niente da fermare


@pytest.mark.req("REQ-UI-31")
def test_interrompi_dall_api_e_revoca_dal_worker(client_amministratore, worker):
    a = _voce(task_id="t5")
    r = client_amministratore.post(f"/api/attivita/{a.pk}/interrompi/")
    assert r.status_code == 202 and r.json()["come"] == "terminata" and r.json()["stato"] == "interrotta"
    assert r.json()["interrompibile"] is False
    assert client_amministratore.post(f"/api/attivita/{a.pk}/interrompi/").status_code == 409
    lav = Arricchimento.objects.create(modulo="x", stato="in corso", task_id="t6")
    b = _voce(tipo="arricchimento", oggetto=f"arricchimento:{lav.pk}", task_id="t6")
    assert client_amministratore.post(f"/api/attivita/{b.pk}/interrompi/", {"subito": True}, format="json").json()["come"] == "terminata"

    class Richiesta:
        id = "t7"
    c = _voce(task_id="t7")
    lavori._revocata(request=Richiesta(), terminated=True)
    c.refresh_from_db()
    assert c.stato == "interrotta" and c.esito.startswith("Interrotta")
    d = _voce(stato="in coda", task_id="t8")
    Richiesta.id = "t8"
    lavori._revocata(request=Richiesta(), terminated=False)
    d.refresh_from_db()
    assert d.esito == "Annullata prima di partire"
    lavori._revocata(request=None)


@pytest.mark.req("REQ-UI-31")
def test_registro(client_amministratore, client_studioso, monkeypatch):
    monkeypatch.setattr("apps.notifications.api.PER_PAGINA", 2)
    adesso = timezone.now()
    _voce(stato="in coda", task_id="q", iniziata_il=None)
    _voce(task_id="r", tipo="controlli")
    _voce(task_id="s", iniziata_il=adesso - timedelta(hours=att.ORE_SENZA_NOTIZIE + 1))
    for i, st in enumerate(["finita", "finita", "errore", "interrotta"]):
        _voce(task_id=f"f{i}", stato=st)
    assert client_studioso.get("/api/attivita/registro/").status_code == 403
    r = client_amministratore.get("/api/attivita/registro/").json()
    assert r["conti"] == {"in coda": 1, "in corso": 1, "senza notizie": 1, "finita": 2, "errore": 1, "interrotta": 1}
    assert r["totale"] == 3 and r["pagina"] == 1 and len(r["attivita"]) == 2 and r["tipi"] == {"importazione": 2, "controlli": 1}
    assert all(a["interrompibile"] for a in r["attivita"])
    assert client_amministratore.get("/api/attivita/registro/", {"pagina": 2}).json()["attivita"][0]["task_id"] == "q"
    assert client_amministratore.get("/api/attivita/registro/", {"stato": "attive", "tipo": "controlli"}).json()["totale"] == 1
    sn = client_amministratore.get("/api/attivita/registro/", {"stato": "senza notizie"}).json()
    assert [a["task_id"] for a in sn["attivita"]] == ["s"] and sn["attivita"][0]["senza_notizie"] is True
    assert client_amministratore.get("/api/attivita/registro/", {"stato": "in corso"}).json()["totale"] == 1
    assert client_amministratore.get("/api/attivita/registro/", {"stato": "finita"}).json()["totale"] == 2
    assert client_amministratore.get("/api/attivita/registro/", {"stato": "tutte"}).json()["totale"] == 7
    assert client_amministratore.get("/api/attivita/registro/", {"stato": "boh"}).status_code == 400
    assert client_amministratore.get("/api/attivita/registro/", {"pagina": "x"}).status_code == 400


@pytest.mark.req("REQ-UI-31")
def test_controlli_parte_dell_importazione_una_volta_sola(fonte, monkeypatch):
    from apps.sources.tasks import import_source_version
    from tests.conftest import FIXTURES
    mia = _voce(task_id="imp-1")
    dopo = _voce(stato="in coda", task_id="imp-2", iniziata_il=None)
    assert qt.altre_importazioni("imp-1") is True
    assert qt.controlli_dopo_importazione("imp-1") == {"controlli": "rimandati all'ultima importazione"}
    dopo.stato = "finita"
    dopo.save()
    prima = ValidationRun.objects.filter(trigger=ValidationRun.Trigger.IMPORT).count()
    esplorate = []
    monkeypatch.setattr("apps.networks.explore.explore", lambda p: esplorate.append(p))
    r = qt.controlli_dopo_importazione("imp-1")
    assert ValidationRun.objects.filter(trigger=ValidationRun.Trigger.IMPORT).count() == prima + 1 and r["controlli"] > 0 and esplorate == [{}]
    _voce(task_id="imp-3", creata_il=mia.creata_il)          # partita insieme: la più recente li fa comunque
    Attivita.objects.filter(task_id="imp-3").update(creata_il=mia.creata_il + timedelta(seconds=5))
    assert qt.altre_importazioni("imp-1") is True and qt.altre_importazioni("imp-3") is False
    Attivita.objects.all().delete()
    from apps.networks.explore import ScopeError
    monkeypatch.setattr("apps.networks.explore.explore", lambda p: (_ for _ in ()).throw(ScopeError("vuoto")))
    esito = import_source_version.apply(args=[fonte.pk, str(FIXTURES / "textor_minimo.xml")], task_id="imp-9").get()
    assert esito["nuova"] is True and isinstance(esito["controlli"], int)
    a = Attivita.objects.get(task_id="imp-9")
    assert a.stato == "finita" and a.esito.endswith("controlli sull'intera base fatti")
    assert not Attivita.objects.filter(compito__endswith="portal_checks_after_import").exists()   # niente attività a sé
    assert qt.portal_checks_after_import.apply(task_id="vecchio").get()["controlli"] > 0
    assert att.riassumi("apps.sources.tasks.importa_edizione_dal_portale",
                        {"versione": 3, "nuova": True, "controlli": "rimandati all'ultima importazione"}) == \
        "Nuova versione 3 · controlli sull'intera base rimandati all'ultima importazione"
    assert att.riassumi("apps.sources.tasks.aggiornamento_notturno_fonti",
                        {"edizioni": [{"nuova": True}, {"nuova": False}, {"errore": "x"}], "controlli": 4}) == \
        "3 edizioni seguite: 1 con novità, 1 con errori · controlli sull'intera base fatti"
    assert att.riassumi("apps.quality.tasks.run_checks", {"stato": "interrotto"}).startswith("Interrotta")
