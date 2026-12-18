"""Esplora su larga scala: rete ridotta ai nodi più legati, misure stimate, cache invalidata dai dati (REQ-NF-06).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import networkx as nx
import pytest
from django.core.cache import cache

from apps.networks import cache as cache_esplora
from apps.networks import explore as ex
from apps.networks.services import riduci
from apps.prosopography.models import Entity
from rfm import network as rn
from tests.conftest import FIXTURES
from apps.sources.services import import_version


@pytest.fixture(autouse=True)
def cache_vuota():
    cache.clear()
    yield
    cache.clear()


def _grafo(n=60, seed=3):
    g = nx.connected_watts_strogatz_graph(n, 6, .2, seed=seed)
    for i, (a, b) in enumerate(g.edges):
        g[a][b]["weight"] = 1 + i % 4
        g[a][b]["distanza"] = 1 / g[a][b]["weight"]
    return g


@pytest.mark.req("REQ-NF-06")
def test_riduzione_ai_nodi_piu_legati_con_le_persone_scelte():
    g = _grafo()
    forza = dict(g.degree(weight="weight"))
    piu_debole = min(g, key=lambda n: (forza[n], -n))
    sub, info = riduci(g, 20, [piu_debole, 9999])
    assert sub.number_of_nodes() == 20 and piu_debole in sub
    attesi = sorted((n for n in g if n != piu_debole), key=lambda n: (-forza[n], n))[:19]
    assert set(attesi) <= set(sub)
    assert info["nodi_totali"] == 60 and info["archi_totali"] == g.number_of_edges() and info["limite"] == 20
    assert info["criterio"] == "forza" and info["forza_minima"] == min(forza[n] for n in attesi)
    assert riduci(g, 100) == (g, None) and riduci(g, 0) == (g, None)


@pytest.mark.req("REQ-NF-06")
def test_closeness_stimata_vicina_alla_esatta_e_pivot_adattivi():
    g = _grafo(200)
    g.add_edge(500, 501, weight=1, distanza=1)                   # una componente piccola: esatta
    g.add_node(600)                                              # un nodo isolato
    esatta = nx.closeness_centrality(g, distance="distanza")
    stimata = rn.closeness_stimata(g, 40, seed=1)
    assert stimata[600] == 0.0 and stimata[500] == pytest.approx(esatta[500])
    errori = [abs(stimata[v] - esatta[v]) / esatta[v] for v in range(200)]
    assert sum(errori) / len(errori) < .05                       # Eppstein e Wang 2004: errore piccolo con pochi pivot
    assert rn.pivot_per(g) == rn.PIVOTS
    grande = nx.Graph()
    grande.add_edges_from((i, i + 1) for i in range(400_000))
    assert rn.pivot_per(grande) == rn.MIN_PIVOTS
    m = rn.measures(g, pivot=30, rapida=True)
    assert g.graph["betweenness_pivot"] == 30 and g.graph["closeness_pivot"] == 30
    assert "clustering_medio" not in g.graph and set(m[0]) >= {"grado", "forza", "closeness", "comunita"}
    intera = g.copy()
    intera.graph.clear()
    rn.measures(intera)                                          # rete salvata, piccola: misure esatte
    assert "clustering_medio" in intera.graph and "closeness_pivot" not in intera.graph


@pytest.mark.req("REQ-NF-06")
def test_esplorazione_ridotta_e_in_cache(fonte, monkeypatch):
    import_version(fonte, FIXTURES / "textor_relazioni.xml")
    monkeypatch.setattr(ex, "LIMITI", (2, 5000))
    r = ex.explore({"limite": "2"})
    assert r["ridotta"]["nodi"] == 2 and r["ridotta"]["nodi_totali"] > 2 and r["dalla_cache"] is False
    assert len(r["nodes"]) == 2 and r["filtri"]["limite"] == 2
    assert ex.explore({"limite": "2"})["dalla_cache"] is True
    tutto = ex.explore({})
    assert tutto["ridotta"] is None and tutto["dalla_cache"] is False
    e = Entity.objects.filter(kind="person").first()                # i dati cambiano: la cache non vale più
    e.label += " "
    e.save()
    assert ex.explore({"limite": "2"})["dalla_cache"] is False
    with pytest.raises(ex.ScopeError, match="numero di nodi"):
        ex.parse({"limite": "molti"})
    assert ex.parse({"limite": "0"})["limite"] == 5000 and ex.parse({"limite": "1"})["limite"] == 2


@pytest.mark.req("REQ-NF-06")
def test_generazione_e_chiavi():
    g = cache_esplora.generazione()
    cache_esplora.invalida()
    assert cache_esplora.generazione() == g + 1
    cache.delete(cache_esplora.CHIAVE_GENERAZIONE)
    cache_esplora.invalida()                                       # chiave sparita: si riparte
    assert cache_esplora.generazione() == 2
    assert cache_esplora.chiave("rete", {"a": 1}) != cache_esplora.chiave("rete", {"a": 2})
    cache.delete(cache_esplora.CHIAVE_GENERAZIONE)
    assert cache_esplora.generazione() == 1


@pytest.mark.req("REQ-NF-06")
def test_scaldare_l_esplorazione(fonte):
    from apps.networks.tasks import scalda_esplorazione
    assert scalda_esplorazione() == {"esito": "nessuna edizione importata nell'ambito scelto"}
    import_version(fonte, FIXTURES / "textor_relazioni.xml")
    r = scalda_esplorazione()
    assert r["nodi"] > 0 and r["dalla_cache"] is False
    assert scalda_esplorazione()["dalla_cache"] is True


@pytest.mark.req("REQ-NF-06")
def test_risposte_compresse_quando_il_browser_le_accetta(fonte):
    import gzip
    import json

    from django.test import Client
    import_version(fonte, FIXTURES / "textor_relazioni.xml")
    c = Client(HTTP_HOST="localhost")
    chiara = c.get("/api/esplora/")
    compressa = c.get("/api/esplora/", HTTP_ACCEPT_ENCODING="gzip")
    assert "Content-Encoding" not in chiara
    assert compressa["Content-Encoding"] == "gzip" and "Accept-Encoding" in compressa["Vary"]
    dati = json.loads(gzip.decompress(compressa.content))
    assert dati["dalla_cache"] is True                             # la seconda richiesta viene dalla cache
    assert {**dati, "dalla_cache": False} == chiara.json()
