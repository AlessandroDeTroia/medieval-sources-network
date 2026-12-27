"""Proposte verso Textor (REQ-CON-11) e lettura del loro stato (REQ-CON-13), con Textor simulato: nessuna proposta
di prova parte davvero (docs/connettore-textor.md).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import re
from datetime import date

import pytest

from apps.factoids.models import Mention, Provenance, ReviewStatus
from apps.notifications.models import Notifica
from apps.prosopography.models import Entity, ExternalId, Proposta
from apps.sources import chiavi, textor_proposte, verso_textor
from apps.sources.models import DataNelTesto, Edizione, InvioTextor, Segment, VoceTextor

CHIAVE = "txp_4b7e1c9d2a6f8e03b5c1d7a9e2f4f3a9"
LISTA, ANTEPRIMA, INVIA = "/api/textor/candidate/", "/api/textor/anteprima/", "/api/textor/invia/"


class Textor:
    """Al posto di Textor: registra le richieste e risponde come gli si dice."""

    def __init__(self):
        self.richieste, self.risposte = [], []

    def __call__(self, metodo, percorso, params=None, corpo=None):
        self.richieste.append((metodo, percorso, params, corpo))
        r = self.risposte.pop(0) if self.risposte else (200, {})
        if isinstance(r, Exception):
            raise r
        return r


@pytest.fixture(autouse=True)
def _senza_anteprime_vecchie():
    from django.core.cache import cache
    cache.clear()                                    # i controlli DTS delle anteprime restano in cache con l'impronta


@pytest.fixture
def textor(monkeypatch):
    t = Textor()
    monkeypatch.setattr(textor_proposte, "richiesta", t)
    monkeypatch.setattr(verso_textor, "_dts", lambda ed, ref: None)        # DTS non risponde, salvo dove si dice
    return t


def _entita(slug_ref):
    return ExternalId.objects.get(scheme="source", value=f"cronaca-prova#{slug_ref}").entity


@pytest.fixture
def decise(versione, amministratore, studioso):
    """Ciò che il portale ha deciso sulla cronaca di prova: un nome non marcato convalidato (scheda dello standOff),
    uno di una scheda nuova, una data nel testo, un'unione di due voci dello standOff, un'identificazione Wikidata."""
    Edizione.objects.create(portale="textor", codice="cronaca", titolo="Cronaca di prova", url="https://example.org/c",
                            fonte=versione.source)
    segs = list(Segment.objects.filter(document__version=versione).order_by("index"))
    s = next(x for x in segs if "rex" in x.text)
    i = s.text.index("rex")
    rex = Mention.objects.create(segment=s, entity=_entita("persona-4"), start=i, end=i + 3, surface="rex",
                                 provenance=Provenance.INFERENCE, resp="rfm.non_marcate v0.1", status=ReviewStatus.VALIDATED)
    nuova = Entity.objects.create(kind="person", label="Consiglieri di Manfredi")
    i = segs[1].text.index("consilium")
    consilium = Mention.objects.create(segment=segs[1], entity=nuova, start=i, end=i + 9, surface="consilium",
                                       provenance=Provenance.INFERENCE, resp="rfm.non_marcate v0.1", status=ReviewStatus.VALIDATED)
    Mention.objects.create(segment=segs[1], entity=nuova, start=0, end=3, surface="Ibi", provenance=Provenance.INFERENCE,
                           resp="rfm.non_marcate v0.1", status=ReviewStatus.UNREVIEWED)           # non convalidata: no
    i = segs[0].text.index("venit")
    data = DataNelTesto.objects.create(segmento=segs[0], start=i, end=i + 5, testo="venit", not_before=date(1255, 1, 1),
                                       not_after=date(1255, 12, 31), precisione="anno", certezza="medium", resp="rfm.date v0.1",
                                       stato=DataNelTesto.Stato.ACCETTATA, motivazione="anno dell'assedio",
                                       evidenza={"indizione": {"citata": 13, "attesa": 13, "stile": "bizantina", "concorda": True}})
    unione = Proposta.objects.create(autore=studioso, entita=_entita("persona-6"), bersaglio=_entita("persona-5"), tipo="unisci",
                                     stato=Proposta.Stato.ACCETTATA, motivazione="Rinaldo di Ostia divenne Alessandro IV")
    wd = ExternalId.objects.create(entity=_entita("persona-3"), scheme="wikidata", value="Q9000009")
    return {"rex": rex, "consilium": consilium, "data": data, "unione": unione, "wikidata": wd}


@pytest.mark.req("REQ-CON-11")
def test_solo_gli_amministratori(decise, client, client_studioso):
    for c in (client, client_studioso):
        assert c.get(LISTA).status_code in (401, 403)
        assert c.post(ANTEPRIMA, {"filtri": {}}, format="json").status_code in (401, 403)
        assert c.post(INVIA, {"filtri": {}, "conferma": "x"}, format="json").status_code in (401, 403)
        assert c.get("/api/textor/invii/").status_code in (401, 403)
        assert c.post("/api/textor/stato/").status_code in (401, 403)


@pytest.mark.req("REQ-CON-11")
def test_candidate_con_la_voce_che_partirebbe(decise, client_amministratore, textor):
    d = client_amministratore.get(LISTA).json()
    assert d["per_origine"] == {"citazione": 0, "menzione": 2, "data": 1, "unione": 1, "wikidata": 1,
                                "marcatura": 0, "voce": 0, "tipo": 0, "relazione": 0, "anomalia": 0}
    assert d["fonti"] == [{"id": decise["rex"].segment.document.version.source_id, "titolo": "Cronaca di prova",
                           "edizione": "cronaca", "candidate": 5}] and not d["chiave"]
    per = {r["chiave"]: r for r in d["risultati"]}
    rex = per[f"menzione:{decise['rex'].pk}@cronaca"]
    assert rex["tipo"] == "markup" and rex["passo"]["tratto"] == "rex" and rex["passo"]["riferimento"] == "1"
    assert rex["voce"] == {"type": "markup", "document": "cronaca/testo", "ref": "1", "find": "rex",
                           "replace": '<persName ref="#persona-4">rex</persName>', "occurrence": 1,
                           "note": "Nome non marcato trovato da rfm.non_marcate v0.1 e convalidato nel portale."}
    cons = per[f"menzione:{decise['consilium'].pk}@cronaca"]["voce"]          # scheda fuori dallo standOff: suggerimento
    assert cons["type"] == "suggestion" and cons["find"] == "consilium" and "non è nello standOff" in cons["note"]
    data = per[f"data:{decise['data'].pk}@cronaca"]["voce"]
    assert data["type"] == "suggestion" and data["find"] == "venit" and "1255-01-01 – 1255-12-31" in data["note"]
    assert "indizione citata 13, attesa 13 (bizantina): concorda" in data["note"] and "anno dell'assedio" in data["note"]
    un = per[f"unione:{decise['unione'].pk}@cronaca"]["voce"]
    assert un["type"] == "suggestion" and "#persona-6" in un["note"] and "#persona-5" in un["note"] and un["ref"] == "2"
    wd = per[f"wikidata:{decise['wikidata'].pk}@cronaca"]["voce"]
    assert "Q9000009" in wd["note"] and "#persona-3" in wd["note"]
    # filtri: per origine e per testo
    assert client_amministratore.get(LISTA, {"origine": "data,unione"}).json()["totale"] == 2
    assert client_amministratore.get(LISTA, {"q": "consiglieri"}).json()["totale"] == 1
    assert client_amministratore.get(LISTA, {"origine": "correzione"}).status_code == 400
    assert textor.richieste == []                                     # elencare non chiama Textor


def _voci(client, origine):
    return {r["chiave"].split("@")[0]: r for r in client.get(LISTA, {"origine": origine}).json()["risultati"]}


@pytest.mark.req("REQ-CON-11")
def test_unione_annullata_non_si_propone(decise, client_amministratore, amministratore, textor):
    from apps.prosopography.vista import separa_comune
    assert list(_voci(client_amministratore, "unione")) == [f"unione:{decise['unione'].pk}"]
    separa_comune(_entita("persona-6"), amministratore, "sono due persone")
    assert _voci(client_amministratore, "unione,voce") == {}


@pytest.mark.req("REQ-CON-11", "REQ-ARR-06")
def test_nomi_marcati_da_correggere_o_togliere(decise, client_amministratore, textor):
    v = decise["rex"].segment.document.version
    m = Mention.objects.filter(segment__document__version=v, surface="Galvano").first()
    m.status = ReviewStatus.REJECTED
    m.save()
    r = _voci(client_amministratore, "marcatura")[f"marcatura:{m.pk}"]
    assert r["descrizione"] == "«Galvano»: togliere la marcatura" and r["passo"]["tratto"] == "Galvano"
    assert r["tipo"] == "suggestion" and set(r["voce"]) == {"type", "document", "ref", "note"}      # mai una sostituzione
    assert r["voce"]["note"] == ("Marcatura da togliere: «Galvano». Nell'edizione: marcato come Galvano Lancia (persona; voce "
                                 "#persona-2; Wikidata Q9000002). Proposta: togliere la marcatura. Rivista nel portale.")
    m.status, m.entity = ReviewStatus.CORRECTED, _entita("persona-3")
    m.save()
    r = _voci(client_amministratore, "marcatura")[f"marcatura:{m.pk}"]
    assert "Proposta: Gervasio de Matino" in r["voce"]["note"] and "voce #persona-3" in r["voce"]["note"]


@pytest.mark.req("REQ-CON-11", "REQ-VAL-22")
def test_nome_non_marcato_di_una_scheda_divisa_resta_una_marcatura(decise, client_amministratore, textor):
    Mention.objects.filter(pk=decise["rex"].pk).update(status=ReviewStatus.CORRECTED, entity=_entita("persona-3"))
    r = _voci(client_amministratore, "menzione,marcatura")
    assert r[f"menzione:{decise['rex'].pk}"]["voce"]["replace"] == '<persName ref="#persona-3">rex</persName>'
    assert not any(k.startswith("marcatura") for k in r)


@pytest.mark.req("REQ-CON-11", "REQ-ARR-06")
def test_voci_unite_in_revisione_tipi_e_segnalazioni(decise, client_amministratore, amministratore, textor):
    from apps.prosopography.tipo import cambia_tipo
    from apps.prosopography.unioni import unisci
    from apps.quality.effetti import D
    from apps.quality.models import Anomaly
    v = decise["rex"].segment.document.version
    unisci(_entita("persona-1"), _entita("persona-2"), "admin", "stessa persona")
    cambia_tipo(_entita("persona-3"), "place", amministratore, "è un casale")
    doc = decise["rex"].segment.document

    def rivista(regola, bersaglio):
        return Anomaly.objects.create(version=v, code="A", level="edizione", rule=regola, severity="media", target=bersaglio,
                                      message=f"messaggio {regola}.", decision=D.REJECT if "indizione" in regola else D.ACCEPT,
                                      decision_status=Anomaly.DecisionStatus.REVIEWED, reason="visto")
    data, file = rivista("indizione_discordante", doc.xml_id), rivista("metadati_mancanti", "cronaca-prova")
    r = _voci(client_amministratore, "voce,tipo,anomalia")
    voce = next(x for k, x in r.items() if k.startswith("voce:"))
    assert voce["voce"]["note"].startswith("Voci dell'indice da unire. Nell'edizione: ") and "stessa persona." in voce["voce"]["note"]
    assert "Il passo è un esempio" in voce["voce"]["note"] and sum(k.startswith("voce:") for k in r) == 1
    tipo = r[f"tipo:{_entita('persona-3').pk}"]["voce"]
    assert "Proposta: luogo." in tipo["note"] and "è un casale" in tipo["note"]
    assert "il passo è il primo" in r[f"anomalia:{data.pk}"]["voce"]["note"]
    assert r[f"anomalia:{file.pk}"]["voce"] is None and "file delle correzioni" in r[f"anomalia:{file.pk}"]["motivo"]
    # l'unione che viene da una proposta resta una volta sola, tra le unioni
    assert not any("persona-6" in x["descrizione"] for x in r.values())


@pytest.mark.req("REQ-CON-11", "REQ-ARR-06")
def test_una_correzione_inviata_non_torna_ed_e_segnata_nel_file(decise, client_amministratore, amministratore, textor):
    from apps.sources.correzioni import raccogli
    v = decise["rex"].segment.document.version
    m = Mention.objects.filter(segment__document__version=v, surface="Galvano").first()
    m.status = ReviewStatus.REJECTED
    m.save()
    chiavi.salva("textor", CHIAVE, amministratore)
    filtri = {"origine": "marcatura"}
    a = client_amministratore.post(ANTEPRIMA, {"filtri": filtri}, format="json").json()
    assert a["voci"] == 1
    textor.risposte = [(201, {"id": 5})]
    assert client_amministratore.post(INVIA, {"filtri": filtri, "conferma": a["impronta"]}, format="json").status_code == 200
    assert _voci(client_amministratore, "marcatura") == {}
    riga = next(c for c in raccogli(v)[0] if c.tipo == "togliere")
    assert riga.textor.startswith("inviata il ")


@pytest.mark.req("REQ-CON-11", "REQ-AGG-05")
def test_cio_che_e_in_conflitto_aspetta(decise, client_amministratore, textor):
    from apps.factoids.models import Conflitto
    d, rex = decise["data"], decise["rex"]
    v = rex.segment.document.version
    Conflitto.objects.create(versione=v, tipo="data", caso="testo", vale="decisione", descrizione="x", data=d, segmento=d.segmento)
    Conflitto.objects.create(versione=v, tipo="menzione", caso="marcatura", vale="decisione", descrizione="x", segmento=rex.segment,
                             start=rex.start, end=rex.end, decisione={"parole": "rex", "schede": [rex.entity_id]})
    r = _voci(client_amministratore, "data,menzione")
    assert list(r) == [f"menzione:{decise['consilium'].pk}"]


@pytest.mark.req("REQ-CON-11")
def test_wikidata_gia_nello_standoff_e_nomi_gia_marcati_non_si_propongono(decise, client_amministratore, textor):
    ExternalId.objects.get_or_create(entity=_entita("persona-1"), scheme="wikidata",
                                     value="https://www.wikidata.org/wiki/Q9000001")      # come lo dà lo standOff
    m = Mention.objects.filter(segment__document__version=decise["rex"].segment.document.version, surface="Manfredus").first()
    m.provenance, m.status = Provenance.INFERENCE, ReviewStatus.VALIDATED
    m.save()
    righe = client_amministratore.get(LISTA, {"origine": "wikidata,menzione"}).json()["risultati"]
    assert [r for r in righe if "Q9000001" in r["descrizione"]] == []             # l'edizione lo riporta già
    gia = next(r for r in righe if r["chiave"] == f"menzione:{m.pk}@cronaca")
    assert gia["voce"] is None and gia["motivo"] == "il nome è già marcato nell'edizione"


@pytest.mark.req("REQ-CON-11")
def test_anteprima_conferma_e_invio_senza_doppioni(decise, client_amministratore, amministratore, textor, monkeypatch):
    voci = [f"menzione:{decise['rex'].pk}@cronaca", f"data:{decise['data'].pk}@cronaca"]
    a = client_amministratore.post(ANTEPRIMA, {"voci": voci}, format="json").json()
    assert a["voci"] == 2 and a["escluse"] == [] and len(a["richieste"]) == 1
    corpo = a["richieste"][0]["corpo"]
    assert corpo["edition"] == "cronaca" and corpo["id"].startswith("msn-") and len(corpo["items"]) == 2
    assert "decisa da un amministratore" in corpo["note"] or "deciso" in corpo["note"]
    assert not re.search(r"\w@\w", json_dumps(corpo))                       # nessun recapito personale
    assert a["richieste"][0]["voci"][0]["controllo"] == {"esito": "non verificabile", "perche": "Textor non ha risposto a DTS"}
    assert textor.richieste == []                                           # l'anteprima non invia nulla
    # senza chiave non parte nulla
    r = client_amministratore.post(INVIA, {"voci": voci, "conferma": a["impronta"]}, format="json")
    assert r.status_code == 400 and "chiave" in r.json()["detail"].lower()
    chiavi.salva("textor", CHIAVE, amministratore)
    # una conferma che non è quella dell'anteprima: non parte nulla
    assert client_amministratore.post(INVIA, {"voci": voci, "conferma": "altra"}, format="json").status_code == 409
    assert textor.richieste == [] and not InvioTextor.objects.exists()
    textor.risposte = [(201, {"id": 77, "status": "received"})]
    r = client_amministratore.post(INVIA, {"voci": voci, "conferma": a["impronta"]}, format="json")
    assert r.status_code == 200, r.json()
    inv = r.json()["invii"][0]
    assert (inv["stato"], inv["id_textor"], inv["id_esterno"], inv["codice_http"]) == ("inviato", "77", corpo["id"], 201)
    assert textor.richieste == [("POST", "proposals", None, corpo)]           # esattamente la richiesta vista
    assert [v["origine"] for v in inv["voci"]] == ["menzione", "data"]
    # ciò che è inviato non torna tra le candidate; un secondo invio delle stesse voci non si fa
    assert client_amministratore.get(LISTA).json()["totale"] == 3
    r = client_amministratore.post(INVIA, {"voci": voci, "conferma": a["impronta"]}, format="json")
    assert r.status_code == 400 and "non più da inviare" in r.json()["detail"]
    # lo stesso insieme di voci dà lo stesso identificativo: Textor non registra due volte
    assert verso_textor._id_stabile("cronaca", list(reversed(voci))) == corpo["id"]


def json_dumps(x):
    import json
    return json.dumps(x, ensure_ascii=False)


@pytest.mark.req("REQ-CON-11")
def test_dts_conferma_o_esclude_le_marcature(decise, client_amministratore, amministratore, textor, monkeypatch):
    voce = f"menzione:{decise['rex'].pk}@cronaca"
    monkeypatch.setattr(verso_textor, "_dts", lambda ed, ref: '<div n="1"><p>Sicut rex David dixit.</p></div>')
    a = client_amministratore.post(ANTEPRIMA, {"voci": [voce]}, format="json").json()
    assert a["richieste"][0]["voci"][0]["controllo"]["esito"] == "confermato"
    # l'invio riusa il controllo dell'anteprima: DTS che nel frattempo non risponde non cambia ciò che parte
    chiavi.salva("textor", CHIAVE, amministratore)
    monkeypatch.setattr(verso_textor, "_dts", lambda ed, ref: None)
    textor.risposte = [(201, {"id": 5})]
    assert client_amministratore.post(INVIA, {"voci": [voce], "conferma": a["impronta"]}, format="json").status_code == 200
    VoceTextor.objects.all().delete()
    InvioTextor.objects.all().delete()
    monkeypatch.setattr(verso_textor, "_dts", lambda ed, ref: '<div n="1"><p>rex rex rex</p></div>')
    a = client_amministratore.post(ANTEPRIMA, {"voci": [voce]}, format="json").json()
    assert a["richieste"] == [] and "l'edizione è cambiata" in a["escluse"][0]["motivo"]


@pytest.mark.req("REQ-CON-11")
def test_textor_irraggiungibile_si_riprova_con_lo_stesso_identificativo_o_si_annulla(decise, client_amministratore,
                                                                                    amministratore, textor):
    chiavi.salva("textor", CHIAVE, amministratore)
    filtri = {"origine": "unione"}
    a = client_amministratore.post(ANTEPRIMA, {"filtri": filtri}, format="json").json()
    textor.risposte = [OSError("rete")]
    inv = client_amministratore.post(INVIA, {"filtri": filtri, "conferma": a["impronta"]}, format="json").json()["invii"][0]
    assert inv["stato"] == "non_inviato" and "non risponde" in inv["messaggio"]
    textor.risposte = [(403, {"error": "chiave non abilitata all'invio"})]
    r = client_amministratore.post(f"/api/textor/invii/{inv['id']}/").json()
    assert r["stato"] == "rifiutato" and "chiave non abilitata all'invio" in r["messaggio"] and r["tentativi"] == 2
    textor.risposte = [(200, {"ok": True})]
    r = client_amministratore.post(f"/api/textor/invii/{inv['id']}/").json()
    assert r["stato"] == "inviato" and r["id_esterno"] == inv["id_esterno"] and r["id_textor"] == ""
    assert [x[3]["id"] for x in textor.richieste] == [inv["id_esterno"]] * 3
    assert client_amministratore.post(f"/api/textor/invii/{inv['id']}/").status_code == 400    # già arrivato
    assert client_amministratore.delete(f"/api/textor/invii/{inv['id']}/").status_code == 400
    # un invio non arrivato si annulla e le voci tornano tra le candidate
    a = client_amministratore.post(ANTEPRIMA, {"filtri": {"origine": "wikidata"}}, format="json").json()
    textor.risposte = [(500, {"error": "guasto"})]
    inv2 = client_amministratore.post(INVIA, {"filtri": {"origine": "wikidata"}, "conferma": a["impronta"]},
                                      format="json").json()["invii"][0]
    assert inv2["stato"] == "non_inviato" and client_amministratore.get(LISTA, {"origine": "wikidata"}).json()["totale"] == 0
    assert client_amministratore.delete(f"/api/textor/invii/{inv2['id']}/").json() == {"annullate": 1}
    assert client_amministratore.get(LISTA, {"origine": "wikidata"}).json()["totale"] == 1


@pytest.mark.req("REQ-CON-13")
def test_stato_letto_da_textor_e_reimportazione_dopo_una_voce_applicata(decise, client_amministratore, amministratore,
                                                                         textor, monkeypatch):
    chiavi.salva("textor", CHIAVE, amministratore)
    voci = [f"menzione:{decise['rex'].pk}@cronaca", f"data:{decise['data'].pk}@cronaca"]
    a = client_amministratore.post(ANTEPRIMA, {"voci": voci}, format="json").json()
    textor.risposte = [(201, {"ok": True})]
    inv = client_amministratore.post(INVIA, {"voci": voci, "conferma": a["impronta"]}, format="json").json()["invii"][0]
    reimportate = []
    from apps.sources import tasks
    monkeypatch.setattr(tasks.importa_edizione_dal_portale, "delay", lambda pk: reimportate.append(pk))
    def proposta(stato, *voci):
        """Come risponde Textor davvero (letto il 23 dicembre 2026)."""
        return {"id": 9, "external_id": inv["id_esterno"], "status": stato, "received": "2026-12-23 18:03:55", "closed": None,
                "items": [{"index": i, "id": 2170 + i, "status": s, "type": "suggerimento", "document": "cronaca/testo", "ref": "1.1",
                           "decided_at": None if s == "pending" else "2026-12-23 19:00:00", "note": n, "modified": bool(n)}
                          for i, s, n in voci]}

    def risposta(*proposte):
        return (200, {"version": 1, "system": "portale", "count": len(proposte), "proposals": list(proposte)})
    # ancora tutte in attesa: nessuno ha deciso nulla, nessun avviso
    textor.risposte = [risposta(proposta("open", (0, "pending", ""), (1, "pending", "")))]
    assert client_amministratore.post("/api/textor/stato/").json()["applicate"] == 0
    assert not Notifica.objects.filter(titolo__startswith="Textor: decise").exists()
    # un'altra proposta con lo stesso numero e le voci in un altro ordine: contano external_id e index
    altra = {**proposta("closed", (0, "rejected", "")), "external_id": "msn-altra"}
    textor.risposte = [risposta(altra, proposta("open", (1, "pending", ""), (0, "applied", "marcato")))]
    r = client_amministratore.post("/api/textor/stato/").json()
    assert r == {"letti": 1, "cambiate": 1, "applicate": 1, "reimportate": ["cronaca"], "non_trovati": 0}
    assert textor.richieste[-1][:2] == ("GET", "proposals") and list(textor.richieste[-1][2]) == ["since"]
    assert dict(VoceTextor.objects.values_list("origine", "esito")) == {"menzione": "applied", "data": "pending"}
    assert reimportate == [Edizione.objects.get(codice="cronaca").pk]
    assert Notifica.objects.filter(titolo__startswith="Textor: decise 1 voci").exists()
    riga = client_amministratore.get("/api/textor/invii/").json()["risultati"][0]
    assert riga["chiusa"] is False and [v["modificata"] for v in riga["voci"]] == [True, False]
    assert [v["decisa_il"] for v in riga["voci"]] == ["2026-12-23", ""] and riga["voci"][0]["nota_textor"] == "marcato"
    # un formato diverso non passa in silenzio
    textor.risposte = [(200, [])]
    r = client_amministratore.post("/api/textor/stato/")
    assert r.status_code == 502
    # la proposta non è nella risposta per data: la si chiede per identificativo
    textor.risposte = [risposta(), risposta(proposta("closed", (0, "applied", "marcato"), (1, "accepted", "")))]
    r = client_amministratore.post("/api/textor/stato/").json()
    assert r["cambiate"] == 1 and textor.richieste[-1][2] == {"ext": inv["id_esterno"]}
    assert client_amministratore.get("/api/textor/invii/").json()["risultati"][0]["chiusa"] is True
    # chiusa dai curatori: non si chiede più nulla, anche se una voce è solo «accepted»
    n = len(textor.richieste)
    assert client_amministratore.post("/api/textor/stato/").json()["letti"] == 0 and len(textor.richieste) == n
    invii = client_amministratore.get("/api/textor/invii/").json()
    assert invii["risultati"][0]["esiti"] == {"applied": 1, "accepted": 1}


@pytest.mark.req("REQ-CON-13")
def test_lavoro_pianificato_e_comando(decise, amministratore, textor, capsys):
    from django.core.management import call_command
    from django.core.management.base import CommandError

    from apps.sources.tasks import stato_proposte_textor
    assert stato_proposte_textor() == {"saltata": "nessuna chiave"} and textor.richieste == []
    with pytest.raises(CommandError, match="chiave"):
        textor.risposte = [textor_proposte.SenzaChiave("Nessuna chiave di Textor salvata.")]
        InvioTextor.objects.create(edizione="cronaca", id_esterno="msn-x", richiesta={}, stato="inviato")
        VoceTextor.objects.create(invio=InvioTextor.objects.get(), edizione="cronaca", posizione=0, origine="data",
                                  origine_id=1, tipo="suggestion", voce={})
        call_command("stato_textor")
    chiavi.salva("textor", CHIAVE, amministratore)
    textor.risposte = [(401, {"error": "chiave ritirata"})]
    assert "chiave ritirata" in stato_proposte_textor()["errore"]
    textor.risposte = [(200, {"proposals": []}), (404, {"error": "non trovata", "status": 404})]
    call_command("stato_textor")
    assert "non trovate nella risposta: 1" in capsys.readouterr().out


@pytest.mark.req("REQ-CON-10", "REQ-CON-11")
def test_passi_senza_riferimento_si_riempiono_dalla_scheda(decise, client_amministratore, client_studioso, textor):
    """Una versione importata prima dei riferimenti DTS: la scheda lo dice, con quanti passi, e un amministratore li
    riempie con un lavoro in coda (lo stesso del comando), che si vede nelle Attività."""
    from apps.notifications.models import Attivita
    v = decise["rex"].segment.document.version
    Segment.objects.filter(document__version=v).update(riferimento={})
    d = client_amministratore.get(LISTA).json()
    assert [(x["fonte"]["slug"], x["versione"]) for x in d["senza_riferimento"]] == [("cronaca-prova", v.pk)]
    assert d["senza_riferimento"][0]["passi"] == Segment.objects.filter(document__version=v).count()
    assert d["senza_riferimento"][0]["lavoro"] is None
    assert all("riferimento DTS" in r["motivo"] for r in d["risultati"] if r["origine"] in ("menzione", "data"))

    assert client_studioso.post("/api/textor/riferimenti/", {"fonte": "cronaca-prova"}, format="json").status_code == 403
    assert client_amministratore.post("/api/textor/riferimenti/", {"fonte": "altra"}, format="json").status_code == 400
    r = client_amministratore.post("/api/textor/riferimenti/", {"fonte": "cronaca-prova"}, format="json")
    assert r.status_code == 202 and r.json()["esito"]["passi_aggiornati"] == Segment.objects.filter(document__version=v).count()
    assert not Segment.objects.filter(document__version=v, riferimento={}).exists()
    a = Attivita.objects.get(task_id=r.json()["task"])
    assert a.titolo == "Riferimenti DTS dei passi di «Cronaca di prova»" and "passi con il riferimento" in a.esito
    d = client_amministratore.get(LISTA).json()
    assert d["senza_riferimento"] == []
    assert any(r["voce"] for r in d["risultati"] if r["origine"] == "menzione")


@pytest.mark.req("REQ-CON-10")
def test_un_solo_lavoro_sui_riferimenti_alla_volta(decise, client_amministratore, textor):
    from apps.notifications.models import Attivita
    Attivita.objects.create(tipo="riferimenti", compito="apps.sources.tasks.aggiorna_riferimenti_dei_passi", task_id="t1",
                            titolo="Riferimenti", oggetto="riferimenti:tutte", stato=Attivita.Stato.IN_CORSO)
    r = client_amministratore.post("/api/textor/riferimenti/", {"fonte": "cronaca-prova"}, format="json")
    assert r.status_code == 409 and r.json()["task"] == "t1"


@pytest.mark.req("REQ-CON-13")
def test_mostra_la_forma_della_risposta_senza_chiave_ne_testi(decise, amministratore, textor, capsys):
    from django.core.management import call_command
    call_command("stato_textor", "--mostra")
    assert "Invii arrivati a Textor: 0" in capsys.readouterr().out and textor.richieste == []
    invio = InvioTextor.objects.create(edizione="cronaca", id_esterno="msn-0a1b", id_textor="7", stato="inviato",
                                       richiesta={}, risposta={"id": 7, "ext": "msn-0a1b", "message": "Grazie, Mario Rossi"})
    VoceTextor.objects.create(invio=invio, edizione="cronaca", posizione=0, origine="data", origine_id=1,
                              tipo="suggestion", voce={})
    risposta = {"proposals": [{"id": 7, "ext": "msn-0a1b", "created": "2026-12-20 10:11:12", "curator": "rossi",
                               "mario@example.org": 1, "key": CHIAVE, "decision": "Vista da Mario Rossi",
                               "items": [{"n": i, "status": "applied", "note": "di Mario Rossi, 333 1234567"} for i in range(5)]}]}
    textor.risposte = [(200, risposta), (200, risposta), (404, {"error": "non trovata"}), OSError("rete")]
    call_command("stato_textor", "--mostra")
    out = capsys.readouterr().out
    for segreto in (CHIAVE, "Rossi", "rossi", "mario", "333"):
        assert segreto not in out
    for utile in ("msn-0a1b", "2026-12-20 10:11:12", "'status=applied': 5", "‹altri 2›", "‹testo, 11 caratteri›", "OSError"):
        assert utile in out
    assert [r[2] for r in textor.richieste][1:] == [{"ext": "msn-0a1b"}, {"id": "msn-0a1b"}, {"id": "7"}]
    assert {r[0] for r in textor.richieste} == {"GET"}
    assert VoceTextor.objects.get().esito == "" and InvioTextor.objects.get().risposta_stato is None


@pytest.mark.req("REQ-CON-11", "REQ-ARR-06")
def test_le_letture_non_crescono_con_le_segnalazioni_riviste(decise, client_amministratore, textor, django_assert_max_num_queries):
    """Con una lettura per segnalazione l'elenco superava il tempo massimo di una richiesta e la pagina restava su «Carico…»."""
    from django.db import connection
    from django.test.utils import CaptureQueriesContext
    from apps.quality.models import Anomaly
    v = decise["rex"].segment.document.version
    doc = decise["rex"].segment.document.xml_id

    def riviste(quante, da=0):
        Anomaly.objects.bulk_create([Anomaly(
            version=v, code="PROVA", rule=regola, severity="bassa", target=indica, message=f"caso {i}", decision=decisione,
            decision_status=Anomaly.DecisionStatus.REVIEWED) for i in range(da, da + quante) for regola, indica, decisione in (
                ("riferimento_rotto", "cronaca-prova#persona-3", Anomaly.Decision.ACCEPT),
                ("indizione_discordante", doc, Anomaly.Decision.REJECT))])
    filtro = {"origine": "anomalia", "quante": 1}
    riviste(1)
    with CaptureQueriesContext(connection) as poche:
        assert client_amministratore.get(LISTA, filtro).json()["totale"] >= 2
    riviste(30, da=1)
    with django_assert_max_num_queries(len(poche)):
        assert client_amministratore.get(LISTA, filtro).json()["totale"] >= 62
