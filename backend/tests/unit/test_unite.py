"""Più persone in una scheda sola: arco di anni e gruppi separati (REQ-VAL-22).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
import pytest

from rfm.unite import Attestazione, arco, giudica, per_anni, separati

pytestmark = pytest.mark.req("REQ-VAL-22")


def att(*anni, accanto=()):
    """Attestazioni da anni, intervalli o coppie (anno, chi è accanto)."""
    out = []
    for i, x in enumerate(anni):
        x, vicini = x if isinstance(x, tuple) and isinstance(x[1], str) else (x, "")
        da, a = x if isinstance(x, tuple) else (x, x)
        out.append(Attestazione(i, da, a, frozenset(vicini)))
    return out


def anni(gruppi):
    return [[x.da for x in g] for g in gruppi]


def test_arco_impossibile_diviso_dove_il_vuoto_e_piu_lungo():
    e = giudica(att(1481, 1333, 1345, 1470))                    # l'«Arnaud Escairac» di Rossi et al. 2014
    assert e.segno == "arco" and anni(e.gruppi) == [[1333, 1345], [1470, 1481]]
    assert anni(giudica(att(1100, 1200, 1300)).gruppi) == [[1100], [1200], [1300]]
    assert giudica(att(1200, 1270)) is None                     # settant'anni: ancora una vita
    assert giudica(att(1200)) is None and giudica([]) is None


def test_le_datazioni_larghe_si_leggono_a_favore_della_scheda():
    larghe = att((1100, 1199), (1200, 1299))
    assert arco(larghe) == 1 and giudica(larghe) is None
    assert arco(att((1100, 1110), (1200, 1210))) == 90


def test_senza_un_vuoto_chiaro_non_si_dice_dove_dividere():
    fitte = att(*range(1100, 1200, 10))
    e = giudica(fitte)
    assert e.segno == "arco" and len(e.gruppi) == 1 and len(e.gruppi[0]) == len(fitte)
    assert len(per_anni(fitte)) == 1


def test_gruppi_separati_per_anni_e_contesto():
    e = giudica(att((1200, "ab"), (1202, "a"), (1240, "xy"), (1243, "x")))
    assert e.segno == "gruppi" and anni(e.gruppi) == [[1200, 1202], [1240, 1243]] and not e.isolate
    assert giudica(att((1200, "ab"), (1202, "a"), (1240, "xb"), (1243, "x"))) is None        # b è in tutti e due
    assert giudica(att((1200, "ab"), (1202, "a"), (1215, "xy"), (1217, "x"))) is None        # anni vicini
    assert giudica(att((1200, "ab"), (1202, "a"), (1240, "xy"), (1243, "x")), anche_gruppi=False) is None


def test_un_documento_isolato_non_prova_nulla():
    assert giudica(att((1200, "ab"), (1202, "a"), (1240, "x"))) is None
    assert giudica(att((1200, "a"), (1202, "b"), (1240, "x"), (1243, "y"))) is None          # nulla tiene i gruppi
    gruppi, isolate = separati(att((1200, "a"), (1202, "a"), (1230, "z"), (1260, "x"), (1262, "x")))
    assert anni(gruppi) == [[1200, 1202], [1260, 1262]] and [x.da for x in isolate] == [1230]
