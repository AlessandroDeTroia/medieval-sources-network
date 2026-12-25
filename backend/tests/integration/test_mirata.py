"""Si rielaborano solo i documenti cambiati (REQ-AGG-04): in una rilettura gli altri restano dove sono, in una versione
nuova i moduli lavorano solo su quelli cambiati e il resto passa com'era.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import json
import shutil
from datetime import date

import pytest

from apps.factoids import multilivello as ml
from apps.factoids import relazioni
from apps.factoids.citazioni import decidi, proponi
from apps.factoids.models import Event, Factoid, Mention, PropostaMenzione, Provenance, ReviewStatus
from apps.prosopography.models import Entity
from apps.sources import conservazione, mirata, non_marcate
from apps.sources.catalogo import _documenti
from apps.sources.enrichment import apply_coreference_rule
from apps.sources.models import DataNelTesto, Document, Segment
from apps.sources.services import import_version, rielabora_versione
from tests.conftest import FIXTURES

FILE = FIXTURES / "textor_relazioni.xml"
#: una frase in più all'inizio del primo libro: i passi del secondo cambiano solo numero
FRASE = ("<head>Sezione I</head>\n     <p>", "<head>Sezione I</head>\n     <p>Incipit liber anno Domini 1255. ")
SECONDA = "Riccardus"


@pytest.fixture
def v(fonte):
    versione = import_version(fonte, FILE)
    relazioni.applica(versione)
    return versione


def cambiato(*cambi):
    testo = FILE.read_text(encoding="utf-8")
    for a, b in cambi:
        assert a in testo
        testo = testo.replace(a, b)
    return testo


def nuova(fonte, tmp_path, *cambi):
    p = tmp_path / "nuova.xml"
    p.write_text(cambiato(*cambi), encoding="utf-8")
    return import_version(fonte, p)


def documenti(versione):
    return list(Document.objects.filter(version=versione).order_by("xml_id").values_list("pk", flat=True))


def passo(versione, parola):
    return Segment.objects.get(document__version=versione, text__contains=parola)


def nome(segmento, parola, scheda, resp=None, **campi):
    i = segmento.text.index(parola)
    return Mention.objects.create(segment=segmento, entity=Entity.objects.get(label=scheda), start=i, end=i + len(parola), surface=parola,
                                  provenance=Provenance.INFERENCE, resp=resp or non_marcate.resp_dei_nomi(), cert="low", **campi)


def data(segmento, parola, resp=None):
    i = segmento.text.index(parola)
    return DataNelTesto.objects.create(segmento=segmento, start=i, end=i + len(parola), testo=parola, not_before=date(1254, 1, 1),
                                       not_after=date(1254, 12, 31), precisione="anno", certezza="high",
                                       resp=resp or non_marcate.resp_delle_date())


def affermazioni(versione):
    return sorted((f.kind, f.relation_type.code if f.relation_type else f.role or f.value, f.subject.label, f.obj.label if f.obj else "",
                   f.status, f.nota, f.segment.text, str(f.not_before), f.event.document.version_id == versione.pk if f.event else None)
                  for f in Factoid.objects.filter(segment__document__version=versione))


# ------------------------------------------------------------------ rilettura
@pytest.mark.req("REQ-AGG-04", "REQ-ARR-05")
def test_una_rilettura_uguale_non_tocca_i_documenti(v, studioso):
    f = Factoid.objects.get(relation_type__code="fratello-di")
    ml.decidi(f, studioso, "corretto", "nota mia", "nipote-di")
    s = passo(v, SECONDA)
    p = decidi(proponi(studioso, s, s.text.index("heredes"), s.text.index("heredes") + 7, Entity.objects.get(label="Corradino")), studioso, True)
    prima = (documenti(v), affermazioni(v), sorted(Mention.objects.values_list("pk", "status")), list(Factoid.objects.order_by("pk").values_list("pk")))
    r = rielabora_versione(v)
    assert (r["documenti_rifatti"], r["documenti_uguali"]) == (0, 2) and r["prima"] == r["dopo"]
    assert prima == (documenti(v), affermazioni(v), sorted(Mention.objects.values_list("pk", "status")),
                     list(Factoid.objects.order_by("pk").values_list("pk")))
    p.refresh_from_db(), v.refresh_from_db()
    assert p.menzione_creata.segment_id == s.pk and v.meta["relazioni"]["modulo"]


@pytest.mark.req("REQ-AGG-04", "REQ-ARR-05")
def test_si_rifa_solo_il_documento_cambiato_e_le_decisioni_restano(v, studioso):
    f, g = Factoid.objects.get(relation_type__code="fratello-di"), Factoid.objects.filter(kind="relazione", segment__document__xml_id="book 2").first()
    ml.decidi(f, studioso, "convalidato", "sì")
    ml.decidi(g, studioso, "rifiutato", "no")
    s = passo(v, SECONDA)
    attesa = proponi(studioso, s, s.text.index("heredes"), s.text.index("heredes") + 7, Entity.objects.get(label="Corradino"))
    primo, secondo = documenti(v)
    suo = g.segment_id
    indice = s.index
    v.stored_path.write_text(cambiato(FRASE), encoding="utf-8")           # come se il connettore leggesse di più
    r = rielabora_versione(v)
    assert (r["documenti_rifatti"], r["documenti_uguali"]) == (1, 1)
    assert documenti(v)[1] == secondo and primo not in documenti(v)
    for x in (f, g, s, attesa):
        x.refresh_from_db()
    assert (f.status, f.nota, f.segment.document_id) == (ReviewStatus.VALIDATED, "sì", documenti(v)[0])
    assert (g.status, g.nota, g.segment_id) == (ReviewStatus.REJECTED, "no", suo)
    # i passi restano numerati di seguito, e la proposta indica ancora il suo
    assert list(Segment.objects.filter(document__version=v).order_by("index").values_list("index", flat=True)) == list(
        range(Segment.objects.filter(document__version=v).count()))
    assert s.index == indice + 1 == attesa.indice_segmento and attesa.segmento_id == s.pk
    # lo stesso risultato di una rilettura completa
    prima = affermazioni(v)
    assert rielabora_versione(v, completa=True)["documenti_uguali"] == 0
    assert affermazioni(v) == prima


@pytest.mark.req("REQ-AGG-04")
def test_senza_impronta_o_con_un_altra_scheda_il_documento_si_rifa(v):
    Document.objects.filter(pk=documenti(v)[0]).update(impronta="")       # letto prima che si conservasse
    assert rielabora_versione(v)["documenti_rifatti"] == 1
    from apps.prosopography.models import ExternalId
    ExternalId.objects.filter(scheme="source", value__endswith="persona-6").update(entity=Entity.objects.create(kind="person", label="Altro"))
    r = rielabora_versione(v)                                             # Riccardo è citato solo nel secondo libro
    assert r["documenti_rifatti"] == 1 and Mention.objects.get(surface=SECONDA).entity.label == "Altro"


@pytest.mark.req("REQ-AGG-04", "REQ-ARR-17")
def test_se_il_modulo_delle_relazioni_e_cambiato_rilegge_tutto(v):
    for vecchio in ({"modulo": "rfm.relazioni.formule v0.1"}, {"modulo_titoli": None}):       # anche solo quello dei titoli
        v.meta["relazioni"].update(vecchio)
        v.save()
        Factoid.objects.all().delete()
        assert rielabora_versione(v)["documenti_rifatti"] == 0
        assert Factoid.objects.filter(segment__document__version=v).exists()


# ------------------------------------------------------------------ versione nuova
@pytest.fixture
def guardati(monkeypatch):
    """Quali passi hanno letto i moduli."""
    visti = {"nomi": [], "date": []}
    for quale in visti:
        vera = getattr(non_marcate, quale)

        def spia(versione, segmenti, *a, _vera=vera, _q=quale, **k):
            visti[_q] += [t for _, t in segmenti]
            return _vera(versione, segmenti, *a, **k)
        monkeypatch.setattr(non_marcate, quale, spia)
    return visti


@pytest.mark.req("REQ-AGG-04", "REQ-ARR-10", "REQ-ARR-17", "REQ-ARR-32")
def test_nella_versione_nuova_i_moduli_leggono_solo_i_documenti_cambiati(v, fonte, studioso, tmp_path, guardati):
    nel_primo, nel_secondo = passo(v, "vicarium"), passo(v, SECONDA)
    nome(nel_primo, "vicarium", "Corradino")
    nome(nel_secondo, "heredes", "Corradino")
    data(nel_secondo, "heredes")
    ml.decidi(Factoid.objects.get(relation_type__code="fratello-di"), studioso, "corretto", "nota mia", "nipote-di")
    prima = affermazioni(v)
    assert "attributo" in {x[0] for x in prima}                           # anche i titoli delle persone
    w = nuova(fonte, tmp_path, FRASE)
    assert w.meta["mirata"]["rispetto_a"] == v.pk
    assert w.meta["mirata"]["documenti"] == {"uguali": 1, "cambiati": 1, "nuovi": 0, "tolti": 0}
    assert _documenti(w) == ": documenti uguali 1, cambiati 1, nuovi 0, tolti 0"
    # dal secondo libro passa ciò che c'era, il primo si rilegge: «vicarium» non è un nome e non torna
    assert guardati["nomi"] and not any(SECONDA in t for t in guardati["nomi"] + guardati["date"])
    qui = Mention.objects.filter(segment__document__version=w, resp__startswith="non-marcati ")
    assert [(m.surface, m.status, m.segment.text) for m in qui] == [("heredes", ReviewStatus.UNREVIEWED, nel_secondo.text)]
    assert dict(DataNelTesto.objects.filter(segmento__document__version=w).values_list("testo", "stato")) == {
        "anno Domini 1255": "proposta", "heredes": "proposta"}
    # le relazioni sono le stesse che il modulo troverebbe rileggendo tutto, e la versione di prima non cambia
    assert affermazioni(w) == prima == affermazioni(v)
    assert w.meta["mirata"]["moduli"]["relazioni"]["copiate"] > 0
    relazioni.applica(w)
    assert affermazioni(w) == prima
    # ripetere non raddoppia
    menzioni = qui.count()
    conservazione.riporta(v, w)
    assert affermazioni(w) == prima and qui.count() == menzioni
    assert Event.objects.filter(document__version=w).count() == Event.objects.filter(document__version=v).count()


@pytest.mark.req("REQ-AGG-04")
def test_un_modulo_mai_usato_non_parte_e_uno_cambiato_rilegge_tutto(v, fonte, tmp_path, guardati):
    data(passo(v, SECONDA), "heredes", resp="non-marcati 0.0")
    w = nuova(fonte, tmp_path, FRASE)
    assert not guardati["nomi"] and any(SECONDA in t for t in guardati["date"])
    assert set(w.meta["mirata"]["moduli"]) == {"date", "relazioni"} and w.meta["mirata"]["moduli"]["date"]["copiate"] == 0
    assert not DataNelTesto.objects.filter(segmento__document__version=w, testo="heredes").exists()


@pytest.mark.req("REQ-AGG-04")
def test_documenti_nuovi_tolti_e_senza_impronta(v, fonte, tmp_path):
    Document.objects.filter(version=v).update(impronta="")
    w = nuova(fonte, tmp_path, ('<div type="book" n="2">', '<div type="book" n="3">'))
    assert w.meta["mirata"]["documenti"] == {"uguali": 0, "cambiati": 1, "nuovi": 1, "tolti": 1}
    assert affermazioni(w) == affermazioni(v)


@pytest.mark.req("REQ-AGG-04", "REQ-ARR-02")
def test_la_coreferenza_passa_alla_versione_nuova(v, fonte, tmp_path, settings):
    cfg = tmp_path / "config"
    shutil.copytree(settings.RFM_CONFIG_DIR, cfg)
    for codice, chiave in (("prova", "Galvano Lancia"), ("assente", "Nessuno")):
        (cfg / f"coref_{codice}.json").write_text(json.dumps({
            "module": f"rfm.coref.{codice}", "version": "0.1", "pattern": r"\b(vicarium|comes)\b", "target_key": chiave,
            "divisions": ["book 1", "book 2"], "cert": "medium"}), encoding="utf-8")
    settings.RFM_CONFIG_DIR = cfg
    assert apply_coreference_rule(v, cfg / "coref_prova.json") == 2
    nome(passo(v, SECONDA), "heredes", "Corradino", resp="rfm.coref.assente v0.1", status=ReviewStatus.REJECTED)
    w = nuova(fonte, tmp_path, FRASE)
    assert w.meta["mirata"]["moduli"]["coreferenza"] == {"copiate": 1, "trovate": 1}
    assert sorted(Mention.objects.filter(segment__document__version=w, resp="rfm.coref.prova v0.1").values_list("surface", flat=True)) == [
        "comes", "vicarium"]


@pytest.mark.req("REQ-AGG-04")
def test_l_impronta_non_dipende_da_numeri_progressivi_e_file(v):
    from rfm.model import Corpus, Mention as M, Segment as S
    def corpus(i, file, testo="a b"):
        c = Corpus("f", {"title": "T"})
        c.documents["d"] = {"xml_id": "d", "title": "D", "file": file, "sha256": file, "attrs": {"temi": {"x", "y"}}}
        c.segments = [S(f"s{i}", "f", "sentence", "d", 1, i, testo), S(f"s{i + 1}", "f", "sentence", "altra", 1, i + 1, "c")]
        c.mentions = [M(f"m{i}", "e", f"s{i}", 0, 1, "a", "prov-edition", "x")]
        return c
    e = {"e": Entity.objects.first()}
    base = mirata.impronte(corpus(0, "1"), e, set())
    assert set(base) == {"d", "altra"} and mirata.impronte(corpus(7, "2"), e, set()) == base
    for altra in (mirata.impronte(corpus(0, "1", "a c"), e, set()), mirata.impronte(corpus(0, "1"), e, {"d"}),
                  mirata.impronte(corpus(0, "1"), {"e": Entity.objects.last()}, set())):
        assert altra["d"] != base["d"] and altra["altra"] == base["altra"]


@pytest.mark.req("REQ-AGG-04", "REQ-ARR-17", "REQ-CON-06")
def test_gli_atti_dei_documenti_uguali_passano_alla_versione_nuova(corpus_mezzogiorno, settings, monkeypatch, tmp_path):
    from rfm.connectors.mezzogiorno import ENV_AUTHORITY
    from apps.sources.models import Source
    monkeypatch.delenv(ENV_AUTHORITY, raising=False)
    settings.MEZZOGIORNO_AUTHORITY_DIR = FIXTURES / "mezzogiorno"
    fonte = Source.objects.create(slug="mm-prova", title="Prova", portal="x", connector="mezzogiorno-medievale", kind="documentaria")
    v = import_version(fonte, FIXTURES / "mezzogiorno" / "ed01")
    relazioni.applica(v)
    ed = tmp_path / "ed01"
    shutil.copytree(FIXTURES / "mezzogiorno" / "ed01", ed)
    f = ed / "ed01-2.xml"
    f.write_text(f.read_text(encoding="utf-8").replace("</p>", " Amen.</p>"), encoding="utf-8")
    w = import_version(fonte, ed)
    assert w.meta["mirata"]["documenti"] == {"uguali": 6, "cambiati": 1, "nuovi": 0, "tolti": 0}

    def atti(x):
        return sorted(Event.objects.filter(document__version=x).values_list("document__xml_id", "event_type", "label", "place", "not_before",
                                                                            "participations__subject", "participations__role"), key=str)
    assert len(atti(v)) > 1 and atti(w) == atti(v)
    relazioni.applica(w)
    assert atti(w) == atti(v)
