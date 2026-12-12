"""Modulo Wikidata: dati esterni, proposte, decisioni e controlli (REQ-ARR-20, 21, REQ-VAL-G7, REQ-UI-11).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from datetime import date

import pytest
from django.core.management import call_command

from apps.factoids.models import Factoid, Mention, Provenance, RelationType
from apps.factoids.relazioni import assicura_vocabolario
from apps.prosopography.models import DatoEsterno, Entity
from apps.prosopography.wikidata import aggiorna, identificate
from apps.quality.portal import wikidata_coherence
from rfm import relazioni
from tests.unit.test_wikidata import claim, elemento, tempo

MANFREDI, GALVANO, DAVIDE, PAPA = "Q9000001", "Q9000002", "Q41370", "Q169915"


def risposte(entita: dict):
    def fetch(ids, props):
        if props == "labels":
            return {"entities": {q: {"labels": {"it": {"value": f"etichetta {q}"}}} for q in ids}}
        return {"entities": {q: entita.get(q, {"missing": ""}) for q in ids}}
    return fetch


BASE = {
    MANFREDI: elemento(P569=[claim("P569", tempo("+1232-00-00T00:00:00Z"), riferimenti=1)],
                       P570=[claim("P570", tempo("+1266-02-26T00:00:00Z", 11))],
                       P22=[claim("P22", {"id": "Q130221"})],
                       P3373=[claim("P3373", {"id": GALVANO})],
                       P39=[claim("P39", {"id": "Q1"}, qualificatori={"P580": tempo("+1258-00-00T00:00:00Z")})]),
    GALVANO: elemento(P3373=[claim("P3373", {"id": MANFREDI})], P1344=[claim("P1344", {"id": "Q2"})]),
    DAVIDE: elemento(),
}


def scheda(label):
    return Entity.objects.get(label=label, merged_into__isnull=True)


@pytest.mark.req("REQ-ARR-20", "REQ-ARR-21")
def test_lettura_dati_e_proposte(versione):
    assert set(identificate()) == {MANFREDI, GALVANO, DAVIDE, PAPA}
    esito = aggiorna(fetch=risposte(BASE), pause=0)
    assert esito["schede_lette"] == 3 and esito["elementi_mancanti"] == 1
    assert esito["nascita"] == 1 and esito["morte"] == 1 and esito["carica"] == 1 and esito["evento"] == 1
    manfredi = scheda("Manfredi di Svevia")
    morte = DatoEsterno.objects.get(entita=manfredi, tipo="morte")
    assert (morte.anno_da, morte.anno_a, morte.elemento, morte.revisione) == (1266, 1266, MANFREDI, 99)
    assert morte.tempo["tempo"]["data"] == "1266-02-26" and morte.tempo["tempo"]["calendario"] == "giuliano"
    padre = DatoEsterno.objects.get(entita=manfredi, proprieta="P22")
    assert padre.oggetto is None and padre.etichetta == "etichetta Q130221" and padre.stato == "informativo"
    # fratelli: Galvano è nel portale e il portale non lo sa → una sola proposta, non due
    proposte = DatoEsterno.objects.filter(stato=DatoEsterno.Stato.PROPOSTA)
    assert proposte.count() == 1 and esito["proposte"] == 1
    p = proposte.get()
    assert {p.entita.label, p.oggetto.label} == {"Manfredi di Svevia", "Galvano Lancia"}


@pytest.mark.req("REQ-ARR-21")
def test_nessuna_proposta_se_il_portale_conosce_gia_la_relazione(versione):
    tipi = assicura_vocabolario(relazioni.carica())
    seg = Mention.objects.filter(segment__document__version=versione).first().segment
    Factoid.objects.create(kind=Factoid.Kind.RELATION, segment=seg, subject=scheda("Galvano Lancia"),
                           obj=scheda("Manfredi di Svevia"), relation_type=tipi["fratello-di"],
                           provenance=Provenance.INFERENCE, resp="prova")
    aggiorna(fetch=risposte(BASE), pause=0)
    assert not DatoEsterno.objects.filter(stato=DatoEsterno.Stato.PROPOSTA).exists()


@pytest.mark.req("REQ-ARR-20", "REQ-ARR-21")
def test_rileggere_conserva_le_decisioni(versione, amministratore):
    aggiorna(fetch=risposte(BASE), pause=0)
    p = DatoEsterno.objects.get(stato=DatoEsterno.Stato.PROPOSTA)
    from apps.prosopography.wikidata import decidi
    decidi(p, amministratore, False, "omonimia")
    n = DatoEsterno.objects.count()
    esito = aggiorna(fetch=risposte(BASE), pause=0)
    assert DatoEsterno.objects.count() == n and esito["gia_decisi"] == 1
    assert DatoEsterno.objects.get(pk=p.pk).stato == DatoEsterno.Stato.RIFIUTATO
    assert not DatoEsterno.objects.filter(stato=DatoEsterno.Stato.PROPOSTA).exists()


@pytest.mark.req("REQ-ARR-21", "REQ-UI-11")
def test_api_dati_esterni_e_decisione_solo_amministratori(versione, anonimo, client_studioso, client_amministratore):
    aggiorna(fetch=risposte(BASE), pause=0)
    manfredi = scheda("Manfredi di Svevia")
    r = anonimo.get(f"/api/entita/{manfredi.pk}/esterni/")
    assert r.status_code == 200 and {d["tipo"] for d in r.json()} == {"nascita", "morte", "carica", "parentela"}
    coda = anonimo.get("/api/dati-esterni/", {"stato": "proposta"}).json()["results"]
    assert len(coda) == 1
    pid = coda[0]["id"]
    assert client_studioso.post(f"/api/dati-esterni/{pid}/decidi/", {"esito": "accettato", "motivazione": "x"}).status_code == 403
    assert client_amministratore.post(f"/api/dati-esterni/{pid}/decidi/", {"esito": "accettato"}).status_code == 400
    assert client_amministratore.post(f"/api/dati-esterni/{pid}/decidi/", {"esito": "forse", "motivazione": "x"}).status_code == 400
    r = client_amministratore.post(f"/api/dati-esterni/{pid}/decidi/", {"esito": "accettato", "motivazione": "Iamsilla lo dice"},
                                   format="json")
    assert r.status_code == 200 and r.json()["stato"] == "accettato" and r.json()["decisa_da"] == "admin"
    again = client_amministratore.post(f"/api/dati-esterni/{pid}/decidi/", {"esito": "rifiutato", "motivazione": "x"})
    assert again.status_code == 400


@pytest.mark.req("REQ-VAL-G7")
def test_menzioni_fuori_dalla_vita_ma_non_quelle_dei_defunti(versione):
    aggiorna(fetch=risposte(BASE), pause=0)
    manfredi = scheda("Manfredi di Svevia")
    docs = list(versione.documents.order_by("pk"))
    docs[0].date_not_before = docs[0].date_not_after = date(1270, 1, 1)     # dopo la morte (1266)
    docs[0].save()
    docs[1].date_not_before = docs[1].date_not_after = date(1220, 1, 1)     # prima della nascita (1232)
    docs[1].save()
    regole = {(f.rule, f.target) for f in wikidata_coherence()}
    assert ("menzione_dopo_la_morte", f"entita-{manfredi.pk}") in regole
    assert ("menzione_prima_della_nascita", f"entita-{manfredi.pk}") in regole
    # le menzioni del 1270 precedute da «quondam» parlano di un defunto
    prefisso = "quondam "
    for seg in {m.segment for m in Mention.objects.filter(segment__document=docs[0], entity=manfredi)}:
        for m in Mention.objects.filter(segment=seg, entity=manfredi).order_by("-start"):
            seg.text = seg.text[:m.start] + prefisso + seg.text[m.start:]
            for altra in Mention.objects.filter(segment=seg, start__gte=m.start):
                altra.start += len(prefisso)
                altra.end += len(prefisso)
                altra.save()
        seg.save()
    regole = {f.rule for f in wikidata_coherence()}
    assert "menzione_dopo_la_morte" not in regole


@pytest.mark.req("REQ-VAL-G7")
def test_parentela_in_contrasto_solo_se_wikidata_conosce_padre_e_madre(versione):
    dati = dict(BASE)
    dati[GALVANO] = elemento(P22=[claim("P22", {"id": "Q500"})], P25=[claim("P25", {"id": "Q501"})])
    aggiorna(fetch=risposte(dati), pause=0)
    tipi = assicura_vocabolario(relazioni.carica())
    seg = Mention.objects.filter(segment__document__version=versione).first().segment
    f = Factoid.objects.create(kind=Factoid.Kind.RELATION, segment=seg, subject=scheda("Galvano Lancia"),
                               obj=scheda("Manfredi di Svevia"), relation_type=tipi["figlio-di"],
                               provenance=Provenance.INFERENCE, resp="prova")
    assert [x.target for x in wikidata_coherence() if x.rule == "parentela_in_contrasto_con_wikidata"] == [f"fattoide-{f.pk}"]
    # Manfredi ha solo il padre in Wikidata: il contrasto non si può dire
    Factoid.objects.create(kind=Factoid.Kind.RELATION, segment=seg, subject=scheda("Manfredi di Svevia"),
                           obj=scheda("Galvano Lancia"), relation_type=RelationType.objects.get(code="figlio-di"),
                           provenance=Provenance.INFERENCE, resp="prova")
    assert len([x for x in wikidata_coherence() if x.rule == "parentela_in_contrasto_con_wikidata"]) == 1


@pytest.mark.req("REQ-ARR-20")
def test_comando_leggi_wikidata(versione, monkeypatch, capsys):
    from apps.prosopography import wikidata as modulo
    originale = modulo.aggiorna
    monkeypatch.setattr(modulo, "aggiorna", lambda pause=1.0: originale(fetch=risposte(BASE), pause=pause))
    call_command("leggi_wikidata", "--pausa", "0")
    out = capsys.readouterr().out
    assert "schede_lette 3" in out and "proposte 1" in out
