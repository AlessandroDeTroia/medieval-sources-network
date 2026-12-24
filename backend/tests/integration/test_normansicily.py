"""Modulo Norman Sicily Project: dati esterni accanto a Wikidata, proposte senza doppi, decisioni conservate (REQ-ARR-34).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from datetime import date

import pytest
from django.core.management import call_command

from apps.factoids import multilivello
from apps.prosopography import normansicily as modulo
from apps.prosopography import wikidata as wdp
from apps.prosopography.models import DatoEsterno, Entity, ExternalId
from apps.quality.portal import wikidata_coherence
from rfm import normansicily as ns
from tests.integration.test_multilivello import misura
from tests.integration.test_wikidata import BASE, GALVANO, MANFREDI, risposte, scheda
from tests.unit.test_normansicily import persona

STATO = DatoEsterno.Stato
GRAFO = [
    persona("10", "Manfred", MANFREDI, deathDate=["1266"], birthDate=["ca. 1232"], honorificSuffix=["King of Sicily"],
            isBrotherOf=["11"]),
    persona("11", "Galvano", GALVANO, isBrotherOf=["10"], deathDate=["after 1267"]),
    persona("12", "Frederick II", "Q130221", isFatherOf=["10"]),
]


def leggi(grafo=GRAFO):
    return modulo.aggiorna(fetch=lambda: grafo)


def proposte():
    """Le parentele proposte: Wikidata propone anche cariche ed eventi (REQ-ARR-21), che qui non contano."""
    return DatoEsterno.objects.filter(stato=STATO.PROPOSTA, tipo="parentela")


@pytest.mark.req("REQ-ARR-34")
def test_dati_del_progetto_e_copertura(versione):
    esito = leggi()
    assert (esito["persone_con_wikidata"], esito["schede_identificate"], esito["schede_coperte"]) == (3, 4, 2)
    manfredi = scheda("Manfredi di Svevia")
    nascita = DatoEsterno.objects.get(entita=manfredi, tipo="nascita")
    assert (nascita.archivio, nascita.elemento, nascita.anno_da, nascita.anno_a) == ("norman-sicily", "10", 1227, 1237)
    assert nascita.tempo["tempo"]["testo"] == "ca. 1232"
    morte = DatoEsterno.objects.get(entita=scheda("Galvano Lancia"), tipo="morte")
    assert (morte.anno_da, morte.anno_a) == (1267, None)
    assert DatoEsterno.objects.get(entita=manfredi, tipo="carica").etichetta == "King of Sicily"
    padre = DatoEsterno.objects.get(entita=manfredi, rapporto="padre")      # Federico II non ha una scheda: informativo
    assert padre.oggetto is None and padre.stato == STATO.INFORMATIVO and padre.etichetta == "Frederick II"
    assert proposte().count() == 1 and esito["proposte"] == 1               # fratelli nei due versi: una proposta sola


@pytest.mark.req("REQ-ARR-34", "REQ-ARR-21")
@pytest.mark.parametrize("prima", ["wikidata", "norman-sicily"])
def test_due_archivi_non_propongono_la_stessa_parentela(versione, prima):
    passi = [lambda: wdp.aggiorna(fetch=risposte(BASE), pause=0), leggi]
    for passo in passi if prima == "wikidata" else reversed(passi):
        passo()
    assert [p.archivio for p in proposte()] == [prima]
    for passo in passi:                                                    # rileggere non cambia chi propone
        passo()
    assert [p.archivio for p in proposte()] == [prima]
    assert set(DatoEsterno.objects.values_list("archivio", flat=True)) == {"wikidata", "norman-sicily"}


@pytest.mark.req("REQ-ARR-34", "REQ-ARR-20")
def test_una_decisione_vale_per_entrambi_gli_archivi(versione, amministratore):
    leggi()
    p = proposte().get()
    wdp.decidi(p, amministratore, False, "omonimia")
    n = DatoEsterno.objects.count()
    assert leggi()["gia_decisi"] == 1 and DatoEsterno.objects.count() == n
    wdp.aggiorna(fetch=risposte(BASE), pause=0)
    assert DatoEsterno.objects.get(pk=p.pk).stato == STATO.RIFIUTATO and not proposte().exists()


@pytest.mark.req("REQ-ARR-34", "REQ-UI-36")
def test_la_proposta_accettata_dalla_coda_entra_nelle_reti_con_il_suo_archivio(versione, client_amministratore):
    leggi()
    assert client_amministratore.get("/api/proposte/da-decidere/").json()["wikidata"] == 1
    voce, = client_amministratore.get("/api/proposte/coda/?tipi=wikidata").json()["risultati"]
    assert voce["autore"] == "Norman Sicily Project" and voce["dettaglio"]["archivio"] == "norman-sicily"
    r = client_amministratore.post(f"/api/dati-esterni/{voce['id']}/decidi/", {"esito": "accettato", "motivazione": "nota"},
                                   format="json")
    assert r.status_code == 200
    wdp.aggiorna(fetch=risposte(BASE), pause=0)                # in Wikidata la stessa parentela resta informativa
    for esterni in ("accettati", "tutti"):
        d = misura(client_amministratore, livelli="parentela", esterni=esterni)
        assert d["per"]["parentela"]["origini"]["norman-sicily"] == 1, esterni
    assert "norman-sicily" not in multilivello.ORIGINE.values()             # non è un'origine delle fonti


@pytest.mark.req("REQ-ARR-34", "REQ-VAL-G7")
def test_il_controllo_sulle_date_dice_quale_archivio(versione):
    leggi()
    doc = versione.documents.order_by("pk").first()
    doc.date_not_before = doc.date_not_after = date(1270, 1, 1)
    doc.save()
    messaggi = [f.message for f in wikidata_coherence() if f.rule == "menzione_dopo_la_morte"]
    # «after 1267» non pone un limite: solo Manfredi, morto nel 1266
    assert len(messaggi) == 1 and "secondo Norman Sicily Project" in messaggi[0]


@pytest.mark.req("REQ-ARR-34")
def test_comando(versione, monkeypatch, capsys):
    monkeypatch.setattr("apps.prosopography.normansicily.aggiorna", lambda: {"schede_coperte": 2})
    call_command("leggi_norman_sicily")
    assert "schede_coperte 2" in capsys.readouterr().out
    assert ns.URL.startswith("https://www.normansicily.org/")


@pytest.mark.req("REQ-UI-47")
def test_il_codice_del_progetto_e_tra_gli_identificativi_della_scheda(versione, anonimo, django_assert_max_num_queries):
    def dalla_scheda(e):
        return [x for x in anonimo.get(f"/api/entita/{e.pk}/").json()["external_ids"] if x["scheme"] == "norman-sicily"]
    manfredi = scheda("Manfredi di Svevia")
    assert dalla_scheda(manfredi) == []
    leggi()
    atteso = [{"scheme": "norman-sicily", "value": "10", "cert": "high", "ignored": False}]
    assert dalla_scheda(manfredi) == atteso
    elenco = {e["id"]: e["external_ids"] for e in anonimo.get("/api/entita/").json()["results"]}
    assert [x for x in elenco[manfredi.pk] if x["scheme"] == "norman-sicily"] == atteso      # anche nei risultati
    assert sum(x["scheme"] == "norman-sicily" for ids in elenco.values() for x in ids) == 2  # Manfredi e Galvano
    with django_assert_max_num_queries(2):                                 # una lettura sola per tutta la pagina
        modulo.identificativi(list(elenco))
    # la certezza è quella dell'identificativo Wikidata da cui passa il riconoscimento; messo da parte, cade anche questo
    wikidata = manfredi.external_ids.filter(scheme="wikidata")
    wikidata.update(cert="low")
    assert dalla_scheda(manfredi)[0]["cert"] == "low"
    wikidata.update(ignored=True)
    assert dalla_scheda(manfredi) == []


@pytest.mark.req("REQ-ARR-20", "REQ-ARR-21", "REQ-ARR-34")
@pytest.mark.parametrize("accetta", [True, False])
def test_dopo_un_unione_cio_che_e_deciso_non_torna(versione, amministratore, accetta):
    """Le decisioni prese sulla scheda di prima valgono per quella a cui è stata ricondotta."""
    wdp.aggiorna(fetch=risposte(BASE), pause=0)
    for p in DatoEsterno.objects.filter(stato=STATO.PROPOSTA):
        wdp.decidi(p, amministratore, accetta, "vista")
    vecchia = scheda("Manfredi di Svevia")
    nuova = Entity.objects.create(kind="person", label="Manfredi re di Sicilia")
    ExternalId.objects.create(entity=nuova, scheme="wikidata", value=MANFREDI)
    Entity.objects.filter(pk=vecchia.pk).update(merged_into=nuova)
    assert wdp.identificate()[MANFREDI] == nuova.pk
    wdp.aggiorna(fetch=risposte(BASE), pause=0)
    leggi()
    assert not DatoEsterno.objects.filter(stato=STATO.PROPOSTA).exists()
