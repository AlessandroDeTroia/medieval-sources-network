"""Date scritte nel testo e non marcate (REQ-ARR-32).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import pytest

from rfm.date_nel_testo import anno_in_parole, giorno_in_parole, romano, trova


def una(testo, **k):
    out = trova(testo, **k)
    assert len(out) == 1, out
    return out[0]


@pytest.mark.req("REQ-ARR-32")
def test_numeri_romani_e_parole_latine():
    assert romano("M°CC°XLV°") == 1245 and romano("MCCLXVI") == 1266 and romano("mill") == 1099
    assert romano("Mons") is None
    assert anno_in_parole("millesimo ducentesimo quadragesimo quinto, die") == (1245, len("millesimo ducentesimo quadragesimo quinto"))
    assert anno_in_parole("millesimo uicesimo et primo")[0] == 1021
    assert giorno_in_parole("vicesimo secundo die mensis iunii") == (6, 22)


@pytest.mark.req("REQ-ARR-32")
@pytest.mark.parametrize("testo, dal, al, precisione, certezza", [
    ("Datum Fogie anno Domini millesimo ducentesimo quadragesimo quinto, die XV aprilis, tertie indictionis. Et cetera",
     "1245-04-15", "1245-04-15", "giorno", "high"),
    ("Actum anno dominice incarnationis M°CC°XLV° mense iulii", "1245-07-01", "1245-07-31", "mese", "medium"),
    ("Scriptum est nobili viro, die XV aprilis, anno 1239", "1239-04-15", "1239-04-15", "giorno", "medium"),
    ("anno MCCLXVI, VI kal. martii, VIIII indictionis", "1266-02-24", "1266-02-24", "giorno", "high"),
    ("Datum Neapoli anno Domini millesimo ducentesimo sexagesimo sexto, quinto die mensis madii, nona indictionis",
     "1266-05-05", "1266-05-05", "giorno", "high"),
    ("anno Domini MCCXL", "1240-01-01", "1240-12-31", "anno", "medium"),
])
def test_date_latine(testo, dal, al, precisione, certezza):
    d = una(testo)
    assert (d.not_before, d.not_after, d.precisione, d.certezza) == (dal, al, precisione, certezza)
    assert d.testo == testo[d.start:d.end].strip() and d.testo.lower().startswith("anno")


@pytest.mark.req("REQ-ARR-32")
def test_indizione_discorde_abbassa_la_certezza():
    d = una("anno Domini millesimo ducentesimo quadragesimo quinto, die XV aprilis, quarte indictionis")
    assert d.certezza == "low"
    assert d.evidenza["indizione"] == {"citata": 4, "stile": "bizantina", "attesa": [3], "concorda": False}
    assert d.evidenza["calendario"].startswith("giuliano")


@pytest.mark.req("REQ-ARR-32")
def test_date_in_italiano_e_cose_che_non_sono_date():
    out = trova("Il re giunse a Lucera il 20 aprile 1239 e vi rimase fino a luglio 1240.")
    assert [(d.testo, d.precisione) for d in out] == [("20 aprile 1239", "giorno"), ("luglio 1240", "mese")]
    assert trova("pagina 1245 di nove anni") == []                    # un numero senza formula non è una data
    assert trova("anno nonagesimo, ut dicitur") == []                  # anno di qualcos'altro, sotto il mille
    assert trova("anno 2045") == [] and trova("anno 45", anno_minimo=1) == []
    assert trova("anno 1239", occupati=[(0, 4)]) == []                 # già marcata
    assert trova("il 31 febbraio 1240") == []                           # giorno che non esiste
    d = una("anno Domini MCCXL, die XXXI februarii")                     # l'anno resta, il giorno no
    assert d.precisione == "anno"
