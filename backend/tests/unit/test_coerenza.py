"""Regole di coerenza su genealogie, date di vita e luoghi (REQ-VAL-21).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest

from rfm import coerenza as c
from rfm.coerenza import Date

pytestmark = pytest.mark.req("REQ-VAL-21")


def test_cerchi_di_tre_o_piu_persone():
    assert c.cicli([(3, 1), (1, 2), (2, 3), (4, 1)]) == [[1, 2, 3]]
    assert c.cicli([(1, 2), (2, 1), (1, 3)]) == []                       # la coppia ha la sua regola
    assert c.cicli([(1, 2), (2, 3), (1, 3), (5, 5)]) == []               # due vie per lo stesso antenato: possibile
    # nello stesso groviglio si mostra il cerchio più corto; gruppi separati si mostrano tutti
    assert c.cicli([(1, 2), (2, 3), (3, 4), (4, 1), (3, 1), (7, 8), (8, 9), (9, 7)]) == [[1, 2, 3], [7, 8, 9]]


def test_cerchio_lungo_senza_ricorsione():
    n = 5000
    assert len(c.cicli([(i, (i + 1) % n) for i in range(n - 1)])) == 0
    assert c.cicli([(i, (i + 1) % 1500) for i in range(1500)])[0][:3] == [0, 1, 2]


def test_tipi_che_si_escludono():
    assert c.incompatibili({"figlio-di", "coniuge-di", "erede-di"}) == [("coniuge-di", "figlio-di")]
    assert c.incompatibili({"figlio-di", "erede-di"}) == []
    assert c.incompatibili({"coniuge-di", "vedova-di"}) == []
    assert c.incompatibili({"coniuge-di", "nipote-di"}) == []            # le nozze tra parenti ci furono


@pytest.mark.parametrize("a, b, atteso", [
    ("Rogerii", "Rogerii de Morra", True), ("Philippi de Sancta Cruce", "Pliilippi de Sancta Cruce", True),
    ("Russonis", "Russonis", True), ("Pagani", "Geronimi", False), ("Rogerii de Morra", "Rogerii de Aquino", False),
])
def test_lo_stesso_genitore_scritto_in_due_modi(a, b, atteso):
    assert c.forse_lo_stesso(a, b) is atteso


@pytest.mark.parametrize("figlio, genitore, impossibile", [
    (Date(nascita=(1200, 1200)), Date(nascita=(1210, 1210)), True),
    (Date(nascita=(1200, 1200)), Date(nascita=(1189, 1189)), True),
    (Date(nascita=(1200, 1200)), Date(nascita=(1188, 1188)), False),
    (Date(nascita=(1200, 1230)), Date(nascita=(1210, 1210)), False),     # un anno possibile basta a salvarla
    (Date(nascita=(1200, None)), Date(nascita=(1210, 1210)), False),     # «nato dopo il 1200»
    (Date(nascita=(1200, 1200)), Date(morte=(1190, 1198)), True),
    (Date(nascita=(1199, 1199)), Date(morte=(1198, 1198)), False),       # figlio postumo
    (Date(nascita=(1200, 1200)), Date(morte=(1190, None)), False),       # «morto dopo il 1190»
    (Date(morte=(1180, 1185)), Date(nascita=(1190, 1190)), True),
    (Date(), Date(nascita=(1190, 1190)), False),
])
def test_eta_di_figli_e_genitori(figlio, genitore, impossibile):
    assert bool(c.eta_incompatibili("figlio-di", figlio, genitore)) is impossibile


def test_eta_dei_coniugi_e_degli_altri_parenti():
    a, b = Date(nascita=(1100, 1100), morte=(1150, 1150)), Date(nascita=(1160, 1160))
    assert "1150" in c.eta_incompatibili("coniuge-di", a, b) and c.eta_incompatibili("vedova-di", b, a)
    assert not c.eta_incompatibili("coniuge-di", a, Date(nascita=(1140, 1160)))
    assert not c.eta_incompatibili("nipote-di", a, b) and not c.eta_incompatibili("fratello-di", a, b)


def test_vite_impossibili():
    assert "dopo la morte" in c.vita_impossibile(Date((1250, 1250), (1200, 1210)))
    assert "100 anni" in c.vita_impossibile(Date((1100, 1110), (1211, 1220)))
    assert not c.vita_impossibile(Date((1100, 1111), (1211, 1220)))
    assert not c.vita_impossibile(Date((1250, 1250), (1200, None))) and not c.vita_impossibile(Date())


def test_intervallo_aperto_se_uno_e_aperto():
    assert c.intervallo([(1100, 1110), (1105, 1120)]) == (1100, 1120)
    assert c.intervallo([(1100, 1110), (None, 1120)]) == (None, 1120)
    assert c.intervallo([]) == (None, None)
    assert [c.anni(x) for x in ((1100, 1100), (1100, 1110), (1100, None), (None, 1110), (None, None))] == [
        "1100", "1100–1110", "dal 1100", "entro il 1110", "?"]


@pytest.mark.parametrize("etichetta, atteso", [
    ("Galca (Halqa) di Palermo", "palermo"), ("Campello (castello presso Itri)", "itri"),
    ("Regno di Francia", ""), ("Val di Noto", ""), ("Lucera", ""),
])
def test_luogo_che_il_nome_indica(etichetta, atteso):
    assert c.luogo_nel_nome(etichetta) == atteso


ROMA, OSTIA, TIVOLI, ALBANO, BASILEA, NAPOLI = 1, 2, 3, 4, 5, 6
PUNTI = {ROMA: (41.89, 12.48), OSTIA: (41.76, 12.29), TIVOLI: (41.96, 12.8), ALBANO: (41.73, 12.66),
         BASILEA: (47.56, 7.59), NAPOLI: (40.85, 14.27)}


def test_zona_dei_luoghi_citati_insieme():
    z = c.zone([{ROMA, BASILEA}, {OSTIA, TIVOLI, BASILEA}, {NAPOLI}], PUNTI)
    assert z[BASILEA].raccolta and 700 < z[BASILEA].distanza(PUNTI[BASILEA]) < 760
    assert not z[ROMA].raccolta                                          # un vicino solo non fa una zona
    assert NAPOLI not in z
    # vicini sparsi: un luogo lontano può essere citato davvero
    z = c.zone([{ROMA, OSTIA, NAPOLI, BASILEA}], PUNTI)
    assert not z[BASILEA].raccolta
    assert c.zone([{ROMA, OSTIA, TIVOLI, ALBANO}], PUNTI)[ALBANO].distanza(PUNTI[ALBANO]) < 20
