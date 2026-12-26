"""Le relazioni marcate dalla fonte nella base: importazione, rilettura, versione nuova, modulo delle formule (REQ-ARR-17).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest

from apps.factoids import multilivello as ml
from apps.factoids.models import Factoid, ReviewStatus
from apps.factoids.relazioni import DALLA_FONTE, applica
from apps.quality.models import Anomaly
from apps.sources.models import LavoroNonRitrovato
from apps.sources.services import import_version, rielabora_versione
from tests.conftest import FIXTURES

FRATELLI = '<relation name="sibling" mutual="#persona-1 #persona-2"/>'
MARCATE = f'''<listRelation>{FRATELLI}
  <relation name="parent" active="#persona-7" passive="#persona-6" cert="medium"/>
  <relation name="friend" mutual="#persona-1 #persona-4"/></listRelation></listPerson>'''


def file_con(tmp_path, nome="marcate.xml", relazioni=MARCATE, *cambi):
    testo = (FIXTURES / "textor_relazioni.xml").read_text(encoding="utf-8").replace("</listPerson>", relazioni)
    for a, b in cambi:
        assert a in testo
        testo = testo.replace(a, b)
    p = tmp_path / nome
    p.write_text(testo, encoding="utf-8")
    return p


@pytest.fixture
def v(fonte, tmp_path):
    return import_version(fonte, file_con(tmp_path))


def della_fonte(versione):
    return Factoid.objects.filter(segment__document__version=versione, role=DALLA_FONTE)


def righe(versione):
    return sorted(della_fonte(versione).values_list("relation_type__code", "subject__label", "obj__label", "status"))


NON_RIVISTE = [("figlio-di", "Riccardo de Trentenaria", "Iacopo", "non verificato"),
               ("fratello-di", "Manfredi di Svevia", "Galvano Lancia", "non verificato")]


@pytest.mark.req("REQ-ARR-17")
def test_importate_come_asserzioni_della_fonte(v):
    assert righe(v) == NON_RIVISTE
    f = della_fonte(v).get(relation_type__code="figlio-di")
    assert f.provenance == "prov-editorial" and f.cert == "medium" and f.nota == "Nella fonte: «parent»"
    assert f.resp == "curatore dell'edizione Textor" and "heredes" in f.segment.text
    assert ml.ORIGINE[f.provenance] == "fonte"
    a = Anomaly.objects.get(version=v, rule="relazione_tipo_ignoto")
    assert a.evidence["relazioni"] == ["friend"]


@pytest.mark.req("REQ-ARR-17")
def test_il_modulo_non_ripete_cio_che_la_fonte_marca_nello_stesso_passo(v):
    esito = applica(v)
    assert esito["gia_nella_fonte"] == 1 and "parentela" not in esito          # «Galvanus frater Manfredi»
    assert righe(v) == NON_RIVISTE
    assert applica(v) == esito


@pytest.mark.req("REQ-ARR-17", "REQ-ARR-05")
def test_la_rilettura_non_le_raddoppia_e_conserva_le_decisioni(v, amministratore):
    applica(v)
    figlio = della_fonte(v).get(relation_type__code="figlio-di")
    ml.decidi(figlio, amministratore, "corretto", "è l'erede", "erede-di")
    for _ in range(2):
        rielabora_versione(v, completa=True)
        assert righe(v) == [("erede-di", "Riccardo de Trentenaria", "Iacopo", "corretto"), NON_RIVISTE[1]]
        assert della_fonte(v).get(status=ReviewStatus.CORRECTED).pk == figlio.pk
    assert not LavoroNonRitrovato.objects.exists()


@pytest.mark.req("REQ-ARR-17", "REQ-ARR-05")
def test_la_versione_nuova_riceve_solo_le_decisioni(v, fonte, tmp_path, amministratore):
    ml.decidi(della_fonte(v).get(relation_type__code="fratello-di"), amministratore, "convalidato", "vero")
    nuova = import_version(fonte, file_con(tmp_path, "nuova.xml", MARCATE + "<!-- x -->"))
    assert righe(nuova) == [NON_RIVISTE[0], (*NON_RIVISTE[1][:3], "convalidato")]
    assert righe(v) == righe(nuova)


@pytest.mark.req("REQ-ARR-17", "REQ-ARR-05")
def test_se_la_fonte_la_toglie_sparisce_ma_non_se_uno_studioso_l_ha_convalidata(v, fonte, tmp_path, amministratore):
    ml.decidi(della_fonte(v).get(relation_type__code="fratello-di"), amministratore, "convalidato", "vero")
    senza = import_version(fonte, file_con(tmp_path, "senza.xml", "</listPerson>"))
    assert righe(senza) == [(*NON_RIVISTE[1][:3], "convalidato")]


@pytest.mark.req("REQ-ARR-17", "REQ-ARR-05")
def test_un_rifiuto_di_cio_che_la_fonte_non_dice_piu_non_passa(v, fonte, tmp_path, amministratore):
    ml.decidi(della_fonte(v).get(relation_type__code="fratello-di"), amministratore, "rifiutato", "no")
    senza = import_version(fonte, file_con(tmp_path, "senza.xml", "</listPerson>"))
    assert righe(senza) == [] and not LavoroNonRitrovato.objects.exists()


@pytest.mark.req("REQ-ARR-17", "REQ-ARR-05")
def test_la_decisione_segue_la_relazione_in_un_altro_passo(v, fonte, tmp_path, amministratore):
    """Il passo di prima non c'è più, ma la fonte dà ancora la relazione: la decisione vale dove sta ora."""
    ml.decidi(della_fonte(v).get(relation_type__code="figlio-di"), amministratore, "convalidato", "vero")
    prima = '<persName key="Riccardo de Trentenaria" ref="#persona-6">Riccardus</persName>, heredes '
    ora = 'Multa alia eo tempore gesta sunt, quorum <persName ref="#persona-6">Riccardus</persName> auctor fuit una cum '
    nuova = import_version(fonte, file_con(tmp_path, "altro.xml", MARCATE, (prima, ora)))
    assert righe(nuova) == [(*NON_RIVISTE[0][:3], "convalidato"), NON_RIVISTE[1]]
    assert "auctor fuit" in della_fonte(nuova).get(relation_type__code="figlio-di").segment.text
    assert not LavoroNonRitrovato.objects.exists()


@pytest.mark.req("REQ-ARR-17")
def test_fidelis_noster_nel_modulo(fonte, tmp_path):
    p = file_con(tmp_path, "atto.xml", "</listPerson>", ('<head>Sezione II</head>', '''<head>Sezione II</head>
      <p><persName ref="#persona-1">Manfredus</persName>, Dei gratia rex Sicilie, universis. Scire vos volumus quod
      <persName ref="#persona-2">Galvanus</persName>, dilectus fidelis noster, venit.</p>'''))
    v = import_version(fonte, p)
    assert applica(v)["emittente"] == 1
    f = Factoid.objects.get(segment__document__version=v, relation_type__code="fedele-di")
    assert (f.subject.label, f.obj.label, f.value, f.cert) == ("Galvano Lancia", "Manfredi di Svevia", "fidelis noster", "medium")
