"""Esportazione della rete disegnata in Esplora (REQ-ESP-01, docs/esporta.md).

Si esporta ciò che si vede: la stessa rete, dalla cache o ricalcolata con gli stessi parametri, ridotta ai nodi e ai
legami che i filtri della vista lasciano sul disegno. Le misure restano quelle della rete intera, come nel pannello.
Se nel frattempo i dati sono cambiati l'impronta non è più la stessa: si dice, invece di dare un'altra rete.

I formati sono in ``rfm.esporta``. Quelli a più livelli si hanno solo con almeno un livello delle relazioni acceso.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import math

import networkx as nx

from apps.networks import explore, livelli
from apps.networks.models import NetworkRun
from apps.networks.services import grafo_da, intestazione, run_graph
from rfm import esporta
from rfm.errori import DatiNonValidi


class VistaCambiata(DatiNonValidi):
    """La rete calcolata ora non è più quella che si vede."""


def _numero(v, nome: str) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError) as exc:
        raise DatiNonValidi(f"«{nome}» vuole numeri") from exc
    if not math.isfinite(x):
        raise DatiNonValidi(f"«{nome}» vuole numeri")
    return x


def esporta_vista(dati, utente=None) -> tuple[bytes, str, str]:
    """La rete della vista nel formato chiesto: (contenuto, tipo MIME, nome del file)."""
    if not isinstance(dati, dict):
        raise DatiNonValidi("la richiesta vuole un oggetto con «formato» e «parametri»")
    formato = str(dati.get("formato") or "graphml")
    formati = {**esporta.FORMATI, **esporta.FORMATI_LIVELLI}
    if formato not in formati:
        raise DatiNonValidi(f"formato non previsto: {formato} (disponibili: {', '.join(formati)})")
    g = _salvata(dati["rete"]) if dati.get("rete") else _esplorata(dati.get("parametri") or {}, utente)
    if dati.get("impronta") and dati["impronta"] != g.graph["impronta"]:
        raise VistaCambiata("i dati sono cambiati da quando la rete è stata disegnata: ricaricare la pagina ed esportare di nuovo")
    ponte = dati.get("ponte")                            # anche vuoto: nessun nodo fa da ponte, la colonna resta
    if ponte is not None and not isinstance(ponte, dict):
        raise DatiNonValidi("«ponte» vuole un valore per nodo")
    g = _disegnata(g, dati.get("nodi"), _numero(dati.get("peso_minimo") or 0, "peso_minimo"))
    if ponte is not None:
        for n in g:
            g.nodes[n]["ponte"] = _numero(ponte.get(str(n), 0), "ponte")
    tipo, estensione = formati[formato]
    return esporta.scrivi(g, formato), tipo, f"msn-{g.graph['impronta'][:12]}-{formato}.{estensione}"


def _salvata(numero) -> nx.Graph:
    try:
        run = NetworkRun.objects.select_related("spec").get(pk=int(numero))
    except (TypeError, ValueError, NetworkRun.DoesNotExist) as exc:
        raise DatiNonValidi("rete salvata inesistente") from exc
    return run_graph(run)


def _esplorata(parametri, utente) -> nx.Graph:
    if not isinstance(parametri, dict):
        raise DatiNonValidi("«parametri» vuole i parametri di Esplora")
    r = explore.explore(parametri, utente)
    g = grafo_da(r["nodes"], r["edges"], r["measures"], **intestazione("Esplora", r["sha256"], r["params"]))
    if r.get("ridotta"):
        g.graph["ridotta"] = (f"i {r['ridotta']['nodi']} nodi più legati su {r['ridotta']['nodi_totali']}, "
                              f"{r['ridotta']['archi']} legami su {r['ridotta']['archi_totali']}")
    if r["livelli"]["accesi"]:
        _stratifica(g, r["livelli"], r["strati"])
    return g


def _stratifica(g: nx.Graph, stato: dict, strati: dict) -> None:
    """Rimette su ogni arco il peso di ciascun livello, prima dei pesi dati ai livelli."""
    from apps.factoids.multilivello import vocabolario
    if strati["totale"] > len(strati["archi"]):         # l'esplorazione ne descrive al più ELENCO_ARCHI
        raise DatiNonValidi(f"la rete ha più di {len(strati['archi'])} legami con relazioni: per esportarla scegliere "
                            "meno fonti, un periodo più breve o meno livelli")
    pesi = stato["pesi"]
    g.graph["livelli"] = [*stato["accesi"], *([livelli.COPRESENZA] if stato["copresenza"] else [])]
    g.graph["pesi_dei_livelli"] = "; ".join(f"{k}: {pesi.get(k, 1):g}" for k in g.graph["livelli"])
    if stato["relazioni"]:                              # livelli ristretti a un tipo e ai più specifici (REQ-MOD-05)
        g.graph["relazioni_dei_livelli"] = "; ".join(f"{k}: {t}" for k, t in stato["relazioni"].items())
    g.graph["livelli_dei_tipi"] = {k: t["livelli"] for k, t in vocabolario()[1].items()}
    for r in strati["archi"]:
        g[r["a"]][r["b"]].update({k: r[k] for k in ("strati", "tipi", "origini", "certezze", "validato")})
    pc = pesi.get(livelli.COPRESENZA, 1)
    for _, _, d in g.edges(data=True):
        if "strati" not in d:                            # sola co-presenza: il peso dell'arco è già moltiplicato
            d["strati"] = {livelli.COPRESENZA: d["weight"] if pc == 1 else round(d["weight"] / pc, 4)}


def _disegnata(g: nx.Graph, nodi, peso_minimo: float) -> nx.Graph:
    """La parte della rete che i filtri della vista lasciano sul disegno."""
    if nodi is None and peso_minimo <= 0:
        return g
    if nodi is not None:
        if not isinstance(nodi, list) or not all(isinstance(n, int) for n in nodi):
            raise DatiNonValidi("«nodi» vuole un elenco di numeri")
        fuori = set(nodi) - set(g)
        if fuori:
            raise DatiNonValidi(f"{len(fuori)} dei nodi chiesti non sono nella rete")
    tutti = (g.number_of_nodes(), g.number_of_edges())
    tenuti = set(g) if nodi is None else set(nodi)
    out = g.subgraph(tenuti).copy()
    out.remove_edges_from([(a, b) for a, b, w in out.edges(data="weight") if w < peso_minimo])
    out.graph["disegno"] = (f"{out.number_of_nodes()} nodi su {tutti[0]} e {out.number_of_edges()} legami su {tutti[1]}, "
                            f"peso minimo {peso_minimo:g}; le misure sono quelle della rete intera")
    return out
