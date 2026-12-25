"""Proposte sulla marcatura di un passo (REQ-MOD-13) e numero delle proposte da decidere (REQ-UI-32).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from datetime import date

import pytest

from apps.factoids.models import Mention, PropostaMenzione, Provenance, ReviewStatus
from apps.notifications.models import Notifica
from apps.prosopography.models import Entity, Proposta
from apps.sources.models import DataNelTesto, Segment
from apps.sources.services import rielabora_versione


def passo(versione, parola):
    return Segment.objects.get(document__version=versione, text__contains=parola)


def tratto(s, testo):
    i = s.text.index(testo)
    return i, i + len(testo)


@pytest.fixture
def lancia(db):
    return Entity.objects.create(kind="person", label="Federico Lancia")


@pytest.mark.req("REQ-MOD-13")
def test_si_propone_un_tratto_piu_lungo_con_un_altra_scheda_e_l_amministratore_accetta(
        versione, client_studioso, client_amministratore, studioso, amministratore, lancia):
    s = passo(versione, "Galvanus")
    galvanus = Mention.objects.get(segment=s, surface="Galvanus")
    a, b = tratto(s, "Galvanus consilium")
    # anteprima: tratto ripulito dagli spazi, avvisi, nulla salvato
    r = client_studioso.post("/api/proposte-citazioni/", {"segmento": s.pk, "start": a - 1, "end": b + 1, "entita": lancia.pk,
                                                         "menzione": galvanus.pk, "anteprima": True}, format="json")
    assert r.status_code == 200, r.json()
    assert (r.json()["start"], r.json()["end"], r.json()["testo"]) == (a, b, "Galvanus consilium")
    assert [x["codice"] for x in r.json()["avvisi"]] == ["sostituisce"]
    assert "Galvano Lancia" in r.json()["avvisi"][0]["messaggio"]
    assert not PropostaMenzione.objects.exists()
    r = client_studioso.post("/api/proposte-citazioni/", {"segmento": s.pk, "start": a, "end": b, "entita": lancia.pk,
                                                         "menzione": galvanus.pk, "nota": "Lancee nel testo"}, format="json")
    assert r.status_code == 201, r.json()
    p = PropostaMenzione.objects.get()
    assert (p.testo, p.documento_xml_id, p.indice_segmento, p.prima[0]["label"]) == ("Galvanus consilium", s.document.xml_id, s.index, "Galvano Lancia")
    assert Mention.objects.filter(pk=galvanus.pk).exists()                    # nulla cambia prima della decisione
    assert Notifica.objects.filter(destinatario=amministratore, titolo__contains="«Galvanus consilium» → Federico Lancia").exists()
    # uguale: rifiutata subito
    r = client_studioso.post("/api/proposte-citazioni/", {"segmento": s.pk, "start": a, "end": b, "entita": lancia.pk}, format="json")
    assert r.status_code == 400 and "già una proposta uguale" in r.json()["errore"]
    # chi non amministra non decide; l'amministratore vede tutte, lo studioso le sue
    assert client_studioso.post(f"/api/proposte-citazioni/{p.pk}/esito/", {"esito": "accettata"}, format="json").status_code == 403
    elenco = client_amministratore.get("/api/proposte-citazioni/", {"stato": "in attesa"}).json()["results"]
    assert [(x["testo"], x["contesto"]["testo"], x["fonte"], x["mia"]) for x in elenco] == [
        ("Galvanus consilium", "Galvanus consilium", "Cronaca di prova", False)]
    r = client_amministratore.post(f"/api/proposte-citazioni/{p.pk}/esito/", {"esito": "accettata"}, format="json")
    assert r.status_code == 200, r.json()
    nuova = Mention.objects.get(segment=s, start=a)
    assert (nuova.end, nuova.entity_id, nuova.provenance, nuova.status) == (b, lancia.pk, Provenance.INTERPRETATION, ReviewStatus.VALIDATED)
    assert nuova.resp == f"proposta {p.pk} di studioso, accettata da admin"
    assert not Mention.objects.filter(pk=galvanus.pk).exists()
    p.refresh_from_db()
    assert (p.stato, p.menzione_creata_id, p.sostituite[0]["surface"]) == ("accettata", nuova.pk, "Galvanus")
    assert Notifica.objects.filter(destinatario=studioso, titolo__contains="è stata accettata",
                                   collegamento=f"/lettore/{versione.pk}?documento={s.document_id}").exists()
    assert client_amministratore.post(f"/api/proposte-citazioni/{p.pk}/esito/", {"esito": "rifiutata", "motivazione": "x"},
                                      format="json").json()["errore"] == "la proposta è già accettata"
    # il lettore mostra la nuova marcatura
    testo = client_studioso.get(f"/api/versioni/{versione.pk}/testo/", {"documento": s.document_id}).json()
    segmento = next(x for d in testo["documents"] for x in d["segments"] if x["id"] == s.pk)
    assert {(m["surface"], m["label"]) for m in segmento["mentions"]} >= {("Galvanus consilium", "Federico Lancia")}


@pytest.mark.req("REQ-MOD-13")
def test_scheda_nuova_di_ogni_tipo_non_marcato_rifiuto_e_ritiro(versione, client_studioso, client_amministratore, studioso):
    s = passo(versione, "consilium")
    a, b = tratto(s, "consilium")
    nuova = {"label": "Consiglio di Lucera", "kind": "group"}
    r = client_studioso.post("/api/proposte-citazioni/", {"segmento": s.pk, "start": a, "end": b, "nuova": nuova}, format="json")
    assert r.status_code == 201, r.json()
    assert r.json()["avvisi"] == [] and r.json()["nuova_kind"] == "group"
    p = PropostaMenzione.objects.get()
    client_amministratore.post(f"/api/proposte-citazioni/{p.pk}/esito/", {"esito": "accettata", "motivazione": "sì"}, format="json")
    e = Entity.objects.get(label="Consiglio di Lucera")
    assert (e.kind, e.provisional, e.attrs["storia"][0]["creata_da_proposta"]) == ("group", True, p.pk)
    assert Mention.objects.filter(segment=s, entity=e, surface="consilium").exists()
    # un luogo al posto di una persona: avviso di tipo; una scheda nuova con il nome di una che c'è: avviso
    g = passo(versione, "Gervasius")
    ga, gb = tratto(g, "Gervasius")
    lucera = Entity.objects.get(label="Lucera")
    r = client_studioso.post("/api/proposte-citazioni/", {"segmento": g.pk, "start": ga, "end": gb, "entita": lucera.pk,
                                                         "anteprima": True}, format="json")
    assert [x["codice"] for x in r.json()["avvisi"]] == ["sostituisce", "tipo"]
    r = client_studioso.post("/api/proposte-citazioni/", {"segmento": g.pk, "start": ga, "end": gb, "anteprima": True,
                                                         "nuova": {"label": "Consiglio di Lucera", "kind": "group"}}, format="json")
    assert "omonima" in [x["codice"] for x in r.json()["avvisi"]]
    # rifiuto con motivazione; ritiro solo di una propria in attesa
    r = client_studioso.post("/api/proposte-citazioni/", {"segmento": g.pk, "start": ga, "end": gb, "entita": lucera.pk}, format="json")
    q = PropostaMenzione.objects.get(pk=r.json()["id"])
    assert client_amministratore.post(f"/api/proposte-citazioni/{q.pk}/esito/", {"esito": "rifiutata"},
                                      format="json").json()["errore"] == "per rifiutare serve una motivazione"
    client_amministratore.post(f"/api/proposte-citazioni/{q.pk}/esito/", {"esito": "rifiutata", "motivazione": "è una persona"}, format="json")
    q.refresh_from_db()
    assert (q.stato, q.motivazione) == ("rifiutata", "è una persona")
    assert Mention.objects.filter(segment=g, surface="Gervasius").exists()
    assert client_studioso.delete(f"/api/proposte-citazioni/{q.pk}/").status_code == 400
    r = client_studioso.post("/api/proposte-citazioni/", {"segmento": g.pk, "start": ga, "end": gb, "entita": lucera.pk}, format="json")
    assert client_studioso.delete(f"/api/proposte-citazioni/{r.json()['id']}/").status_code == 204


@pytest.mark.req("REQ-MOD-13")
def test_errori_varianti_e_rielaborazione(versione, client_studioso, client_amministratore, lancia):
    s = passo(versione, "Galvanus")
    galvanus = Mention.objects.get(segment=s, surface="Galvanus")
    url = "/api/proposte-citazioni/"
    assert client_studioso.post(url, {"segmento": s.pk, "start": 0, "end": 9999, "entita": lancia.pk}, format="json").status_code == 400
    assert client_studioso.post(url, {"segmento": s.pk, "start": 0, "end": 3}, format="json").json()["errore"].startswith("serve una scheda")
    assert client_studioso.post(url, {"segmento": "x"}, format="json").status_code == 400
    assert client_studioso.post(url, {"segmento": 999999, "start": 0, "end": 1, "entita": lancia.pk}, format="json").status_code == 404
    assert "già marcato così" in client_studioso.post(url, {"segmento": s.pk, "start": galvanus.start, "end": galvanus.end,
                                                           "entita": galvanus.entity_id}, format="json").json()["errore"]
    lontano = Mention.objects.filter(segment=s).exclude(pk=galvanus.pk).first()
    assert "non sta nel tratto" in client_studioso.post(url, {"segmento": s.pk, "start": galvanus.start, "end": galvanus.end,
                                                             "entita": lancia.pk, "menzione": lontano.pk}, format="json").json()["errore"]
    assert "vuoto" in client_studioso.post(url, {"segmento": s.pk, "start": s.text.index(" "), "end": s.text.index(" ") + 1,
                                                "entita": lancia.pk}, format="json").json()["errore"]
    assert "un nome e un tipo" in client_studioso.post(url, {"segmento": s.pk, "start": 0, "end": 3,
                                                            "nuova": {"label": "X", "kind": "drago"}}, format="json").json()["errore"]
    assert not PropostaMenzione.objects.exists()
    # una variante ricondotta: la proposta va alla scheda principale
    variante = Entity.objects.create(kind="person", label="Federicus Lancee", merged_into=lancia)
    a, b = tratto(s, "Galvanus consilium")
    r = client_studioso.post(url, {"segmento": s.pk, "start": a, "end": b, "entita": variante.pk}, format="json")
    assert r.json()["entita_scheda"]["label"] == "Federico Lancia"
    p = PropostaMenzione.objects.get()
    client_amministratore.post(f"{url}{p.pk}/esito/", {"esito": "accettata"}, format="json")
    # rielaborando la versione la marcatura accettata torna sul nuovo passo
    voce = rielabora_versione(versione, completa=True)
    assert voce["proposte_citazioni"] == {"riapplicate": 1, "non_ritrovate": []}
    s2 = passo(versione, "Galvanus")
    assert s2.pk != s.pk
    assert Mention.objects.filter(segment=s2, surface="Galvanus consilium", entity=lancia).exists()
    assert not Mention.objects.filter(segment=s2, surface="Galvanus").exists()
    p.refresh_from_db()
    assert (p.segmento_id, p.sostituite[0]["surface"]) == (s2.pk, "Galvanus")


@pytest.mark.req("REQ-UI-32")
def test_numero_delle_proposte_da_decidere(versione, client_studioso, client_amministratore, studioso, lancia):
    url = "/api/proposte/da-decidere/"
    assert client_studioso.get(url).status_code == 403
    assert client_amministratore.get(url).json() == {"conflitti": 0, "schede": 0, "citazioni": 0, "date": 0, "wikidata": 0, "relazioni": 0, "concordanze": 0,
                                                       "partecipazioni": 0, "titoli": 0, "totale": 0}
    s = passo(versione, "Galvanus")
    a, b = tratto(s, "Galvanus consilium")
    client_studioso.post("/api/proposte-citazioni/", {"segmento": s.pk, "start": a, "end": b, "entita": lancia.pk}, format="json")
    Proposta.objects.create(autore=studioso, entita=lancia, tipo="escludi")
    DataNelTesto.objects.create(segmento=s, start=0, end=1, testo="x", not_before=date(1266, 1, 1), not_after=date(1266, 1, 1),
                                precisione="anno", certezza="high", resp="prova")
    assert client_amministratore.get(url).json() == {"conflitti": 0, "schede": 1, "citazioni": 1, "date": 1, "wikidata": 0, "relazioni": 0, "concordanze": 0,
                                                       "partecipazioni": 0, "titoli": 0, "totale": 3}
    p = PropostaMenzione.objects.get()
    client_amministratore.post(f"/api/proposte-citazioni/{p.pk}/esito/", {"esito": "rifiutata", "motivazione": "no"}, format="json")
    assert client_amministratore.get(url).json()["totale"] == 2



@pytest.mark.req("REQ-MOD-13", "REQ-UI-25")
def test_dalla_scheda_la_menzione_porta_al_passo_intero(versione, anonimo, client_studioso, lancia):
    s = passo(versione, "Galvanus")
    galvanus = Mention.objects.get(segment=s, surface="Galvanus")
    voce = next(m for m in anonimo.get(f"/api/entita/{galvanus.entity_id}/menzioni/").json()["results"]
                if m["id"] == galvanus.pk)
    assert (voce["segmento"], voce["start"], voce["end"]) == (s.pk, galvanus.start, galvanus.end)
    r = anonimo.get(f"/api/segmenti/{s.pk}/")
    assert r.status_code == 200
    d = r.json()
    assert (d["text"], d["documento"], d["versione"]) == (s.text, s.document_id, versione.pk)
    assert [m["id"] for m in d["mentions"]] == sorted((m.pk for m in s.mentions.all()),
                                                     key=lambda pk: Mention.objects.get(pk=pk).start)
    assert {"start", "end", "surface", "entity", "kind", "label", "provenance", "cert"} <= set(d["mentions"][0])
    assert anonimo.get("/api/segmenti/999999/").status_code == 404
    # la proposta parte dagli stessi dati, come dal Lettore
    r = client_studioso.post("/api/proposte-citazioni/", {"segmento": d["id"], "start": voce["start"], "end": voce["end"],
                                                         "menzione": voce["id"], "entita": lancia.pk,
                                                         "anteprima": True}, format="json")
    assert r.status_code == 200 and r.json()["testo"] == "Galvanus"
