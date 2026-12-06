"""Peso aoristico del periodo e rete ego (REQ-ANA-05, REQ-ANA-10).

Riferimenti: Ratcliffe 2000 (assegnazione aoristica); Crossley et al. 2015 (reti ego).
"""
from datetime import date

import networkx as nx
import pytest

from apps.networks.services import aoristic_weight, ego_filter, period_bounds

pytestmark = pytest.mark.req("REQ-ANA-05", "REQ-ANA-10")


def anno(y):
    return date(y, 1, 1), date(y, 12, 31)


def test_periodo_assente_senza_anni():
    assert period_bounds({}) is None
    assert period_bounds(None) is None
    assert period_bounds({"persona": 3}) is None


def test_periodo_con_un_solo_estremo_e_invertito():
    assert period_bounds({"dal": 1250}) == (date(1250, 1, 1), date(9999, 12, 31))
    assert period_bounds({"al": 1266}) == (date(1, 1, 1), date(1266, 12, 31))
    assert period_bounds({"dal": 1270, "al": 1260}) == (date(1260, 1, 1), date(1270, 12, 31))


def test_documento_non_datato_restituisce_none():
    assert aoristic_weight(None, None, anno(1260)) is None


def test_datazione_tutta_nel_periodo_pesa_uno():
    assert aoristic_weight(date(1260, 3, 1), date(1260, 3, 31), anno(1260)) == 1


def test_datazione_fuori_periodo_pesa_zero():
    assert aoristic_weight(date(1250, 1, 1), date(1250, 12, 31), anno(1260)) == 0


def test_datazione_su_due_anni_si_ripartisce_per_giorni():
    w1269 = aoristic_weight(date(1269, 1, 1), date(1270, 12, 31), anno(1269))
    w1270 = aoristic_weight(date(1269, 1, 1), date(1270, 12, 31), anno(1270))
    assert w1269 == pytest.approx(365 / 730)
    assert w1269 + w1270 == pytest.approx(1)


def test_estremo_mancante_vale_come_data_puntuale():
    assert aoristic_weight(date(1266, 2, 26), None, anno(1266)) == 1
    assert aoristic_weight(None, date(1266, 2, 26), anno(1267)) == 0


def test_estremi_invertiti_non_danno_pesi_negativi():
    assert aoristic_weight(date(1270, 12, 31), date(1269, 1, 1), anno(1270)) == pytest.approx(0.5, abs=0.01)


def rete():
    g = nx.Graph(nodi=5)
    g.add_edges_from([(1, 2), (1, 3), (2, 3), (3, 4), (4, 5), (6, 7)])
    return g


def test_ego_comprende_i_legami_tra_gli_alter():
    ego = ego_filter(rete(), 1)
    assert set(ego) == {1, 2, 3}
    assert ego.has_edge(2, 3)                    # Crossley et al. 2015: la rete ego include i legami tra alter


def test_ego_a_raggio_due():
    assert set(ego_filter(rete(), 1, 2)) == {1, 2, 3, 4}


def test_ego_di_piu_persone_e_unione_con_i_legami_tra_le_cerchie():
    ego = ego_filter(rete(), [1, 5])
    assert set(ego) == {1, 2, 3, 4, 5}
    assert ego.has_edge(3, 4)                    # il legame che unisce le due cerchie
    assert set(ego_filter(rete(), [6, 99])) == {6, 7}      # chi manca dalla rete non conta
    assert set(ego_filter(rete(), "1")) == {1, 2, 3}       # come nelle reti salvate prima
    assert ego_filter(rete(), []).number_of_nodes() == 7


def test_raggio_limitato_tra_uno_e_due():
    assert set(ego_filter(rete(), 1, 9)) == {1, 2, 3, 4}
    assert set(ego_filter(rete(), 1, 0)) == {1, 2, 3}


def test_persona_assente_da_rete_vuota_e_senza_persona_la_rete_intera():
    assert ego_filter(rete(), 99).number_of_nodes() == 0
    g = rete()
    assert ego_filter(g, None) is g


def test_ego_conserva_gli_attributi_della_rete():
    assert ego_filter(rete(), 1).graph["nodi"] == 5
