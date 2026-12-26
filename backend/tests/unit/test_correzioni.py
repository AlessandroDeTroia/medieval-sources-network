"""Il file delle correzioni per i curatori (REQ-ARR-06): tabella e pagina da leggere.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import csv
import io

import pytest

from rfm.correzioni import COLONNE, Correzione, scrivi
from rfm.errori import DatiNonValidi

TESTATA = {"edizione": "Cronaca <di prova>", "versione": "1.0", "DOI": ""}
RIGA = Correzione("menzione:7", "marcatura", "non marcato", "Davide (persona)", documento="I", titolo="Libro I", passo="1",
                  prima="…venit\n", parole="rex", dopo=" & regina", occorrenza=2, motivo="=SOMMA(A1)")


@pytest.mark.req("REQ-ARR-06")
def test_csv_si_apre_in_un_foglio_di_calcolo():
    dati = scrivi(TESTATA, [RIGA], "csv")
    assert dati.startswith(b"\xef\xbb\xbf")                          # gli accenti in Excel
    r, = csv.DictReader(io.StringIO(dati.decode("utf-8-sig")))
    assert list(r) == ["edizione", "versione", *COLONNE]
    assert r["edizione"] == "Cronaca <di prova>" and r["contesto"] == "…venit rex & regina" and r["occorrenza"] == "2"
    assert r["motivo"] == "'=SOMMA(A1)"                               # testo, non una formula


@pytest.mark.req("REQ-ARR-06")
def test_html_con_testata_e_testi_protetti():
    t = scrivi(TESTATA, [RIGA], "html").decode()
    assert "Cronaca &lt;di prova&gt;" in t and "<di prova>" not in t and "<dt>DOI</dt>" not in t
    assert "<mark>rex</mark> &amp; regina" in t and "2ª volta nel passo" in t and "Marcature da togliere" not in t
    assert "Nessuna correzione" in scrivi(TESTATA, [], "html").decode()


@pytest.mark.req("REQ-ARR-06")
def test_formato_sconosciuto():
    with pytest.raises(DatiNonValidi):
        scrivi(TESTATA, [], "pdf")
