"""Abbinamento di luoghi e gruppi: nomi ricondotti, identificativi, distanza, compagni e membri (REQ-ARR-31).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import pytest

from rfm.abbinamento_luoghi import Voce, confronta_nomi, descrivi, giudica, giudica_coppia, parole


def voce(i, tipo, etichetta, **k):
    return Voce(i, tipo, etichetta, **{"fonti": {f"f{i}"}, **k}).prepara(__import__("rfm.abbinamento", fromlist=["x"]).carica())


@pytest.mark.req("REQ-ARR-31")
@pytest.mark.parametrize("a, b", [("Lucerie", "Lucera"), ("Luceria", "Lucera"), ("Fogia", "Foggia"),
                                  ("Sancti Severi", "San Severo"), ("civitas Neapolis", "Neapolis"),
                                  ("castrum Lucerie", "Lucera"), ("Thelesie", "Telese")])
def test_stesso_nome_tra_latino_declinato_e_italiano(a, b):
    assert parole(a, tipo="place") == parole(b, tipo="place")


@pytest.mark.req("REQ-ARR-31")
def test_gruppi_parola_per_parola():
    assert confronta_nomi(voce(1, "group", "milites Lucerie"), voce(2, "group", "milites Fogie"))[0] is None
    assert confronta_nomi(voce(1, "group", "milites Lucerie"), voce(2, "group", "milites Luceriae"))[0] == "uguale"
    assert confronta_nomi(voce(1, "group", "fratres Predicatores"), voce(2, "group", "fratres Predicatorum"))[0] == "simile"
    # le parole generiche dei luoghi restano nei gruppi: «homines terre Bari» non è «Bari»
    assert parole("homines terre Bari") != parole("Bari", tipo="place")


@pytest.mark.req("REQ-ARR-31")
def test_distanza_identificativi_e_compagni():
    lucera = voce(1, "place", "Lucera", lat=41.505, lon=15.335)
    luceria = voce(2, "place", "Luceria", lat=41.51, lon=15.34)
    g = giudica_coppia(lucera, luceria)
    assert g.esito == "probabile" and g.probabilita > .9
    assert [c["campo"] for c in g.campi] == ["nome", "distanza"]
    # due Troia lontane: omonimi, non si propongono; con lo stesso identificativo sì
    troia, troade = voce(3, "place", "Troia", lat=41.36, lon=15.31), voce(4, "place", "Troia", lat=39.96, lon=26.24)
    assert giudica_coppia(troia, troade) is None
    # identificativi diversi dello stesso archivio: cose diverse anche con lo stesso nome
    assert giudica_coppia(voce(5, "place", "Troia", esterni={"geonames": {"1"}}),
                          voce(6, "place", "Troia", esterni={"geonames": {"2"}})) is None
    stesso = giudica_coppia(voce(7, "place", "Ascoli", esterni={"wikidata": {"Q1"}}),
                            voce(8, "place", "Esculum", esterni={"wikidata": {"Q1"}}))
    assert stesso.esito == "probabile" and stesso.probabilita > .99
    # il solo nome non basta per «probabile»
    solo_nome = giudica_coppia(voce(9, "place", "Melfi"), voce(10, "place", "Melfie"))
    assert solo_nome.esito == "possibile" and .6 < solo_nome.probabilita < .9
    con_compagni = giudica_coppia(voce(9, "group", "milites Melfie", compagni={1, 2}), voce(10, "group", "milites Melfie", compagni={1, 2, 3}))
    assert con_compagni.esito == "probabile"
    con_membri = giudica_coppia(voce(9, "group", "familiares regis", membri={7}), voce(10, "group", "familiares regis", membri={7}))
    assert con_membri.esito == "probabile" and "membri in comune comuni" in descrivi(con_membri)


@pytest.mark.req("REQ-ARR-31")
def test_stessa_fonte_pesa_contro_e_tipi_diversi_non_si_confrontano():
    a = voce(1, "place", "Bari", fonti={"x"})
    b = voce(2, "place", "Bari", fonti={"x"})
    assert giudica_coppia(a, b).probabilita < .6
    luogo, gruppo = voce(3, "place", "Bari"), voce(4, "group", "Bari")
    assert giudica([luogo, gruppo], soglia=.1) == []
    tre = [voce(5, "place", "Lucera", lat=41.5, lon=15.33), voce(6, "place", "Lucerie", lat=41.5, lon=15.34),
           voce(7, "place", "Lucera", lat=41.51, lon=15.33)]
    assert [(g.a.id, g.b.id) for g in giudica(tre, con={5})] in ([(5, 6), (5, 7)], [(5, 7), (5, 6)])


@pytest.mark.req("REQ-ARR-31")
def test_numeri_tali_e_quali_e_compagni_in_proporzione():
    assert parole("Luogo 2988") != parole("Luogo 2998")
    molto_citati = set(range(100, 200))
    a = voce(1, "place", "Bari", compagni=molto_citati | {1000, 1001})
    b = voce(2, "place", "Bari", compagni={1000, 1001, 7, 8, 9} | set(range(300, 400)))
    g = giudica_coppia(a, b)
    assert all(c["campo"] != "compagni" for c in g.campi) and g.esito == "possibile"   # 2 su 100: per caso
    c = voce(3, "place", "Bari", compagni={1000, 1001, 7})
    assert any(c_["campo"] == "compagni" and c_["livello"] == "molti" for c_ in giudica_coppia(b, c).campi)


@pytest.mark.req("REQ-NF-19")
def test_una_coppia_con_piu_parole_comuni_esce_una_volta_sola():
    from itertools import combinations

    from rfm import abbinamento, abbinamento_luoghi as al
    cfg = abbinamento.carica()
    nomi = ["Monte Sancti Angeli", "Mons Sancti Angeli", "Castrum Montis", "Sancti Angeli de Monte", "Troia", "Castrum Troie"]
    voci = [al.Voce(i, "place", n).prepara(cfg) for i, n in enumerate(nomi)]
    blocchi = list(al._blocchi(voci).values())
    attese = {(a.id, b.id) for m in blocchi for a, b in combinations(m, 2)}
    trovate = [(a.id, b.id) for a, b in al.candidate(voci)]
    assert len(trovate) == len(set(trovate)) == len(attese) and set(trovate) == attese
    assert sum(len(m) * (len(m) - 1) // 2 for m in blocchi) > len(attese)              # più blocchi in comune
    assert {frozenset(c) for c in al.candidate(voci, con=set())} == set()
