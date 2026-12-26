"""Da quando a quando vale un legame (REQ-RET-10).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from datetime import date

import pytest

from rfm import durata as d
from rfm import relazioni

pytestmark = pytest.mark.req("REQ-RET-10")
F = d.Fatto
VIVI = {"a": 1232, "b": 1194}
MORTI = {"a": 1266, "b": 1250}


def anni(x):
    return (x.da, x.a, x.fino, x.inizio, x.fine)


def test_le_regole_riguardano_tipi_del_vocabolario():
    tipi = {t["code"] for t in relazioni.carica()["tipi"]}
    conf = d.carica()
    assert set(conf["tipi"]) <= tipi and set(conf["rotture"]) <= tipi
    assert set(conf["regole"]) == set(d.REGOLE) == {*(x["regola"] for x in conf["tipi"].values()), d.INTERAZIONE}


def test_interazione_nell_anno_o_anche_nel_seguente():
    assert anni(d.durata(F("favorisce", 1240, 1240), d.INTERAZIONE, {}, {})) == (1240, 1240, 1240, "attestazione", "attestazione")
    assert anni(d.durata(F("favorisce", 1240, 1240), d.INTERAZIONE, {}, {}, interazioni=2))[:3] == (1240, 1241, 1241)
    assert d.durata(F("favorisce"), d.INTERAZIONE, VIVI, MORTI) is None


def test_fedelta_fino_alla_morte_del_primo_dei_due():
    x = d.durata(F("fedele-di", 1240, 1240), d.FINO_ALLA_FINE, VIVI, MORTI)
    assert anni(x) == (1240, 1250, 1250, "attestazione", "morte")
    assert x.fuori(1230, 1239) == d.NON_ANCORA and x.fuori(1251, 1260) == d.FINITO and x.fuori(1249, 1260) is None


def test_fedelta_fino_alla_rottura_solo_se_viene_dopo():
    f = F("fedele-di", 1240, 1240)
    assert anni(d.durata(f, d.FINO_ALLA_FINE, VIVI, MORTI, rotture=[(1246, 1246), (1248, 1248)]))[1:] == (1246, 1246, "attestazione", "rottura")
    assert d.durata(f, d.FINO_ALLA_FINE, VIVI, MORTI, rotture=[(1235, 1235)]).fine == "morte"


def test_senza_una_fine_nota_non_si_va_oltre_l_ultima_attestazione():
    x = d.durata(F("fedele-di", 1240, 1240), d.FINO_ALLA_FINE, {"a": None}, {"a": None}, ultima=1244)
    assert anni(x) == (1240, None, 1244, "attestazione", "")


def test_parentela_dalla_nascita_alla_morte_anche_se_l_atto_e_piu_tardo():
    x = d.durata(F("figlio-di", 1270, 1270), d.TUTTA_LA_VITA, VIVI, MORTI)
    assert anni(x) == (1232, 1250, 1250, "nascita", "morte")
    # per il figlio basta la sua nascita; per i fratelli servono tutte e due
    assert d.durata(F("figlio-di", 1240, 1240), d.TUTTA_LA_VITA, {"a": 1232, "b": None}, MORTI).da == 1232
    assert d.durata(F("fratello-di", 1240, 1240), d.TUTTA_LA_VITA, {"a": 1232, "b": None}, MORTI).da == 1240


def test_inizio_ignoto_conta_solo_l_ultimo_anno_in_cui_si_sa_che_c_era():
    x = d.durata(F("figlio-di"), d.TUTTA_LA_VITA, {"a": None, "b": 1194}, {"a": None, "b": 1250})
    assert anni(x) == (None, 1250, 1250, "", "morte") and x.fuori(1240, 1249) == d.NON_ANCORA
    # «fedele del fu Federico» in un atto del 1270: il legame era già finito
    assert anni(d.durata(F("fedele-di", 1270, 1270), d.FINO_ALLA_FINE, VIVI, MORTI))[:3] == (None, 1250, 1250)
    # il passo parla al passato: entro il 1245
    assert anni(d.durata(F("fedele-di", None, 1245), d.FINO_ALLA_FINE, VIVI, MORTI))[:3] == (None, 1245, 1245)
    assert d.durata(F("figlio-di"), d.TUTTA_LA_VITA, {"a": None, "b": None}, {"a": None, "b": None}) is None


def test_matrimonio_dal_fatto_se_ha_una_data():
    assert d.durata(F("coniuge-di", 1245, 1245, origine="archivio"), d.TUTTA_LA_VITA, VIVI, MORTI).da == 1245
    assert d.durata(F("coniuge-di"), d.TUTTA_LA_VITA, VIVI, MORTI).da == 1232
    chiuso = d.durata(F("coniuge-di", 1245, 1247, chiuso=True, origine="archivio"), d.TUTTA_LA_VITA, VIVI, MORTI)
    assert anni(chiuso) == (1245, 1247, 1247, "archivio", "archivio")


def test_potenziali_sono_le_parentele():
    assert d.scegli(["figlio-di", "fedele-di", "erede-di"], d.POTENZIALI) == ["figlio-di"]
    assert d.scegli(["figlio-di", "fedele-di", "erede-di"], d.ATTIVI) == ["fedele-di", "erede-di"]
    assert d.scegli(["figlio-di", "fedele-di"], "") == ["figlio-di", "fedele-di"]


def test_periodo_allargato_per_le_interazioni_di_due_anni():
    p = (date(1251, 1, 1), date(1252, 12, 31))
    assert d.allarga(p, 1) == p and d.allarga(None, 2) is None
    assert d.allarga(p, 2) == (date(1250, 1, 1), date(1252, 12, 31))
