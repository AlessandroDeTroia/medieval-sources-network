"""Le decisioni prese sui passi restano dopo una rilettura e passano alla versione nuova (REQ-ARR-05, REQ-ARR-17,
REQ-MOD-03).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from datetime import date

import pytest

from apps.factoids import multilivello as ml
from apps.factoids.models import Factoid, Mention, PropostaMenzione, Provenance, ReviewStatus
from apps.factoids.relazioni import applica
from apps.notifications.models import Notifica
from apps.prosopography.models import Entity
from apps.quality.models import Anomaly
from apps.sources import conservazione, versioni
from apps.sources.models import (Concordanza, DataNelTesto, Document, InvioTextor, LavoroNonRitrovato, Segment, Source,
                                 SourceVersion, VoceTextor)
from apps.sources.services import import_version, rielabora_versione
from tests.conftest import FIXTURES

FILE = FIXTURES / "textor_relazioni.xml"


@pytest.fixture
def v(fonte):
    versione = import_version(fonte, FILE)
    applica(versione)
    return versione


def fotografia(versione, *, con_numero=False):
    return sorted(((f.pk,) if con_numero else ()) + (
        f.relation_type.code, f.subject.label, f.obj.label, f.provenance, f.status, f.nota, str(f.decisa_da),
        f.tipo_proposto.code if f.tipo_proposto else "", f.segment.text)
        for f in Factoid.objects.filter(kind="relazione", segment__document__version=versione))


def rivedi(versione, chi):
    """Una relazione corretta, una rifiutata e una aggiunta dal Lettore; le altre due restano da rivedere."""
    tutte = Factoid.objects.filter(segment__document__version=versione)
    f = tutte.get(relation_type__code="fratello-di")
    ml.decidi(f, chi, "corretto", "nota mia", "nipote-di")
    ml.decidi(tutte.get(relation_type__code="ufficio-in"), chi, "rifiutato", "non è lui")
    ml.aggiungi(chi, f.segment_id, f.subject_id, f.obj_id, "erede-di", "medium", "letta da me")


def nuova_versione(fonte, tmp_path, *cambi, nome="nuova.xml"):
    testo = FILE.read_text(encoding="utf-8")
    for a, b in cambi or [("</teiCorpus>", "<!-- x --></teiCorpus>")]:
        assert a in testo
        testo = testo.replace(a, b)
    p = tmp_path / nome
    p.write_text(testo, encoding="utf-8")
    return import_version(fonte, p)


# ------------------------------------------------------------------ rilettura
@pytest.mark.req("REQ-ARR-17", "REQ-MOD-03", "REQ-ARR-05")
def test_la_rilettura_conserva_le_relazioni_riviste_e_quelle_aggiunte(v, studioso):
    rivedi(v, studioso)
    prima, documenti = fotografia(v, con_numero=True), set(v.documents.values_list("pk", flat=True))
    r = rielabora_versione(v, completa=True)
    assert fotografia(v, con_numero=True) == prima                     # anche i numeri: le anomalie li nominano
    assert not documenti & set(v.documents.values_list("pk", flat=True))
    assert r["lavoro"] == {"conservati": {"relazioni": 3}, "non_ritrovati": {}}
    rielabora_versione(v, completa=True)
    assert fotografia(v, con_numero=True) == prima


@pytest.mark.req("REQ-ARR-17", "REQ-ARR-05")
def test_il_modulo_non_ripropone_il_tipo_corretto(v, studioso):
    rivedi(v, studioso)
    prima = fotografia(v, con_numero=True)
    applica(v)
    assert fotografia(v, con_numero=True) == prima
    # corretta prima che si ricordasse il tipo di partenza
    Factoid.objects.filter(status=ReviewStatus.CORRECTED).update(tipo_proposto=None)
    applica(v)
    assert not Factoid.objects.filter(relation_type__code="fratello-di").exists()


@pytest.mark.req("REQ-ARR-17")
def test_la_correzione_dalla_coda_ricorda_il_tipo_del_modulo(v, client_amministratore):
    f = Factoid.objects.get(relation_type__code="fratello-di")
    from config.coda import Decisione
    from django.contrib.auth import get_user_model
    d = Decisione(utente=get_user_model().objects.get(username="admin"), esito="correggi", motivazione="x", tipo_relazione="nipote-di")
    assert d.applica({"relazione": [f.pk]})["decise"]
    f.refresh_from_db()
    assert (f.relation_type.code, f.tipo_proposto.code) == ("nipote-di", "fratello-di")


@pytest.mark.req("REQ-VAL-D7", "REQ-ARR-05")
def test_l_anomalia_di_una_relazione_resta_la_sua(v, studioso):
    f = Factoid.objects.get(relation_type__code="ufficio-in")
    from apps.quality.effetti import decidi
    a = Anomaly.objects.create(code="P1", rule="relazione_con_se_stessa", key=f"relazione_con_se_stessa|fattoide-{f.pk}",
                               target=f"fattoide-{f.pk}", level="base", severity="media", message="x", decision="rinviare")
    decidi(a, "rinviare", "da vedere", studioso)
    rielabora_versione(v, completa=True)
    f.refresh_from_db()
    assert f.status == ReviewStatus.DEFERRED and f.segment.document.version_id == v.pk
    decidi(a, "accettare", "va bene", studioso)
    f.refresh_from_db()
    assert f.status == ReviewStatus.UNREVIEWED


@pytest.mark.req("REQ-ARR-05")
def test_lo_stato_torna_alla_menzione_giusta_tra_piu_uguali(v):
    """«Gervasius» è marcato due volte nello stesso documento: è la seconda a essere rifiutata."""
    qs = Mention.objects.filter(segment__document__version=v, surface="Gervasius").order_by("segment__index", "start")
    seconda = qs[1]
    Mention.objects.filter(pk=seconda.pk).update(status=ReviewStatus.REJECTED)
    assert rielabora_versione(v, completa=True)["stati_ripristinati"] == 1
    assert list(qs.values_list("status", flat=True)) == [ReviewStatus.UNREVIEWED, ReviewStatus.REJECTED]


@pytest.mark.req("REQ-ARR-05", "REQ-ARR-10", "REQ-CON-11")
def test_restano_i_nomi_non_marcati_e_le_voci_gia_inviate(v):
    s = Segment.objects.get(document__version=v, text__contains="Riccardus")
    i = s.text.index("heredes")
    m = Mention.objects.create(segment=s, entity=Entity.objects.get(label="Corradino"), start=i, end=i + 7, surface="heredes",
                               provenance=Provenance.INFERENCE, resp="non-marcati 0.1", status=ReviewStatus.VALIDATED)
    da_rivedere = Mention.objects.create(segment=s, entity=m.entity, start=0, end=0, surface="", resp="non-marcati 0.1",
                                         provenance=Provenance.INFERENCE)
    invio = InvioTextor.objects.create(edizione="e", id_esterno="x", richiesta={})
    voce = VoceTextor.objects.create(invio=invio, edizione="e", posizione=0, origine="menzione", origine_id=m.pk, tipo="markup", voce={})
    rielabora_versione(v, completa=True)
    m.refresh_from_db()
    da_rivedere.refresh_from_db()
    voce.refresh_from_db()
    assert m.segment.document.version_id == v.pk and m.segment_id != s.pk and m.segment.text[m.start:m.end] == "heredes"
    assert voce.origine_id == m.pk and da_rivedere.segment_id == m.segment_id


def data(segmento, parole, chi, stato=DataNelTesto.Stato.ACCETTATA):
    i = segmento.text.index(parole)
    return DataNelTesto.objects.create(
        segmento=segmento, start=i, end=i + len(parole), testo=parole, not_before=date(1254, 1, 1), not_after=date(1254, 12, 31),
        precisione="anno", certezza="high", resp="non-marcati 0.1", stato=stato, motivazione="letta", decisa_da=chi)


@pytest.mark.req("REQ-ARR-32", "REQ-VAL-32", "REQ-ARR-05")
def test_restano_le_date_e_le_concordanze(v, studioso, corpus_mezzogiorno):
    s = Segment.objects.get(document__version=v, text__contains="Riccardus")
    si = data(s, "heredes", studioso)
    s.date_not_before, s.date_not_after = si.not_before, si.not_after
    s.save()
    no = data(s, "Iacobi", studioso, DataNelTesto.Stato.RIFIUTATA)
    altra = Source.objects.create(slug="altra", title="Altra", portal="x", connector="textor", kind="narrativa")
    fuori = Document.objects.create(version=SourceVersion.objects.create(source=altra, sha256="a", file_path="a"), xml_id="d")
    c = Concordanza.objects.create(documento_a=s.document, documento_b=fuori, origine="proposta", stato="rifiutata",
                                   motivazione="altro atto", decisa_da=studioso)
    r = rielabora_versione(v, completa=True)
    for x in (si, no, c):
        x.refresh_from_db()
    assert si.segmento.document.version_id == no.segmento.document.version_id == v.pk
    assert (si.segmento.date_not_before, si.decisa_da) == (date(1254, 1, 1), studioso)
    assert c.documento_a_id == fuori.pk and c.documento_b.version_id == v.pk and c.motivazione == "altro atto"
    assert r["lavoro"]["conservati"] == {"concordanze": 1, "date": 2}


@pytest.mark.req("REQ-MOD-11", "REQ-ARR-05")
def test_la_rilettura_non_rifa_un_unione_rovesciata(v, amministratore, monkeypatch):
    """Il connettore riconduce Corradino a Manfredi; chi amministra rovescia l'unione: la rilettura non fa un cerchio."""
    from apps.prosopography.vista import inverti_unione, separa_comune
    from rfm.validation import Validator
    vera = Validator.run

    def con_rinvio(self, corpus):
        fatto = vera(self, corpus)
        nomi = {e.label: k for k, e in corpus.entities.items()}
        fatto.canonical[nomi["Corradino"]] = nomi["Manfredi di Svevia"]
        return fatto
    monkeypatch.setattr(Validator, "run", con_rinvio)
    rielabora_versione(v, completa=True)
    a, b = Entity.objects.get(label="Corradino"), Entity.objects.get(label="Manfredi di Svevia")
    assert a.merged_into_id == b.pk
    inverti_unione(a, amministratore, "è il contrario")
    rielabora_versione(v, completa=True)
    a.refresh_from_db(), b.refresh_from_db()
    assert (a.merged_into_id, b.merged_into_id) == (None, a.pk)
    separa_comune(b, amministratore, "sono due")
    rielabora_versione(v, completa=True)
    a.refresh_from_db(), b.refresh_from_db()
    assert (a.merged_into_id, b.merged_into_id) == (None, None)


# ------------------------------------------------------------------ versione nuova
@pytest.mark.req("REQ-ARR-17", "REQ-MOD-03")
def test_la_versione_nuova_riceve_una_copia_delle_decisioni(v, fonte, studioso, tmp_path):
    rivedi(v, studioso)
    s = Segment.objects.get(document__version=v, text__contains="Riccardus")
    data(s, "heredes", studioso)
    prima = fotografia(v)
    w = nuova_versione(fonte, tmp_path)
    assert w.pk != v.pk and fotografia(w) == prima == fotografia(v)     # quella di prima resta com'è
    assert DataNelTesto.objects.filter(segmento__document__version=w).count() == 1
    w.refresh_from_db()
    assert w.meta["lavoro_riportato"] == {"da": v.pk, "conservati": {"date": 1, "relazioni": 3}, "non_ritrovati": {}}
    conservazione.riporta(v, w)                                         # ripetere non raddoppia
    assert fotografia(w) == prima and DataNelTesto.objects.filter(segmento__document__version=w).count() == 1
    rielabora_versione(w, completa=True)
    assert fotografia(w) == prima


@pytest.mark.req("REQ-CON-11", "REQ-ARR-06")
def test_le_correzioni_gia_inviate_seguono_la_versione_nuova(v, fonte, studioso, tmp_path):
    """Una correzione inviata a Textor non si ripropone quando l'edizione si reimporta: la voce passa alla riga nuova."""
    rivedi(v, studioso)
    m = Mention.objects.filter(segment__document__version=v, surface="Gervasius").first()
    Mention.objects.filter(pk=m.pk).update(status=ReviewStatus.REJECTED)
    f = Factoid.objects.get(segment__document__version=v, relation_type__code="ufficio-in")
    a = Anomaly.objects.filter(version=v).first() or Anomaly.objects.create(
        version=v, code="A", level="edizione", rule="prova", severity="media", target="x", message="x", decision="rinviare")
    invio = InvioTextor.objects.create(edizione="e", id_esterno="x", richiesta={})
    VoceTextor.objects.bulk_create([
        VoceTextor(invio=invio, edizione="e", posizione=i, origine=o, origine_id=n, tipo="suggestion", voce={})
        for i, (o, n) in enumerate((("marcatura", m.pk), ("relazione", f.pk), ("anomalia", a.pk), ("voce", m.entity_id)))])
    w = nuova_versione(fonte, tmp_path)
    if not Anomaly.objects.filter(version=w, key=a.key).exists():        # il controllo non la ritrova: si mette a mano
        Anomaly.objects.create(version=w, key=a.key, code=a.code, level=a.level, rule=a.rule, severity=a.severity, target=a.target,
                               message=a.message, decision=a.decision)
        conservazione.riporta(v, w)
    ora = dict(VoceTextor.objects.values_list("origine", "origine_id"))
    assert Mention.objects.get(pk=ora["marcatura"]).segment.document.version_id == w.pk
    assert Mention.objects.get(pk=ora["marcatura"]).status == ReviewStatus.REJECTED
    assert Factoid.objects.get(pk=ora["relazione"]).segment.document.version_id == w.pk
    assert Anomaly.objects.get(pk=ora["anomalia"]).version_id == w.pk and ora["voce"] == m.entity_id


@pytest.mark.req("REQ-ARR-17", "REQ-MOD-03")
def test_un_passo_poco_cambiato_si_ritrova_e_uno_riscritto_resta_da_rifare(v, fonte, studioso, amministratore, tmp_path):
    rivedi(v, studioso)
    w = nuova_versione(fonte, tmp_path, (" venit. Ibi", " uenit. Ibi"), (", mil., castellanus castri ", " cum multis aliis ivit et "),
                       ("erat. ", "postea pervenit atque mansit. "))
    relazioni = {x[0]: x for x in fotografia(w)}
    assert {"nipote-di", "erede-di"} <= set(relazioni) and "uenit" in relazioni["nipote-di"][-1]
    assert "ufficio-in" not in relazioni
    perso = LavoroNonRitrovato.objects.get()
    assert (perso.versione, perso.dalla_versione, perso.tipo) == (w, v, "relazione")
    assert perso.dati["nota"] == "non è lui" and perso.dati["decisa_da"] == "studioso" and "castellanus" in perso.passo
    assert Notifica.objects.filter(destinatario=amministratore, titolo__contains="1 decisioni non ritrovate").exists()


@pytest.mark.req("REQ-ARR-17", "REQ-VAL-G8", "REQ-AGG-08")
def test_le_decisioni_seguono_la_versione_in_uso(v, fonte, studioso, client_amministratore, tmp_path):
    SourceVersion.objects.filter(pk=v.pk).update(outcome="accettato", outcome_reason="ok")
    w = nuova_versione(fonte, tmp_path)
    SourceVersion.objects.filter(pk=w.pk).update(outcome="in quarantena")
    assert versioni.in_uso(fonte).pk == v.pk
    rivedi(v, studioso)                                                 # si lavora ancora su quella di prima
    s = Segment.objects.get(document__version=v, text__contains="Riccardus")
    i = s.text.index("heredes")
    from apps.factoids.citazioni import decidi, proponi
    p = decidi(proponi(studioso, s, i, i + 7, Entity.objects.get(label="Corradino")), studioso, True)
    attesa = proponi(studioso, s, 0, len("Riccardus"), Entity.objects.get(label="Corradino"))
    r = client_amministratore.post(f"/api/versioni/{w.pk}/esito/", {"esito": "accettato", "motivazione": "va bene"}, format="json")
    assert r.status_code == 200 and versioni.in_uso(Source.objects.get(pk=fonte.pk)).pk == w.pk
    assert fotografia(w) == fotografia(v)
    p.refresh_from_db(), attesa.refresh_from_db()
    assert p.versione_id == attesa.versione_id == w.pk and p.menzione_creata.segment.document.version_id == w.pk
    assert attesa.stato == PropostaMenzione.Stato.IN_ATTESA and attesa.segmento.document.version_id == w.pk
    # tornando alla versione di prima tornano anche le proposte, senza raddoppiare niente
    prima = fotografia(v)
    versioni.fissa(Source.objects.get(pk=fonte.pk), v, "meglio questa", studioso)
    p.refresh_from_db()
    assert p.versione_id == v.pk and p.menzione_creata.segment_id == s.pk and fotografia(v) == prima
    assert Mention.objects.filter(segment=s, surface="heredes").count() == 1


@pytest.mark.req("REQ-ARR-17")
def test_vale_la_decisione_piu_recente(v, fonte, studioso, amministratore, tmp_path):
    rivedi(v, studioso)
    w = nuova_versione(fonte, tmp_path)
    ml.decidi(Factoid.objects.get(segment__document__version=w, relation_type__code="ufficio-in"), amministratore, "convalidato", "è lui")
    conservazione.riporta(v, w)
    assert Factoid.objects.get(segment__document__version=w, relation_type__code="ufficio-in").nota == "è lui"
    conservazione.riporta(w, v)
    assert Factoid.objects.get(segment__document__version=v, relation_type__code="ufficio-in").nota == "è lui"


@pytest.mark.req("REQ-ARR-05")
def test_le_formule_uguali_si_ritrovano_in_ordine(fonte):
    a = SourceVersion.objects.create(source=fonte, sha256="1", file_path="1")
    b = SourceVersion.objects.create(source=fonte, sha256="2", file_path="2")
    def documento(ver, testi):
        d = Document.objects.create(version=ver, xml_id="d")
        return [Segment.objects.create(document=d, index=i, text=t) for i, t in enumerate(testi)]
    vecchi = documento(a, ["Item solvit.", "Petrus venit.", "Item solvit.", "Iohannes de Fogia dixit quod veniet cras", "Finis."])
    nuovi = documento(b, ["Prologus.", "Item  solvit.", "Petrus venit.", "Item solvit.", "Iohannes de Fogia dixit quod venit cras"])
    passi = conservazione.Passi(a.documents.all(), b.documents.all())
    def dove(s, **k):
        p = passi.trova(s.pk, s.document_id, **k)
        return p and p.pk
    assert [dove(s) for s in vecchi] == [nuovi[1].pk, nuovi[2].pk, nuovi[3].pk, None, None]
    assert dove(vecchi[3], anche_simile=True) == nuovi[4].pk and dove(vecchi[4], anche_simile=True) is None
    p = passi.trova(vecchi[3].pk, vecchi[3].document_id, anche_simile=True)
    assert p.tratto(11, 16) == (11, 16) and p.tratto(29, 35) is None


# ------------------------------------------------------------------ controllo delle riletture passate
@pytest.mark.req("REQ-ARR-05")
def test_il_controllo_delle_riletture_elenca_le_tracce_e_non_scrive(v, studioso, capsys):
    from django.core.management import call_command
    rivedi(v, studioso)
    rielabora_versione(v, completa=True)
    # com'era dopo una rilettura di prima: lo stato senza nota né autore, e una relazione che non c'è più
    Factoid.objects.filter(status=ReviewStatus.REJECTED).update(nota="", decisa_da=None, decisa_il=None)
    Anomaly.objects.create(code="P9", rule="x", key="x|fattoide-999999", target="fattoide-999999", level="base", severity="media",
                           message="sparita", decision="accettare", decision_status="rivista", reason="vista")
    prima = fotografia(v, con_numero=True)
    call_command("controlla_riletture")
    out = capsys.readouterr().out
    assert "Gervasio de Matino" in out.split("nota e autore")[1].split("==")[0]
    assert "P9 «sparita»: accettare, vista" in out and "1 su 1" in out
    assert "relazioni aggiunte dal Lettore 1, relazioni corrette 1, relazioni rifiutate 1" in out
    assert fotografia(v, con_numero=True) == prima
    Factoid.objects.filter(status=ReviewStatus.REJECTED).update(nota="si scrive ancora")
