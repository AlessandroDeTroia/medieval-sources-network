"""Partecipazioni agli atti e titoli delle persone: prodotti dal modulo, decisi nella casella, mostrati nelle schede (REQ-MOD-03).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from datetime import date

import pytest

from apps.factoids.date_dei_fatti import ridata
from apps.factoids.models import Factoid, Mention, Provenance, ReviewStatus
from apps.factoids.relazioni import MODULO, applica
from apps.sources.services import import_version, rielabora_versione
from tests.conftest import FIXTURES

URL = "/api/proposte/coda/"
DECIDI = "/api/proposte/coda/decidi/"
ATTESA = ReviewStatus.UNREVIEWED


@pytest.fixture
def v(fonte):
    v = import_version(fonte, FIXTURES / "textor_relazioni.xml")
    applica(v)
    return v


@pytest.fixture
def titolo(v):
    return Factoid.objects.get(kind=Factoid.Kind.ATTRIBUTE)


@pytest.fixture
def partecipazione(v):
    return Factoid.objects.get(kind=Factoid.Kind.PARTICIPATION)          # «Scriptum est nobili viro Gervasio»


def decidi(client, voce, esito, **altro):
    r = client.post(DECIDI, {"voci": [voce], "esito": esito, **altro}, format="json")
    assert r.status_code == 200, r.content
    return r.json()


@pytest.mark.req("REQ-MOD-03", "REQ-ARR-03")
def test_il_modulo_legge_i_titoli_come_inferenze(v, titolo):
    assert (titolo.subject.label, titolo.value) == ("Gervasio de Matino", "cavaliere")
    assert (titolo.provenance, titolo.status, titolo.obj_id) == (Provenance.INFERENCE, ATTESA, None)
    assert titolo.resp.startswith(MODULO) and titolo.resp.endswith(", titoli v0.1")
    # l'ufficio con il luogo («castellanus castri Lucerie», «comes Acerre») resta soltanto una relazione
    assert not Factoid.objects.filter(kind=Factoid.Kind.ATTRIBUTE, value__in=["castellano", "conte"]).exists()
    # rilanciato, ritrova lo stesso titolo con lo stesso numero
    assert applica(v)["titoli"] == 1 and Factoid.objects.get(kind=Factoid.Kind.ATTRIBUTE).pk == titolo.pk


@pytest.mark.req("REQ-MOD-03")
def test_uno_stesso_titolo_si_propone_una_volta_per_documento(v, titolo):
    altro = Mention.objects.filter(entity=titolo.subject, segment__document=titolo.segment.document).exclude(
        segment=titolo.segment).select_related("segment").first()
    s = altro.segment
    s.text = s.text[:altro.end] + ", miles" + s.text[altro.end:]
    s.save()
    esito = applica(v)
    assert esito["titoli"] == 1 and Factoid.objects.filter(kind=Factoid.Kind.ATTRIBUTE).count() == 1
    # e se è già deciso in un passo, non torna da un altro passo dello stesso documento
    Factoid.objects.filter(pk=titolo.pk).update(status=ReviewStatus.REJECTED, segment=s)
    assert applica(v)["gia_rivisti"] == 1 and Factoid.objects.filter(kind=Factoid.Kind.ATTRIBUTE).count() == 1


@pytest.mark.req("REQ-MOD-03", "REQ-UI-36")
def test_partecipazioni_e_titoli_nella_casella_con_il_passo(titolo, partecipazione, client_amministratore):
    d = client_amministratore.get(URL, {"tipi": "partecipazione,titolo"}).json()
    assert (d["per_tipo"]["partecipazione"], d["per_tipo"]["titolo"], d["totale"]) == (1, 1, 2)
    p, t = d["risultati"]
    assert (p["voce"], t["voce"]) == (f"partecipazione:{partecipazione.pk}", f"titolo:{titolo.pk}")
    evidenziati = {x["ruolo"]: x["t"] for x in t["contesto"] if x["ruolo"]}
    assert evidenziati == {"soggetto": "Gervasius", "titolo": "mil"} or evidenziati == {"soggetto": "Gervasius", "titolo": "mil."}
    assert p["dettaglio"]["valore"] == "destinatario" and p["dettaglio"]["valore_etichetta"]
    assert "destinatario" not in {x["codice"] for x in p["dettaglio"]["valori_possibili"]}
    assert {"notaio", "giudice"} <= {x["codice"] for x in t["dettaglio"]["valori_possibili"]}
    conta = client_amministratore.get("/api/proposte/da-decidere/").json()
    assert (conta["partecipazioni"], conta["titoli"]) == (1, 1)

    def quante(**q):
        per_tipo = client_amministratore.get(URL, {"tipi": "partecipazione,titolo", **q}).json()["per_tipo"]
        return {k: n for k, n in per_tipo.items() if k in ("partecipazione", "titolo")}
    assert quante(q="cavaliere") == {"partecipazione": 0, "titolo": 1} and quante(q="Gervasio") == {"partecipazione": 1, "titolo": 1}
    assert quante(scheda=titolo.subject_id) == {"partecipazione": 1, "titolo": 1}
    assert quante(scheda=titolo.subject_id, ruolo="bersaglio") == {"partecipazione": 0, "titolo": 0}
    assert quante(livello="parentela") == {}


@pytest.mark.req("REQ-MOD-03", "REQ-UI-36")
def test_correggere_un_titolo_o_un_ruolo(v, titolo, partecipazione, client_amministratore, amministratore):
    t, p = f"titolo:{titolo.pk}", f"partecipazione:{partecipazione.pk}"
    c = client_amministratore
    assert decidi(c, t, "correggi", valore_corretto="notaio")["errori"]                          # manca la nota
    assert decidi(c, t, "correggi", valore_corretto="astronauta", motivazione="x")["errori"][0]["errore"] == "titolo sconosciuto"
    assert decidi(c, p, "correggi", valore_corretto="notaio", motivazione="x")["errori"][0]["errore"] == "ruolo sconosciuto"
    assert "già" in decidi(c, t, "correggi", valore_corretto="cavaliere", motivazione="x")["errori"][0]["errore"]
    assert c.post(DECIDI, {"voci": [t], "esito": "accetta", "valore_corretto": "notaio"}, format="json").status_code == 400
    assert decidi(c, t, "correggi", valore_corretto="notaio", motivazione="riletto", anteprima=True)["decise"] == [t]
    titolo.refresh_from_db()
    assert titolo.value == "cavaliere"                                                           # l'anteprima non tocca nulla

    assert decidi(c, t, "correggi", valore_corretto="notaio", motivazione="riletto")["decise"] == [t]
    assert decidi(c, p, "correggi", valore_corretto="testimone", motivazione="riletto")["decise"] == [p]
    titolo.refresh_from_db()
    partecipazione.refresh_from_db()
    assert (titolo.value, titolo.valore_proposto, titolo.status, titolo.decisa_da) == (
        "notaio", "cavaliere", ReviewStatus.CORRECTED, amministratore)
    assert (partecipazione.role, partecipazione.valore_proposto) == ("testimone", "destinatario")
    assert decidi(c, t, "accetta")["errori"][0]["errore"] == "è già accettata"

    # il modulo non ripropone ciò che si è corretto, e la rilettura lo conserva
    assert applica(v)["gia_rivisti"] >= 1
    rielabora_versione(v)
    assert [(f.value, f.valore_proposto, f.nota) for f in Factoid.objects.filter(kind=Factoid.Kind.ATTRIBUTE)] == [
        ("notaio", "cavaliere", "riletto")]


@pytest.mark.req("REQ-MOD-03", "REQ-AGG-05")
def test_la_correzione_passa_a_una_versione_nuova(v, titolo, client_amministratore, fonte, tmp_path):
    decidi(client_amministratore, f"titolo:{titolo.pk}", "correggi", valore_corretto="notaio", motivazione="riletto")
    nuovo = tmp_path / "nuova.xml"
    nuovo.write_text((FIXTURES / "textor_relazioni.xml").read_text(encoding="utf-8").replace("2026-12-01", "2026-12-02"), encoding="utf-8")
    w = import_version(fonte, nuovo)
    applica(w)
    f = Factoid.objects.get(kind=Factoid.Kind.ATTRIBUTE, segment__document__version=w)
    assert (f.value, f.valore_proposto, f.status) == ("notaio", "cavaliere", ReviewStatus.CORRECTED)


@pytest.mark.req("REQ-MOD-03", "REQ-MOD-10")
def test_chi_non_amministra_non_li_vede_nella_casella_e_non_decide(titolo, partecipazione, client_studioso):
    assert client_studioso.get(URL).json()["per_tipo"] == {"scheda": 0, "citazione": 0}
    r = client_studioso.post(DECIDI, {"voci": [f"titolo:{titolo.pk}"], "esito": "accetta"}, format="json")
    assert r.status_code == 403


@pytest.mark.req("REQ-MOD-03", "REQ-VAL-D7")
def test_nella_scheda_ci_sono_titoli_e_atti_senza_i_rifiutati(titolo, partecipazione, client_amministratore, anonimo):
    profilo = f"/api/entita/{titolo.subject_id}/profilo/"
    d = anonimo.get(profilo).json()
    assert [(t["valore"], t["documenti"], t["convalidato"]) for t in d["titoli"]] == [("cavaliere", 1, False)]
    assert d["titoli"][0]["versione"] == titolo.segment.document.version_id
    assert (d["atti_totale"], d["atti"][0]["ruolo"], d["atti"][0]["documento"]) == (1, "destinatario", partecipazione.segment.document_id)
    decidi(client_amministratore, f"titolo:{titolo.pk}", "accetta")
    decidi(client_amministratore, f"partecipazione:{partecipazione.pk}", "rifiuta", motivazione="è un omonimo")
    d = anonimo.get(profilo).json()
    assert d["titoli"][0]["convalidato"] and (d["atti"], d["atti_totale"]) == ([], 0)


@pytest.mark.req("REQ-MOD-03", "REQ-MOD-06")
def test_il_titolo_ha_la_data_del_passo_se_ne_ha_una_sua(v, titolo, anonimo, client_amministratore):
    s = titolo.segment
    s.date_not_before, s.date_not_after = date(1266, 2, 26), date(1266, 2, 26)
    s.save()
    ridata(segment=s.pk)
    titolo.refresh_from_db()
    assert (titolo.not_before, titolo.date_origine) == (date(1266, 2, 26), "passo")
    applica(v)                                                    # e il modulo, rilanciato, la conserva
    titolo.refresh_from_db()
    assert titolo.not_after == date(1266, 2, 26)
    t = anonimo.get(f"/api/entita/{titolo.subject_id}/profilo/").json()["titoli"][0]
    assert (t["da"], t["a"]) == (1266, 1266)
    d = client_amministratore.get(URL, {"tipi": "titolo"}).json()["risultati"][0]["dettaglio"]
    assert (d["not_before"], d["date_origine"]) == ("1266-02-26", "passo")
