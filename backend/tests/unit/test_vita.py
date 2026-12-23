"""Estremi della vita dalle date di un archivio esterno (REQ-ANA-35).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest

from rfm.vita import DURATA_MASSIMA, vita

pytestmark = pytest.mark.req("REQ-ANA-35")


def test_nascita_e_morte_estremi_compresi():
    v = vita([("nascita", 1232, 1232), ("morte", 1266, 1266)])
    assert (v.da, v.a) == (1232, 1266)
    assert v.tocca(1266, 1300) and v.tocca(1200, 1232) and v.tocca(1240, 1241)
    assert not v.tocca(1267, 1300) and not v.tocca(1200, 1231)


def test_date_imprecise_valgono_per_intero():
    v = vita([("nascita", 1201, 1300), ("morte", 1290, 1299)])
    assert (v.da, v.a) == (1201, 1299)


def test_un_solo_estremo_si_limita_con_la_durata_massima():
    assert (vita([("nascita", 1230, 1239)]).da, vita([("nascita", 1230, 1239)]).a) == (1230, 1239 + DURATA_MASSIMA)
    v = vita([("morte", 1250, 1250)])
    assert (v.da, v.a, v.nascita, v.morte) == (1250 - DURATA_MASSIMA, 1250, None, (1250, 1250))


def test_floruit_solo_senza_nascita_e_morte():
    v = vita([("floruit", 1240, 1250)])
    assert (v.da, v.a) == (1140, 1350)
    v = vita([("floruit", 1240, 1250), ("morte", 1251, 1251)])
    assert (v.da, v.a) == (1151, 1251)


def test_date_discordi_si_tiene_intervallo_largo_e_contraddittorie_non_valgono():
    v = vita([("nascita", 1230, 1230), ("nascita", 1232, 1232), ("morte", 1266, 1266)])
    assert (v.da, v.a) == (1230, 1266)
    assert vita([("nascita", 1300, 1300), ("morte", 1266, 1266)]) is None
    assert vita([]) is None and vita([("nascita", None, None), ("carica", 1200, 1210)]) is None


def test_una_data_aperta_non_chiude_la_vita():
    """«Morto dopo il 1267» non è «morto nel 1267»; «nato prima del 1200» non è «nato nel 1200»."""
    v = vita([("morte", 1267, None)])
    assert (v.da, v.a, v.morte) == (1167, 1367, (1267, None))
    v = vita([("nascita", 1210, 1210), ("morte", 1267, None)])
    assert (v.da, v.a) == (1210, 1310) and v.tocca(1268, 1268)
    assert vita([("nascita", 1150, 1150), ("morte", 1267, None)]).a == 1267       # era vivo nel 1267, oltre il limite
    v = vita([("nascita", None, 1200), ("morte", 1266, 1266)])
    assert (v.da, v.a, v.nascita) == (1166, 1266, (None, 1200))
    assert (vita([("nascita", None, 1200)]).da, vita([("nascita", None, 1200)]).a) == (1100, 1300)
    assert (vita([("morte", None, 1089)]).da, vita([("morte", None, 1089)]).a) == (989, 1089)
    assert vita([("morte", 1267, None), ("morte", 1268, 1268)]).a == 1268          # un'altra dichiarazione la chiude
    assert vita([("nascita", 1300, None), ("morte", None, 1266)]) is None
