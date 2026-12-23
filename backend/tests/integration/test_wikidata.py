"""Modulo Wikidata: dati esterni, proposte, decisioni e controlli (REQ-ARR-20, 21, REQ-VAL-G7, REQ-UI-11).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from datetime import date

import pytest
from django.core.management import call_command

from apps.factoids.models import Factoid, Mention, Provenance, RelationType
from apps.factoids.relazioni import assicura_vocabolario
from apps.prosopography.models import DatoEsterno, Entity, ExternalId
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
    # con la carica e l'evento, che il portale non ha: tre in tutto
    proposte = DatoEsterno.objects.filter(stato=DatoEsterno.Stato.PROPOSTA, tipo="parentela")
    assert proposte.count() == 1 and esito["proposte"] == 3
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
    assert not DatoEsterno.objects.filter(stato=DatoEsterno.Stato.PROPOSTA, tipo="parentela").exists()


@pytest.mark.req("REQ-ARR-20", "REQ-ARR-21")
def test_rileggere_conserva_le_decisioni(versione, amministratore):
    aggiorna(fetch=risposte(BASE), pause=0)
    p = DatoEsterno.objects.get(stato=DatoEsterno.Stato.PROPOSTA, tipo="parentela")
    from apps.prosopography.wikidata import decidi
    decidi(p, amministratore, False, "omonimia")
    n = DatoEsterno.objects.count()
    esito = aggiorna(fetch=risposte(BASE), pause=0)
    assert DatoEsterno.objects.count() == n and esito["gia_decisi"] == 1
    assert DatoEsterno.objects.get(pk=p.pk).stato == DatoEsterno.Stato.RIFIUTATO
    assert not DatoEsterno.objects.filter(stato=DatoEsterno.Stato.PROPOSTA, tipo="parentela").exists()


@pytest.mark.req("REQ-ARR-21", "REQ-UI-11")
def test_api_dati_esterni_e_decisione_solo_amministratori(versione, anonimo, client_studioso, client_amministratore):
    aggiorna(fetch=risposte(BASE), pause=0)
    manfredi = scheda("Manfredi di Svevia")
    r = anonimo.get(f"/api/entita/{manfredi.pk}/esterni/")
    assert r.status_code == 200 and {d["tipo"] for d in r.json()} == {"nascita", "morte", "carica", "parentela"}
    coda = anonimo.get("/api/dati-esterni/", {"stato": "proposta"}).json()["results"]
    assert sorted(d["tipo"] for d in coda) == ["carica", "evento", "parentela"]
    pid = next(d["id"] for d in coda if d["tipo"] == "parentela")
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
    assert "schede_lette 3" in out and "proposte 3" in out


# ------------------------------------------------------------------ cariche, eventi e identificativi (REQ-ARR-21)
def proposte(tipo):
    return DatoEsterno.objects.filter(tipo=tipo, stato=DatoEsterno.Stato.PROPOSTA)


def re_di_sicilia(da="+1258-00-00T00:00:00Z", a=None):
    q = {**({"P580": tempo(da)} if da else {}), **({"P582": tempo(a)} if a else {})}
    return claim("P39", {"id": "Q1"}, qualificatori=q)


def leggi(**claims):
    return aggiorna(fetch=risposte({MANFREDI: elemento(**claims)}), pause=0)


@pytest.mark.req("REQ-ARR-21")
def test_cariche_ed_eventi_accettati_entrano_nella_scheda(versione, amministratore, anonimo):
    from apps.prosopography.wikidata import decidi
    aggiorna(fetch=risposte(BASE), pause=0)
    manfredi = scheda("Manfredi di Svevia")
    profilo = f"/api/entita/{manfredi.pk}/profilo/"
    assert anonimo.get(profilo).json()["accettati"] == []                      # una proposta non è ancora nella base
    decidi(proposte("carica").get(), amministratore, True, "RI V 1")
    accettati = anonimo.get(profilo).json()["accettati"]
    assert [(d["tipo"], d["etichetta"], d["tempo"]["inizio"]["da"], d["archivio"], d["elemento"]) for d in accettati] == [
        ("carica", "etichetta Q1", 1258, "wikidata", MANFREDI)]
    decidi(proposte("evento").get(), amministratore, False, "non è lui")
    galvano = scheda("Galvano Lancia")
    assert anonimo.get(f"/api/entita/{galvano.pk}/profilo/").json()["accettati"] == []
    aggiorna(fetch=risposte(BASE), pause=0)                                    # rileggere non ripropone né l'una né l'altro
    assert not proposte("carica").exists() and not proposte("evento").exists()


@pytest.mark.req("REQ-ARR-21")
def test_una_carica_decisa_non_torna_se_cambia_solo_la_datazione(versione, amministratore):
    from apps.prosopography.wikidata import decidi
    leggi(P39=[re_di_sicilia()])
    decidi(proposte("carica").get(), amministratore, False, "data sbagliata")
    leggi(P39=[re_di_sicilia(a="+1266-00-00T00:00:00Z")])
    assert not proposte("carica").exists()
    assert DatoEsterno.objects.filter(tipo="carica", stato="informativo", anno_a=1266).exists()   # la novità resta visibile
    leggi(P39=[re_di_sicilia("+1250-00-00T00:00:00Z", "+1254-00-00T00:00:00Z")])                   # un altro mandato, invece sì
    assert proposte("carica").get().anno_da == 1250


@pytest.mark.req("REQ-ARR-21")
def test_fatti_doppi_o_fuori_dalla_vita_non_diventano_proposte(versione):
    nel_1266 = {"P585": tempo("+1266-00-00T00:00:00Z")}
    esito = leggi(P570=[claim("P570", tempo("+1266-02-26T00:00:00Z", 11))],
                  P1344=[claim("P1344", {"id": "Q2"}, qualificatori=nel_1266)],
                  P607=[claim("P607", {"id": "Q2"}, qualificatori=nel_1266)],
                  P793=[claim("P793", {"id": "Q3"}, qualificatori={"P585": tempo("+1300-00-00T00:00:00Z")})])
    assert [(d.oggetto_qid, d.anno_da, d.anno_a) for d in proposte("evento")] == [("Q2", 1266, 1266)]
    assert esito["fuori_dalla_vita"] == 1 and DatoEsterno.objects.get(oggetto_qid="Q3").stato == "informativo"


ID = {"P214": [claim("P214", "12345")], "P227": [claim("P227", "118577085")]}


@pytest.mark.req("REQ-ARR-21")
def test_un_identificativo_accettato_entra_nella_scheda(versione, amministratore, client_amministratore):
    from apps.prosopography.wikidata import decidi
    manfredi = scheda("Manfredi di Svevia")
    variante = Entity.objects.create(kind="person", label="Manfredus princeps", merged_into=manfredi)
    ExternalId.objects.create(entity=variante, scheme="viaf", value="http://viaf.org/viaf/12345/")
    esito = leggi(**ID)
    assert esito["identificativi_gia_presenti"] == 1 and not DatoEsterno.objects.filter(rapporto="viaf").exists()
    d = proposte("identificativo").get()
    assert (d.rapporto, d.etichetta, d.oggetto_qid) == ("gnd", "118577085", "")
    decidi(d, amministratore, True, "controllato nel catalogo")
    x = ExternalId.objects.get(entity=manfredi, scheme="gnd")
    assert (x.value, x.cert, x.ignored) == ("https://d-nb.info/gnd/118577085", "high", False)
    assert leggi(**ID)["gia_decisi"] == 1 and not proposte("identificativo").exists()


@pytest.mark.req("REQ-ARR-21")
def test_due_codici_della_stessa_proprieta_si_decidono_uno_per_uno(versione, amministratore):
    from apps.prosopography.wikidata import decidi
    due = {"P214": [claim("P214", "12345"), claim("P214", "67890")]}
    leggi(**due)
    decidi(proposte("identificativo").get(etichetta="12345"), amministratore, False, "altra persona")
    leggi(**due)
    assert [d.etichetta for d in proposte("identificativo")] == ["67890"]


@pytest.mark.req("REQ-ARR-21")
def test_un_identificativo_messo_da_parte_non_si_ripropone_e_non_si_riprende_accettando(versione, client_amministratore):
    manfredi = scheda("Manfredi di Svevia")
    leggi(P227=ID["P227"])
    d = proposte("identificativo").get()
    ExternalId.objects.create(entity=manfredi, scheme="gnd", value="118577085", ignored=True)
    r = client_amministratore.post(f"/api/dati-esterni/{d.pk}/decidi/", {"esito": "accettato", "motivazione": "x"}, format="json")
    assert r.status_code == 400 and "messo da parte" in r.json()["errore"]
    d.refresh_from_db()
    assert d.stato == "proposta"                                               # nulla è cambiato a metà
    leggi(P227=ID["P227"])
    assert not proposte("identificativo").exists()


@pytest.mark.req("REQ-ARR-21", "REQ-UI-36")
def test_la_casella_mostra_gli_avvisi_e_filtra_per_dato(versione, client_amministratore):
    manfredi, galvano = scheda("Manfredi di Svevia"), scheda("Galvano Lancia")
    ExternalId.objects.create(entity=galvano, scheme="gnd", value="https://d-nb.info/gnd/118577085")
    ExternalId.objects.create(entity=manfredi, scheme="gnd", value="999999999")
    tipi = assicura_vocabolario(relazioni.carica())
    seg = Mention.objects.filter(segment__document__version=versione).first().segment
    Factoid.objects.create(kind=Factoid.Kind.RELATION, segment=seg, subject=manfredi, obj=scheda("Lucera"),
                           relation_type=tipi["ufficio-in"], provenance=Provenance.INFERENCE, resp="prova")
    leggi(P39=[re_di_sicilia()], **ID)

    def coda(**q):
        return client_amministratore.get("/api/proposte/coda/", q)
    assert coda(tipi="wikidata").json()["totale"] == 3
    r = coda(dato="identificativo").json()
    assert r["per_tipo"] == {"wikidata": 2} and r["totale"] == 2
    gnd = next(v for v in r["risultati"] if v["dettaglio"]["rapporto"] == "gnd")
    assert len(gnd["avvisi"]) == 2 and "Galvano Lancia" in gnd["avvisi"][0] and "999999999" in gnd["avvisi"][1]
    assert next(v for v in r["risultati"] if v["dettaglio"]["rapporto"] == "viaf")["avvisi"] == []
    [carica] = coda(dato="carica").json()["risultati"]
    assert carica["avvisi"] == ["Uffici e signorie già letti nelle fonti: ha un ufficio in Lucera (1 passo)."]
    assert coda(dato="luna").status_code == 400
    # «tutte quelle dei filtri» decide solo quel tipo di dato
    fatto = client_amministratore.post("/api/proposte/coda/decidi/", {
        "filtri": {"dato": "carica"}, "esito": "accetta", "motivazione": "controllata"}, format="json").json()
    assert len(fatto["decise"]) == 1 and proposte("identificativo").count() == 2
