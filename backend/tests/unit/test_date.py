"""Normalizzazione delle date TEI in intervalli e calcolo dell'indizione (rfm.dates)."""
from datetime import date

import pytest

from rfm.dates import indiction, indiction_in_text, indictions_in, interval, parse_w3c


@pytest.mark.req("REQ-ARR-15", "REQ-MOD-06")
@pytest.mark.parametrize("value, attese", [
    ("1041", (date(1041, 1, 1), date(1041, 12, 31), "anno")),
    ("1292-02", (date(1292, 2, 1), date(1292, 2, 29), "mese")),              # 1292 bisestile
    ("1291-02", (date(1291, 2, 1), date(1291, 2, 28), "mese")),
    ("1276-09-04", (date(1276, 9, 4), date(1276, 9, 4), "giorno")),
    ("0947", (date(947, 1, 1), date(947, 12, 31), "anno")),
])
def test_valore_w3c_come_intervallo(value, attese):
    assert parse_w3c(value) == attese


@pytest.mark.req("REQ-ARR-15", "REQ-VAL-21")
@pytest.mark.parametrize("value", ["", None, "1292-13", "1292-02-30", "verso il 1290", "0000", "12-05-1292"])
def test_valori_non_validi(value):
    assert parse_w3c(value) is None


@pytest.mark.req("REQ-ARR-15", "REQ-MOD-06")
def test_intervallo_dagli_attributi_tei():
    assert interval(when="1292-05") == {"not_before": "1292-05-01", "not_after": "1292-05-31",
                                        "precisione": "mese", "valido": True}
    assert interval(not_before="1290", not_after="1291-03")["not_after"] == "1291-03-31"
    assert interval(from_="1290-01-05", to="1290-01-09")["not_before"] == "1290-01-05"
    assert interval(not_before="1290")["not_after"] is None
    assert interval() == {"not_before": None, "not_after": None, "precisione": None, "valido": True}
    assert interval(when="1290-xx")["valido"] is False
    assert interval(not_before="1290", not_after="dopo")["valido"] is False


@pytest.mark.req("REQ-ARR-15")
def test_indizione_negli_stili_del_mezzogiorno():
    # bizantina: dal 1° settembre (Cappelli 1930)
    assert indiction(date(1292, 1, 15)) == 5 and indiction(date(1291, 9, 1)) == 5
    assert indiction(date(1291, 8, 31)) == 4 and indiction(date(1292, 12, 1)) == 6
    assert indiction(date(1041, 5, 1)) == 9 and indiction(date(1276, 9, 4)) == 5
    # bedana: dal 24 settembre; romana: anno civile
    assert indiction(date(1291, 9, 10), "bedana") == 4 and indiction(date(1291, 9, 30), "bedana") == 5
    assert indiction(date(1291, 12, 31), "romana") == 4
    assert indictions_in("1292-08-01", "1292-09-30") == {5, 6}
    assert indictions_in("1292-05-01", "1292-05-31") == {5}


@pytest.mark.req("REQ-ARR-15")
@pytest.mark.parametrize("text, n", [
    ("die decembris sic quinte indictionis", 5),
    ("IV septembris V ind.", 5),
    ("mense magius, nona indictione", 9),
    ("anno Domini MCCXC, indictione XIV", 14),
    ("tertiedecime indictionis", 13),
    ("quarta decima indictione", 14),
    ("prime indictionis", 1),
    ("anno Domini MCCXCII", None),
    ("", None),
    ("XX ind.", None),
])
def test_indizione_citata_nella_clausola(text, n):
    assert indiction_in_text(text) == n


# ------------------------------------------------------------- data dalla clausola (REQ-ARR-15)
from rfm.dates import deduci_data, giorno_e_mese  # noqa: E402


@pytest.mark.req("REQ-ARR-15")
@pytest.mark.parametrize("testo, atteso", [
    ("Datum Neapoli, XV aprelis XIII ind.", (4, 15, "progressivo")),
    ("die XIIII maii quinte indictionis", (5, 14, "progressivo")),
    ("Datum Neapoli, ultimo aprelis XIII ind.", (4, 30, "progressivo")),
    ("penultimo februarii", (2, 27, "progressivo")),
    ("primo madii", (5, 1, "progressivo")),
    ("X kal. maii", (4, 22, "romano")),            # Cappelli 1930: 22 aprile
    ("kal. ianuarii", (1, 1, "romano")),
    ("III kal. martii", (2, 27, "romano")),         # febbraio di 28 giorni: 27 (pridie = 28)
    ("idus martii", (3, 15, "romano")),
    ("pridie non. iunii", (6, 4, "romano")),
    ("VIII id. ianuarii", (1, 6, "romano")),
    ("XXX februarii", None),
    ("Datum Neapoli", None),
    ("XL kal. maii", None),
    ("XX id. maii", None),
])
def test_giorno_e_mese_della_clausola(testo, atteso):
    assert giorno_e_mese(testo) == atteso


@pytest.mark.req("REQ-ARR-15")
def test_deduci_l_anno_dall_indizione_nell_arco_dell_edizione():
    d = deduci_data("Datum Neapoli, XV aprelis XIII ind.", 1266, 1270)
    assert d == {"data": "1270-04-15", "indizione": 13, "stile": "bizantina", "computo": "progressivo", "arco": [1266, 1270]}
    assert deduci_data("Datum Capue, V aprelis", 1266, 1270) is None           # senza indizione
    assert deduci_data("XV aprelis XIII ind.", 1250, 1290) is None             # più anni possibili (1255, 1270, 1285)
    assert deduci_data("XV aprelis XIII ind.", 1271, 1284) is None             # nessun anno
    assert deduci_data("XV aprelis XIII ind.", 1270, 1266) is None
    # settembre: con lo stile bizantino l'indizione cambia il 1° del mese
    assert deduci_data("V septembris XIV ind.", 1266, 1270)["data"] == "1270-09-05"
    assert deduci_data("V septembris XIV ind.", 1266, 1270, "romana") is None


from rfm.dates import data_italiana  # noqa: E402


@pytest.mark.req("REQ-ARR-15")
@pytest.mark.parametrize("testo, atteso", [
    ("1246.", ("1246-01-01", "1246-12-31", "anno", "high")),
    ("luglio 1245.", ("1245-07-01", "1245-07-31", "mese", "high")),
    ("febbraio 1240", ("1240-02-01", "1240-02-29", "mese", "high")),
    ("febbraio 1241", ("1241-02-01", "1241-02-28", "mese", "high")),
    ("20 aprile 1239, Treviso.", ("1239-04-20", "1239-04-20", "giorno", "high")),
    ("1253 ca.", ("1253-01-01", "1253-12-31", "anno", "low")),
    ("1239?La datazione…", ("1239-01-01", "1239-12-31", "anno", "low")),
    ("ante 26 aprile 1247.", (None, "1247-04-26", "giorno", "medium")),
    ("post 1° dicembre 1241.", ("1241-12-01", None, "giorno", "medium")),
    ("estate/autunno 1251Secondo…", ("1251-01-01", "1251-12-31", "anno", "medium")),
    ("1245-1246", ("1245-01-01", "1246-12-31", "anno", "high")),
])
def test_datazione_dell_editore_in_italiano(testo, atteso):
    d = data_italiana(testo)
    assert (d["not_before"], d["not_after"], d["precisione"], d["certezza"]) == atteso


@pytest.mark.req("REQ-ARR-15")
def test_datazione_incerta_o_non_riconosciuta():
    assert data_italiana("incerta.") is None and data_italiana("") is None and data_italiana(None) is None
    assert data_italiana("31 febbraio 1240") is None
    assert data_italiana("estate/autunno 1251")["stagione"] == "estate/autunno"


from rfm.dates import anni_di_regno, anno_di_regno_citato, anno_di_regno_in_testo  # noqa: E402


@pytest.mark.req("REQ-ARR-15")
@pytest.mark.parametrize("testo, atteso", [
    ("XIII junii, IX ind., R. n. a. I", 1),
    ("primo iulii, IX ind., R. n. a. II", 2),
    ("XV iulii VIII indictionis, Regni nostri anno primo", 1),
    ("Regnante domino Karolo rege Sicilie a. IV, feliciter amen", 4),
    ("regni eius anno quintodecimo", 15),
    ("XXIII decembris, X ind., R. n. a.", None),
    ("Datum Neapoli, XV aprelis XIII ind.", None),
])
def test_anno_di_regno_nella_clausola(testo, atteso):
    assert anno_di_regno_in_testo(testo) == atteso


@pytest.mark.req("REQ-ARR-15")
def test_anni_di_regno_dall_epoca_di_carlo_i():
    """Epoca 28 giugno 1265 (Filangieri 1950): le date del vol. I usate per fissarla."""
    e = "1265-06-28"
    assert anni_di_regno("1266-06-13", "1266-06-13", e) == {1}      # n. 55
    assert anni_di_regno("1266-07-01", "1266-07-01", e) == {2}      # n. 56
    assert anni_di_regno("1266-12-23", "1266-12-23", e) == {2}      # n. 116 (non l'incoronazione)
    assert anni_di_regno("1268-06-27", "1268-06-27", e) == {3}      # n. 324
    assert anni_di_regno("1268-06-28", "1268-06-28", e) == {4}
    assert anni_di_regno("1268-06-01", "1268-07-31", e) == {3, 4}
    assert anni_di_regno("1264-01-01", "1264-12-31", e) == set()
    assert anno_di_regno_citato("X ind., R. n. a.") and not anno_di_regno_citato("X ind.")
