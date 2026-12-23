"""Connettore openMGH: opere per sezioni e diplomi, su file sintetici con la struttura di quelli veri (REQ-CON-06)."""
import re
import zipfile

import pytest

from rfm import plugins
from rfm.connectors.openmgh import ErroreOpenMGH
from rfm.validation import metadati_mancanti

from ..conftest import FIXTURES

CARTELLA = FIXTURES / "openmgh"


def zippa(tmp_path, *nomi, nome="volume.zip", modifica=lambda t: t):
    dest = tmp_path / nome
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for n in nomi:
            z.writestr(n, modifica((CARTELLA / n).read_text(encoding="utf-8")))
    return dest


@pytest.fixture
def connettore():
    return plugins.get("connector", "openmgh").factory()


@pytest.fixture
def opera(connettore, tmp_path):
    return connettore.load(zippa(tmp_path, "bsb99999991.xml"), "prova")


@pytest.fixture
def diplomi(connettore):
    return connettore.load(CARTELLA / "bsb99999992.xml", "prova")


def leggi(corpus, div):
    return " ".join(s.text for s in corpus.segments if s.div == div)


@pytest.mark.req("REQ-CON-01", "REQ-CON-06")
def test_metadati_licenza_e_stampa(opera, diplomi):
    m = opera.meta
    assert (m["title"], m["editor"], m["bsb"], m["sigla"]) == (
        "MGH Prova 1: Chronica de prova", "Rossi, Anna; Bianchi, Bruno", "bsb99999991", "MGH Prova 1")
    assert m["stampa"]["anno"] == "1930" and m["version"] == "file del 2020-06-16"
    assert m["licence"] == diplomi.meta["licence"] == "http://creativecommons.org/licenses/by/4.0/"   # anche solo a parole
    assert "Bayerische Staatsbibliothek" in m["attribuzione"]
    assert diplomi.meta["title"] == diplomi.meta["bsb"] == "bsb99999992"                       # intestazione vuota


@pytest.mark.req("REQ-VAL-15")
def test_senza_data_del_file_mancano_versione_e_data(connettore, opera, tmp_path):
    assert metadati_mancanti(opera.meta) == ["doi"] and "generated_on" not in opera.meta
    testo = (CARTELLA / "bsb99999991.xml").read_text(encoding="utf-8")
    senza = tmp_path / "bsb99999991.xml"
    senza.write_text(re.sub(r'<date when="[^"]*">[^<]*</date>', "", testo), encoding="utf-8")
    assert metadati_mancanti(connettore.load(senza, "prova").meta) == ["doi", "version", "date"]


@pytest.mark.req("REQ-CON-06")
def test_sezioni_dell_opera(opera):
    assert list(dict.fromkeys(s.div for s in opera.segments)) == [
        "opera Chronica", "opera Chronica, parte 1, sezione 1", "opera Chronica, parte 1, sezione 2",
        "opera Chronica, parte 1, sezione 2, colonna 2", "opera Chronica (2)"]


@pytest.mark.req("REQ-CON-04", "REQ-CON-06")
def test_parole_divise_abbreviazioni_e_cambio_pagina(opera):
    frasi = [s for s in opera.segments if s.div == "opera Chronica, parte 1, sezione 1"]
    # «Ca-/puam» si riunisce; «Dat.» e «S.» non chiudono la frase; «rediit<pb/>Neapolim» non si attacca
    assert [s.text for s in frasi] == ["Rex venit Capuam.", "Dat. Capue per S. Petrum.", "Inde rediit Neapolim.",
                                       "Obiit anno sequenti."]
    assert [s.rif["ref"] for s in frasi] == ["p. 1, r. 2", "p. 1, r. 3", "p. 1, r. 3", "p. 2, r. 1"]
    assert frasi[0].rif["testo"] == "bsb99999991" and frasi[0].rif["id"] == "bsb99999991_00010_2"


@pytest.mark.req("REQ-CON-06")
def test_colonne_parallele_sono_due_redazioni(opera):
    base = "opera Chronica, parte 1, sezione 2"
    # la parola divisa tra due pagine si riunisce dentro la sua colonna
    assert leggi(opera, base) == "Dux pugnavit cum Saracenis et vicit. Finis utriusque."
    assert leggi(opera, f"{base}, colonna 2") == "Dux magnus pugnavit contra paganos."
    assert leggi(opera, "opera Chronica (2)") == "Primus versus. Secundus versus."       # colonne solo tipografiche


@pytest.mark.req("REQ-CON-06", "REQ-ARR-15")
def test_diplomi_con_data_e_luogo_dell_editore(diplomi):
    assert list(diplomi.documents) == ["D Pr 1", "D Pr 2", "D 3"]                 # il deperdito non ha testo
    d = diplomi.documents["D Pr 1"]
    assert (d["xml_id"], d["doc_type"], d["not_before"], d["date_cert"]) == ("D_Pr_1", "diploma", "1195-06-25", "high")
    assert d["attrs"]["luogo_editore"] == "Palermo" and d["attrs"]["rinvio"].endswith("/D_Pr_1")
    assert d["attrs"]["data"]["provenienza"] == "prov-editorial"
    assert diplomi.meta["statistiche"]["titoli_senza_testo"] == ["D Depp. Pr 1"]
    assert diplomi.meta["datazione"]["copertura"]["da"] == "1195-06-25"
    # una data impossibile resta come l'editore l'ha scritta, con una segnalazione; un atto senza data non ne ha
    assert diplomi.documents["D Pr 2"]["not_before"] is None
    assert [(i["rule"], i["target"]) for i in diplomi.issues] == [("data_non_normalizzabile", "D Pr 2")]


@pytest.mark.req("REQ-CON-05", "REQ-CON-06")
def test_nessun_nome_marcato_e_la_diagnosi_lo_dice(connettore, opera):
    assert not opera.entities and not opera.mentions
    righe = {r["elemento"]: r for r in connettore.diagnose(opera)}
    assert righe["Persone"]["stato"] == "assente" and "arricchimento" in righe["Persone"]["dettaglio"]
    assert righe["Redazioni parallele"]["dettaglio"].startswith("1 ")


@pytest.mark.req("REQ-CON-01")
def test_impronta_ignora_compressione_e_data_di_generazione(connettore, tmp_path):
    base = connettore.content_fingerprint(CARTELLA / "bsb99999991.xml")
    rigenerato = zippa(tmp_path, "bsb99999991.xml", modifica=lambda t: t.replace("2020-06-16", "2027-01-01"))
    cambiato = zippa(tmp_path, "bsb99999991.xml", nome="b.zip", modifica=lambda t: t.replace("Obiit", "Abiit"))
    assert connettore.content_fingerprint(rigenerato) == base != connettore.content_fingerprint(cambiato)


@pytest.mark.req("REQ-CON-06")
def test_archivi_non_validi(connettore, tmp_path):
    with pytest.raises(ErroreOpenMGH, match="trovati 2"):
        connettore.load(zippa(tmp_path, "bsb99999991.xml", "bsb99999992.xml"), "prova")
    connettore.cfg["max_xml_bytes"] = 100
    with pytest.raises(ErroreOpenMGH, match="supera"):
        connettore.load(zippa(tmp_path, "bsb99999991.xml"), "prova")
    html = tmp_path / "pagina.xml"
    html.write_text("<html/>")
    with pytest.raises(ErroreOpenMGH, match="non è un file TEI"):
        connettore.load(html, "prova")
