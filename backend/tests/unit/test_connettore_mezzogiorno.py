"""Connettore «Mezzogiorno medievale»: mappatura dichiarativa, provenienza, persone, luoghi, date, tradizione.

Le fixture in ``tests/fixtures/mezzogiorno`` sono sintetiche: riproducono la struttura dei file TEI del
portale (un file per documento, authority file luoghi.xml e persone.xml), con testo e identificativi inventati.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import hashlib
import json
import zipfile

import pytest

from rfm import plugins
from rfm.connectors.mezzogiorno import ENV_AUTHORITY, MezzogiornoConnector, _ortho
from rfm.plugins import CONFIG_DIR
from rfm.validation import Validator

from ..conftest import FIXTURES

ED = FIXTURES / "mezzogiorno" / "ed01"
CONFIG = CONFIG_DIR / "mezzogiorno-medievale.json"


@pytest.fixture(autouse=True)
def senza_variabile_ambiente(monkeypatch):
    monkeypatch.delenv(ENV_AUTHORITY, raising=False)


@pytest.fixture
def connettore():
    return MezzogiornoConnector(CONFIG)


@pytest.fixture
def corpus(connettore):
    return connettore.load(ED, "prova")


@pytest.fixture
def zip_edizione(tmp_path):
    """Archivio come quello del portale: cartella ed01/ nello zip, authority file nella cartella del download."""
    z = tmp_path / "tei_ed01.zip"
    with zipfile.ZipFile(z, "w") as out:
        for f in sorted(ED.glob("*.xml")):
            out.write(f, f"ed01/{f.name}")
    for name in ("luoghi.xml", "persone.xml"):
        (tmp_path / name).write_bytes((FIXTURES / "mezzogiorno" / name).read_bytes())
    return z


def _custom(tmp_path, change) -> MezzogiornoConnector:
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    change(cfg)
    path = tmp_path / "mappatura.json"
    path.write_text(json.dumps(cfg), encoding="utf-8")
    return MezzogiornoConnector(path)


# ------------------------------------------------------------------ registrazione e metadati
@pytest.mark.req("REQ-CON-06", "REQ-ARR-04", "REQ-NF-02")
def test_plugin_registrato_con_versione_e_riferimenti(monkeypatch):
    monkeypatch.setenv(ENV_AUTHORITY, str(FIXTURES / "mezzogiorno"))
    info = plugins.get("connector", "mezzogiorno-medievale")
    assert info.version == "0.1.0" and "Bradley e Short 2005" in info.references
    connector = info.factory()
    assert connector.authority_dir == FIXTURES / "mezzogiorno"
    assert len(connector.load(ED, "x").documents) == 7


@pytest.mark.req("REQ-CON-01", "REQ-VAL-15")
def test_metadati_di_edizione_versione_doi_licenza_e_impronte(corpus):
    meta = corpus.meta
    assert meta["title"] == "Registri di prova, V (1291-1292)"
    assert meta["editor"] == "Editore di prova" and meta["project_editor"] == "Curatore di prova"
    assert meta["doi"] == "10.0000/prova"
    assert meta["licence"] == "https://creativecommons.org/licenses/by-nc-sa/4.0/"
    assert meta["version"] == "conversione 2026-11-27" and meta["generated_on"] == "2026-11-27"
    assert meta["arco_cronologico"] == [1291, 1292]
    assert meta["schemas"] == ["../../schema/tei_all.rng"]
    assert "bizantina" in meta["dating_style"][0]
    luoghi = (FIXTURES / "mezzogiorno" / "luoghi.xml").read_bytes()
    assert meta["authority"]["luoghi"]["sha256"] == hashlib.sha256(luoghi).hexdigest()
    assert meta["authority"]["luoghi"]["voci"] == 6 and meta["authority"]["persone"]["voci"] == 1


@pytest.mark.req("REQ-CON-01")
def test_impronta_dello_zip_e_della_cartella(connettore, zip_edizione, tmp_path, corpus):
    da_zip = connettore.load(zip_edizione, "prova")
    assert da_zip.meta["sha256"] == hashlib.sha256(zip_edizione.read_bytes()).hexdigest()
    assert len(da_zip.documents) == 7 and da_zip.documents["documento ed01-1"]["file"] == "ed01/ed01-1.xml"
    assert da_zip.meta["authority"]["luoghi"]["voci"] == 6               # accanto allo zip, come ../luoghi.xml
    # cartella: impronta dell'elenco ordinato dei file, che cambia se cambia un file
    copia = tmp_path / "ed01"
    copia.mkdir()
    for f in ED.glob("*.xml"):
        (copia / f.name).write_bytes(f.read_bytes())
    assert MezzogiornoConnector(CONFIG, FIXTURES / "mezzogiorno").load(copia, "p").meta["sha256"] == corpus.meta["sha256"]
    (copia / "ed01-3.xml").write_text((copia / "ed01-3.xml").read_text().replace("sine nominibus", "sine nomine"))
    assert MezzogiornoConnector(CONFIG, FIXTURES / "mezzogiorno").load(copia, "p").meta["sha256"] != corpus.meta["sha256"]


@pytest.mark.req("REQ-CON-01")
def test_file_singolo_e_authority_assente(connettore, tmp_path):
    f = tmp_path / "ed01-4.xml"
    f.write_bytes((ED / "ed01-4.xml").read_bytes())
    c = connettore.load(f, "uno")
    assert c.meta["sha256"] == hashlib.sha256(f.read_bytes()).hexdigest()
    assert c.meta["authority"]["luoghi"] == {"file": None}
    # senza gazetteer il @ref non si risolve: la menzione resta senza entità (riferimento rotto)
    assert [m.entity_id for m in c.mentions if m.surface == "Luceria"] == [None]


# ------------------------------------------------------------------ provenienza e testo
@pytest.mark.req("REQ-CON-03", "REQ-NF-03", "REQ-MOD-03")
def test_provenienza_responsabile_e_certezza_dalla_fonte(corpus):
    by = {m.surface: m for m in corpus.mentions}
    # «#prov-normalization #prov-inference»: si registra la categoria più debole
    neapoli = next(m for m in corpus.mentions if m.surface == "Neapoli" and m.cert == "low")
    assert neapoli.provenance == "prov-inference" and neapoli.resp == "Procedura di conversione di prova"
    # @cert assente su marcatura automatica: «medium» dichiarato dalla mappatura
    assert by["Iohanni"].cert == "medium"
    # nessuna @ana propria: si eredita dalla divisione (prov-edition) e il responsabile non è dichiarato
    assert by["Valle di Crati"].provenance == "prov-edition"
    assert by["Valle di Crati"].resp == "responsabilità non dichiarata sull'elemento" and by["Valle di Crati"].cert == "high"
    assert corpus.meta["statistiche"]["provenienza"] == {"prov-inference": 16, "prov-edition": 6}
    assert any(i["rule"] == "provenienza_non_dichiarata" and i["evidence"]["menzioni"] == 6 for i in corpus.issues)


@pytest.mark.req("REQ-CON-04")
def test_posizioni_esatte_anche_per_menzioni_annidate(corpus):
    segments = {s.id: s for s in corpus.segments}
    for m in corpus.mentions:
        assert segments[m.segment_id].text[m.start:m.end] == m.surface
    surfaces = [m.surface for m in corpus.mentions]
    assert "Rogerius de Neapoli" in surfaces and "Neapoli" in surfaces        # luogo d'origine dentro la persona
    assert {s.level for s in corpus.segments} == {"paragraph"}
    assert corpus.segments[0].text == "1." and corpus.segments[0].div == "documento ed01-1"
    # le note (tradizione, clausola) non entrano nel testo
    assert not any("Repertorium" in s.text for s in corpus.segments)
    assert corpus.meta["statistiche"]["documenti_senza_testo"] == 1


# ------------------------------------------------------------------ persone
@pytest.mark.req("REQ-CON-02", "REQ-MOD-01")
def test_persone_per_chiave_nel_documento(corpus):
    persone = {e.id: e for e in corpus.entities.values() if e.kind == "person"}
    ioan = persone["prova#ed01-1/ioan"]
    assert ioan.attrs["forme"] == ["Iohanni", "Iohannes"] and ioan.attrs["identita"] == "document_key"
    assert "prova#ed01-2/ioan" in persone                                      # altro documento, altra persona
    assert persone["prova#ed01-6/paul"] is not persone["prova#ed01-7/paul"]
    carlo = persone["mm-persone#p_carlo2"]                                      # @ref a persone.xml
    assert carlo.label == "Carlo II d'Angiò" and carlo.external_ids == ["https://www.wikidata.org/wiki/Q9000020"]
    assert "prova#ed01-7/m21" in persone                                       # @ref sconosciuto e nessuna @key
    assert any(i["rule"] == "riferimento_persona_sconosciuto" for i in corpus.issues)


@pytest.mark.req("REQ-CON-02")
@pytest.mark.parametrize("identita, attese", [
    ("corpus_key", {"prova#chiave/ioan", "prova#chiave/paul"}),
    ("mention", set()),
])
def test_identita_delle_persone_dichiarata_nella_mappatura(tmp_path, identita, attese):
    def change(cfg):
        cfg["persons"]["identity"] = identita
    c = _custom(tmp_path, change)
    c.authority_dir = FIXTURES / "mezzogiorno"
    corpus = c.load(ED, "prova")
    ids = {e.id for e in corpus.entities.values() if e.kind == "person"}
    assert attese <= ids
    if identita == "mention":
        assert len([i for i in ids if i.startswith("prova#")]) == 10           # una persona per menzione


# ------------------------------------------------------------------ luoghi
@pytest.mark.req("REQ-ARR-16", "REQ-ANA-04", "REQ-CON-02")
def test_luoghi_dal_gazetteer_con_wikidata_geonames_e_coordinate(corpus):
    napoli = corpus.entities["mm-luoghi#pl_napoli"]
    assert napoli.label == "Napoli" and napoli.attrs["voce"] == "pl_napoli"
    assert napoli.external_ids == ["https://www.wikidata.org/wiki/Q9000010", "https://sws.geonames.org/9900010/"]
    assert (napoli.attrs["lat"], napoli.attrs["lon"]) == (40.8358, 14.2486)
    assert napoli.attrs["forme"] == ["Neapoli"]
    # gli URI su dominio segnaposto non diventano identificativi
    assert not any(".example" in x for e in corpus.entities.values() for x in e.external_ids)
    assert any(i["rule"] == "uri_segnaposto" and i["evidence"]["identificativi"] == 2 for i in corpus.issues)
    # coordinate illeggibili: luogo senza coordinate e segnalazione
    assert "lat" not in corpus.entities["mm-luoghi#pl_storta"].attrs
    assert any(i["rule"] == "coordinate_non_valide" for i in corpus.issues)


@pytest.mark.req("REQ-VAL-12", "REQ-CON-02")
def test_riferimenti_ai_luoghi_locali_irrisolti_e_assenti(corpus):
    by = {m.surface: m for m in corpus.mentions}
    assert by["Lucera"].entity_id == "mm-luoghi#pl_lucera"                     # @ref="#pl_lucera" senza file
    assert by["Castrum Ignotum"].entity_id is None                            # voce assente dal gazetteer
    mariliani = corpus.entities["prova#ed01-1/luogo/mariliani"]               # nessun @ref
    assert mariliani.attrs["non_identificato"] is True
    rules = {i["rule"] for i in corpus.issues}
    assert {"riferimento_luogo_locale", "luogo_senza_riferimento"} <= rules
    assert corpus.meta["statistiche"]["riferimenti_irrisolti"] == 1


@pytest.mark.req("REQ-VAL-14")
def test_persone_marcate_con_nomi_di_luogo(corpus):
    sospette = {i["target"]: i for i in corpus.issues if i["rule"] == "marcatura_tipo_sospetto"}
    assert set(sospette) == {"prova#ed01-1/napol", "prova#ed01-1/forcalquer"}
    assert sospette["prova#ed01-1/forcalquer"]["evidence"]["luogo"] == "pl_forcalquier"   # «Forchalquerii»
    assert _ortho("Forchalquerii") == _ortho("Forcalquerii") == "forcalqueri"
    v = Validator(CONFIG_DIR / "policy.json").run(corpus)
    assert {"prova#ed01-1/napol", "prova#ed01-1/forcalquer"} <= v.excluded   # fuori dalle reti finché non riviste


@pytest.mark.req("REQ-VAL-14", "REQ-CON-02")
def test_controllo_dei_tipi_solo_sul_nome_italiano(tmp_path):
    def change(cfg):
        cfg["places"]["type_check_forms"] = "label"
        cfg["places"]["orthographic_normalization"] = False
    c = _custom(tmp_path, change)
    c.authority_dir = FIXTURES / "mezzogiorno"
    corpus = c.load(ED, "prova")
    assert {i["target"] for i in corpus.issues if i["rule"] == "marcatura_tipo_sospetto"} == {"prova#ed01-1/napol"}


# ------------------------------------------------------------------ documenti: tipologia, date, tradizione
@pytest.mark.req("REQ-MOD-06", "REQ-ARR-15")
def test_date_dei_documenti_come_intervalli(corpus):
    d = corpus.documents
    assert (d["documento ed01-1"]["not_before"], d["documento ed01-1"]["not_after"]) == ("1292-05-14", "1292-05-14")
    assert (d["documento ed01-2"]["not_before"], d["documento ed01-2"]["not_after"]) == ("1292-12-01", "1292-12-31")
    assert (d["documento ed01-3"]["not_before"], d["documento ed01-3"]["not_after"]) == ("1290-01-01", "1290-02-28")
    assert d["documento ed01-3"]["date_cert"] == "medium"
    assert d["documento ed01-3"]["attrs"]["data"]["provenienza"] == "prov-editorial"
    assert d["documento ed01-3"]["attrs"]["data"]["resp"] == "Editore di prova"
    assert d["documento ed01-5"]["not_before"] is None and d["documento ed01-5"]["date_cert"] == ""
    assert corpus.meta["statistiche"]["precisione_date"] == {"giorno": 2, "mese": 1, "intervallo": 2, "assente": 2}


@pytest.mark.req("REQ-ARR-15", "REQ-VAL-21")
def test_clausola_di_datazione_e_indizione(corpus):
    cl = corpus.documents["documento ed01-1"]["attrs"]["clausola"]
    assert cl["testo"] == "Datum Neapoli, die XIIII maii quinte indictionis" and cl["when"] == "1292-05-14"
    assert cl["nota"].startswith("Datazione nel testo")
    discordanti = [i for i in corpus.issues if i["rule"] == "indizione_discordante"]
    assert [i["target"] for i in discordanti] == ["documento ed01-2"]          # dicembre 1292 = indizione VI
    assert discordanti[0]["evidence"]["indizioni_data"] == [6] and discordanti[0]["evidence"]["stile"] == "bizantina"


@pytest.mark.req("REQ-ARR-15", "REQ-CON-02")
def test_stile_dell_indizione_dalla_mappatura(connettore):
    assert connettore._indiction_style({"dating_style": ["stile dell'indizione bedana"]}) == "bedana"
    assert connettore._indiction_style({"dating_style": ["indizione romana"]}) == "romana"
    assert connettore._indiction_style({}) == "bizantina"


@pytest.mark.req("REQ-CON-02", "REQ-VAL-21")
def test_clausola_discordante_dalla_data_dell_intestazione(tmp_path):
    f = tmp_path / "doc.xml"
    f.write_text((ED / "ed01-1.xml").read_text().replace('<date when="1292-05-14">die', '<date when="1292-06-14">die'))
    c = MezzogiornoConnector(CONFIG, FIXTURES / "mezzogiorno").load(f, "p")
    assert [i["rule"] for i in c.issues if i["rule"] == "clausola_discordante"] == ["clausola_discordante"]
    v = Validator(CONFIG_DIR / "policy.json").run(c)
    assert "documento ed01-1" in v.dates_held


@pytest.mark.req("REQ-CON-02")
def test_tipologia_e_tradizione(corpus):
    d1, d2 = corpus.documents["documento ed01-1"], corpus.documents["documento ed01-2"]
    assert d1["doc_type"] == "tenor" and d1["attrs"]["tipologia"]["descrizione"].startswith("tenor")
    assert corpus.documents["documento ed01-6"]["doc_type"] == "charta"
    assert d2["doc_type"] == "notitia"
    assert any(i["rule"] == "tipologia_discordante" and i["target"] == "documento ed01-2" for i in corpus.issues)
    tr = d1["attrs"]["tradizione"]
    assert tr["registro_perduto"] == "Reg. 1, f. 1" and tr["registro_originario"] == "REGISTRUM PROBATIONIS"
    assert tr["testimoni"] == [{"testo": "Repertorium di prova, f. 1", "forma": "trascrizione"}]
    assert tr["manoscritti"] == [{"tipo": "testimone", "segnatura": "ms. 1, f. 2", "luogo": "Napoli",
                                  "deposito": "Biblioteca di prova"}]
    assert tr["risoluzione"] == ["Nell’edizione: «ut supra.»"] and tr["note"] == ["Repertorium di prova, f. 1."]
    assert d1["attrs"]["luogo"] == "mm-luoghi#pl_napoli" and d1["attrs"]["numero"] == "1"
    assert corpus.meta["statistiche"]["tipologie"] == {"tenor": 1, "notitia": 2, "regestum": 1, "item": 1, "charta": 2}


# ------------------------------------------------------------------ validazione e diagnosi
@pytest.mark.req("REQ-VAL-21", "REQ-VAL-D2", "REQ-VAL-D3", "REQ-VAL-13")
def test_validazione_delle_date_e_delle_segnalazioni(corpus):
    v = Validator(CONFIG_DIR / "policy.json").run(corpus)
    rules = {a.rule: a for a in v.anomalies}
    assert rules["intervallo_date_invertito"].target == "documento ed01-6"
    assert rules["data_implausibile"].target == "documento ed01-7"
    assert rules["data_fuori_arco_edizione"].target == "documento ed01-3"
    assert rules["documenti_senza_data"].evidence["documenti"] == 2
    assert rules["data_non_normalizzabile"].target == "documento ed01-4"
    assert rules["identificativo_condiviso_luoghi"].evidence["voci"] == ["Valle di Crati", "Terra Giordana"]
    assert rules["riferimento_rotto"].severity == "alta"
    # date tenute fuori: intervallo invertito (rifiutare), anno implausibile e indizione discordante (rinviare)
    assert v.dates_held == {"documento ed01-6", "documento ed01-7", "documento ed01-2"}
    assert all(a.decision_status == "automatica, non rivista" for a in v.anomalies)
    # il luogo di redazione usato dal documento non è una voce «senza menzioni»
    assert not any(a.rule == "entita_senza_menzioni" and a.target == "mm-luoghi#pl_forcalquier" for a in v.anomalies)


@pytest.mark.req("REQ-CON-05")
def test_profilo_di_copertura_dell_edizione(connettore, corpus):
    rows = {r["elemento"]: r for r in connettore.diagnose(corpus)}
    assert rows["Data dei documenti"]["stato"] == "parziale" and "5 documenti datati su 7" in rows["Data dei documenti"]["dettaglio"]
    assert rows["Persone"]["stato"] == "presente ma automatico"
    assert rows["Luoghi"]["stato"] == "parziale" and "1 @ref irrisolti" in rows["Luoghi"]["dettaglio"]
    assert rows["Tipologia"]["stato"] == "presente e verificato"
    assert rows["Tradizione"]["stato"] == "parziale"
    assert rows["Provenienza"]["stato"] == "parziale" and "prov-inference 16" in rows["Provenienza"]["dettaglio"]
    assert rows["Istituzioni e gruppi"]["stato"] == "assente"


def test_to_dict_comprende_documenti_e_segnalazioni(corpus):
    d = corpus.to_dict()
    assert len(d["documents"]) == 7 and d["issues"]
    json.dumps(d)
