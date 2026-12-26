"""Il passo mostrato come prova di un legame fa leggere le due menzioni (REQ-CMP-10).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest

from apps.networks.livelli import estratto

RIEMPITIVO = "verba multa " * 60


def tratto(testo, nome, lato, da=0):
    i = testo.index(nome, da)
    return i, i + len(nome), lato


@pytest.mark.req("REQ-CMP-10")
def test_un_passo_corto_resta_intero():
    assert estratto("Galvanus et Manfredus", [(0, 8, 0), (12, 21, 1)]) == "Galvanus et Manfredus"


@pytest.mark.req("REQ-CMP-10")
def test_menzioni_vicine_in_fondo_a_un_passo_lungo():
    t = f"{RIEMPITIVO}Galvanus {RIEMPITIVO}Galvanus et Manfredus venerunt {RIEMPITIVO}"
    e = estratto(t, [tratto(t, "Galvanus", 0), tratto(t, "Galvanus", 0, len(RIEMPITIVO) + 9), tratto(t, "Manfredus", 1)])
    assert "Galvanus et Manfredus venerunt" in e and e.startswith("…") and e.endswith("…") and len(e) < 330
    assert set(e.strip("…").split()) <= set(t.split())                       # nessuna parola tagliata


@pytest.mark.req("REQ-CMP-10")
def test_menzioni_lontane_due_pezzi():
    t = f"Galvanus {RIEMPITIVO}Manfredus"
    e = estratto(t, [tratto(t, "Manfredus", 1), tratto(t, "Galvanus", 0)])
    assert e.startswith("Galvanus") and e.endswith("Manfredus") and " … " in e and len(e) < 330


@pytest.mark.req("REQ-CMP-10")
def test_una_sola_menzione_o_nessuna():
    t = f"{RIEMPITIVO}Galvanus"
    assert estratto(t, [tratto(t, "Galvanus", 0)]).endswith("Galvanus")
    assert estratto(t, []) == t[:300] + "…"
