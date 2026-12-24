"""Il modulo «non-marcati»: nomi noti non marcati come menzioni inferite, date nel testo come proposte (REQ-ARR-10,
REQ-ARR-32, REQ-ARR-03, REQ-ARR-05).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import datetime

import pytest

from apps.factoids.models import Mention, Provenance, ReviewStatus
from apps.networks.cache import generazione
from apps.prosopography.models import Arricchimento, Entity
from apps.sources import opzioni
from apps.sources.models import DataNelTesto, Segment, SourceVersion
from apps.sources.non_marcate import cerca
from apps.sources.services import import_version
from tests.conftest import FIXTURES

PASSO = ("Iterum Gervasio de Matino venit, et Manfredus princeps; anno Domini millesimo ducentesimo quinquagesimo "
         "octavo, die X augusti, prime indictionis. Postea anno 1260.")


@pytest.fixture
def v1(fonte):
    v = import_version(fonte, FIXTURES / "textor_relazioni.xml")
    doc = v.documents.order_by("pk").first()
    Segment.objects.create(document=doc, index=999, text=PASSO)
    return v


def lavoro(fonte, chi):
    return Arricchimento.objects.create(modulo="non-marcati", parametri={"fonte": fonte.pk}, avviato_da=chi)


@pytest.mark.req("REQ-ARR-10", "REQ-ARR-32", "REQ-ARR-03")
def test_nomi_inferiti_e_date_proposte(amministratore, fonte, v1):
    g = generazione()
    esito = cerca(lavoro(fonte, amministratore))
    assert esito["passi"] >= 3 and generazione() > g
    nuove = Mention.objects.filter(resp__startswith="non-marcati ")
    gervasio = nuove.get(surface="Gervasio de Matino")
    assert gervasio.entity == Entity.objects.get(label="Gervasio de Matino")
    assert gervasio.provenance == Provenance.INFERENCE and gervasio.cert == "medium"
    assert gervasio.status == ReviewStatus.UNREVIEWED
    assert PASSO[gervasio.start:gervasio.end] == "Gervasio de Matino"
    assert not nuove.filter(surface="Manfredus").exists()              # nome nudo: non si inferisce
    assert esito["nomi"]["menzioni_inferite"] == nuove.count()
    assert esito["nomi"]["forme_scartate"]["nomi_nudi"] >= 1
    date = list(DataNelTesto.objects.order_by("start"))
    assert [(d.not_before, d.precisione, d.certezza) for d in date] == [
        (datetime.date(1258, 8, 10), "giorno", "high"), (datetime.date(1260, 1, 1), "anno", "medium")]
    assert date[0].evidenza["indizione"]["concorda"] is True and date[0].resp.startswith("non-marcati ")
    assert esito["date"] == {"date_proposte": 2, "per_precisione": {"giorno": 1, "anno": 1},
                             "per_stile_anno": {"come nel testo": 1, "non convertita": 1}, "indizione_discorde": 0,
                             "date_rifatte": 0}


@pytest.mark.req("REQ-ARR-05", "REQ-ARR-32")
def test_si_riesegue_senza_perdere_le_revisioni(amministratore, fonte, v1, client_amministratore, client_studioso):
    cerca(lavoro(fonte, amministratore))
    inferite = Mention.objects.filter(resp__startswith="non-marcati ")
    n = inferite.count()
    convalidata = inferite.first()
    convalidata.status = ReviewStatus.VALIDATED
    convalidata.save()
    prima, seconda = DataNelTesto.objects.order_by("start")
    url = f"/api/date-nel-testo/{prima.pk}/decidi/"
    assert client_studioso.post(url, {"esito": "accettata", "motivazione": "x"}).status_code == 403
    assert client_amministratore.post(url, {"esito": "forse", "motivazione": "x"}).status_code == 400
    r = client_amministratore.post(url, {"esito": "accettata", "motivazione": ""})
    assert r.status_code == 400 and "motivazione" in r.json()["errore"]
    r = client_amministratore.post(url, {"esito": "accettata", "motivazione": "data della clausola"})
    assert r.status_code == 200 and r.json()["stato"] == "accettata" and r.json()["decisa_da"]
    seg = Segment.objects.get(pk=prima.segmento_id)
    assert (seg.date_not_before, seg.date_not_after) == (datetime.date(1258, 8, 10), datetime.date(1258, 8, 10))
    r = client_amministratore.post(f"/api/date-nel-testo/{seconda.pk}/decidi/", {"esito": "accettata", "motivazione": "y"})
    assert r.json()["stato"] == "accettata" and r.json()["del_passo"] is False       # letta bene, ma il passo ha già la sua
    seg.refresh_from_db()
    assert seg.date_not_before == datetime.date(1258, 8, 10)
    assert client_amministratore.post(url, {"esito": "rifiutata", "motivazione": "z"}).status_code == 400   # già decisa
    # di nuovo: le decisioni restano, niente doppioni
    esito = cerca(lavoro(fonte, amministratore))
    assert Mention.objects.filter(pk=convalidata.pk, status=ReviewStatus.VALIDATED).exists()
    assert inferite.count() == n and esito["nomi"]["inferite_rifatte"] == n - 1
    assert esito["date"]["date_proposte"] == 0 and DataNelTesto.objects.count() == 2
    elenco = client_studioso.get("/api/date-nel-testo/", {"fonte": fonte.pk}).json()["results"]
    assert [(d["stato"], d["del_passo"]) for d in elenco] == [("accettata", True), ("accettata", False)]
    assert elenco[0]["contesto"]["data"].startswith("anno Domini millesimo") and elenco[0]["fonte_titolo"] == "Cronaca di prova"
    assert client_studioso.get("/api/date-nel-testo/", {"stato": "proposta"}).json()["count"] == 0


@pytest.mark.req("REQ-ARR-10", "REQ-ARR-25")
def test_dal_pannello_e_opzioni(amministratore, fonte, v1, client_amministratore):
    moduli = client_amministratore.get("/api/arricchimenti/moduli/").json()
    m = next(x for x in moduli if x["nome"] == "non-marcati")
    assert m["documentazione"] == "docs/non-marcati.md" and m["parametri"][0]["tipo"] == "fonte"
    opzioni.salva("enricher", "non-marcati", {"nomi": False, "anno_massimo": 1259}, amministratore)
    esito = cerca(lavoro(fonte, amministratore))
    assert "nomi" not in esito and esito["date"]["date_proposte"] == 1     # il 1260 è fuori dagli anni accettati
    r = client_amministratore.post("/api/arricchimenti/", {"modulo": "non-marcati", "fonte": fonte.pk})
    assert r.status_code == 202
    assert Arricchimento.objects.get(pk=r.json()["id"]).stato == "finito"


@pytest.mark.req("REQ-ARR-05", "REQ-ARR-10", "REQ-ARR-32")
def test_un_rifiuto_torna_solo_se_cambia_il_bersaglio(amministratore, fonte, v1):
    cerca(lavoro(fonte, amministratore))
    gervasio = Entity.objects.get(label="Gervasio de Matino")
    proposta = Mention.objects.get(resp__startswith="non-marcati ", surface="Gervasio de Matino")
    proposta.status = ReviewStatus.REJECTED
    proposta.save()
    data = DataNelTesto.objects.get(not_before=datetime.date(1260, 1, 1))
    data.stato = DataNelTesto.Stato.RIFIUTATA
    data.save()

    # stesso tratto, stessa scheda, stessa data: non tornano
    esito = cerca(lavoro(fonte, amministratore))
    stesso = Mention.objects.filter(segment=proposta.segment, start=proposta.start, entity=gervasio)
    nel_1260 = DataNelTesto.objects.filter(not_before=datetime.date(1260, 1, 1))
    assert stesso.count() == 1 and list(nel_1260.values_list("stato", flat=True)) == [DataNelTesto.Stato.RIFIUTATA]
    assert esito["date"]["date_proposte"] == 1                                    # solo quella del 1258, ancora in attesa

    # il rifiuto era per un'altra scheda e per un'altra data: sullo stesso tratto si propongono quelle nuove
    altra = Entity.objects.create(kind="person", label="Gervasio di Foggia")
    stesso.update(entity=altra)
    DataNelTesto.objects.filter(pk=data.pk).update(not_before=datetime.date(1206, 1, 1), not_after=datetime.date(1206, 12, 31))
    esito = cerca(lavoro(fonte, amministratore))
    nuova = Mention.objects.get(segment=proposta.segment, start=proposta.start, entity=gervasio)
    assert nuova.status == ReviewStatus.UNREVIEWED and nuova.provenance == Provenance.INFERENCE
    assert Mention.objects.get(pk=proposta.pk).status == ReviewStatus.REJECTED          # il rifiuto resta
    assert esito["date"]["date_proposte"] == 2
    assert nel_1260.get().stato == DataNelTesto.Stato.PROPOSTA                     # la proposta nuova, accanto al rifiuto


@pytest.mark.req("REQ-UI-41", "REQ-ARR-32")
def test_una_data_corretta_non_si_ripropone(amministratore, fonte, v1, client_amministratore):
    cerca(lavoro(fonte, amministratore))
    d = DataNelTesto.objects.get(not_before=datetime.date(1260, 1, 1))
    r = client_amministratore.post("/api/proposte/coda/decidi/", {
        "voci": [f"data:{d.pk}"], "esito": "correggi", "motivazione": "la data è quella che precede",
        "data_corretta": {"start": 0, "end": d.start - 1, "da": "1259"}}, format="json")
    assert r.json()["decise"] == [f"data:{d.pk}"], r.json()
    cerca(lavoro(fonte, amministratore))
    # né il tratto corretto né quello letto prima dal modulo tornano tra le proposte
    assert not DataNelTesto.objects.filter(segmento=d.segmento_id, stato=DataNelTesto.Stato.PROPOSTA).exists()


@pytest.mark.req("REQ-ARR-15")
def test_stile_dell_anno_dal_luogo_e_dalla_data_dell_edizione(amministratore, fonte, v1):
    doc = v1.documents.order_by("pk").first()
    testo = "Anno Domini millesimo ducentesimo tricesimo, die X octobris, ego Petrus."
    seg = Segment.objects.create(document=doc, index=1000, text=testo)

    def letta():
        cerca(lavoro(fonte, amministratore))
        return DataNelTesto.objects.get(segmento=seg)

    assert letta().evidenza["stile_anno"]["esito"] == "non documentato"
    doc.attrs = {**(doc.attrs or {}), "luogo_testo": "Barletta"}
    doc.save()
    d = letta()
    assert (d.not_before, d.not_after, d.precisione) == (datetime.date(1229, 10, 10), datetime.date(1230, 10, 10), "intervallo")
    # la data dell'edizione è già moderna: sceglie la lettura e non si tocca
    doc.date_not_before = doc.date_not_after = datetime.date(1229, 10, 10)
    doc.save()
    d = letta()
    assert d.not_before == d.not_after == datetime.date(1229, 10, 10) and d.evidenza["stile_anno"]["esito"] == "convertita"
    doc.refresh_from_db()
    assert doc.date_not_before == datetime.date(1229, 10, 10)
    opzioni.salva("enricher", "non-marcati", {"stile_anno": "come-scritto"}, amministratore)
    assert letta().not_before == datetime.date(1230, 10, 10)


@pytest.mark.req("REQ-ARR-05", "REQ-ARR-32", "REQ-UI-36")
def test_le_date_approvate_insieme_non_tornano(amministratore, fonte, v1, client_amministratore):
    """Un passo con più date: si approvano tutte in blocco, e a un nuovo avvio non ne torna nessuna."""
    cerca(lavoro(fonte, amministratore))
    tutte = {"filtri": {"tipi": "data", "stato": "attesa"}, "esito": "accetta", "motivazione": "lette bene"}
    r = client_amministratore.post("/api/proposte/coda/decidi/", tutte, format="json").json()
    assert r["per_tipo"] == {"data": {"decise": 2, "saltate": 0}} and r["errori"] == []
    assert cerca(lavoro(fonte, amministratore))["date"]["date_proposte"] == 0
    assert client_amministratore.get("/api/proposte/coda/", {"tipi": "data"}).json()["totale"] == 0


@pytest.mark.req("REQ-ARR-32", "REQ-VAL-G9")
def test_si_avvisa_che_il_passo_ha_gia_la_sua_data(amministratore, fonte, v1, client_amministratore):
    cerca(lavoro(fonte, amministratore))
    prima = DataNelTesto.objects.order_by("start").first()

    def avvisi():
        voci = client_amministratore.get("/api/proposte/coda/", {"tipi": "data"}).json()["risultati"]
        return [v["avvisi"] for v in voci]

    assert avvisi() == [[], []]
    client_amministratore.post(f"/api/date-nel-testo/{prima.pk}/decidi/", {"esito": "accettata", "motivazione": "x"})
    (uno,), = avvisi()
    assert "ha già la sua data" in uno and "1258-08-10" in uno


@pytest.mark.req("REQ-ARR-05", "REQ-ARR-32", "REQ-AGG-08")
def test_le_date_seguono_la_versione_in_uso(amministratore, fonte, v1, client_amministratore, tmp_path):
    """Con una versione nuova restano le date approvate, anche più d'una per passo, e la coda mostra solo le sue proposte."""
    testo = (FIXTURES / "textor_relazioni.xml").read_text(encoding="utf-8")
    un_passo = PASSO.replace("indictionis. Postea", "indictionis; postea")               # una frase sola, due date
    con_date = testo.replace("recessit.</p>", f"recessit. {un_passo}</p>")
    versioni = []
    for i, contenuto in enumerate((con_date, con_date.replace("venit. Ibi", "venit. Tunc ibi"))):
        f = tmp_path / f"v{i}.xml"
        f.write_text(contenuto, encoding="utf-8")
        versioni.append(import_version(fonte, f))
        SourceVersion.objects.filter(pk=versioni[-1].pk).update(outcome="accettato")
        cerca(lavoro(fonte, amministratore))
        assert DataNelTesto.objects.filter(segmento__document__version=versioni[i]).count() == 2
    coda = client_amministratore.get("/api/proposte/coda/", {"tipi": "data"}).json()
    assert {v["dettaglio"]["documento"]["versione"] for v in coda["risultati"]} == {versioni[1].pk} and coda["totale"] == 2
    assert client_amministratore.get("/api/proposte/da-decidere/").json()["date"] == 2

    client_amministratore.post("/api/proposte/coda/decidi/", {
        "filtri": {"tipi": "data"}, "esito": "accetta", "motivazione": "lette bene"}, format="json")
    f = tmp_path / "v2.xml"
    f.write_text(con_date.replace("venit. Ibi", "venit. Postea ibi"), encoding="utf-8")
    terza = import_version(fonte, f)
    SourceVersion.objects.filter(pk=terza.pk).update(outcome="accettato")
    assert cerca(lavoro(fonte, amministratore))["date"]["date_proposte"] == 0
    portate = DataNelTesto.objects.filter(segmento__document__version=terza).order_by("start")
    assert [(d.stato, d.del_passo) for d in portate] == [("accettata", True), ("accettata", False)]
    assert portate[0].segmento_id == portate[1].segmento_id
    assert portate[0].segmento.date_not_before == datetime.date(1258, 8, 10)
