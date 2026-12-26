"""Importazione di Mezzogiorno medievale nell'archivio di lavoro: documenti datati, luoghi georiferiti,
riconciliazione tramite gazetteer e Wikidata, reti per documento.

Le fixture sono sintetiche (struttura dei file del portale, testo e identificativi inventati); l'ultimo test
usa il campione reale scaricato da scripts/campione_mezzogiorno.py, se è presente in data/ (fuori da git).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import json
import zipfile
from datetime import date
from pathlib import Path

import pytest
from django.core.management import call_command

from apps.networks.models import NetworkSpec
from apps.networks.services import compute
from apps.prosopography.models import Entity
from apps.quality.models import Anomaly
from apps.sources.models import Document, Source, SourceVersion
from apps.sources.services import import_version
from rfm import plugins
from rfm.connectors.mezzogiorno import ENV_AUTHORITY

from ..conftest import FIXTURES

MM = FIXTURES / "mezzogiorno"
ED = MM / "ed01"
DATA = Path(__file__).resolve().parents[3] / "data" / "mezzogiorno"


@pytest.fixture(autouse=True)
def gazetteer_di_prova(settings, monkeypatch):
    monkeypatch.delenv(ENV_AUTHORITY, raising=False)
    settings.MEZZOGIORNO_AUTHORITY_DIR = MM


def fonte(slug, corpus):
    s = Source.objects.create(slug=slug, title=slug, portal="Mezzogiorno medievale",
                              connector="mezzogiorno-medievale", kind=Source.Kind.DOCUMENTARIA)
    s.corpora.add(corpus)
    return s


@pytest.fixture
def versione_mm(corpus_mezzogiorno):
    return import_version(fonte("mm-prova", corpus_mezzogiorno), ED)


def rete(versioni, **spec):
    return compute(NetworkSpec.objects.create(name=spec.pop("name", "r"), **spec), [v.pk for v in versioni])


@pytest.mark.req("REQ-CON-01", "REQ-CON-04", "REQ-CON-06")
def test_cartella_conservata_con_impronta_e_versione(versione_mm):
    stored = versione_mm.stored_path
    assert stored.is_dir() and stored.name == versione_mm.sha256 == versione_mm.meta["sha256"]
    assert sorted(p.name for p in stored.glob("*.xml")) == sorted(p.name for p in ED.glob("*.xml"))
    assert (stored / "ed01-1.xml").read_bytes() == (ED / "ed01-1.xml").read_bytes()
    assert versione_mm.label == "conversione 2026-11-27" and versione_mm.doi == "10.0000/prova"
    assert versione_mm.meta["file"] == "ed01"
    assert {r["elemento"] for r in versione_mm.diagnosis} >= {"Data dei documenti", "Tradizione", "Tipologia"}


@pytest.mark.req("REQ-AGG-02", "REQ-CON-01")
def test_versione_identica_non_si_reimporta_e_lo_zip_e_una_versione(versione_mm, tmp_path):
    assert import_version(versione_mm.source, ED).pk == versione_mm.pk
    z = tmp_path / "tei_ed01.zip"
    with zipfile.ZipFile(z, "w") as out:
        for f in sorted(ED.glob("*.xml")):
            out.write(f, f"ed01/{f.name}")
    v2 = import_version(versione_mm.source, z)
    assert v2.pk != versione_mm.pk and v2.stored_path.suffix == ".zip"
    assert v2.documents.count() == 7


@pytest.mark.req("REQ-MOD-06", "REQ-ARR-15", "REQ-CON-02")
def test_documenti_con_tipologia_date_e_attributi(versione_mm):
    docs = {d.xml_id: d for d in versione_mm.documents.all()}
    assert len(docs) == 7                                       # anche il documento senza testo
    d1 = docs["ed01-1"]
    assert d1.doc_type == "tenor" and d1.title == "Documento di prova 1"
    assert (d1.date_not_before, d1.date_not_after, d1.date_cert) == (date(1292, 5, 14), date(1292, 5, 14), "high")
    assert d1.attrs["clausola"]["when"] == "1292-05-14"
    assert d1.attrs["tradizione"]["registro_perduto"] == "Reg. 1, f. 1"
    assert Entity.objects.get(pk=d1.attrs["luogo"]).label == "Napoli"
    d3 = docs["ed01-3"]
    assert (d3.date_not_before, d3.date_not_after, d3.date_cert) == (date(1290, 1, 1), date(1290, 2, 28), "medium")
    # date tenute fuori dalla validazione: indizione discordante, intervallo invertito, anno implausibile
    for xml_id in ("ed01-2", "ed01-6", "ed01-7"):
        assert docs[xml_id].date_not_before is None and docs[xml_id].attrs["data_esclusa"]
        assert docs[xml_id].attrs["data"]["valore"]             # il valore della fonte resta registrato
    for d in docs.values():
        d.full_clean()


@pytest.mark.req("REQ-ARR-16", "REQ-ANA-04", "REQ-MOD-01")
def test_luoghi_georiferiti_con_identificativi_esterni(versione_mm):
    napoli = Entity.objects.get(kind="place", label="Napoli")
    assert (napoli.latitude, napoli.longitude) == (40.8358, 14.2486)
    schemes = dict(napoli.external_ids.values_list("scheme", "value"))
    assert schemes["wikidata"] == "https://www.wikidata.org/wiki/Q9000010"
    assert schemes["geonames"] == "https://sws.geonames.org/9900010/"
    assert schemes["source"] == "mm-luoghi#pl_napoli"
    assert Entity.objects.get(label="Torre storta").latitude is None


@pytest.mark.req("REQ-VAL-14", "REQ-RET-08", "REQ-VAL-D7", "REQ-VAL-D2")
def test_persone_marcate_come_luoghi_restano_fuori_dalle_reti(versione_mm):
    sospetta = Entity.objects.get(external_ids__value="mm-prova#ed01-1/napol")
    assert sospetta.attrs["escluso_dalle_reti"] is True
    a = Anomaly.objects.get(version=versione_mm, rule="marcatura_tipo_sospetto", target="mm-prova#ed01-1/napol")
    assert a.decision == "rinviare" and a.decision_status == "automatica, non rivista"
    r = rete([versione_mm], kinds=["person"], unit="document", include_inferred=True)
    assert "Napoli" not in {n[1] for n in r.nodes}
    assert "Forchalquerii" not in {n[1] for n in r.nodes}


@pytest.mark.req("REQ-RET-01", "REQ-RET-03", "REQ-RET-05", "REQ-ARR-03")
def test_rete_per_documento_e_inferenze(versione_mm):
    luoghi = rete([versione_mm], kinds=["place"], unit="document", include_inferred=True)
    assert luoghi.params["unita"] == "document"
    labels = {n[0]: n[1] for n in luoghi.nodes}
    archi = {frozenset((labels[a], labels[b])) for a, b, _ in luoghi.edges}
    assert frozenset(("Napoli", "Lucera")) in archi                       # stesso documento ed01-1
    assert "Mariliani" not in labels.values()                              # luogo senza @ref: rinviato
    # la marcatura automatica è un'inferenza della conversione: senza inferenze restano i soli @ref non inferiti
    solo_fonte = rete([versione_mm], kinds=["place"], unit="document", name="s")
    assert {n[1] for n in solo_fonte.nodes} == {"Napoli", "Valle di Crati", "Terra Giordana", "Torre storta", "Lucera"}
    persone = rete([versione_mm], kinds=["person"], unit="document", name="p", include_inferred=True)
    assert len(persone.edges) and not rete([versione_mm], kinds=["person"], unit="document", name="q").nodes


@pytest.mark.req("REQ-VAL-31", "REQ-VAL-41")
def test_stesso_luogo_tra_edizioni_e_tra_portali(versione_mm, versione, corpus_mezzogiorno, tmp_path):
    # Textor (fixture «versione»): Lucera con https://www.wikidata.org/wiki/Q9000003;
    # gazetteer di Mezzogiorno medievale: http://www.wikidata.org/entity/Q9000003, ricondotto alla stessa forma
    lucera = Entity.objects.filter(kind="place", label="Lucera")
    assert lucera.count() == 1
    assert set(lucera[0].external_ids.filter(scheme="source").values_list("value", flat=True)) == {
        "cronaca-prova#luogo-1", "mm-luoghi#pl_lucera"}
    # un'altra edizione dello stesso portale usa lo stesso luogo del gazetteer
    altra = tmp_path / "ed02"
    altra.mkdir()
    (altra / "ed01-4.xml").write_bytes((ED / "ed01-4.xml").read_bytes())
    v2 = import_version(fonte("mm-altra", corpus_mezzogiorno), altra)
    r = rete([versione_mm, v2], kinds=["place"], unit="document", include_inferred=True)
    assert [n[1] for n in r.nodes].count("Lucera") == 1
    assert r.params["versioni"] == {versione_mm.pk: versione_mm.sha256, v2.pk: v2.sha256}


@pytest.mark.req("REQ-UI-02", "REQ-ANA-08")
def test_lettore_con_tipologia_date_e_provenienza(versione_mm, anonimo):
    doc = versione_mm.documents.get(xml_id="ed01-1")
    r = anonimo.get(f"/api/versioni/{versione_mm.pk}/testo/", {"documento": doc.pk})
    assert r.status_code == 200
    d = r.json()["documents"][0]
    assert d["doc_type"] == "tenor" and d["date_not_before"] == "1292-05-14"
    assert d["attrs"]["clausola"]["testo"].startswith("Datum Neapoli")
    menzioni = [m for s in d["segments"] for m in s["mentions"]]
    assert {m["provenance"] for m in menzioni} == {"prov-inference", "prov-edition"}
    assert {m["cert"] for m in menzioni} >= {"medium", "low", "high"}


@pytest.mark.req("REQ-CON-06", "REQ-RET-01")
def test_comandi_con_il_connettore_e_l_unita_documento(db, capsys):
    call_command("importa_fonte", "mm-cmd", str(ED), "--titolo", "Prova", "--portale", "Mezzogiorno medievale",
                 "--connettore", "mezzogiorno-medievale", "--tipo", "documentaria")
    v = SourceVersion.objects.get(source__slug="mm-cmd")
    assert "in quarantena" in capsys.readouterr().out                    # persone non identificate
    call_command("calcola_rete", "Luoghi per documento", str(v.pk), "--unita", "document", "--tipi", "place",
                 "--inferenze")
    assert "nodi" in capsys.readouterr().out
    assert NetworkSpec.objects.get(name="Luoghi per documento").unit == "document"


@pytest.mark.req("REQ-CON-06", "REQ-CON-04", "REQ-VAL-D3")
@pytest.mark.skipif(not (DATA / "campione.json").exists(),
                    reason="campione reale assente: scaricarlo con scripts/campione_mezzogiorno.py")
def test_campione_reale_del_portale(corpus_mezzogiorno, settings):
    """Sul campione reale: ogni documento scelto diventa un Document e ogni menzione punta al testo esatto."""
    settings.MEZZOGIORNO_AUTHORITY_DIR = DATA / "download"
    manifest = json.loads((DATA / "campione.json").read_text(encoding="utf-8"))
    for parte in manifest["parziali"]:
        v = import_version(fonte(f"mm-{parte['sigla']}", corpus_mezzogiorno), DATA / "campione" / parte["sigla"])
        assert v.documents.count() == len(parte["scelti"])
        assert v.meta["authority"]["luoghi"]["sha256"] == manifest["authority"][0]["sha256"]
        for d in Document.objects.filter(version=v):
            for s in d.segments.all():
                for m in s.mentions.all():
                    assert s.text[m.start:m.end] == m.surface


@pytest.mark.req("REQ-CON-01", "REQ-NF-09")
def test_authority_file_conservati_con_l_originale(versione_mm, settings):
    """luoghi.xml e persone.xml restano con l'originale: un ricontrollo li ritrova anche senza la cartella di partenza."""
    companion = versione_mm.stored_path.parent / f"{versione_mm.stored_path.name}-autorita"
    assert sorted(p.name for p in companion.iterdir()) == ["luoghi.xml", "persone.xml"]
    assert (companion / "luoghi.xml").read_bytes() == (MM / "luoghi.xml").read_bytes()
    settings.MEZZOGIORNO_AUTHORITY_DIR = None
    connector = plugins.get("connector", "mezzogiorno-medievale").factory()
    assert connector.find_authority(versione_mm.stored_path, "luoghi.xml") == companion / "luoghi.xml"
    corpus = connector.load(versione_mm.stored_path, "mm-prova")
    assert corpus.meta["authority"]["luoghi"]["sha256"] == versione_mm.meta["authority"]["luoghi"]["sha256"]


@pytest.mark.req("REQ-ARR-11")
def test_persona_identificata_importata_con_certezza_media(db, tmp_path):
    """L'identificazione dedotta resta riconoscibile: certezza media sugli identificativi e nella scheda."""
    from apps.prosopography.models import ExternalId
    from apps.sources.models import Source
    from apps.sources.services import import_version
    from rfm.connectors.mezzogiorno import usa_autorita

    from ..unit.test_connettore_mezzogiorno import PERSONE, _doc, _p
    ed = tmp_path / "pr"
    ed.mkdir()
    (ed / "pr-1.xml").write_text(_doc("1", "1268-12-06", f"Regnante domino {_p('Karolo')} rege Sicilie."), encoding="utf-8")
    (tmp_path / "persone.xml").write_text(PERSONE, encoding="utf-8")
    (tmp_path / "luoghi.xml").write_bytes((MM / "luoghi.xml").read_bytes())
    fonte = Source.objects.create(slug="mm-pr", title="Prova", portal="Mezzogiorno medievale",
                                  connector="mezzogiorno-medievale", kind="documentaria")
    with usa_autorita(tmp_path):
        import_version(fonte, ed)
    x = ExternalId.objects.get(scheme="wikidata", value="https://www.wikidata.org/wiki/Q203829")
    assert x.cert == "medium" and x.entity.label == "Carlo I d'Angiò"
    assert x.entity.attrs["identificazione"]["documenti"] == ["pr-1"]


@pytest.mark.req("REQ-ARR-05", "REQ-NF-09")
def test_rielaborazione_con_gli_authority_conservati(versione_mm, settings):
    """La rielaborazione rilegge archivio e authority file conservati, senza la cartella di partenza."""
    from apps.sources.services import rielabora_versione
    settings.MEZZOGIORNO_AUTHORITY_DIR = None
    prima = versione_mm.documents.count()
    r = rielabora_versione(versione_mm, completa=True)
    assert r["dopo"]["documenti"] == prima and r["connettore"] == "mezzogiorno-medievale 0.5.0"
    versione_mm.refresh_from_db()
    assert versione_mm.meta["authority"]["luoghi"]["file"] == "luoghi.xml"


@pytest.mark.req("REQ-CON-03", "REQ-ARR-05")
def test_certezza_degli_identificativi_dichiarata_dalla_fonte(versione_mm, settings):
    """luoghi.xml dichiara «medium» un identificativo di Napoli; una versione già importata si corregge rielaborandola."""
    from apps.sources.services import rielabora_versione
    ids = Entity.objects.get(kind="place", label="Napoli").external_ids
    assert dict(ids.values_list("scheme", "cert")) == {"wikidata": "high", "geonames": "medium", "source": "high"}
    ids.update(cert="high")                                     # com'era con il connettore precedente
    ids.filter(scheme="wikidata").update(cert="low")            # deciso altrove: la fonte non dichiara nulla, resta
    settings.MEZZOGIORNO_AUTHORITY_DIR = None
    rielabora_versione(versione_mm, completa=True)
    assert dict(ids.values_list("scheme", "cert")) == {"wikidata": "low", "geonames": "medium", "source": "high"}


@pytest.mark.req("REQ-CON-14", "REQ-VAL-41")
def test_collegamento_del_curatore_ritrova_la_scheda_del_portale(versione, corpus_mezzogiorno, tmp_path):
    """Manfredi è già nel portale da Textor con lo stesso Wikidata: la nuova edizione usa quella scheda."""
    from ..unit.test_connettore_mezzogiorno import _doc, _wd
    manfredi = Entity.objects.get(external_ids__value="https://www.wikidata.org/wiki/Q9000001")
    ed = tmp_path / "cur"
    ed.mkdir()
    (ed / "pr-1.xml").write_text(_doc("1", "1258", f"{_wd('persName', 'Manfredus', 'Q9000001', 'Manfredi di Svevia')} apud "
                                                   f"{_wd('placeName', 'Pragam', 'Q9000102', 'Praga')}"), encoding="utf-8")
    v = import_version(fonte("mm-cur", corpus_mezzogiorno), ed)
    persona = Entity.objects.get(kind="person", mentions__segment__document__version=v)
    assert persona.pk == manfredi.pk and persona.label == manfredi.label
    assert set(persona.external_ids.filter(scheme="source").values_list("value", flat=True)) >= {
        "mm-wikidata#person/Q9000001"}
    x = persona.external_ids.get(scheme="wikidata")
    assert x.cert == "high"
    assert Entity.objects.get(kind="place", mentions__segment__document__version=v).label == "Praga"
