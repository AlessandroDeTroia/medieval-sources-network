"""Le regole che riconoscono le presenze d'ufficio (REQ-RET-13).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest

from rfm.ufficio import SOGLIE, riconosci

pytestmark = pytest.mark.req("REQ-RET-13")
TOTALI = {1: 100, 2: 10}


def atti(**quanti):
    """{atto: {ruolo}} con tanti atti per ruolo."""
    return dict(enumerate({r} for r, n in quanti.items() for _ in range(n)))


def test_la_funzione_si_riconosce_dal_ruolo_anche_se_rara():
    x = riconosci(atti(giudice=2, scrittore=3, testimone=5), {1: 12}, TOTALI)
    assert (x.motivo, x.ruolo, x.atti, x.con_ruolo, x.documenti, x.su, x.quota) == ("ruolo", "scrittore", 5, 10, 12, 100, 0.12)
    assert riconosci(atti(giudice=2), {1: 12}, TOTALI) is None                         # troppo pochi atti
    assert riconosci(atti(giudice=5, testimone=6), {1: 12}, TOTALI) is None            # di solito è un testimone


def test_chi_da_gli_atti_deve_anche_comparire_spesso():
    assert riconosci(atti(autore=10), {1: 24}, TOTALI) is None
    assert riconosci(atti(autore=10), {1: 25}, TOTALI).motivo == "autore"
    assert riconosci(atti(testimone=20), {1: 40}, TOTALI) is None                      # un testimone assiduo non è un ufficio


def test_il_titolo_vale_con_la_frequenza():
    re = {d: {"re"} for d in range(20)}
    x = riconosci({}, {1: 40}, TOTALI, re)
    assert (x.motivo, x.ruolo, x.atti, x.con_ruolo) == ("titolo", "re", 20, 40)
    assert riconosci({}, {1: 41}, TOTALI, re) is None                                  # meno di metà dei documenti che lo nominano
    assert riconosci({}, {1: 20}, TOTALI, re) is None                                  # troppo raro nell'edizione
    assert riconosci({}, {1: 40}, TOTALI, {d: {"vescovo"} for d in range(40)}) is None


def test_la_sola_frequenza_si_misura_nelle_edizioni_abbastanza_grandi():
    assert riconosci({}, {1: 50}, TOTALI).motivo == "frequenza"
    assert riconosci({}, {1: 49}, TOTALI) is None
    assert riconosci({}, {2: 10}, TOTALI) is None                                      # dieci documenti: non dice nulla
    assert riconosci({}, {1: 1, 2: 10}, TOTALI) is None
    assert set(SOGLIE) == {"atti_minimi", "quota_ruolo", "quota_titolo", "quota_insieme", "quota_frequenza", "documenti_minimi"}
