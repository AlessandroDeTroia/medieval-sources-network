"""Gerarchia dei tipi di relazione (REQ-MOD-05): forma dei dati, tipi compresi, conteggi e restrizioni.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import json

import pytest

from rfm import multilivello as mm
from rfm import relazioni, tipi_relazione

TIPI = {t["code"]: t for t in relazioni.carica()["tipi"]}
PADRI = tipi_relazione.padri(TIPI)
GERARCHIA = json.loads(tipi_relazione.CONFIG.read_text(encoding="utf-8"))


def legame(a, b, tipo, livelli=None):
    return mm.Legame(a=a, b=b, tipo=tipo, livelli=tuple(livelli or TIPI[tipo]["livelli"]), origine="fonte")


@pytest.mark.req("REQ-MOD-05")
def test_ogni_tipo_ha_un_posto_deciso_nella_gerarchia():
    propri = {t["code"] for t in json.loads(relazioni.CONFIG.read_text(encoding="utf-8"))["tipi"]}
    assert propri - set(GERARCHIA["padri"]) == set()             # anche chi sta da sé si scrive, con null
    generali = {t["code"] for t in GERARCHIA["generali"]}
    assert not generali & set(GERARCHIA["padri"])
    assert {p for p in GERARCHIA["padri"].values() if p} | {t["padre"] for t in GERARCHIA["generali"] if t["padre"]} <= generali


@pytest.mark.req("REQ-MOD-05")
def test_un_tipo_generale_sta_nei_livelli_di_tutti_quelli_che_comprende():
    for t in TIPI.values():
        if t["padre"]:
            padre = TIPI[t["padre"]]
            assert set(padre["livelli"]) <= set(t["livelli"]) and padre["oggetto"] == t["oggetto"], t["code"]
            assert t["code"] not in tipi_relazione.compresi(t["code"], {**PADRI, t["code"]: None}) - {t["code"]}
    assert len(relazioni.carica()["tipi"]) == len(TIPI)


@pytest.mark.req("REQ-MOD-05")
def test_tipi_compresi_a_ogni_profondita():
    assert tipi_relazione.compresi("consanguineo-di", PADRI) == {"consanguineo-di", "figlio-di", "fratello-di", "nipote-di"}
    parenti = tipi_relazione.compresi("parente-di", PADRI)
    assert {"figlio-di", "coniuge-di", "vedova-di", "affine-di", "unito-per-matrimonio"} <= parenti
    assert "erede-di" not in parenti                             # l'erede può non essere un parente
    assert tipi_relazione.compresi("figlio-di", PADRI) == {"figlio-di"}
    assert {"ufficio-in", "signore-di", "origine-da"} <= tipi_relazione.compresi("legato-al-luogo", PADRI)
    assert "origine-da" not in tipi_relazione.compresi("autorita-su", PADRI)
    assert tipi_relazione.compresi("a", {"a": "b", "b": "a"}) == {"a", "b"}      # un cerchio, scritto a mano, non blocca


@pytest.mark.req("REQ-MOD-05")
def test_un_generale_senza_tipi_sotto_non_si_mostra():
    solo = tipi_relazione.applica([{"code": "figlio-di"}, {"code": "mai-visto"}])
    assert [t["code"] for t in solo] == ["parente-di", "consanguineo-di", "figlio-di", "mai-visto"]
    assert solo[-1]["padre"] is None and solo[-1]["assegnabile"]


@pytest.mark.req("REQ-MOD-05")
def test_i_conteggi_di_un_generale_sono_coppie_distinte():
    coppie = {"figlio-di": {(1, 2), (1, 3)}, "nipote-di": {(1, 2)}, "coniuge-di": {(4, 5)}, "erede-di": {(1, 2)}}
    righe = tipi_relazione.albero(coppie, TIPI)
    assert [(r["codice"], r["profondita"], r["coppie"]) for r in righe] == [
        ("parente-di", 0, 3), ("consanguineo-di", 1, 2), ("figlio-di", 2, 2), ("nipote-di", 2, 1),
        ("unito-per-matrimonio", 1, 1), ("coniuge-di", 2, 1), ("erede-di", 0, 1)]
    assert tipi_relazione.albero({}, TIPI) == []


@pytest.mark.req("REQ-MOD-05")
def test_restringere_un_livello_non_tocca_gli_altri():
    figlio, erede = legame(1, 2, "figlio-di"), legame(3, 4, "erede-di")
    scelte = {"parentela": {"tipo": "parente-di", "compresi": sorted(tipi_relazione.compresi("parente-di", PADRI))}}
    a, b = tipi_relazione.restringi([figlio, erede], scelte)
    assert a is figlio and b.livelli == ("economico",)          # l'erede esce dalla parentela, resta nell'economico
    assert tipi_relazione.restringi([legame(1, 2, "coniuge-di")], {"parentela": {"tipo": "figlio-di", "compresi": ["figlio-di"]}}) == []
    assert tipi_relazione.restringi([figlio], None) == [figlio]


@pytest.mark.req("REQ-MOD-05", "REQ-ARR-19")
def test_le_deduzioni_usano_le_premesse_anche_se_il_loro_tipo_non_e_scelto():
    legami = [legame(1, 9, "figlio-di"), legame(2, 9, "figlio-di")]
    solo_fratelli = {"parentela": {"tipo": "fratello-di", "compresi": ["fratello-di"]}}
    v = mm.valuta(legami, ["parentela"], deduzioni=True, tipi=TIPI, relazioni=solo_fratelli)
    assert v.livelli[0]["legami"] == 1 and v.livelli[0]["tipi"] == {"fratello-di": 1} and v.deduzioni_totale == 1
    v = mm.valuta(legami, ["parentela"], deduzioni=True, tipi=TIPI)
    assert v.livelli[0]["gerarchia"][0] == {"codice": "parente-di", "etichetta": "parente di", "padre": None, "profondita": 0,
                                            "generale": True, "coppie": 3}
