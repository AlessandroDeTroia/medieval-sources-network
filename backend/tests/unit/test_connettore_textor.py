"""Connettore Textor: lettura dichiarativa dell'edizione TEI nel modello comune."""
import hashlib
import json

import pytest

from rfm import plugins
from rfm.connectors.textor import TextorConnector
from rfm.plugins import CONFIG_DIR


@pytest.fixture
def corpus(fixture_path):
    return plugins.get("connector", "textor").factory().load(fixture_path, "prova")


@pytest.mark.req("REQ-CON-01")
def test_metadati_con_impronta_versione_e_licenza(corpus, fixture_path):
    meta = corpus.meta
    assert meta["sha256"] == hashlib.sha256(fixture_path.read_bytes()).hexdigest()
    assert meta["connector"] == "textor"
    assert meta["file"] == fixture_path.name
    assert meta["imported_on"]


@pytest.mark.req("REQ-CON-02", "REQ-CON-06")
def test_entita_lette_dagli_indici_secondo_la_mappatura(corpus):
    kinds = sorted(e.kind for e in corpus.entities.values())
    assert kinds.count("person") == 6 and kinds.count("place") == 2
    manfredi = corpus.entities["prova#persona-1"]
    assert manfredi.label == "Manfredi di Svevia"
    assert manfredi.external_ids == ["https://www.wikidata.org/wiki/Q9000001"]


@pytest.mark.req("REQ-CON-02")
def test_la_mappatura_e_un_file_di_configurazione(tmp_path, fixture_path):
    """Cambiando solo la configurazione (niente codice) cambia ciò che il connettore legge."""
    cfg = json.loads((CONFIG_DIR / "textor.json").read_text(encoding="utf-8"))
    del cfg["entity_lists"]["place"]
    custom = tmp_path / "solo-persone.json"
    custom.write_text(json.dumps(cfg), encoding="utf-8")
    corpus = TextorConnector(custom).load(fixture_path, "prova")
    assert {e.kind for e in corpus.entities.values()} == {"person"}


@pytest.mark.req("REQ-CON-03", "REQ-NF-03")
def test_ogni_menzione_ha_provenienza_responsabile_e_certezza(corpus):
    assert len(corpus.mentions) == 11
    for m in corpus.mentions:
        assert m.provenance == "prov-editorial"
        assert m.resp == "curatore dell'edizione Textor"
        assert m.cert == "high"


@pytest.mark.req("REQ-CON-04")
def test_posizioni_delle_menzioni_puntano_al_testo_esatto(corpus):
    segments = {s.id: s for s in corpus.segments}
    for m in corpus.mentions:
        assert segments[m.segment_id].text[m.start:m.end] == m.surface


@pytest.mark.req("REQ-CON-04")
def test_segmentazione_non_spezza_i_nomi_marcati(corpus):
    """«princeps Manfredus» resta una sola menzione anche se il testo contiene punti."""
    surfaces = [m.surface for m in corpus.mentions]
    assert "princeps Manfredus" in surfaces
    assert [s.div for s in corpus.segments][0] == "book 1"
    assert {s.level for s in corpus.segments} == {"sentence"}


@pytest.mark.req("REQ-CON-02")
def test_chiave_e_sameas_della_fonte_conservati(corpus):
    m = next(m for m in corpus.mentions if m.surface == "Rainaldus")
    assert m.key == "Rinaldo di Ostia" and m.same_as is None
    m = next(m for m in corpus.mentions if m.surface == "Luceriam")
    assert m.same_as == "https://www.wikidata.org/wiki/Q9000003"


def test_to_dict_serializza_il_corpus(corpus):
    d = corpus.to_dict()
    assert d["source_id"] == "prova"
    assert len(d["entities"]) == 8 and len(d["mentions"]) == 11


@pytest.mark.req("REQ-CON-01")
def test_impronta_del_contenuto_ignora_la_data_di_generazione(fixture_path, tmp_path):
    """Textor riscrive «Generato da Textor … il <data>» a ogni esportazione: non è una versione nuova."""
    testo = fixture_path.read_text(encoding="utf-8")
    assert "Generato da Textor 1.0.94 il 2026-12-01" in testo
    oggi = tmp_path / "oggi.xml"
    oggi.write_text(testo.replace("il 2026-12-01", "il 2026-12-02"), encoding="utf-8")
    cambiato = tmp_path / "cambiato.xml"
    cambiato.write_text(testo.replace("Manfredi di Svevia", "Manfredi re di Sicilia", 1), encoding="utf-8")
    base = TextorConnector.content_fingerprint(fixture_path)
    assert TextorConnector.content_fingerprint(oggi) == base
    assert TextorConnector.content_fingerprint(cambiato) != base
    assert hashlib.sha256(oggi.read_bytes()).hexdigest() != hashlib.sha256(fixture_path.read_bytes()).hexdigest()


@pytest.mark.req("REQ-CON-01")
def test_versione_datata_con_il_giorno_di_generazione(corpus):
    assert corpus.meta["version"] == "stato del 2026-12-01"
    assert corpus.meta["textor_version"] == "1.0.94"          # versione del software, conservata a parte
    assert corpus.meta["sha256_contenuto"] != corpus.meta["sha256"]
