"""Connettore Textor: lettura dichiarativa dell'edizione TEI nel modello comune."""
import hashlib
import json
import re

import pytest

from rfm import plugins
from rfm.connectors.textor import TextorConnector
from rfm.plugins import CONFIG_DIR
from rfm.validation import metadati_mancanti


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


@pytest.mark.req("REQ-VAL-15")
def test_senza_nota_di_generazione_mancano_versione_e_data(corpus, fixture_path, tmp_path):
    assert metadati_mancanti(corpus.meta) == ["doi", "licence"]
    senza = tmp_path / "senza.xml"
    senza.write_text(fixture_path.read_text(encoding="utf-8").replace("Generato da Textor 1.0.94 il 2026-12-01", ""),
                     encoding="utf-8")
    meta = plugins.get("connector", "textor").factory().load(senza, "prova").meta
    assert metadati_mancanti(meta) == ["doi", "licence", "version", "date"]


@pytest.mark.req("REQ-CON-08", "REQ-CON-01")
def test_nota_di_generazione_di_textor_3(fixture_path, tmp_path):
    """Da Textor 3 la nota sta in <date when="…">: il giorno compare due volte e nessuno dei due fa una versione nuova."""
    testo = fixture_path.read_text(encoding="utf-8")
    vecchia = "<p>Generato da Textor 1.0.94 il 2026-12-01"
    inizio = testo.index(vecchia)
    fine = testo.index("</p>", inizio) + len("</p>")

    def scrivi(nome: str, giorno: str, altra: str = "1258-08-10"):
        f = tmp_path / nome
        f.write_text(testo[:inizio] + f'<date when="{giorno}">Generato da Textor 3.0.0 il {giorno}</date>'
                     f'<date when="{altra}">altra data</date>' + testo[fine:], encoding="utf-8")
        return f

    oggi, domani = scrivi("oggi.xml", "2026-12-23"), scrivi("domani.xml", "2026-12-24")
    impronta = TextorConnector.content_fingerprint
    assert impronta(oggi) == impronta(domani)
    assert impronta(oggi) != impronta(scrivi("altra.xml", "2026-12-23", "1258-08-11"))      # ogni altra data conta
    meta = plugins.get("connector", "textor").factory().load(oggi, "prova").meta
    assert (meta["textor_version"], meta["generated_on"]) == ("3.0.0", "2026-12-23")
    assert meta["version"] == "stato del 2026-12-23"


# ------------------------------------------------- edizioni con più testi, apparato, lettere (REQ-CON-02)
@pytest.fixture
def raccolta():
    from rfm.connectors.textor import TextorConnector
    from rfm.plugins import CONFIG_DIR
    from ..conftest import FIXTURES
    return TextorConnector(CONFIG_DIR / "textor.json").load(FIXTURES / "textor_raccolta.xml", "raccolta")


def _testo(corpus, div):
    return " ".join(s.text for s in corpus.segments if s.div == div)


@pytest.mark.req("REQ-CON-02", "REQ-CON-04")
def test_solo_i_testi_dell_edizione_senza_pagine_di_presentazione(raccolta):
    assert "introduzione" not in " ".join(s.text for s in raccolta.segments)
    assert list(dict.fromkeys(s.div for s in raccolta.segments)) == ["liber01 1", "liber02 epistola 7", "liber02 epistola 8"]
    assert raccolta.meta["statistiche"]["testi"] == 2


@pytest.mark.req("REQ-CON-02", "REQ-CON-04")
def test_lemma_si_varianti_note_rilievi_e_pagine_no(raccolta):
    t = _testo(raccolta, "liber01 1")
    assert t == "Fridericus imperator et Sicilie rex Petrum misit. contra Saracenos pugnavit."
    assert "Vineis" not in t and "Nota" not in t and "I.1" not in t


@pytest.mark.req("REQ-CON-02")
def test_menzioni_annidate_in_lemma_seg_e_nome(raccolta):
    seg_txt = {s.id: s.text for s in raccolta.segments}
    per_sup = {m.surface: m for m in raccolta.mentions}
    assert set(per_sup) == {"Fridericus imperator et Sicilie", "Sicilie", "Petrum", "Saracenos", "Capue", "Sicilia"}
    for m in raccolta.mentions:                                   # ogni posizione punta al testo esatto
        assert seg_txt[m.segment_id][m.start:m.end] == m.surface
    assert raccolta.meta["statistiche"]["menzioni_annidate"] == 1  # Sicilie dentro il nome dell'imperatore
    assert per_sup["Saracenos"].entity_id == "raccolta#o_saraceni"
    assert raccolta.entities["raccolta#o_saraceni"].kind == "group"
    assert raccolta.entities["raccolta#o_saraceni"].attrs == {"categoria": "popolo"}


@pytest.mark.req("REQ-CON-03")
def test_certezza_e_responsabile_dichiarati_sul_nome(raccolta):
    petrum = next(m for m in raccolta.mentions if m.surface == "Petrum")
    assert (petrum.cert, petrum.resp) == ("medium", "Curatrice di prova")
    altri = [m for m in raccolta.mentions if m.surface != "Petrum"]
    assert {m.cert for m in altri} == {"high"} and {m.provenance for m in raccolta.mentions} == {"prov-editorial"}
    assert {m.resp for m in altri} == {"curatore dell'edizione Textor"}
    st = raccolta.meta["statistiche"]
    assert (st["menzioni_con_cert"], st["menzioni_con_resp"]) == (1, 1) and raccolta.issues == []
    # la certezza dell'identificazione sta sull'identificativo, solo dove la fonte la dichiara
    fed, pietro = raccolta.entities["raccolta#p_fed"], raccolta.entities["raccolta#p_pietro"]
    assert fed.ids_cert == {"https://www.wikidata.org/wiki/Q9000101": "medium"} and pietro.ids_cert == {}


@pytest.mark.req("REQ-CON-03")
def test_certezza_ignota_o_estranea_e_responsabile_non_descritto(tmp_path, fixture_path):
    testo = (fixture_path.parent / "textor_raccolta.xml").read_text(encoding="utf-8")
    for da, a in (('cert="medium" resp="#ed">Petrum', 'cert="unknown" resp="#ed #ignoto">Petrum'),
                  ('<orgName ref="#o_saraceni">Saracenos', '<orgName ref="#o_saraceni" cert="0.8">Saracenos')):
        assert da in testo
        testo = testo.replace(da, a)
    f = tmp_path / "e.xml"
    f.write_text(testo, encoding="utf-8")
    c = plugins.get("connector", "textor").factory().load(f, "prova")
    per_sup = {m.surface: m for m in c.mentions}
    # «unknown» non diventa certezza alta; il puntatore senza descrizione resta scritto com'è
    assert (per_sup["Petrum"].cert, per_sup["Petrum"].resp) == ("low", "Curatrice di prova / #ignoto")
    assert per_sup["Saracenos"].cert == "high"
    segnalate = {i["rule"]: i["evidence"] for i in c.issues}
    assert segnalate == {"certezza_non_riconosciuta": {"menzioni": 1, "valori": ["0.8"]},
                         "responsabile_non_descritto": {"menzioni": 1, "riferimenti": ["#ignoto"]}}
    assert c.meta["statistiche"]["menzioni_con_cert"] == 1


@pytest.mark.req("REQ-CON-02", "REQ-ARR-15")
def test_lettere_con_regesto_e_datazione_dell_editore(raccolta):
    ep7 = raccolta.documents["liber02 epistola 7"]
    assert ep7["xml_id"] == "ep7" and ep7["title"] == "II, 7" and ep7["doc_type"] == "epistola"
    assert (ep7["not_before"], ep7["not_after"], ep7["date_cert"]) == (None, "1247-04-26", "medium")
    assert ep7["attrs"]["data"]["provenienza"] == "prov-editorial"
    assert ep7["attrs"]["regesto"][0] == "L'imperatore scrive ai Capuani."
    assert _testo(raccolta, "liber02 epistola 7") == "Incipit epistola Datum Capue. Versus de Sicilia"
    ep8 = raccolta.documents["liber02 epistola 8"]
    assert ep8["not_before"] is None and ep8["attrs"]["datazione_editore"] == "incerta."
    assert raccolta.meta["statistiche"]["documenti_con_regesto"] == 2
    assert raccolta.meta["statistiche"]["date_editore"] == 1


# ------------------------------------------------- riferimento DTS di ogni passo (REQ-CON-10)
@pytest.mark.req("REQ-CON-10")
def test_ogni_passo_conserva_testo_riferimento_dts_e_posizione(raccolta):
    rif = [s.rif for s in raccolta.segments]
    # due frasi dello stesso paragrafo: stessa unità «1.1», stesso paragrafo, posizioni diverse nel suo testo
    assert rif[0] == {"testo": "liber01-testo", "ref": "1.1", "p": 0, "inizio": 1}
    assert rif[1]["ref"] == "1.1" and rif[1]["p"] == 0 and rif[1]["inizio"] > rif[0]["inizio"]
    # più testi: la chiave del testo distingue i riferimenti; nell'epistola annidata l'unità è «libro.epistola»
    assert [(r["testo"], r["ref"], r["p"]) for r in rif[2:]] == [
        ("liber02-testo", "2.7", 0), ("liber02-testo", "2.7", 1), ("liber02-testo", "2.7", 2), ("liber02-testo", "2.8", 0)]


@pytest.mark.req("REQ-CON-10")
def test_il_riferimento_dts_sono_i_primi_due_n_del_percorso():
    from lxml import etree
    body = etree.fromstring('<body><div n="I"><div n="3"><p n="9"><s>x</s></p></div></div><div><p>y</p></div></body>')
    p_annidato, p_senza_n = body.iter("p")
    assert TextorConnector.percorso(p_annidato, body) == ["I", "3", "9"]
    assert TextorConnector.riferimento(p_annidato, body) == "I.3"
    assert TextorConnector.riferimento(p_senza_n, body) == ""
