"""Conversione degli stili dell'anno (REQ-ARR-15).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
from datetime import date

import pytest

from rfm.date_nel_testo import trova
from rfm.stili_anno import STILI, attestati, converti, copertura, pasqua, risolvi, usi

pytestmark = pytest.mark.req("REQ-ARR-15")


def d(s):
    return date.fromisoformat(s)


def una(testo, **k):
    out = trova(testo, **k)
    assert len(out) == 1, out
    return out[0]


def esito(t):
    return t.not_before, t.not_after, t.evidenza["stile_anno"]["esito"]


@pytest.mark.parametrize("stile, scritto, moderno", [
    ("moderno", (1195, 11, 15), "1195-11-15"),
    ("bizantino", (1195, 11, 15), "1194-11-15"), ("bizantino", (1195, 8, 31), "1195-08-31"),
    ("natività", (1292, 12, 25), "1291-12-25"), ("natività", (1292, 12, 24), "1292-12-24"),
    ("fiorentino", (1240, 3, 24), "1241-03-24"), ("fiorentino", (1240, 3, 25), "1240-03-25"),
    ("pisano", (1240, 3, 24), "1240-03-24"), ("pisano", (1240, 3, 25), "1239-03-25"),
    ("veneto", (1240, 2, 10), "1241-02-10"), ("veneto", (1240, 3, 1), "1240-03-01"),
    ("pasqua", (1282, 2, 10), "1283-02-10"), ("pasqua", (1282, 5, 1), "1282-05-01"),
])
def test_ogni_stile_ai_suoi_confini(stile, scritto, moderno):
    assert converti(*scritto, stile) == [(d(moderno), d(moderno))]


def test_pasqua_giuliana_e_giorni_doppi_o_mancanti():
    # Vespri siciliani: lunedì dopo la Pasqua del 29 marzo 1282; Pasqua del 1283 il 18 aprile
    assert pasqua(1282) == d("1282-03-29") and pasqua(1283) == d("1283-04-18")
    assert converti(1282, 4, 10, "pasqua") == [(d("1282-04-10"),) * 2, (d("1283-04-10"),) * 2]
    assert converti(1283, 4, 10, "pasqua") == []                       # Pasqua 1283 – Pasqua 1284 (9 aprile)


def test_mese_diviso_e_anno_intero():
    assert converti(1292, 12, None, "natività") == [(d("1291-12-25"), d("1291-12-31")), (d("1292-12-01"), d("1292-12-24"))]
    assert converti(1195, None, None, "bizantino") == [(d("1194-09-01"), d("1195-08-31"))]
    for s in STILI:                                                    # gli anni si susseguono senza buchi
        assert (copertura(1201, s)[0] - copertura(1200, s)[1]).days == 1


def test_bari_si_converte_con_lo_studio_che_lo_attesta():
    # Cannataro 2003, nota 13: tra settembre e dicembre l'anno segna un'unità in più
    t = una("Actum Bari, anno dominice incarnationis millesimo centesimo sexagesimo quarto, mense octobris")
    assert esito(t) == ("1163-10-01", "1163-10-31", "convertita") and t.certezza == "medium"
    assert any("Cannataro" in f for f in t.evidenza["stile_anno"]["fonti"])
    assert t.evidenza["calendario"].endswith("stile moderno")


def test_stile_incerto_resta_un_intervallo_e_l_indizione_sceglie():
    t = una("Actum Baroli, anno Domini millesimo ducentesimo tricesimo, die X octobris")
    assert esito(t) == ("1229-10-10", "1230-10-10", "intervallo") and t.precisione == "intervallo"
    assert [p["stili"] for p in t.evidenza["stile_anno"]["possibili"]] == [["bizantino"], ["moderno"]]
    t = una("Actum Baroli, anno Domini millesimo ducentesimo tricesimo, die X octobris, tertie indictionis")
    assert esito(t) == ("1229-10-10", "1229-10-10", "convertita")
    assert t.certezza == "high" and t.evidenza["stile_anno"]["scelta"] == "indizione" and t.precisione == "giorno"
    t = una("Actum Baroli, anno Domini millesimo ducentesimo tricesimo, die X octobris, quarte indictionis")
    assert esito(t) == ("1230-10-10", "1230-10-10", "come nel testo") and t.certezza == "high"


def test_sicilia_due_stili_insieme():
    assert esito(una("Actum Panormi, anno Domini MCCCX, die X februarii")) == ("1310-02-10", "1311-02-10", "intervallo")
    assert esito(una("Actum Panormi, anno Domini MCCCX, die X maii")) == ("1310-05-10", "1310-05-10", "come nel testo")


def test_la_cancelleria_viene_prima_del_luogo():
    t = una("Datum Bari, anno Domini MCXCV, die X octobris, regni nostri anno primo")
    assert esito(t) == ("1195-10-10", "1195-10-10", "non documentato")
    assert t.evidenza["stile_anno"]["ambito"] == "cancelleria regia"
    assert attestati(1150, "Actum Bari, regni domini nostri regis Rogerii anno")["ambito"] == "Bari"
    assert attestati(1150, "Datum Bari")["certo"] is False and attestati(1150, "Actum Bari")["certo"] is True
    assert attestati(1150, "", "Bari")["certo"] is True


def test_senza_studi_l_anno_resta_e_lo_dice():
    t = una("anno Domini MCCXL, die X februarii")
    assert esito(t) == ("1240-02-10", "1240-02-10", "non documentato")
    # con uno stile non attestato l'indizione tornerebbe (Registri angioini XXXVIII, ra38-0-p2-477): intervallo
    t = una("anno Domini MCCLXXXXII, mense decembris, quinte indictionis, regnorum nostrorum anno septimo")
    assert t.not_before <= "1291-12-25" and t.not_after == "1292-12-31" and t.certezza == "low"


def test_non_si_corregge_due_volte():
    for testo in ("Actum Bari, anno 1160, die X octobris", "Actum Bari il 10 ottobre 1160"):
        assert [(t.not_before, t.not_after) for t in trova(testo)] == [("1160-10-10", "1160-10-10")]
    # la data dell'editore è già moderna: sceglie la lettura, non si sposta
    testo = "Actum Baroli, anno Domini millesimo ducentesimo tricesimo, die X octobris"
    giorno = (d("1229-10-10"),) * 2
    t = una(testo, data_editore=giorno)
    assert esito(t) == ("1229-10-10", "1229-10-10", "convertita")
    assert t.evidenza["stile_anno"]["scelta"] == "data dell'editore"
    assert esito(una(testo, data_editore=(d("1229-01-01"), d("1230-12-31"))))[2] == "intervallo"


def test_stile_dichiarato_o_scelto():
    assert esito(una("anno a nativitate Domini MCCXL, die XXVI decembris")) == ("1239-12-26", "1239-12-26", "convertita")
    assert risolvi(1240, 5, 1, testo="secundum cursum Pisanorum")["da"] == d("1239-05-01")
    testo = "Actum Bari, anno Domini MCXL, die X octobris"
    assert esito(una(testo, stile_anno="pisano"))[0] == "1139-10-10"
    assert esito(una(testo, stile_anno="come-scritto")) == ("1140-10-10", "1140-10-10", "come nel testo")


def test_usi_ben_formati():
    dati, viste = usi(), set()
    for voce in [*dati["luoghi"], *dati["cancellerie"].values()]:
        prima = 0
        for u in voce["usi"]:
            assert prima < u["da"] <= u["a"] and u["fonti"] and set(u["fonti"]) <= dati["fonti"].keys()
            assert set(u["stili"]) <= STILI.keys() and (not u.get("certo") or len(u["stili"]) == 1)
            prima = u["a"]
        for f in voce.get("forme", []):
            assert f == f.lower() and f not in viste
            viste.add(f)
