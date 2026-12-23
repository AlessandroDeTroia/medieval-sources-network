"""Quale data vale quando gli archivi esterni non concordano (REQ-ARR-35).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest

from rfm.gerarchia import discordi, prevalenti

pytestmark = pytest.mark.req("REQ-ARR-35")
NS, WD = "norman-sicily", "wikidata"


def test_vale_il_primo_archivio_che_da_la_data_tipo_per_tipo():
    righe = [(WD, "nascita", 1230, 1230), (WD, "morte", 1266, 1266), (NS, "morte", 1265, 1265)]
    p = prevalenti(righe, [NS, WD])
    assert p == {"nascita": [righe[0]], "morte": [righe[2]]}
    assert prevalenti(righe, [WD, NS])["morte"] == [righe[1]]


def test_una_data_aperta_cede_a_chi_la_chiude_e_resta_se_nessuno_lo_fa():
    aperta, chiusa = (NS, "morte", 1267, None), (WD, "morte", 1268, 1268)
    assert prevalenti([aperta, chiusa], [NS, WD])["morte"] == [chiusa]
    assert prevalenti([aperta], [NS, WD])["morte"] == [aperta]
    assert prevalenti([(NS, "nascita", None, 1089), (WD, "nascita", 1080, 1080)], [NS, WD])["nascita"][0][0] == WD


def test_piu_date_dello_stesso_archivio_restano_e_chi_e_fuori_dall_ordine_viene_dopo():
    righe = [("altro", "morte", 1200, 1200), (WD, "morte", 1250, 1250), (WD, "morte", 1251, 1251), (NS, "morte", None, None)]
    assert prevalenti(righe, [NS, WD])["morte"] == righe[1:3]


def test_discordano_solo_le_date_senza_un_anno_in_comune():
    assert discordi([(NS, "nascita", 1227, 1237), (WD, "nascita", 1232, 1232)]) == set()
    assert discordi([(NS, "morte", 1267, None), (WD, "morte", 1268, 1268)]) == set()
    assert discordi([(NS, "morte", 1265, 1265), (WD, "morte", 1266, 1266), (WD, "nascita", 1232, 1232)]) == {"morte"}
