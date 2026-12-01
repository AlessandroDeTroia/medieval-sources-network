"""Robustezza delle classifiche e modello nullo per reti di co-occorrenza."""
import random
from collections import Counter

import pytest

from rfm import plugins
from rfm.robustness import compare, curveball, kendall, null_model, projection, top_overlap


@pytest.mark.req("REQ-VAL-51", "REQ-RET-07")
def test_tau_di_kendall_su_classifiche_note():
    a = {"a": 4, "b": 3, "c": 2, "d": 1}
    assert kendall(a, a) == 1.0
    assert kendall(a, {k: -v for k, v in a.items()}) == -1.0
    assert kendall(a, {"a": 1, "b": 2}) is None                  # meno di tre nodi comuni
    assert kendall({"a": 1, "b": 1, "c": 1}, {"a": 1, "b": 2, "c": 3}) is None   # nessuna variazione


@pytest.mark.req("REQ-VAL-51")
def test_sovrapposizione_dei_primi_k():
    a = {"a": 5, "b": 4, "c": 3, "d": 2}
    assert top_overlap(a, {"a": 5, "b": 4, "c": 0, "d": 9}, k=2) == 0.5
    assert top_overlap(a, a, k=10) == 1.0
    assert top_overlap({}, a) is None


@pytest.mark.req("REQ-VAL-51", "REQ-RET-07")
def test_confronto_conta_nodi_comuni_persi_e_nuovi():
    base = {n: {"forza": v, "betweenness": v} for n, v in zip("abcd", [4, 3, 2, 1])}
    other = {n: {"forza": v, "betweenness": v} for n, v in zip("abce", [4, 3, 2, 1])}
    c = compare(base, other, k=3)
    assert (c["nodi_comuni"], c["nodi_persi"], c["nodi_nuovi"]) == (3, 1, 1)
    assert c["forza"] == {"tau": 1.0, "primi_3": 1.0}


@pytest.mark.req("REQ-RET-04")
def test_proiezione_pesa_le_unita_condivise():
    g = projection([["a", "b"], ["a", "b", "c"], ["d"]])
    assert g["a"]["b"]["weight"] == 2 and g["a"]["b"]["distanza"] == 0.5
    assert g["b"]["c"]["weight"] == 1 and "d" in g and g.degree("d") == 0


@pytest.mark.req("REQ-VAL-51")
def test_curveball_conserva_dimensioni_delle_unita_e_presenze():
    rng = random.Random(1)
    units = [["a", "b"], ["c", "d"], ["a", "c", "e"], ["b"], ["d", "e"], ["a"]]
    shuffled = curveball(units, rng, trades=200)
    assert [len(u) for u in shuffled] == [len(u) for u in units]
    assert Counter(n for u in shuffled for n in u) == Counter(n for u in units for n in u)
    assert all(len(set(u)) == len(u) for u in shuffled)           # resta binaria: nessun doppione
    assert shuffled != [sorted(u) for u in units]                 # ha davvero rimescolato
    assert curveball([["a"]], rng) == [["a"]]


@pytest.mark.req("REQ-VAL-51", "REQ-RET-06")
def test_modello_nullo_riproducibile_con_lo_stesso_seme():
    units = [["a", "b"], ["a", "b"], ["a", "b"], ["c", "d"], ["c", "d"], ["c", "d"], ["a", "c"], ["e"], ["b", "d"]]
    r1 = null_model(units, samples=30, seed=7)
    r2 = null_model(units, samples=30, seed=7)
    assert r1 == r2
    assert r1["campioni"] == 30 and r1["nodi"] == 5 and r1["unita"] == 9
    mod = r1["globali"]["modularita"]
    assert set(mod) == {"osservato", "media", "dev", "z", "p"}
    assert 1 / 31 <= mod["p"] <= 1
    assert set(r1["per_nodo"]["a"]) == {"grado", "betweenness"}


@pytest.mark.req("REQ-VAL-51")
def test_due_gruppi_separati_sono_piu_modulari_del_caso():
    gruppo1, gruppo2 = list("abcde"), list("fghij")
    units = [[x, y] for g in (gruppo1, gruppo2) for i, x in enumerate(g) for y in g[i + 1:]] * 2
    units += [["a", "f"]]
    r = null_model(units, samples=40, seed=3)
    mod = r["globali"]["modularita"]
    assert mod["osservato"] > mod["media"] and mod["z"] > 2 and mod["p"] < 0.05
    assert r["per_nodo"]["a"]["betweenness"]["osservato"] > r["per_nodo"]["b"]["betweenness"]["osservato"]


def test_statistica_costante_senza_z():
    r = null_model([["a", "b"]], samples=5)                       # una sola unità: nessuno scambio possibile
    assert r["globali"]["archi"]["z"] is None and r["globali"]["archi"]["dev"] == 0


@pytest.mark.req("REQ-NF-02", "REQ-ARR-04")
def test_plugin_di_misura_con_riferimenti():
    p = plugins.get("measure", "robustezza-e-modello-nullo")
    assert "Strona et al. 2014" in p.references and p.factory().null_model is null_model
