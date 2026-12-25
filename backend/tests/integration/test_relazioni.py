"""Modulo delle relazioni su una versione importata (REQ-ARR-05, 12, 14, 17, 18, 23, REQ-VAL-21).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest
from django.core.management import call_command

from apps.factoids import citazioni
from apps.factoids.models import Event, Factoid, Mention, Provenance, RelationType, ReviewStatus
from apps.factoids.relazioni import applica
from apps.prosopography.models import Entity
from apps.prosopography.unioni import unisci
from apps.quality.coerenza import incoerenze
from apps.sources.services import import_version, rielabora_versione
from tests.conftest import FIXTURES


@pytest.fixture
def versione_relazioni(fonte):
    return import_version(fonte, FIXTURES / "textor_relazioni.xml")


def relazioni(versione):
    return sorted((f.relation_type.code, f.subject.label, f.obj.label, f.value)
                  for f in Factoid.objects.filter(segment__document__version=versione, kind=Factoid.Kind.RELATION)
                  .select_related("relation_type", "subject", "obj"))


@pytest.mark.req("REQ-ARR-17", "REQ-ARR-23", "REQ-ARR-03")
def test_relazioni_dalle_formule_come_inferenze(versione_relazioni):
    esito = applica(versione_relazioni)
    assert relazioni(versione_relazioni) == [
        ("fratello-di", "Galvano Lancia", "Manfredi di Svevia", ""),
        ("origine-da", "Gervasio de Matino", "Foggia", ""),
        ("signore-di", "Tommaso conte di Acerra", "Acerra", "conte"),
        ("ufficio-in", "Gervasio de Matino", "Lucera", "castellano"),
    ]
    assert esito["modulo"] == "rfm.relazioni.formule v0.4"
    assert esito["parentela"] == 1 and esito["uffici"] == 2 and esito["origine"] == 1
    for f in Factoid.objects.filter(segment__document__version=versione_relazioni):
        assert f.provenance == Provenance.INFERENCE and f.status == ReviewStatus.UNREVIEWED
        assert f.resp in ("rfm.relazioni.formule v0.4", "rfm.relazioni.formule v0.4, titoli v0.1") and f.cert in ("high", "medium")
    versione_relazioni.refresh_from_db()
    assert versione_relazioni.meta["relazioni"]["modulo"] == "rfm.relazioni.formule v0.4"


@pytest.mark.req("REQ-ARR-18")
def test_vocabolario_con_livelli_inverso_e_oggetto(versione_relazioni):
    applica(versione_relazioni)
    figlio = RelationType.objects.get(code="figlio-di")
    assert figlio.livelli == ["parentela"] and figlio.inverse_label == "genitore di" and figlio.oggetto == "persona"
    ufficio = RelationType.objects.get(code="ufficio-in")
    assert ufficio.livelli == ["politico", "luoghi"] and ufficio.oggetto == "luogo"
    assert RelationType.objects.get(code="fratello-di").symmetric


@pytest.mark.req("REQ-ARR-12", "REQ-ARR-14")
def test_atto_con_luogo_di_emissione_e_destinatario(versione_relazioni):
    doc = versione_relazioni.documents.get(segments__text__contains="Scriptum est")
    lucera = Entity.objects.get(label="Lucera")
    doc.attrs = {**doc.attrs, "luogo": lucera.pk}
    doc.save()
    esito = applica(versione_relazioni)
    ev = Event.objects.get(document=doc)
    assert ev.event_type == "atto" and ev.place == lucera and ev.cert == "high"
    assert ev.provenance == Provenance.INFERENCE and ev.resp == "rfm.relazioni.formule v0.4"
    p = Factoid.objects.get(event=ev)
    assert p.kind == Factoid.Kind.PARTICIPATION and p.role == "destinatario" and p.subject.label == "Gervasio de Matino"
    assert esito["atti"] == 1 and esito["luogo_di_emissione"] == 1 and esito["destinatario"] == 1


@pytest.mark.req("REQ-ARR-05")
def test_riapplicare_conserva_le_revisioni_e_non_duplica(versione_relazioni):
    applica(versione_relazioni)
    tutti = Factoid.objects.filter(segment__document__version=versione_relazioni)
    n = tutti.count()
    convalidato = tutti.get(relation_type__code="fratello-di")
    convalidato.status = ReviewStatus.VALIDATED
    convalidato.save()
    rifiutato = tutti.get(relation_type__code="origine-da")
    rifiutato.status = ReviewStatus.REJECTED
    rifiutato.save()

    esito = applica(versione_relazioni)

    assert tutti.count() == n and esito["gia_rivisti"] == 2
    assert Factoid.objects.get(pk=convalidato.pk).status == ReviewStatus.VALIDATED
    assert Factoid.objects.get(pk=rifiutato.pk).status == ReviewStatus.REJECTED


@pytest.mark.req("REQ-ARR-05")
def test_una_versione_nuova_del_modulo_sostituisce_le_vecchie(versione_relazioni):
    applica(versione_relazioni)
    Factoid.objects.filter(segment__document__version=versione_relazioni).update(resp="rfm.relazioni.formule v0.1")
    applica(versione_relazioni)
    resp = set(Factoid.objects.filter(segment__document__version=versione_relazioni).values_list("resp", flat=True))
    assert resp == {"rfm.relazioni.formule v0.4", "rfm.relazioni.formule v0.4, titoli v0.1"}


@pytest.mark.req("REQ-ARR-05")
def test_rielaborazione_riapplica_il_modulo_e_ritrova_le_revisioni(versione_relazioni):
    applica(versione_relazioni)
    f = Factoid.objects.get(segment__document__version=versione_relazioni, relation_type__code="ufficio-in")
    f.status = ReviewStatus.CORRECTED
    f.save()
    r = rielabora_versione(versione_relazioni, completa=True)
    assert r["relazioni"]["uffici"] + r["relazioni"].get("gia_rivisti", 0) == 2
    assert r["relazioni"]["stati_ripristinati"] == 1
    assert Factoid.objects.get(segment__document__version=versione_relazioni,
                               relation_type__code="ufficio-in").status == ReviewStatus.CORRECTED


@pytest.mark.req("REQ-ARR-05")
def test_rielaborazione_senza_modulo_non_lo_applica(versione_relazioni):
    r = rielabora_versione(versione_relazioni, completa=True)
    assert r["relazioni"] == {} and not Factoid.objects.exists()


@pytest.mark.req("REQ-ARR-17")
def test_comando_applica_relazioni(versione_relazioni, capsys):
    call_command("applica_relazioni", versione_relazioni.pk)
    out = capsys.readouterr().out
    assert "rfm.relazioni.formule v0.4" in out and "parentela 1" in out


@pytest.mark.req("REQ-ARR-17")
def test_comando_senza_relazioni(fonte, fixture_path, capsys):
    v = import_version(fonte, fixture_path)
    Mention.objects.filter(segment__document__version=v).delete()          # senza nomi non c'è nulla da leggere
    call_command("applica_relazioni", v.pk)
    assert "nessuna relazione trovata" in capsys.readouterr().out


@pytest.mark.req("REQ-VAL-21")
def test_controllo_relazioni_impossibili(versione_relazioni):
    applica(versione_relazioni)
    galvano = Entity.objects.get(label="Galvano Lancia")
    manfredi = Entity.objects.get(label="Manfredi di Svevia")
    seg = Factoid.objects.filter(segment__document__version=versione_relazioni).first().segment
    figlio = RelationType.objects.get(code="figlio-di")
    for s, o in ((galvano, manfredi), (manfredi, galvano)):
        Factoid.objects.create(kind=Factoid.Kind.RELATION, segment=seg, subject=s, obj=o, relation_type=figlio,
                               provenance=Provenance.INFERENCE, resp="prova")
    gervasio = Entity.objects.get(label="Gervasio de Matino")
    doppione = Entity.objects.create(kind="person", label="Gervasius", merged_into=gervasio)
    Factoid.objects.create(kind=Factoid.Kind.RELATION, segment=seg, subject=gervasio, obj=doppione,
                           relation_type=figlio, provenance=Provenance.INFERENCE, resp="prova")
    regole = sorted(f.rule for f in incoerenze())
    # la fonte dice già un altro legame tra i due, che con «figlio di» si esclude
    assert regole == ["parentela_circolare", "relazione_con_se_stessa", "relazioni_incompatibili"]


@pytest.mark.req("REQ-ARR-05", "REQ-ARR-17", "REQ-MOD-11")
@pytest.mark.parametrize("stato", [ReviewStatus.VALIDATED, ReviewStatus.REJECTED])
def test_una_relazione_decisa_non_torna_dopo_un_unione(versione_relazioni, amministratore, stato):
    """La citazione passa a un'altra scheda e poi le due si uniscono: è la stessa relazione, già decisa."""
    applica(versione_relazioni)
    decise = Factoid.objects.filter(segment__document__version=versione_relazioni, kind=Factoid.Kind.RELATION)
    decise.update(status=stato)
    prima = set(decise.values_list("pk", flat=True))
    gervasio = Entity.objects.get(label="Gervasio de Matino")
    doppia = Entity.objects.create(kind="person", label="Gervasius de Matino")
    for m in list(Mention.objects.filter(entity=gervasio, segment__document__version=versione_relazioni)):
        p = citazioni.proponi(amministratore, m.segment, m.start, m.end, entita=doppia)
        citazioni.decidi(p, amministratore, True)

    # finché sono due persone diverse la relazione della seconda va decisa
    applica(versione_relazioni)
    assert set(decise.filter(status=ReviewStatus.UNREVIEWED).values_list("subject__label", flat=True)) == {"Gervasius de Matino"}

    # riconosciute come la stessa, vale la decisione presa e i doppioni in attesa spariscono
    unisci(gervasio, doppia, "admin", "la stessa persona")
    applica(versione_relazioni)
    assert set(decise.values_list("pk", flat=True)) == prima and not decise.filter(status=ReviewStatus.UNREVIEWED).exists()


@pytest.mark.req("REQ-ARR-05")
def test_una_relazione_in_attesa_segue_la_scheda_citata_ora(versione_relazioni):
    applica(versione_relazioni)
    f = Factoid.objects.get(segment__document__version=versione_relazioni, relation_type__code="ufficio-in")
    nuova = Entity.objects.create(kind="person", label="Gervasius de Matino")
    Entity.objects.filter(pk=f.subject_id).update(merged_into=nuova)
    Mention.objects.filter(entity=f.subject_id).update(entity=nuova)
    applica(versione_relazioni)
    f.refresh_from_db()                                    # la stessa relazione, con il suo numero
    assert f.subject == nuova and f.status == ReviewStatus.UNREVIEWED


@pytest.mark.req("REQ-ARR-23", "REQ-ARR-03", "REQ-ARR-05")
def test_possesso_e_presenza_nei_luoghi_dal_testo(fonte, tmp_path, anonimo):
    originale = (FIXTURES / "textor_relazioni.xml").read_text(encoding="utf-8")
    passo = 'Manfredus</persName> de <placeName key="Foggia" ref="#luogo-2">Fogia</placeName> recessit.'
    assert passo in originale
    nuovo = ('Manfredus</persName> erat in <placeName key="Foggia" ref="#luogo-2">Fogia</placeName>. Castrum '
             '<placeName key="Lucera" ref="#luogo-1">Lucerie</placeName>, quod tenuit <persName key="Galvano Lancia" '
             'ref="#persona-2">Galvanus</persName>, redditum est.')
    edizione = tmp_path / "possesso.xml"
    edizione.write_text(originale.replace(passo, nuovo), encoding="utf-8")
    v = import_version(fonte, edizione)
    v.documents.update(date_not_before="1255-01-01", date_not_after="1255-12-31")
    esito = applica(v)
    assert esito["possesso"] == 1 and esito["presenza"] == 1
    assert {("possesso-di", "Galvano Lancia", "Lucera", "tenuta (passata)"),
            ("presenza-in", "Manfredi di Svevia", "Foggia", "soggiorno")} <= set(relazioni(v))
    f = {x.relation_type.code: x for x in Factoid.objects.filter(segment__document__version=v, kind=Factoid.Kind.RELATION)}
    possesso, presenza = f["possesso-di"], f["presenza-in"]
    assert possesso.provenance == presenza.provenance == Provenance.INFERENCE
    assert possesso.status == presenza.status == ReviewStatus.UNREVIEWED
    # «tenne»: prima dell'atto, non si sa da quando; la presenza ha invece la data del documento
    assert possesso.not_before is None and str(possesso.not_after) == "1255-12-31" and possesso.cert == "medium"
    assert str(presenza.not_before) == "1255-01-01" and presenza.cert == "high"
    assert RelationType.objects.get(code="possesso-di").livelli == ["economico", "feudale", "luoghi"]
    n = Factoid.objects.count()
    applica(v)
    assert Factoid.objects.count() == n and Factoid.objects.filter(pk=possesso.pk).exists()
    # nella mappa di Esplora, con le inferenze
    coppie = {t["codice"]: t["coppie"] for t in anonimo.get("/api/esplora/", {"inferenze": 1}).json()["legami_luoghi"]["tipi"]}
    assert coppie["possesso-di"] == 1 and coppie["presenza-in"] == 1
