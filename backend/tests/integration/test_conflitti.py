"""La fonte aggiornata contraddice ciò che era stato deciso: si vede, si sceglie e la scelta resta (REQ-AGG-05).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from datetime import date

import pytest

from apps.factoids.citazioni import decidi as decidi_proposta
from apps.factoids.citazioni import proponi
from apps.factoids.models import Conflitto, Factoid, Mention, PropostaMenzione, Provenance, ReviewStatus
from apps.factoids.relazioni import applica
from apps.notifications.models import Notifica
from apps.prosopography.models import Entity
from apps.quality.effetti import eredita
from apps.quality.models import Anomaly
from apps.sources import conservazione, versioni
from apps.sources.conflitti import decidi, prova_di_relazione, stesse_parole
from apps.sources.models import DataNelTesto, Document, LavoroNonRitrovato, Segment, Source, SourceVersion
from apps.sources.services import import_version, rielabora_versione
from rfm.errori import DatiNonValidi
from tests.conftest import FIXTURES

FILE = FIXTURES / "textor_relazioni.xml"
CODA, DECIDI = "/api/proposte/coda/", "/api/proposte/coda/decidi/"
IACOPO = '<persName key="Iacopo" ref="#persona-7">Iacobi</persName>'
CORRADO = '<persName key="Corrado Capece" ref="#persona-5">Iacobi</persName>'
RICCARDO = '<persName key="Riccardo de Trentenaria" ref="#persona-6">Iacobi</persName>'
#: il curatore riconduce «Iacobi» a un'altra persona
ALTRO = (IACOPO, CORRADO)


@pytest.fixture
def v(fonte):
    versione = import_version(fonte, FILE)
    applica(versione)
    SourceVersion.objects.filter(pk=versione.pk).update(outcome="accettato", outcome_reason="ok")
    return versione


@pytest.fixture
def nuova(fonte, tmp_path):
    """Importa la fonte con i cambiamenti dati e la ammette, come farebbe chi amministra."""
    def _nuova(*cambi, nome="nuova", ammessa=True):
        testo = FILE.read_text(encoding="utf-8").replace("</teiCorpus>", f"<!-- {nome} --></teiCorpus>")
        for a, b in cambi:
            assert a in testo
            testo = testo.replace(a, b)
        p = tmp_path / f"{nome}.xml"
        p.write_text(testo, encoding="utf-8")
        w = import_version(fonte, p)
        SourceVersion.objects.filter(pk=w.pk).update(outcome="accettato" if ammessa else "in quarantena", outcome_reason="ok")
        w.refresh_from_db()
        return w
    return _nuova


def scheda(nome):
    return Entity.objects.get(label=nome)


def menzione(versione, parole="Iacobi"):
    return Mention.objects.get(segment__document__version=versione, surface=parole)


def convalida(versione, stato=ReviewStatus.VALIDATED, parole="Iacobi"):
    m = menzione(versione, parole)
    m.status = stato
    m.save()
    return m


def marca(versione, chi, parole, nome):
    s = Segment.objects.get(document__version=versione, text__contains=parole)
    i = s.text.index(parole)
    return decidi_proposta(proponi(chi, s, i, i + len(parole), scheda(nome)), chi, True, "letto così")


def stato(m):
    m.refresh_from_db()
    return m.entity.label, m.status


# ------------------------------------------------------------------ menzioni confermate
@pytest.mark.req("REQ-AGG-05")
def test_senza_cambiamenti_o_se_la_fonte_da_ragione_non_c_e_conflitto(v, nuova, studioso):
    convalida(v)
    marca(v, studioso, "Thomas", "Riccardo de Trentenaria")
    rifiutata = convalida(v, ReviewStatus.REJECTED, "Riccardus")
    w = nuova(('key="Riccardo de Trentenaria" ref="#persona-6">Riccardus', 'key="Corradino" ref="#persona-4">Riccardus'),
              ('key="Tommaso conte di Acerra" ref="#persona-8">Thomas', 'key="Riccardo de Trentenaria" ref="#persona-6">Thomas'))
    assert not Conflitto.objects.exists() and not LavoroNonRitrovato.objects.exists()
    assert stato(menzione(w)) == ("Iacopo", ReviewStatus.VALIDATED)
    assert stato(menzione(w, "Thomas")) == ("Riccardo de Trentenaria", ReviewStatus.VALIDATED)      # corretta anche dalla fonte
    assert stato(menzione(w, "Riccardus")) == ("Corradino", ReviewStatus.UNREVIEWED)                 # il rifiuto non serve più
    w.refresh_from_db()
    assert w.meta["lavoro_riportato"]["superate"] == 1 and rifiutata.status == ReviewStatus.REJECTED


@pytest.mark.req("REQ-AGG-05")
def test_una_convalida_che_la_fonte_smentisce_aspetta_una_scelta(v, nuova, amministratore):
    convalida(v)
    w = nuova(ALTRO)
    c = Conflitto.objects.get()
    assert (c.versione, c.dalla_versione, c.tipo, c.caso, c.vale) == (w, v, "menzione", "altra_scheda", "fonte")
    assert c.decisione["etichetta"] == "Iacopo" and [f["label"] for f in c.fonte_ora] == ["Corrado Capece"]
    assert stato(menzione(w)) == ("Corrado Capece", ReviewStatus.UNREVIEWED)                         # intanto vale la fonte
    assert not LavoroNonRitrovato.objects.exists()
    with pytest.raises(DatiNonValidi, match="motivazione"):
        decidi(c, amministratore, True, " ")
    decidi(c, amministratore, True, "è Iacopo, lo dice il documento seguente")
    assert stato(menzione(w)) == ("Iacopo", ReviewStatus.CORRECTED)
    with pytest.raises(DatiNonValidi, match="già sciolto"):
        decidi(c, amministratore, False, "ripenso")
    # la scelta resta riportando di nuovo, rileggendo e nella versione dopo, se la fonte lì non cambia ancora
    conservazione.riporta(v, w)
    rielabora_versione(w, completa=True)
    assert stato(menzione(w)) == ("Iacopo", ReviewStatus.CORRECTED)
    x = nuova(ALTRO, nome="terza")
    assert stato(menzione(x)) == ("Iacopo", ReviewStatus.CORRECTED) and Conflitto.objects.count() == 1
    # se cambia ancora, si torna a chiedere: ora la decisione corregge la fonte, e intanto vale lei
    y = nuova((IACOPO, RICCARDO), nome="quarta")
    c = Conflitto.objects.get(versione=y)
    assert (c.vale, c.stato) == ("decisione", "da decidere") and stato(menzione(y)) == ("Iacopo", ReviewStatus.CORRECTED)
    assert [f["label"] for f in c.fonte_prima] == ["Corrado Capece"]
    decidi(c, amministratore, False, "ha ragione il curatore")
    assert stato(menzione(y)) == ("Riccardo de Trentenaria", ReviewStatus.VALIDATED)
    rielabora_versione(y, completa=True)
    assert stato(menzione(y)) == ("Riccardo de Trentenaria", ReviewStatus.VALIDATED)


@pytest.mark.req("REQ-AGG-05")
def test_seguita_la_fonte_il_conflitto_non_torna(v, nuova, amministratore):
    convalida(v)
    w = nuova(ALTRO)
    decidi(Conflitto.objects.get(), amministratore, False, "il curatore ha controllato")
    assert stato(menzione(w)) == ("Corrado Capece", ReviewStatus.VALIDATED)
    conservazione.riporta(v, w)
    rielabora_versione(w, completa=True)
    conservazione.riporta(v, w)
    assert stato(menzione(w)) == ("Corrado Capece", ReviewStatus.VALIDATED)
    assert Conflitto.objects.count() == 1 and not LavoroNonRitrovato.objects.exists()


@pytest.mark.req("REQ-AGG-05")
def test_la_fonte_non_marca_piu_le_parole(v, nuova, amministratore):
    convalida(v)
    w = nuova((IACOPO, "Iacobi"))
    c = Conflitto.objects.get()
    assert (c.caso, c.vale, c.fonte_ora) == ("non_marcata", "fonte", [])
    decidi(c, amministratore, True, "è comunque lui")
    m = menzione(w)
    assert stato(m) == ("Iacopo", ReviewStatus.VALIDATED) and m.provenance == Provenance.INTERPRETATION and "admin" in m.resp
    rielabora_versione(w, completa=True)
    assert stato(menzione(w)) == ("Iacopo", ReviewStatus.VALIDATED) and Conflitto.objects.count() == 1


@pytest.mark.req("REQ-AGG-05")
def test_un_conflitto_aperto_passa_alla_versione_dopo(v, nuova):
    convalida(v)
    nuova(ALTRO)
    x = nuova((IACOPO, RICCARDO), nome="terza")
    c = Conflitto.objects.get(versione=x)
    assert [f["label"] for f in c.fonte_prima] == ["Iacopo"] and [f["label"] for f in c.fonte_ora] == ["Riccardo de Trentenaria"]
    y = nuova(nome="quarta")                                                # la fonte torna a dire ciò che si era convalidato
    assert not Conflitto.objects.filter(versione=y).exists() and stato(menzione(y)) == ("Iacopo", ReviewStatus.VALIDATED)


@pytest.mark.req("REQ-AGG-05")
def test_un_conflitto_aperto_segue_il_passo_in_una_rilettura(v, nuova, amministratore):
    convalida(v)
    w = nuova(ALTRO)
    rielabora_versione(w, completa=True)
    c = Conflitto.objects.get()
    assert c.segmento.document.version_id == w.pk and c.segmento.text[c.start:c.end] == "Iacobi"
    decidi(c, amministratore, True, "è lui")
    assert stato(menzione(w)) == ("Iacopo", ReviewStatus.CORRECTED)


# ------------------------------------------------------------------ marcature che correggono la fonte
@pytest.mark.req("REQ-AGG-05", "REQ-MOD-13")
def test_la_fonte_cambia_dove_una_proposta_accettata_la_corregge(v, nuova, amministratore):
    p = marca(v, amministratore, "Iacobi", "Corradino")
    w = nuova(ALTRO)
    c = Conflitto.objects.get()
    assert (c.caso, c.vale) == ("marcatura", "decisione") and c.decisione["chi"] == "admin" and c.decisione["nota"] == "letto così"
    assert [[f["label"] for f in x] for x in (c.fonte_prima, c.fonte_ora)] == [["Iacopo"], ["Corrado Capece"]]
    assert stato(menzione(w)) == ("Corradino", ReviewStatus.VALIDATED)                               # intanto vale la correzione
    conservazione.riporta(v, w)
    rielabora_versione(w, completa=True)
    assert Conflitto.objects.filter(stato="da decidere").count() == 1
    decidi(Conflitto.objects.get(), amministratore, False, "ha ragione il curatore")
    assert stato(menzione(w)) == ("Corrado Capece", ReviewStatus.VALIDATED)
    p.refresh_from_db()
    assert p.stato == PropostaMenzione.Stato.RIFIUTATA and "ha ragione il curatore" in p.motivazione
    rielabora_versione(w, completa=True)                                                   # la proposta non torna
    assert stato(menzione(w)) == ("Corrado Capece", ReviewStatus.VALIDATED)


@pytest.mark.req("REQ-AGG-05", "REQ-MOD-13")
def test_tenuta_la_correzione_non_si_richiede(v, nuova, amministratore):
    marca(v, amministratore, "Iacobi", "Corradino")
    w = nuova(ALTRO)
    decidi(Conflitto.objects.get(), amministratore, True, "resta Corradino")
    rielabora_versione(w, completa=True)
    x = nuova(ALTRO, nome="terza")
    assert stato(menzione(w)) == stato(menzione(x)) == ("Corradino", ReviewStatus.VALIDATED) and Conflitto.objects.count() == 1


@pytest.mark.req("REQ-AGG-05", "REQ-VAL-22")
def test_una_scheda_divisa_non_e_un_conflitto_finche_la_fonte_non_cambia(v, nuova):
    altra = Entity.objects.create(kind="person", label="Iacopo il giovane", attrs={"divisa_da": scheda("Iacopo").pk})
    Mention.objects.filter(pk=menzione(v).pk).update(entity=altra, status=ReviewStatus.CORRECTED)
    w = nuova()
    assert stato(menzione(w)) == ("Iacopo il giovane", ReviewStatus.CORRECTED) and not Conflitto.objects.exists()
    x = nuova(ALTRO, nome="terza")
    assert stato(menzione(x)) == ("Iacopo il giovane", ReviewStatus.CORRECTED) and Conflitto.objects.get().vale == "decisione"


# ------------------------------------------------------------------ relazioni
@pytest.mark.req("REQ-AGG-05")
def test_la_prova_di_una_relazione_e_il_tratto_tra_le_due_schede():
    testo = "In primis dominus rex venit. Galvanus frater Manfredi venit et cum eo milites multi de Fogia recesserunt."
    g, m = testo.index("Galvanus"), testo.index("Manfredi")
    prova = prova_di_relazione(testo, [(g, g + 8)], [(m, m + 8)])
    assert prova == "In primis dominus rex venit. Galvanus frater Manfredi venit et cum eo milites"
    assert prova_di_relazione(testo, [(g, g + 8)], []) == testo
    assert stesse_parole("Galvanus, frater", "galuanus  frater") and not stesse_parole("frater", "pater")


@pytest.mark.req("REQ-AGG-05", "REQ-ARR-17")
def test_il_testo_su_cui_si_regge_una_relazione_e_cambiato(v, nuova, amministratore):
    from apps.factoids import multilivello as ml
    f = Factoid.objects.get(relation_type__code="fratello-di")
    ml.decidi(f, amministratore, "convalidato", "chiaro")
    ml.decidi(Factoid.objects.get(relation_type__code="ufficio-in", subject__label="Gervasio de Matino"), amministratore,
              "rifiutato", "non è lui")
    grafia = nuova((" venit. Ibi", " uenit. Ibi"), nome="grafia")
    assert not Conflitto.objects.exists()                                   # solo la grafia
    w = nuova((" frater ", " filius "), nome="testo")
    c = Conflitto.objects.get()
    assert (c.versione, c.tipo, c.caso, c.vale) == (w, "relazione", "testo", "decisione")
    assert "frater" in c.fonte_prima[0]["testo"] and "filius" in c.fonte_ora[0]["testo"]
    g = Factoid.objects.get(segment__document__version=w, relation_type__code="fratello-di")
    assert c.fattoide == g and g.status == ReviewStatus.VALIDATED
    x = nuova((" frater ", " filius "), nome="ancora")                      # ancora aperto: passa alla versione dopo
    c = Conflitto.objects.get(versione=x)
    assert "frater" in c.fonte_prima[0]["testo"] and "frater" in c.passo_prima
    decidi(c, amministratore, False, "la fonte ora dice figlio")
    c.fattoide.refresh_from_db()
    assert c.fattoide.status == ReviewStatus.REJECTED and "figlio" in c.fattoide.nota
    g.refresh_from_db()
    assert g.status == ReviewStatus.VALIDATED and grafia.pk != x.pk          # le altre versioni restano com'erano


@pytest.mark.req("REQ-AGG-05", "REQ-ARR-17")
def test_le_schede_di_una_relazione_non_sono_piu_quelle_del_passo(v, nuova, amministratore):
    from apps.factoids import multilivello as ml
    f = Factoid.objects.filter(segment__document__version=v, kind="relazione", obj__label="Manfredi di Svevia").get()
    ml.decidi(f, amministratore, "convalidato", "chiaro")
    nuova(('key="Manfredi di Svevia" ref="#persona-1">Manfredi', 'key="Corradino" ref="#persona-4">Manfredi'))
    c = Conflitto.objects.get()
    assert (c.tipo, c.caso) == ("relazione", "schede_del_passo") and [x["label"] for x in c.fonte_ora] == ["Corradino"]


# ------------------------------------------------------------------ date
@pytest.mark.req("REQ-AGG-05", "REQ-ARR-32")
def test_la_data_del_documento_cambia_e_lascia_fuori_quella_del_passo(v, fonte, studioso, amministratore):
    def versione_con(anno, impronta):
        ver = SourceVersion.objects.create(source=fonte, sha256=impronta, file_path=impronta, outcome="accettato")
        d = Document.objects.create(version=ver, xml_id="d", date_not_before=date(anno, 1, 1), date_not_after=date(anno, 12, 31))
        return ver, Segment.objects.create(document=d, index=0, text="Actum anno quinquagesimo quarto")
    a, s = versione_con(1254, "a")
    DataNelTesto.objects.create(segmento=s, start=6, end=31, testo="anno quinquagesimo quarto", not_before=date(1254, 1, 1),
                                not_after=date(1254, 12, 31), precisione="anno", certezza="high", resp="x", stato="accettata",
                                motivazione="letta", decisa_da=studioso)
    b, t = versione_con(1266, "b")
    conservazione.riporta(a, b)
    c = Conflitto.objects.get()
    assert (c.tipo, c.caso, c.vale) == ("data", "data_documento", "decisione") and c.decisione["chi"] == "studioso"
    assert c.fonte_ora == [{"testo": "1266-01-01 – 1266-12-31"}]
    t.refresh_from_db()
    assert t.date_not_before == date(1254, 1, 1)
    decidi(c, amministratore, False, "la data nuova è documentata")
    t.refresh_from_db()
    assert t.date_not_before is None and DataNelTesto.objects.get(segmento=t).stato == "rifiutata"
    conservazione.riporta(a, b)
    assert Conflitto.objects.count() == 1


@pytest.mark.req("REQ-AGG-05", "REQ-VAL-G9")
def test_la_decisione_su_una_data_non_vale_per_la_data_nuova(v, fonte, amministratore):
    def con(anno, impronta):
        ver = SourceVersion.objects.create(source=fonte, sha256=impronta, file_path=impronta, outcome="accettato")
        Document.objects.create(version=ver, xml_id="d", date_not_before=date(anno, 1, 1), date_not_after=date(anno, 1, 1))
        return ver, Anomaly.objects.create(version=ver, rule="indizione_discordante", key="indizione_discordante|d", target="d",
                                           level="edizione", severity="media", message="x", code="A1", decision="rinviare")
    from apps.quality.effetti import decidi as decidi_anomalia
    a, prima = con(1254, "a")
    decidi_anomalia(prima, "rifiutare", "anno sbagliato", amministratore)
    b, uguale = con(1254, "b")
    assert eredita(b) == 1                                                  # la stessa data: la decisione passa
    c, cambiata = con(1255, "c")
    assert eredita(c) == 0
    cambiata.refresh_from_db()
    assert cambiata.decision_status != "rivista" and Document.objects.get(version=c).date_not_before == date(1255, 1, 1)
    assert cambiata.evidence["decisa_prima"]["motivo"].endswith("anno sbagliato")
    assert cambiata.evidence["decisa_prima"]["data_ora"] == ["1255-01-01", "1255-01-01"]


# ------------------------------------------------------------------ la casella delle proposte
@pytest.mark.req("REQ-AGG-05", "REQ-UI-36", "REQ-VAL-G8")
def test_i_conflitti_si_sciolgono_dalla_casella(v, nuova, fonte, amministratore, client_amministratore, client_studioso):
    convalida(v)
    w = nuova(ALTRO, ammessa=False)
    assert versioni.in_uso(fonte).pk == v.pk
    Notifica.objects.all().delete()
    assert client_amministratore.get(CODA, {"tipi": "conflitto"}).json()["totale"] == 0              # versione trattenuta
    r = client_amministratore.post(f"/api/versioni/{w.pk}/esito/", {"esito": "accettato", "motivazione": "va bene"}, format="json")
    assert r.status_code == 200 and versioni.in_uso(Source.objects.get(pk=fonte.pk)).pk == w.pk
    n = Notifica.objects.get(titolo__contains="in conflitto con la fonte")
    assert "1 decisione" in n.titolo and "tipi=conflitto" in n.collegamento
    d = client_amministratore.get(CODA, {"tipi": "conflitto"}).json()
    voce = d["risultati"][0]
    assert d["per_tipo"]["conflitto"] == 1 and voce["stato"] == "attesa" and voce["schede"][0]["label"] == "Iacopo"
    assert {"t": "Iacobi", "ruolo": "proposta"} in voce["contesto"]
    x = voce["dettaglio"]
    assert x["vale"] == "fonte" and x["passo_prima"] is None and x["fonte_ora"][0]["scheda"]["label"] == "Corrado Capece"
    assert client_amministratore.get("/api/proposte/da-decidere/").json()["conflitti"] == 1
    filtra = lambda **q: client_amministratore.get(CODA, {"tipi": "conflitto", **q}).json()["totale"]
    assert filtra(scheda=scheda("Iacopo").pk) == filtra(fonte=fonte.pk) == filtra(q="iacopo") == 1
    assert filtra(scheda=scheda("Corradino").pk) == filtra(q="nessuno") == 0
    assert "conflitto" not in client_studioso.get(CODA).json()["per_tipo"]
    senza = client_amministratore.post(DECIDI, {"voci": [voce["voce"]], "esito": "accetta"}, format="json").json()
    assert senza["decise"] == [] and "motivazione" in senza["errori"][0]["errore"]
    fatto = client_amministratore.post(DECIDI, {"voci": [voce["voce"]], "esito": "accetta", "motivazione": "è lui"}, format="json").json()
    assert fatto["decise"] == [voce["voce"]] and stato(menzione(w)) == ("Iacopo", ReviewStatus.CORRECTED)
    decisa = client_amministratore.get(CODA, {"tipi": "conflitto", "stato": "accettata"}).json()["risultati"][0]
    assert (decisa["stato_proprio"], decisa["motivazione"], decisa["decisa_da"]) == ("tenuta la decisione", "è lui", "admin")


# ------------------------------------------------------------------ messi a posto da un'altra parte
def aperti():
    return list(Conflitto.objects.filter(stato="da decidere").values_list("tipo", "caso"))


@pytest.mark.req("REQ-AGG-05", "REQ-MOD-13")
def test_marcato_di_nuovo_dal_lettore_il_conflitto_si_chiude(v, nuova, amministratore):
    convalida(v)
    w = nuova(ALTRO)
    marca(w, amministratore, "Iacobi", "Corradino")                         # né la decisione né la fonte
    c = Conflitto.objects.get()
    assert (c.stato, c.decisa_da) == ("risolto altrove", amministratore) and "letto così" in c.motivazione
    conservazione.riporta(v, w)
    rielabora_versione(w, completa=True)
    assert stato(menzione(w)) == ("Corradino", ReviewStatus.VALIDATED) and Conflitto.objects.count() == 1


@pytest.mark.req("REQ-AGG-05", "REQ-MOD-13")
def test_corretta_di_nuovo_una_correzione_il_conflitto_non_torna(v, nuova, amministratore):
    marca(v, amministratore, "Iacobi", "Corradino")
    w = nuova(ALTRO)
    marca(w, amministratore, "Iacobi", "Riccardo de Trentenaria")
    assert not aperti()
    rielabora_versione(w, completa=True)
    assert stato(menzione(w)) == ("Riccardo de Trentenaria", ReviewStatus.VALIDATED) and not aperti()
    x = nuova(ALTRO, nome="terza")
    assert stato(menzione(x)) == ("Riccardo de Trentenaria", ReviewStatus.VALIDATED) and not aperti()


@pytest.mark.req("REQ-AGG-05")
def test_altre_marcature_del_passo_non_chiudono_il_conflitto(v, nuova, amministratore):
    convalida(v)
    w = nuova(ALTRO)
    m = menzione(w)
    altra = next(p for p in m.segment.text.split() if len(p) > 4 and p.isalpha() and p != "Iacobi"
                 and not m.segment.mentions.filter(surface__contains=p).exists())
    marca(w, amministratore, altra, "Corradino")
    assert aperti() == [("menzione", "altra_scheda")]


@pytest.mark.req("REQ-AGG-05", "REQ-ARR-28")
def test_unite_le_due_schede_non_c_e_piu_nulla_da_scegliere(v, nuova):
    from apps.prosopography.unioni import unisci
    convalida(v)
    w = nuova(ALTRO)
    unisci(scheda("Riccardo de Trentenaria"), scheda("Corradino"), "admin", "altre due")
    assert aperti()
    unisci(scheda("Iacopo"), scheda("Corrado Capece"), "admin", "la stessa persona")
    c = Conflitto.objects.get()
    assert c.stato == "risolto altrove" and "la stessa persona" in c.motivazione
    assert menzione(w).status == ReviewStatus.VALIDATED                     # la convalida vale di nuovo


@pytest.mark.req("REQ-AGG-05", "REQ-ARR-17")
@pytest.mark.parametrize("dove", ["scheda", "revisione", "nome"])
def test_messa_a_posto_la_relazione_il_conflitto_si_chiude(v, nuova, amministratore, dove):
    from apps.factoids import multilivello as ml
    trova = lambda ver: Factoid.objects.get(segment__document__version=ver, kind="relazione", obj__label="Manfredi di Svevia")
    ml.decidi(trova(v), amministratore, "convalidato", "chiaro")
    w = nuova(('key="Manfredi di Svevia" ref="#persona-1">Manfredi', 'key="Corradino" ref="#persona-4">Manfredi'))
    assert aperti() == [("relazione", "schede_del_passo")]
    if dove == "scheda":
        ml.decidi(trova(w), amministratore, "rifiutato", "non più")
    elif dove == "revisione":
        from apps.quality.effetti import decidi as decidi_anomalia
        a = Anomaly.objects.create(version=w, rule="x", key="x|f", target=f"fattoide-{trova(w).pk}", level="edizione", severity="media",
                                   message="x", code="A1", decision="accettare")
        decidi_anomalia(a, "rifiutare", "non regge", amministratore)
    else:
        f = trova(w)
        m = f.segment.mentions.get(entity=scheda("Corradino"))
        decidi_proposta(proponi(amministratore, f.segment, m.start, m.end, scheda("Manfredi di Svevia")), amministratore, True, "è lui")
    assert not aperti() and Conflitto.objects.get().stato == "risolto altrove"


@pytest.mark.req("REQ-AGG-05")
def test_la_data_del_documento_messa_da_parte_chiude_il_conflitto(v, fonte, studioso, amministratore):
    from apps.quality.effetti import decidi as decidi_anomalia
    def versione_con(anno, impronta):
        ver = SourceVersion.objects.create(source=fonte, sha256=impronta, file_path=impronta, outcome="accettato")
        d = Document.objects.create(version=ver, xml_id="d", date_not_before=date(anno, 1, 1), date_not_after=date(anno, 12, 31))
        return ver, Segment.objects.create(document=d, index=0, text="Actum anno quinquagesimo quarto")
    a, s = versione_con(1254, "a")
    DataNelTesto.objects.create(segmento=s, start=6, end=31, testo="anno quinquagesimo quarto", not_before=date(1254, 1, 1),
                                not_after=date(1254, 12, 31), precisione="anno", certezza="high", resp="x", stato="accettata",
                                motivazione="letta", decisa_da=studioso)
    b, _ = versione_con(1266, "b")
    conservazione.riporta(a, b)
    assert aperti() == [("data", "data_documento")]
    x = Anomaly.objects.create(version=b, rule="indizione_discordante", key="indizione_discordante|d", target="d", level="edizione",
                               severity="media", message="x", code="A1", decision="accettare")
    decidi_anomalia(x, "rifiutare", "anno sbagliato", amministratore)
    assert not aperti()


# ------------------------------------------------------------------ una rilettura non ne inventa e non li riapre
@pytest.mark.req("REQ-AGG-05", "REQ-ARR-17")
@pytest.mark.parametrize("da", ["proposta", "modulo"])
def test_una_relazione_su_un_nome_aggiunto_dal_portale_non_e_un_conflitto(v, nuova, amministratore, da):
    """Difetto del 26 dicembre 2026: il nome torna sul passo dopo le relazioni, e a ogni rilettura sembrava sparito."""
    from apps.factoids import multilivello as ml
    if da == "proposta":
        marca(v, amministratore, "Iacobi", "Corradino")
    else:
        Mention.objects.filter(pk=menzione(v).pk).update(entity=scheda("Corradino"), provenance=Provenance.INFERENCE, resp="rfm.coref prova v1")
    m = menzione(v)
    f = ml.aggiungi(amministratore, m.segment_id, m.entity_id, scheda("Manfredi di Svevia").pk, "fratello-di", "high", "letta")
    rielabora_versione(v, completa=True)
    f.refresh_from_db()
    assert f.status == ReviewStatus.VALIDATED and not Conflitto.objects.exists()
    nuova(nome="uguale")
    assert not Conflitto.objects.exists()


@pytest.mark.req("REQ-AGG-05", "REQ-ARR-17")
def test_una_relazione_tornata_da_rivedere_non_riapre_il_conflitto(v, nuova, amministratore):
    from apps.factoids import multilivello as ml
    f = Factoid.objects.get(relation_type__code="fratello-di")
    ml.decidi(f, amministratore, "rifiutato", "non è lui")
    w = nuova((" frater ", " filius "), nome="testo")
    decidi(Conflitto.objects.get(), amministratore, False, "si rivede")
    conservazione.riporta(v, w)
    assert Factoid.objects.get(segment__document__version=w, relation_type__code="fratello-di").status == ReviewStatus.UNREVIEWED
    assert Conflitto.objects.count() == 1
    ml.decidi(f, amministratore, "convalidato", "ripensandoci")              # una decisione più recente passa ancora
    conservazione.riporta(v, w)
    assert Factoid.objects.get(segment__document__version=w, relation_type__code="fratello-di").status == ReviewStatus.VALIDATED


@pytest.mark.req("REQ-AGG-05", "REQ-UI-36")
def test_la_casella_dice_quali_altri_conflitti_si_sono_chiusi(v, nuova, amministratore, client_amministratore):
    from apps.factoids import multilivello as ml
    f = Factoid.objects.get(segment__document__version=v, kind="relazione", obj__label="Manfredi di Svevia")
    ml.decidi(f, amministratore, "convalidato", "chiaro")
    convalida(v, parole="Manfredi")
    nuova(('key="Manfredi di Svevia" ref="#persona-1">Manfredi', 'key="Corradino" ref="#persona-4">Manfredi'))
    m, r = Conflitto.objects.get(tipo="menzione"), Conflitto.objects.get(tipo="relazione")
    corpo = {"voci": [f"conflitto:{m.pk}"], "esito": "accetta", "motivazione": "è Manfredi"}
    assert client_amministratore.post(DECIDI, {**corpo, "anteprima": True}, format="json").json()["chiuse"] == []
    fatto = client_amministratore.post(DECIDI, corpo, format="json").json()
    assert fatto["decise"] == [f"conflitto:{m.pk}"] and fatto["chiuse"] == [f"conflitto:{r.pk}"]
    assert client_amministratore.get(CODA, {"tipi": "conflitto"}).json()["totale"] == 0
    assert client_amministratore.get(CODA, {"tipi": "conflitto", "stato": "accettata"}).json()["totale"] == 2


@pytest.mark.req("REQ-AGG-05")
def test_la_migrazione_chiude_quelli_gia_a_posto_e_lascia_gli_altri(v, nuova):
    from importlib import import_module

    from django.apps import apps
    convalida(v)
    w = nuova(ALTRO)
    migra = import_module("apps.factoids.migrations.0012_conflitti_risolti_altrove").chiudi_quelli_a_posto
    migra(apps, None)
    assert aperti()
    Mention.objects.filter(pk=menzione(w).pk).update(entity=scheda("Iacopo"), status=ReviewStatus.CORRECTED)
    migra(apps, None)
    assert not aperti()
