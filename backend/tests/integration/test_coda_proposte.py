"""Coda unica delle proposte (REQ-UI-36): schede, citazioni, date, dati da Wikidata e relazioni in un elenco solo,
con filtri comuni e decisioni in blocco, anche miste, con l'anteprima.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from datetime import date

import pytest
from django.utils import timezone

from apps.factoids.models import (
    Factoid,
    Mention,
    PropostaMenzione,
    Provenance,
    ReviewStatus,
)
from apps.factoids.relazioni import assicura_vocabolario
from apps.prosopography.models import DatoEsterno, Entity, Proposta
from apps.sources.models import DataNelTesto, Segment
from rfm import relazioni

URL = "/api/proposte/coda/"
DECIDI = "/api/proposte/coda/decidi/"


@pytest.fixture
def coda(versione, client_studioso, studioso):
    """Una voce per tipo, tutte in attesa, più due relazioni."""
    tipi = assicura_vocabolario(relazioni.carica())
    m = Mention.objects.filter(segment__document__version=versione).select_related("segment", "entity").first()
    s = m.segment
    altra = Mention.objects.filter(segment=s).exclude(entity=m.entity).select_related("entity").first()
    a, b = m.entity, (altra.entity if altra else Entity.objects.exclude(pk=m.entity_id).filter(kind="person").first())
    luogo = Entity.objects.create(kind="place", label="Lucera di prova")
    lancia = Entity.objects.create(kind="person", label="Federico Lancia")
    i = s.text.index(m.surface)
    r = client_studioso.post("/api/proposte-citazioni/", {"segmento": s.pk, "start": i, "end": i + len(m.surface),
                                                         "entita": lancia.pk}, format="json")
    assert r.status_code == 201, r.json()
    Proposta.objects.create(autore=studioso, entita=lancia, tipo="escludi", nota="non è nelle fonti")
    DataNelTesto.objects.create(segmento=s, start=0, end=4, testo=s.text[:4], not_before=date(1266, 1, 1),
                                not_after=date(1266, 12, 31), precisione="anno", certezza="high", resp="prova")
    DatoEsterno.objects.create(entita=a, elemento="Q1", letto_il=timezone.now(), proprieta="P22", tipo="parentela",
                               rapporto="padre", oggetto=b, etichetta=b.label, stato=DatoEsterno.Stato.PROPOSTA)
    rel = [Factoid.objects.create(kind=Factoid.Kind.RELATION, segment=s, subject=a, obj=b, relation_type=tipi["fratello-di"],
                                  provenance=Provenance.INFERENCE, resp="rfm.relazioni.formule v0.5"),
           Factoid.objects.create(kind=Factoid.Kind.RELATION, segment=s, subject=a, obj=luogo, relation_type=tipi["origine-da"],
                                  provenance=Provenance.INFERENCE, resp="rfm.relazioni.formule v0.5")]
    return {"a": a, "b": b, "lancia": lancia, "relazioni": rel, "segmento": s, "tipi": tipi}


@pytest.mark.req("REQ-UI-36", "REQ-UI-32")
def test_tutti_i_tipi_in_un_elenco_con_conteggi_e_contatore(coda, client_amministratore):
    r = client_amministratore.get(URL)
    assert r.status_code == 200
    d = r.json()
    assert d["per_tipo"] == {"conflitto": 0, "scheda": 1, "citazione": 1, "data": 1, "wikidata": 1, "concordanza": 0, "relazione": 2,
                             "partecipazione": 0, "titolo": 0}
    assert d["totale"] == 6
    assert [v["tipo"] for v in d["risultati"]] == ["scheda", "citazione", "data", "wikidata", "relazione", "relazione"]
    assert all(v["stato"] == "attesa" and v["voce"] == f"{v['tipo']}:{v['id']}" for v in d["risultati"])
    rel = d["risultati"][4]
    assert [x["label"] for x in rel["schede"]] == [coda["a"].label, coda["b"].label]
    assert {p["ruolo"] for p in rel["contesto"]} >= {"soggetto", None}          # il passo con le schede evidenziate
    assert all(t["codice"] != "fratello-di" for t in rel["dettaglio"]["tipi_possibili"])
    cit = d["risultati"][1]
    assert [p["ruolo"] for p in cit["contesto"]] == [None, "proposta", None] and cit["autore"] == "studioso"
    # il contatore del menu conta tutto ciò che aspetta, relazioni comprese
    assert client_amministratore.get("/api/proposte/da-decidere/").json() == {
        "conflitti": 0, "schede": 1, "citazioni": 1, "date": 1, "wikidata": 1, "concordanze": 0, "relazioni": 2,
        "partecipazioni": 0, "titoli": 0, "totale": 6}
    # pagine esatte attraverso i tipi
    p = client_amministratore.get(URL, {"inizio": 3, "quante": 2}).json()
    assert [v["tipo"] for v in p["risultati"]] == ["wikidata", "relazione"] and p["totale"] == 6
    assert client_amministratore.get(URL, {"ordine": "recenti", "tipi": "relazione"}).json()["risultati"][0]["id"] == coda["relazioni"][1].pk


@pytest.mark.req("REQ-UI-36")
def test_filtri_comuni_e_filtri_che_escludono_i_tipi(coda, client_amministratore, versione):
    get = lambda **q: client_amministratore.get(URL, q).json()
    assert get(tipi="relazione,data")["totale"] == 3
    assert get(livello="parentela")["per_tipo"] == {"relazione": 1}          # i tipi a cui il filtro non si applica escono
    assert get(fonte=versione.source_id)["per_tipo"] == {"conflitto": 0, "citazione": 1, "data": 1, "concordanza": 0, "relazione": 2,
                                                     "partecipazione": 0, "titolo": 0}   # le schede non hanno fonte
    assert get(scheda=coda["lancia"].pk)["per_tipo"] == {"conflitto": 0, "scheda": 1, "citazione": 1, "data": 0, "wikidata": 0, "concordanza": 0, "relazione": 0,
                                                         "partecipazione": 0, "titolo": 0}
    assert get(scheda=coda["b"].pk, ruolo="bersaglio", tipi="relazione,wikidata")["totale"] == 2
    assert get(scheda=coda["b"].pk, ruolo="proposta", tipi="relazione,wikidata")["totale"] == 0
    assert get(q="Lucera di prova")["totale"] == 1
    assert get(stato="accettata")["totale"] == 0 and get(stato="tutte")["totale"] == 6
    for sbagliati in ({"tipi": "nulla"}, {"stato": "forse"}, {"scheda": "x"}, {"origine": "luna"}, {"inizio": "a"}, {"ruolo": "altro"}):
        assert client_amministratore.get(URL, sbagliati).status_code == 400


@pytest.mark.req("REQ-UI-36", "REQ-MOD-10")
def test_chi_non_amministra_vede_solo_le_sue_proposte_e_non_decide(coda, client_studioso, anonimo):
    d = client_studioso.get(URL).json()
    assert d["per_tipo"] == {"scheda": 1, "citazione": 1} and d["totale"] == 2
    assert client_studioso.post(DECIDI, {"voci": ["scheda:1"], "esito": "accetta"}, format="json").status_code == 403
    assert anonimo.get(URL).status_code in (401, 403)


@pytest.mark.req("REQ-UI-36", "REQ-ARR-17")
def test_decisione_mista_con_anteprima_motivazioni_e_voci_saltate(coda, client_amministratore):
    voci = [v["voce"] for v in client_amministratore.get(URL).json()["risultati"]]
    # accettare senza motivazione: date e Wikidata la chiedono sempre, gli altri no
    prova = client_amministratore.post(DECIDI, {"voci": voci, "esito": "accetta", "anteprima": True}, format="json").json()
    assert prova["prova"] and prova["per_tipo"]["relazione"] == {"decise": 2, "saltate": 0}
    assert prova["per_tipo"]["data"] == {"decise": 0, "saltate": 1} and prova["per_tipo"]["wikidata"]["saltate"] == 1
    assert Factoid.objects.filter(status=ReviewStatus.UNREVIEWED).count() == 2           # l'anteprima non decide
    fatto = client_amministratore.post(DECIDI, {"voci": voci, "esito": "accetta", "motivazione": "riletto il passo"},
                                       format="json").json()
    assert not fatto["prova"] and len(fatto["decise"]) == 6 and fatto["errori"] == []
    assert set(Factoid.objects.filter(kind=Factoid.Kind.RELATION).values_list("status", flat=True)) == {ReviewStatus.VALIDATED}
    assert PropostaMenzione.objects.get().stato == "accettata" and Proposta.objects.get().stato == "accettata"
    assert DataNelTesto.objects.get().stato == "accettata" and DatoEsterno.objects.get().stato == "accettato"
    assert client_amministratore.get("/api/proposte/da-decidere/").json()["totale"] == 0
    # una seconda volta: tutte saltate, con il perché
    di_nuovo = client_amministratore.post(DECIDI, {"voci": voci[:1], "esito": "rifiuta", "motivazione": "x"}, format="json").json()
    assert di_nuovo["decise"] == [] and di_nuovo["errori"][0]["errore"] == "è già accettata"


@pytest.mark.req("REQ-UI-36", "REQ-ARR-17")
def test_rifiutare_chiede_il_motivo_e_correggere_vale_solo_per_relazioni_compatibili(coda, client_amministratore):
    rel_persona, rel_luogo = coda["relazioni"]
    senza = client_amministratore.post(DECIDI, {"voci": [f"relazione:{rel_persona.pk}"], "esito": "rifiuta"}, format="json").json()
    assert senza["errori"] == [{"voce": f"relazione:{rel_persona.pk}", "errore": "per rifiutare serve una motivazione"}]
    r = client_amministratore.post(DECIDI, {"voci": [f"relazione:{rel_persona.pk}", f"relazione:{rel_luogo.pk}", "scheda:1"],
                                            "esito": "correggi", "tipo_relazione": "figlio-di", "motivazione": "filius"},
                                   format="json").json()
    assert r["decise"] == [f"relazione:{rel_persona.pk}"]
    errori = {e["voce"]: e["errore"] for e in r["errori"]}
    assert "vuole come oggetto una persona" in errori[f"relazione:{rel_luogo.pk}"]
    assert errori["scheda:1"] == "si corregge il tipo solo di una relazione"
    rel_persona.refresh_from_db()
    assert rel_persona.status == ReviewStatus.CORRECTED and rel_persona.relation_type.code == "figlio-di"
    assert rel_persona.nota == "filius" and rel_persona.decisa_da.username == "admin"
    for corpo in ({"voci": ["relazione:1"], "esito": "forse"}, {"voci": ["relazione:1"], "esito": "correggi"},
                  {"voci": ["relazione:1"], "esito": "correggi", "tipo_relazione": "boh"}, {"voci": "relazione:1", "esito": "accetta"},
                  {"voci": ["altro:1"], "esito": "accetta"}, {"filtri": "x", "esito": "accetta"}):
        assert client_amministratore.post(DECIDI, corpo, format="json").status_code == 400


@pytest.mark.req("REQ-UI-36")
def test_tutte_quelle_dei_filtri(coda, client_amministratore):
    filtri = {"tipi": "relazione", "livello": "parentela"}
    prova = client_amministratore.post(DECIDI, {"filtri": filtri, "esito": "rifiuta", "motivazione": "formula letta male",
                                                "anteprima": True}, format="json").json()
    assert prova["per_tipo"] == {"relazione": {"decise": 1, "saltate": 0}}
    client_amministratore.post(DECIDI, {"filtri": filtri, "esito": "rifiuta", "motivazione": "formula letta male"}, format="json")
    assert sorted(Factoid.objects.filter(kind=Factoid.Kind.RELATION).values_list("status", flat=True)) == [
        ReviewStatus.UNREVIEWED, ReviewStatus.REJECTED]
    assert client_amministratore.get(URL, {"stato": "rifiutata"}).json()["risultati"][0]["motivazione"] == "formula letta male"
    # le relazioni rifiutate non contano più: né in Esplora né nel contatore
    assert client_amministratore.get("/api/proposte/da-decidere/").json()["relazioni"] == 1


@pytest.mark.req("REQ-UI-36", "REQ-AGG-09")
def test_relazioni_di_fonti_spente_fuori_dalla_coda(coda, client_amministratore, versione):
    fonte = versione.source
    fonte.attiva = False
    fonte.save()
    assert client_amministratore.get(URL).json()["per_tipo"]["relazione"] == 0
    assert Segment.objects.filter(pk=coda["segmento"].pk).exists()


def _data_nel_passo(coda, tratto: str, da: date, a: date, **campi):
    """La proposta di data della coda, spostata su un tratto vero di un testo di prova."""
    s = coda["segmento"]
    s.text = "Actum anno Domini M°CC°LVIII°, die decimo augusti, prime indictionis, apud Fogiam."
    s.save()
    d = DataNelTesto.objects.get()
    d.start = s.text.index(tratto)
    d.end, d.testo, d.not_before, d.not_after = d.start + len(tratto), tratto, da, a
    for k, v in campi.items():
        setattr(d, k, v)
    d.save()
    return d, s


def _correggi(client, d, corretta, **altro):
    r = client.post(DECIDI, {"voci": [f"data:{d.pk}"], "esito": "correggi", "motivazione": "riletto", "data_corretta": corretta,
                             **altro}, format="json")
    return r.json() if r.status_code == 200 else r


@pytest.mark.req("REQ-UI-41", "REQ-ARR-32")
def test_una_data_si_accetta_corretta_nel_testo_e_nell_intervallo(coda, client_amministratore):
    d, s = _data_nel_passo(coda, "anno Domini M°CC°LVIII°", date(1257, 1, 1), date(1257, 12, 31), certezza="medium")
    intorno = client_amministratore.get(URL, {"tipi": "data"}).json()["risultati"][0]["dettaglio"]["intorno"]
    assert intorno["prima"] + intorno["data"] + intorno["dopo"] == s.text and intorno["inizio"] == 0
    fine = s.text.index(", apud")
    corretta = {"start": d.start, "end": fine, "da": "1258-08-10"}                 # il tratto arriva all'indizione
    assert _correggi(client_amministratore, d, corretta, anteprima=True)["decise"] == [f"data:{d.pk}"]
    d.refresh_from_db()
    assert d.stato == "proposta" and d.not_before == date(1257, 1, 1)                      # l'anteprima non tocca nulla
    assert _correggi(client_amministratore, d, corretta)["errori"] == []
    d.refresh_from_db(), s.refresh_from_db()
    assert d.stato == "accettata" and d.testo == s.text[d.start:d.end] and d.testo.endswith("prime indictionis")
    assert (d.not_before, d.not_after, d.precisione) == (date(1258, 8, 10), date(1258, 8, 10), "giorno")
    assert (s.date_not_before, s.date_not_after) == (date(1258, 8, 10), date(1258, 8, 10))
    assert d.evidenza["indizione"]["concorda"] is True and d.certezza == "high"
    assert d.evidenza["proposta"]["not_before"] == "1257-01-01" and d.evidenza["proposta"]["testo"] == "anno Domini M°CC°LVIII°"


@pytest.mark.req("REQ-UI-41")
def test_solo_il_testo_o_solo_l_intervallo(coda, client_amministratore):
    d, s = _data_nel_passo(coda, "anno Domini", date(1258, 1, 1), date(1258, 12, 31), certezza="low", metodo="numeri romani")
    _correggi(client_amministratore, d, {"start": d.start, "end": d.end + 11})             # con uno spazio in testa e senza date
    d.refresh_from_db()
    assert d.testo == "anno Domini M°CC°LVIII" and (d.precisione, d.certezza, d.metodo) == ("anno", "low", "numeri romani")
    d.stato, d.evidenza = "proposta", {}
    d.save()
    _correggi(client_amministratore, d, {"da": "1258", "a": "1260-03"})
    d.refresh_from_db()
    assert (d.not_before, d.not_after, d.precisione, d.certezza) == (date(1258, 1, 1), date(1260, 3, 31), "intervallo", "medium")


@pytest.mark.req("REQ-UI-41")
def test_correzioni_che_non_valgono(coda, client_amministratore):
    d, s = _data_nel_passo(coda, "anno Domini", date(1258, 1, 1), date(1258, 12, 31))
    for corretta, perche in (({}, "uguale alla proposta"), ({"da": "1258-13"}, "data non valida"), ({"a": "1259"}, "data non valida"),
                             ({"da": "1260", "a": "1259"}, "prima dell'inizio"), ({"start": -1}, "non sta nel passo"),
                             ({"start": "0"}, "non sta nel passo"), ({"end": len(s.text) + 1}, "non sta nel passo"),
                             ({"start": 5, "end": 6}, "vuoto")):
        for prova in (True, False):
            r = _correggi(client_amministratore, d, corretta, anteprima=prova)
            assert r["decise"] == [] and perche in r["errori"][0]["errore"], corretta
    assert "motivazione" in _correggi(client_amministratore, d, {"da": "1259"}, motivazione="")["errori"][0]["errore"]
    s.text = "a" * 600
    s.save()
    assert "troppo lungo" in _correggi(client_amministratore, d, {"start": 0, "end": 600})["errori"][0]["errore"]
    # accanto a un rifiuto con la stessa lettura non si crea un doppione
    altra = DataNelTesto.objects.create(segmento=s, start=d.start, end=d.end, testo="x", not_before=date(1259, 1, 1),
                                        not_after=date(1259, 12, 31), precisione="anno", certezza="low", resp="prova", stato="rifiutata")
    assert "già una proposta" in _correggi(client_amministratore, d, {"da": "1259"})["errori"][0]["errore"]
    r = _correggi(client_amministratore, d, {"da": "1261"}, voci=[f"data:{d.pk}", f"data:{altra.pk}"])
    assert {e["errore"] for e in r["errori"]} == {"le date si correggono una per volta"}
    r = _correggi(client_amministratore, d, {"da": "1261"}, voci=[f"relazione:{coda['relazioni'][0].pk}"])
    assert r["errori"][0]["errore"] == "tratto e data si correggono solo in una data"
    assert _correggi(client_amministratore, d, "1261").status_code == 400
    assert _correggi(client_amministratore, d, {"da": "1261"}, esito="accetta").status_code == 400
    d.refresh_from_db()
    assert d.stato == "proposta"
