"""Quanto gli indizi sostengono un'appartenenza (REQ-MOD-04).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest

from rfm.appartenenze import SUFFICIENTI, carica, etichette, sostegno


@pytest.mark.req("REQ-MOD-04")
@pytest.mark.parametrize("indizi, atteso", [
    ([], "senza"),
    ([("titolo", 1)], "debole"),
    ([("giuramento", 1)], "debole"),
    ([("titolo", 1), ("titolo", 2), ("titolo", 3)], "debole"),          # ripetuto, resta un titolo
    ([("titolo", 1), ("giuramento", 1)], "debole"),                     # nello stesso passo: una testimonianza sola
    ([("giuramento", 1), ("servizio", 2)], "concordi"),
    ([("dichiarazione", 1)], "dichiarata"),
])
def test_un_titolo_o_un_giuramento_da_solo_non_basta(indizi, atteso):
    assert sostegno(indizi) == atteso


@pytest.mark.req("REQ-MOD-04")
def test_il_vocabolario_non_ha_la_copresenza_e_ogni_codice_e_unico():
    cfg = carica()
    assert not {"copresenza", "co-presenza", "comunita"} & set(etichette("indizi"))
    assert all(len({v["codice"] for v in voci}) == len(voci) for voci in cfg.values())
    assert set(SUFFICIENTI) < set(etichette("sostegni"))
    assert "atto" not in etichette("eventi")                            # gli atti li produce il modulo delle relazioni
