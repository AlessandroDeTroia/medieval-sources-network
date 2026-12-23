"""Datazioni in tedesco degli editori dei Diplomata (rfm.date_tedesche); gli esempi vengono dal volume DD Ks."""
import pytest

from rfm.date_tedesche import data_tedesca


@pytest.mark.req("REQ-CON-06", "REQ-ARR-15")
@pytest.mark.parametrize("testo, atteso", [
    ("Palermo, 1195 Juni 25", ("1195-06-25", "1195-06-25", "giorno", "high", "Palermo")),
    ("Palermo, 1196 März", ("1196-03-01", "1196-03-31", "mese", "high", "Palermo")),
    ("(Palermo, 1196)", ("1196-01-01", "1196-12-31", "anno", "medium", "Palermo")),
    ("Palermo, 119(5) Dezember (25-31?)", ("1195-12-25", "1195-12-31", "intervallo", "low", "Palermo")),
    ("Messina, 119 (8 Januar)", ("1198-01-01", "1198-01-31", "mese", "medium", "Messina")),
    ("(—) 1197 April 25", ("1197-04-25", "1197-04-25", "giorno", "high", "")),
    ("(1195 Mai – 1198 November 28)", ("1195-05-01", "1198-11-28", "intervallo", "medium", "")),
    ("(1198 Februar – November 28; 1198 August?)", ("1198-02-01", "1198-11-28", "intervallo", "low", "")),
    ("(Palermo, 1198 Oktober – Mitte November)", ("1198-10-01", "1198-11-20", "intervallo", "medium", "Palermo")),
    ("1198 (vor November 28)", ("1198-01-01", "1198-11-28", "intervallo", "medium", "")),
    ("Palermo, 1197 (nach Oktober 8)", ("1197-10-08", "1197-12-31", "intervallo", "medium", "Palermo")),
    ("vor 1160", (None, "1160-01-01", "intervallo", "high", "")),
    ("Würzburg, um 1170", ("1170-01-01", "1170-12-31", "anno", "low", "Würzburg")),
])
def test_intervallo_certezza_e_luogo(testo, atteso):
    d = data_tedesca(testo)
    assert (d["not_before"], d["not_after"], d["precisione"], d["certezza"], d["luogo"]) == atteso


@pytest.mark.req("REQ-ARR-15")
@pytest.mark.parametrize("testo", [None, "", "undatiert", "Palermo, 1197 April (25-31?)", "(Palermo, 1198 Mal 17 – 31)",
                                   "1196 Frühjahr", "1198 vor", "1198 17"])
def test_una_data_che_non_si_legge_per_intero_non_si_inventa(testo):
    """Il 31 aprile non esiste e «Mal» non è un mese: resta il testo dell'editore."""
    assert data_tedesca(testo) is None
