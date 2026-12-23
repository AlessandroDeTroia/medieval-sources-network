"""Somiglianza tra nomi per i duplicati candidati (Jaro-Winkler con blocchi)."""
import pytest

from rfm.similarity import block_key, candidate_pairs, jaro, jaro_winkler, normalize


@pytest.mark.req("REQ-VAL-51")
def test_valori_noti_di_jaro_e_jaro_winkler():
    # esempi classici della letteratura sul record linkage (Winkler 1990)
    assert jaro("martha", "marhta") == pytest.approx(0.944, abs=1e-3)
    assert jaro_winkler("martha", "marhta") == pytest.approx(0.961, abs=1e-3)
    assert jaro_winkler("dwayne", "duane") == pytest.approx(0.84, abs=1e-3)
    assert jaro("abc", "abc") == 1.0 and jaro("", "abc") == 0.0 and jaro("abc", "xyz") == 0.0


@pytest.mark.req("REQ-VAL-51")
def test_normalizzazione_delle_grafie_latine():
    assert normalize("Iacopo Napoleone Orsini") == normalize("Jacopo Napoleone Orsini")
    assert normalize("Carlo I d’Angiò") == "carlo i d angio"
    assert normalize("Vgo") == normalize("Ugo")
    assert block_key("  Ålberto  da Romano") == "alb"


@pytest.mark.req("REQ-VAL-51")
def test_coppie_candidate_solo_tra_gruppi_diversi_e_nello_stesso_blocco():
    items = [(1, "textor", "Gualtiero di Ocre"), (2, "mm", "Gualterio di Ocre"),
             (3, "textor", "Gualtiero de Ocre"),      # stessa fonte di 1: non si confronta
             (4, "mm", "Corrado Capece"), (5, "textor", "Corrado IV di Germania"),
             (6, "mm", "Ualtiero di Ocre")]           # blocco diverso: non si confronta con 1
    pairs = {(a, b) for a, b, _ in candidate_pairs(items, threshold=0.92)}
    assert pairs == {(1, 2), (2, 3)}
    assert all(s >= 0.92 for *_, s in candidate_pairs(items))
    assert list(candidate_pairs([(1, "a", ""), (2, "b", "")])) == []          # nomi vuoti: nessun blocco
