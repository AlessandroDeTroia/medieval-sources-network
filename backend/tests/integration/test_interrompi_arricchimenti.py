"""Arricchimenti: avanzamento con stima del tempo, interruzione da un amministratore e annullamento delle modifiche
(REQ-ARR-29).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import pytest
from django.core.cache import cache
from django.utils import timezone

from apps.notifications import attivita as att
from apps.notifications import avanzamento as av
from apps.notifications.models import Attivita
from apps.prosopography import arricchimenti as ar
from apps.prosopography.models import Arricchimento, Entity
from rfm import avanzamento


@pytest.fixture(autouse=True)
def cache_vuota():
    cache.clear()
    yield
    cache.clear()


@pytest.mark.req("REQ-ARR-29")
def test_quota_annidata_fasi_e_stima_del_tempo(monkeypatch):
    visti = []
    for x in avanzamento.ciclo([1, 2]):                          # senza nessuno che segue: niente da fare
        avanzamento.passo("x")
    avanzamento.controlla()
    with avanzamento.fasi("a", "b") as fase:
        fase("b")
    monkeypatch.setattr(avanzamento, "OGNI_SECONDI", 0)
    with avanzamento.segui(visti.append):
        with avanzamento.fasi("lettura", "calcolo") as fase:
            fase("lettura")
            fase("calcolo")
            for i in avanzamento.ciclo(range(4), fase="schede"):
                for _ in avanzamento.ciclo(iter(range(2)), totale=2):
                    avanzamento.passo("dentro")
                if i == 1:
                    break
            fase("non prevista")                                 # resta dov'era
        for _ in avanzamento.ciclo(iter([1, 2])):              # senza totale: nessuna quota
            pass
    assert visti[0]["quota"] == 0 and visti[0]["restano_s"] is None
    quote = [v["quota"] for v in visti]
    a_meta = [v for v in visti if v["passi"] == [[1, 2], [1, 4], [0, 2]]][-1]
    assert a_meta["quota"] == pytest.approx(.5 + .5 * .25) and a_meta["fase"] == "calcolo · schede · dentro"
    assert max(quote) <= 1 and quote.index(.5) < len(quote) - 1
    assert any(v["restano_s"] is not None for v in visti)
    doppie = []
    with avanzamento.segui(doppie.append), avanzamento.fasi("coppie") as fase:
        fase("coppie")
        for _ in avanzamento.ciclo([1], fase="coppie"):
            pass
    assert {v["fase"] for v in doppie} <= {"", "coppie"}           # la stessa fase non si ripete


def _modulo(monkeypatch, esegui):
    monkeypatch.setitem(ar.MODULI, "prova", ar.Modulo("prova", "Prova", "", esegui))
    monkeypatch.setattr(ar.plugins, "get", lambda tipo, nome: type("I", (), {"version": "0", "references": []}))
    monkeypatch.setattr(avanzamento, "OGNI_SECONDI", 0)
    return Arricchimento.objects.create(modulo="prova", task_id="t-prova")


@pytest.mark.req("REQ-ARR-29")
def test_interrotto_a_meta_annulla_tutto(monkeypatch, db):
    def scrive(lavoro):
        for i in avanzamento.ciclo(range(5), fase="schede"):
            Entity.objects.create(kind="person", label=f"Prova {i}")
            if i == 2:
                av.chiedi_interruzione("t-prova")
        return {"scritte": 5}
    lavoro = ar.esegui(_modulo(monkeypatch, scrive))
    assert lavoro.stato == "interrotto" and lavoro.esito == {} and "annullate" in lavoro.errore and lavoro.finito_il
    assert not Entity.objects.filter(label__startswith="Prova").exists()
    letto = av.leggi("t-prova")
    assert letto["interruzione_chiesta"] is True and letto["passi"] == [[3, 5]]


@pytest.mark.req("REQ-ARR-29")
def test_interrotto_dopo_l_ultimo_passo_e_errore_annullano_tutto(monkeypatch, db):
    def tardi(lavoro):
        Entity.objects.create(kind="person", label="Prova tardi")
        av.chiedi_interruzione("t-prova")                         # dopo l'ultima segnalazione del ciclo
        return {}
    assert ar.esegui(_modulo(monkeypatch, tardi)).stato == "interrotto"

    def rotto(lavoro):
        Entity.objects.create(kind="person", label="Prova rotta")
        raise RuntimeError("guasto")
    cache.clear()
    lavoro = ar.esegui(_modulo(monkeypatch, rotto))
    assert lavoro.stato == "errore" and lavoro.errore == "RuntimeError: guasto" and lavoro.esito == {}
    assert not Entity.objects.filter(label__startswith="Prova").exists()

    def buono(lavoro):
        Entity.objects.create(kind="person", label="Prova buona")
        return {"scritte": 1}
    lavoro = ar.esegui(_modulo(monkeypatch, buono))
    assert lavoro.stato == "finito" and lavoro.esito == {"scritte": 1}
    assert Entity.objects.filter(label="Prova buona").exists() and av.leggi("t-prova")["quota"] == 0


@pytest.mark.req("REQ-ARR-29")
def test_interrompere_dal_pannello_e_dalle_attivita(client_amministratore, client_studioso, monkeypatch):
    lavoro = _modulo(monkeypatch, lambda lavoro: {})
    att_ = Attivita.objects.create(tipo="arricchimento", compito="apps.prosopography.tasks.esegui_arricchimento",
                                   titolo="Arricchimento: prova", oggetto=f"arricchimento:{lavoro.pk}",
                                   task_id="t-prova", stato="in coda")
    assert client_studioso.post(f"/api/arricchimenti/{lavoro.pk}/interrompi/").status_code == 403
    assert client_studioso.post(f"/api/attivita/{att_.pk}/interrompi/").status_code == 403
    monkeypatch.setattr("celery.current_app.control.revoke", lambda tid: (_ for _ in ()).throw(OSError("broker")))
    d = client_amministratore.get("/api/attivita/").json()["attivita"][0]
    assert d["interrompibile"] is True and d["avanzamento"] is None
    r = client_amministratore.post(f"/api/attivita/{att_.pk}/interrompi/")
    assert r.status_code == 202 and r.json()["stato"] == "interrotta" and r.json()["interrompibile"] is False
    lavoro.refresh_from_db()
    assert lavoro.stato == "interrotto" and av.interruzione_chiesta("t-prova")
    assert ar.esegui(lavoro).stato == "interrotto"               # il lavoro che parte comunque non fa nulla
    assert client_amministratore.post(f"/api/arricchimenti/{lavoro.pk}/interrompi/").status_code == 409
    assert client_amministratore.post(f"/api/attivita/{att_.pk}/interrompi/").status_code == 409
    assert client_amministratore.post("/api/attivita/999999/interrompi/").status_code == 404
    assert ar.interrompi(lavoro).stato == "interrotto"            # già finito: nulla da fare

    # in corso: si chiede l'interruzione, l'avanzamento si vede nel pannello e nelle attività
    cache.clear()
    in_corso = Arricchimento.objects.create(modulo="prova", stato="in corso", task_id="t-due", iniziato_il=timezone.now())
    a2 = Attivita.objects.create(tipo="arricchimento", compito="x", titolo="Arricchimento: prova",
                                 oggetto=f"arricchimento:{in_corso.pk}", task_id="t-due", stato="in corso")
    with avanzamento.segui(av.registro("t-due")):
        for _ in avanzamento.ciclo(range(4)):
            pass
    assert client_amministratore.get(f"/api/arricchimenti/{in_corso.pk}/").json()["avanzamento"]["quota"] == 1
    d = next(x for x in client_amministratore.get("/api/attivita/").json()["attivita"] if x["id"] == a2.pk)
    assert d["avanzamento"]["passi"] == [[4, 4]]
    r = client_amministratore.post(f"/api/arricchimenti/{in_corso.pk}/interrompi/")
    assert r.status_code == 202 and r.json()["stato"] == "in corso" and av.interruzione_chiesta("t-due")
    with pytest.raises(avanzamento.Interrotto):
        av.registro("t-due")({"quota": .5})
    av.registro("")({"quota": .5})                                # nessun lavoro da seguire
    assert av.leggi("") is None
    av.dimentica("t-due")
    assert not av.interruzione_chiesta("t-due")

    # dalle attività: senza scheda di arricchimento, o di un altro tipo
    orfana = Attivita.objects.create(tipo="arricchimento", compito="x", titolo="?", oggetto="arricchimento:999999",
                                     stato="in corso")
    assert client_amministratore.post(f"/api/attivita/{orfana.pk}/interrompi/").status_code == 404
    altra = Attivita.objects.create(tipo="importazione", compito="x", titolo="?", stato="in corso")
    assert client_amministratore.post(f"/api/attivita/{altra.pk}/interrompi/").status_code == 409
    senza_id = Arricchimento.objects.create(modulo="prova", stato="in corso")
    a3 = Attivita.objects.create(tipo="arricchimento", compito="x", titolo="?", oggetto=f"arricchimento:{senza_id.pk}",
                                 task_id="t-tre", stato="in corso")
    assert client_amministratore.post(f"/api/attivita/{a3.pk}/interrompi/").status_code == 202
    assert av.interruzione_chiesta("t-tre")


@pytest.mark.django_db
@pytest.mark.req("REQ-ARR-29")
def test_attivita_interrotta_registrata():
    a = Attivita.objects.create(tipo="arricchimento", compito="apps.prosopography.tasks.esegui_arricchimento",
                                titolo="x", task_id="t-4", stato="in corso")

    class Richiesta:
        id = "t-4"

    class Compito:
        request = Richiesta()
    att._finita(sender=Compito(), result={"stato": "interrotto", "esito": {}, "errore": "x"})
    a.refresh_from_db()
    assert a.stato == "interrotta" and a.esito == "Interrotto da un amministratore: le modifiche sono state annullate"
    att._finita(sender=Compito(), result={"stato": "finito", "esito": {"n": 1}, "errore": ""})
    a.refresh_from_db()
    assert a.stato == "finita"


@pytest.mark.req("REQ-ARR-29")
def test_stima_con_la_velocita_recente(monkeypatch):
    ore = iter([0, 0, 0, 10, 20, 30, 40, 100])                  # inizio, segui, contatore, poi un passo per riga
    monkeypatch.setattr(avanzamento.time, "monotonic", lambda: next(ore))
    monkeypatch.setattr(avanzamento, "OGNI_SECONDI", 0)
    monkeypatch.setattr(avanzamento, "FINESTRA_SECONDI", 60)
    visti = []
    with avanzamento.segui(visti.append), avanzamento.contatore(100, "coppie") as c:
        c.avanza(1)                                                # t=10: 1% → nessuna stima
        c.avanza(9)                                                # t=20: 10%, 20 s dall'inizio → velocità recente
        c.avanza(10)                                               # t=30
        c.avanza(10)                                               # t=40
        c.avanza(10)                                               # t=100: 40%, finestra ristretta all'ultimo minuto
    assert visti[2]["restano_s"] is None
    assert visti[3]["restano_s"] == pytest.approx(.9 * 20 / .1)
    # nell'ultimo minuto (da t=40) la velocità è scesa: la stima la segue invece della media dall'inizio
    assert visti[-1]["quota"] == .4 and visti[-1]["restano_s"] == pytest.approx(.6 * 60 / .1)
    assert visti[-1]["fase"] == "coppie"


@pytest.mark.req("REQ-ARR-29")
def test_coppie_solo_con_una_fonte_sono_le_stesse():
    from rfm import abbinamento as ab
    cfg = ab.carica()
    nomi = ["Iohannes de Capua", "Iohannes de Capua", "Iohannes de Capua miles", "Iohannes Pipinus",
            "Petrus de Vinea", "Petrus de Vinea", "Iacobus de Fano"]
    schede = [ab.scheda(i, {f"f{i % 3}"}, n, set(), cfg) for i, n in enumerate(nomi)]
    con = {0, 4}
    tutte = {(a.id, b.id) for a, b, _ in ab.candidate(schede)}
    solo = [(a.id, b.id) for a, b, _ in ab.candidate(schede, con)]
    assert set(solo) == {p for p in tutte if p[0] in con or p[1] in con} and len(solo) == len(set(solo))
    assert ab.candidate(schede, set()) == []
