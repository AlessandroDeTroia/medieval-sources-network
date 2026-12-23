"""Connettore «Mezzogiorno medievale»: mappatura dichiarativa, provenienza, persone, luoghi, date, tradizione.

Le fixture in ``tests/fixtures/mezzogiorno`` sono sintetiche: riproducono la struttura dei file TEI del
portale (un file per documento, authority file luoghi.xml e persone.xml), con testo e identificativi inventati.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import hashlib
import json
import re
import zipfile

import pytest

from rfm import plugins
from rfm.connectors.mezzogiorno import ENV_AUTHORITY, MezzogiornoConnector, _ortho
from rfm.plugins import CONFIG_DIR
from rfm.validation import Validator, metadati_mancanti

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
    assert info.version == "0.5.0" and "Bradley e Short 2005" in info.references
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
    assert meta["data_edizione"] == "2026-11-27" and metadati_mancanti(meta) == []
    assert meta["arco_cronologico"] == [1291, 1292]
    assert meta["schemas"] == ["../../schema/tei_all.rng"]
    assert "bizantina" in meta["dating_style"][0]
    luoghi = (FIXTURES / "mezzogiorno" / "luoghi.xml").read_bytes()
    assert meta["authority"]["luoghi"]["sha256"] == hashlib.sha256(luoghi).hexdigest()
    assert meta["authority"]["luoghi"]["voci"] == 6 and meta["authority"]["persone"]["voci"] == 1


@pytest.mark.req("REQ-VAL-15")
@pytest.mark.parametrize("data, mancanti", [(None, ["version", "date"]), ("2026-11", [])])
def test_edizione_senza_data_di_revisione_o_con_il_solo_mese(connettore, tmp_path, data, mancanti):
    copia = tmp_path / "ed01"
    copia.mkdir()
    for f in ED.glob("*.xml"):
        testo = re.sub(r'(<change\b[^>]*?) when="[^"]*"', rf'\1 when="{data}"' if data else r"\1",
                       f.read_text(encoding="utf-8"))
        (copia / f.name).write_text(testo, encoding="utf-8")
    meta = connettore.load(copia, "prova").meta
    assert metadati_mancanti(meta) == mancanti
    assert meta["generated_on"] is None                         # senza il giorno il ritardo non si misura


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


@pytest.mark.req("REQ-CON-02")
def test_un_indirizzo_e_di_wikidata_solo_per_il_suo_host():
    from rfm.connectors.mezzogiorno import _di_wikidata
    assert _di_wikidata("http://www.wikidata.org/entity/Q1") and _di_wikidata("https://wikidata.org/wiki/Q1")
    for altro in ("https://esempio.org/wikidata.org/Q1", "https://wikidata.org.esempio.org/Q1", "https://finto-wikidata.org/Q1",
                  "http://[malformato/Q1", "Q1", ""):
        assert not _di_wikidata(altro)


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
    assert not {"certezza_non_riconosciuta", "responsabile_non_descritto"} & {i["rule"] for i in corpus.issues}
    # la certezza dichiarata in luoghi.xml resta sull'identificativo a cui si riferisce
    assert corpus.entities["mm-luoghi#pl_napoli"].ids_cert == {"https://sws.geonames.org/9900010/": "medium"}
    assert corpus.meta["authority"]["luoghi"]["identificativi_con_cert"] == 1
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


# --------------------------------------------- identificazione delle persone e date dalla clausola
PERSONE = """<?xml version="1.0" encoding="UTF-8"?>
<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader><fileDesc><titleStmt><title>Persone di prova</title></titleStmt>
<publicationStmt><p>Prova.</p></publicationStmt><sourceDesc><p>Inventato.</p></sourceDesc></fileDesc></teiHeader>
<standOff><listPerson>
<person xml:id="p_carlo1"><persName xml:lang="it">Carlo I d'Angiò</persName><persName xml:lang="la" type="forma_attestata">Karolus</persName><idno type="wikidata">http://www.wikidata.org/entity/Q203829</idno><note>re di Sicilia (1266-1285)</note></person>
<person xml:id="p_gregorio"><persName xml:lang="it">Gregorio di Bernardino</persName><persName xml:lang="la" type="forma_attestata">Gregorius Bernardini</persName><note>mercante senese</note></person>
<person xml:id="p_orlando"><persName xml:lang="it">Orlando</persName><note>mercante senese</note></person>
<person xml:id="p_manfredi"><persName xml:lang="it">Manfredi di Svevia</persName><persName xml:lang="la" type="forma_attestata">Manfredus princeps</persName><note>principe di Taranto (m. 1266)</note></person>
<person xml:id="p_doppio1"><persName xml:lang="la">Petrus de Prova</persName></person>
<person xml:id="p_doppio2"><persName xml:lang="la">Petrus de Prova</persName></person>
</listPerson></standOff></TEI>"""


def _doc(n, data, testo, clausola=""):
    creation = f'<creation><date when="{data}" cert="high">{data}</date></creation>' if data else ""
    seg = f'<seg type="datatio">{clausola}</seg>' if clausola else ""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<TEI xmlns="http://www.tei-c.org/ns/1.0" xml:id="pr-{n}"><teiHeader><fileDesc>
<titleStmt><title type="main">Documento {n}</title><respStmt xml:id="conv"><resp>Conversione</resp><name>Prova</name></respStmt></titleStmt>
<publicationStmt><p>Prova.</p></publicationStmt>
<sourceDesc><listBibl><bibl type="edition"><title level="m">Registri di prova</title><biblScope unit="volume">I (1266-1270)</biblScope></bibl></listBibl></sourceDesc>
</fileDesc><encodingDesc><editorialDecl><p>Date normalizzate secondo lo stile dell'indizione bizantina (1° settembre).</p></editorialDecl></encodingDesc>
<profileDesc>{creation}<textClass><keywords scheme="#tipologia"><term>notitia</term></keywords></textClass></profileDesc>
<revisionDesc><change when="2026-11-22">Prova.</change></revisionDesc></teiHeader>
<text><body><div type="edition"><div type="document" subtype="notitia" n="{n}"><p>{testo} {seg}</p></div></div></body></text></TEI>"""


def _p(nome, key="x"):
    return f'<persName key="{key}" ana="#prov-inference" resp="#conv">{nome}</persName>'


@pytest.fixture
def edizione_persone(tmp_path):
    ed = tmp_path / "pr"
    ed.mkdir()
    docs = [
        ("1", "1268-12-06", f"Regnante domino {_p('Karolo', 'karol')} rege Sicilie."),
        ("2", "1270-05", f"presentibus {_p('Karolo', 'karol')} primogenito et {_p('Philippo', 'phil')}, filiis nostris."),
        ("3", "1269-03", f"Mercatores {_p('Gregorius Bernardini', 'greg')} et {_p('Orlando', 'orl')} de Senis."),
        ("4", "1267-01", f"per {_p('Manfredum principem', 'manf')}"),
        ("5", "1269", f"{_p('Petrus de Prova', 'petr')} miles."),
        ("6", "1260-01", f"Regis {_p('Karoli', 'karol')} mandato."),
        ("7", "", "Mandatum regium.", "Datum Neapoli, XV aprelis XIII ind."),
        ("8", "", "Mandatum regium.", "Datum Capue, V aprelis"),
    ]
    for d in docs:
        (ed / f"pr-{d[0]}.xml").write_text(_doc(*d), encoding="utf-8")
    (tmp_path / "persone.xml").write_text(PERSONE, encoding="utf-8")
    (tmp_path / "luoghi.xml").write_bytes((FIXTURES / "mezzogiorno" / "luoghi.xml").read_bytes())
    return ed


@pytest.mark.req("REQ-ARR-11")
def test_identificazione_delle_persone_da_persone_xml(connettore, edizione_persone):
    corpus = connettore.load(edizione_persone, "prova")
    esiti = corpus.meta["statistiche"]["identificazione_persone"]
    carlo = corpus.entities["mm-persone#p_carlo1"]
    assert carlo.external_ids == ["https://www.wikidata.org/wiki/Q203829"]
    info = carlo.attrs["identificazione"]
    assert info["documenti"] == ["pr-1"] and info["menzioni"] == 1 and info["cert"] == "medium"
    assert "Herde" in info["regola"] and info["modulo"].startswith("mezzogiorno-medievale/identificazione-persone v")
    assert corpus.entities["mm-persone#p_gregorio"].attrs["identificazione"]["documenti"] == ["pr-3"]
    per_menzione = {m.surface: m.entity_id for m in corpus.mentions}
    assert per_menzione["Orlando"].startswith("prova#")            # nome singolo senza regola: non identificato
    assert per_menzione["Petrus de Prova"].startswith("prova#")    # due persone con lo stesso nome
    assert per_menzione["Karoli"].startswith("prova#")             # 1260: prima degli anni del re (1266-1285)
    assert per_menzione["Manfredum principem"].startswith("prova#")  # forma diversa da «Manfredus princeps»
    assert esiti == {"identificate": 2, "escluse_dal_contesto": 1, "nome_singolo_senza_regola": 1,
                     "ambigue": 1, "escluse_dalla_data": 1}


@pytest.mark.req("REQ-ARR-11")
def test_anni_della_nota_e_desinenze(connettore, edizione_persone):
    auth, _ = connettore.load_persons(edizione_persone.parent / "persone.xml")
    assert auth["p_carlo1"]["anni"] == [1266, 1285] and auth["p_manfredi"]["anni"] == [None, 1266]
    assert auth["p_orlando"]["anni"] is None
    idx = connettore._indice_persone(auth)
    assert {f for f, p in idx.items() if p == {"p_carlo1"} and f.startswith("karol")} == {
        "karolus", "karoli", "karolo", "karolum", "karole"}
    assert idx[_ortho("Gregorius Bernardini")] == {"p_gregorio"}
    assert idx[_ortho("Petrus de Prova")] == {"p_doppio1", "p_doppio2"}


@pytest.mark.req("REQ-ARR-11")
def test_identificazione_disattivabile(tmp_path, edizione_persone):
    c = _custom(tmp_path, lambda cfg: cfg["persons"].pop("identification"))
    corpus = c.load(edizione_persone, "prova")
    assert "mm-persone#p_carlo1" not in corpus.entities
    assert corpus.meta["statistiche"]["identificazione_persone"] == {}


@pytest.mark.req("REQ-ARR-15")
def test_data_dedotta_dalla_clausola(connettore, edizione_persone, tmp_path):
    corpus = connettore.load(edizione_persone, "prova")
    d7 = next(d for d in corpus.documents.values() if d["xml_id"] == "pr-7")
    assert (d7["not_before"], d7["not_after"], d7["date_cert"]) == ("1270-04-15", "1270-04-15", "medium")
    data = d7["attrs"]["data"]
    assert data["provenienza"] == "prov-inference" and data["precisione"] == "giorno"
    assert data["dedotta"]["indizione"] == 13 and data["dedotta"]["arco"] == [1266, 1270]
    assert data["resp"].startswith("mezzogiorno-medievale/data-dalla-clausola v")
    d8 = next(d for d in corpus.documents.values() if d["xml_id"] == "pr-8")
    assert d8["not_before"] is None                                 # senza indizione l'anno resta ignoto
    st = corpus.meta["statistiche"]
    assert st["date_dedotte"] == 1 and st["date_dedotte_dettaglio"][0]["data"] == "1270-04-15"
    # disattivabile dalla mappatura
    c = _custom(tmp_path, lambda cfg: cfg["date"].pop("deduce_from_clause"))
    assert c.load(edizione_persone, "prova").meta["statistiche"]["date_dedotte"] == 0


@pytest.mark.req("REQ-ARR-15")
def test_controllo_dell_anno_di_regno(connettore, tmp_path):
    ed = tmp_path / "rg"
    ed.mkdir()
    casi = [
        ("1", "1266-12-23", "Datum Capue, XXIII decembris, X ind., R. n. a. II"),      # concorde
        ("2", "1268-06-27", "Datum Fogie, XXVII iunii, XI ind., R. n. a. IV"),          # discorde: è il III
        ("3", "1266-12-23", "Datum Capue, XXIII decembris, X ind., R. n. a. "),         # numero perso
        ("4", "1290-05-01", "Datum Neapoli, primo madii, R. n. a. VI"),                 # Carlo II: epoca non dichiarata
    ]
    for n, data, clausola in casi:
        (ed / f"pr-{n}.xml").write_text(_doc(n, data, "Mandatum.", clausola), encoding="utf-8")
    (tmp_path / "persone.xml").write_text(PERSONE, encoding="utf-8")
    (tmp_path / "luoghi.xml").write_bytes((FIXTURES / "mezzogiorno" / "luoghi.xml").read_bytes())
    corpus = connettore.load(ed, "rg")
    st = corpus.meta["statistiche"]
    assert st["anni_di_regno"] == {"concordi": 1, "discordanti": 1, "senza_numero": 1, "senza_sovrano": 1}
    disc = [i for i in corpus.issues if i["rule"] == "anno_di_regno_discordante"]
    assert len(disc) == 1 and disc[0]["evidence"]["anno_testo"] == 4 and disc[0]["evidence"]["anni_data"] == [3]
    assert "Filangieri" in disc[0]["evidence"]["riferimento"]
    senza = next(i for i in corpus.issues if i["rule"] == "anno_di_regno_senza_numero")
    assert senza["evidence"]["documenti"] == [d for d in st["anni_di_regno_senza_numero"]] and len(senza["evidence"]["documenti"]) == 1
    # la validazione tiene fuori dalle analisi temporali la data discorde
    v = Validator(CONFIG.parent / "policy.json").run(corpus)
    assert disc[0]["target"] in v.dates_held


# ------------------------------------------------------------------ opzioni del connettore e nomi pieni (REQ-UI-30, REQ-ARR-28)
@pytest.fixture
def edizione_nomi(tmp_path):
    """Lo stesso «Rogerius de Neapoli» in due documenti, declinato diversamente; due «Iohannes» nudi nel primo."""
    ed = tmp_path / "ed01"
    ed.mkdir()
    for f in ED.glob("*.xml"):
        testo = f.read_text(encoding="utf-8")
        if f.name == "ed01-2.xml":
            testo = testo.replace('<persName key="ioan" ana="#prov-inference" resp="#conv">Giovanni</persName>',
                                  '<persName key="rogeri de napol" ana="#prov-inference" resp="#conv">Rogerio de Neapoli</persName>')
        (ed / f.name).write_text(testo, encoding="utf-8")
    for name in ("luoghi.xml", "persone.xml"):
        (tmp_path / name).write_bytes((FIXTURES / "mezzogiorno" / name).read_bytes())
    return ed


def _persone(corpus):
    return {e.id: e for e in corpus.entities.values() if e.kind == "person"}


@pytest.mark.req("REQ-ARR-28", "REQ-UI-30")
def test_nome_pieno_una_scheda_per_edizione(connettore, edizione_nomi):
    connettore.configura(plugins.get("connector", "mezzogiorno-medievale").predefinite())
    corpus = connettore.load(edizione_nomi, "prova")
    persone = _persone(corpus)
    piene = [e for e in persone.values() if e.attrs.get("identita") == "nome pieno"]
    assert len(piene) == 1
    rogerio = piene[0]
    assert rogerio.id.startswith("prova#nome/") and rogerio.attrs["forme"] == ["Rogerius de Neapoli", "Rogerio de Neapoli"]
    assert persone["prova#ed01-1/ioan"].attrs["forme"] == ["Iohanni", "Iohannes"]     # nudi: nello stesso documento
    assert corpus.meta["opzioni_connettore"]["persone_nomi_pieni"] == "edizione"


@pytest.mark.req("REQ-ARR-28", "REQ-UI-30")
def test_opzioni_per_documento_e_per_menzione(connettore, edizione_nomi):
    connettore.configura({"persone_nomi_pieni": "documento", "persone_nomi_nudi": "menzione"})
    persone = _persone(connettore.load(edizione_nomi, "prova"))
    rogeri = [e for e in persone.values() if "Neapoli" in e.label]
    assert len(rogeri) == 2                                                          # un documento, una scheda
    assert not any(e.attrs.get("identita") == "nome pieno" for e in persone.values())
    assert "prova#ed01-1/ioan" in persone                                            # documento: la @key nel documento
    c2 = MezzogiornoConnector(CONFIG)
    c2.configura({"persone_nomi_pieni": "edizione", "persone_nomi_nudi": "menzione"})
    persone = _persone(c2.load(edizione_nomi, "prova"))
    ioan = [e for e in persone.values() if e.label in ("Iohanni", "Iohannes")]
    assert len(ioan) == 2 and all(e.attrs["identita"] == "mention" for e in ioan)   # ogni menzione a sé


@pytest.mark.req("REQ-ARR-11", "REQ-UI-30")
def test_nomi_singoli_finestra_e_controllo_dei_luoghi(edizione_persone):
    c = MezzogiornoConnector(CONFIG)
    c.configura({"identifica_nomi_singoli": False, "finestra_contesto": 120, "luoghi_controllo_forme": "label"})
    assert c.cfg["persons"]["identification"]["window"] == 120 and c.cfg["places"]["type_check_forms"] == "label"
    corpus = c.load(edizione_persone, "prova")
    assert "mm-persone#p_carlo1" not in corpus.entities                              # «Karolo» accanto a «rege»: ora no
    assert "mm-persone#p_gregorio" in corpus.entities                                # due parole: sì
    c3 = _custom_senza_identificazione()
    c3.configura({"identifica_nomi_singoli": False})                                 # senza identificazione: niente da fare
    assert "identification" not in c3.cfg["persons"]


def _custom_senza_identificazione():
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    cfg["persons"].pop("identification")
    c = MezzogiornoConnector(CONFIG)
    c.cfg = cfg
    return c


# ------------------------------------------------------------------ collegamenti a Wikidata dei curatori
WD = "https://www.wikidata.org/wiki/"


def _wd(tag, nome, qid, key, base=WD):
    return f'<{tag} key="{key}" ref="{base}{qid}" ana="#prov-editorial" resp="#conv">{nome}</{tag}>'


@pytest.fixture
def edizione_curata(edizione_persone, tmp_path):
    """Come le edizioni «Studium» di Napoli: persName e placeName con @ref diretto a Wikidata."""
    ed = tmp_path / "cur"
    ed.mkdir()
    docs = [
        ("1", "1267", f"{_wd('persName', 'Fridericus', 'Q9000101', 'Federico di Prova')} apud "
                      f"{_wd('placeName', 'Pragam', 'Q9000102', 'Praga')} et {_wd('placeName', 'Luceriam', 'Q9000003', 'Lucera')}"),
        ("2", "1268", f"{_wd('persName', 'Frederico', 'Q9000101', 'Federico di Prova', 'http://www.wikidata.org/entity/')} et "
                      f"{_wd('persName', 'Karolus', 'Q203829', 'Carlo I')} et {_p('Fridericus', 'frideric')}"),
        ("3", "1269", f"{_wd('persName', 'Neapoli', 'Q9000103', 'Napoli detto il Giovane')} apud "
                      f"{_wd('placeName', 'Vallem', 'Q9000012', 'Valle')} et "
                      '<placeName ref="https://example.org/Q1">Ignotum</placeName>'),
    ]
    for d in docs:
        (ed / f"pr-{d[0]}.xml").write_text(_doc(*d), encoding="utf-8")
    return ed


@pytest.mark.req("REQ-CON-14")
def test_persona_collegata_dal_curatore_e_la_stessa_in_tutta_l_edizione(connettore, edizione_curata):
    corpus = connettore.load(edizione_curata, "cur")
    federico = corpus.entities["mm-wikidata#person/Q9000101"]
    assert federico.label == "Federico di Prova" and federico.external_ids == [WD + "Q9000101"]
    assert federico.attrs["forme"] == ["Fridericus", "Frederico"]
    assert "identificazione" not in federico.attrs                     # non è un'inferenza del portale
    sue = [m for m in corpus.mentions if m.entity_id == federico.id]
    assert len(sue) == 2 and all(m.same_as and m.provenance == "prov-editorial" for m in sue)
    # lo stesso nome senza collegamento non diventa la stessa persona
    altro = [m for m in corpus.mentions if m.surface == "Fridericus" and m.key == "frideric"]
    assert len(altro) == 1 and altro[0].entity_id != federico.id
    assert not corpus.entities[altro[0].entity_id].external_ids


@pytest.mark.req("REQ-CON-14")
def test_collegamento_del_curatore_a_una_voce_degli_authority_file(connettore, edizione_curata):
    corpus = connettore.load(edizione_curata, "cur")
    carlo = corpus.entities["mm-persone#p_carlo1"]
    assert carlo.label == "Carlo I d'Angiò" and "identificazione" not in carlo.attrs
    assert corpus.entities["mm-luoghi#pl_lucera"].attrs["lat"]
    assert "mm-wikidata#place/Q9000003" not in corpus.entities


@pytest.mark.req("REQ-CON-14")
def test_luogo_collegato_dal_curatore_fuori_dal_gazetteer(connettore, edizione_curata):
    corpus = connettore.load(edizione_curata, "cur")
    praga = corpus.entities["mm-wikidata#place/Q9000102"]
    assert praga.kind == "place" and praga.label == "Praga" and praga.external_ids == [WD + "Q9000102"]
    # un QID condiviso da due voci del gazetteer non sceglie una delle due a caso
    assert "mm-wikidata#place/Q9000012" in corpus.entities
    # un @ref che non è né del gazetteer né di Wikidata resta irrisolto
    assert corpus.meta["statistiche"]["riferimenti_irrisolti"] == 1
    assert corpus.meta["statistiche"]["menzioni_collegate_dal_curatore"] == 7


@pytest.mark.req("REQ-CON-14")
def test_persona_del_curatore_con_nome_di_luogo_non_e_sospetta(connettore, edizione_curata):
    corpus = connettore.load(edizione_curata, "cur")
    assert not any(i["rule"] == "marcatura_tipo_sospetto" for i in corpus.issues)
