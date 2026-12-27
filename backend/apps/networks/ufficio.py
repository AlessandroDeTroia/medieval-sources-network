"""Presenze d'ufficio nelle reti di Esplora: chi sono, toglierle, e la rete con e senza (REQ-RET-13).

Le regole sono in ``rfm.ufficio``. Qui si leggono, per l'ambito, il periodo e la vista scelti, i documenti che nominano
ogni persona e i ruoli che ha negli atti (REQ-ARR-12), dalle sole fonti non narrative. Di norma la rete non cambia. Su
richiesta (``ufficio=senza``) queste persone escono da tutta la rete dell'ambito: co-presenza, relazioni, legami con i
luoghi. Chi è tolto è scritto per numero nei filtri della rete, quindi nell'impronta: una rete salvata si ricalcola
senza le stesse persone, anche se poi i ruoli letti cambiano. ``ufficio_tieni`` rimette quelle che lo studioso vuole
tenere, ``ufficio_togli`` aggiunge quelle che le regole non riconoscono; le persone scelte per la rete ego non si tolgono mai.

I ruoli contano anche quando nessuno li ha ancora rivisti: servono a riconoscere una funzione, non a creare legami.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import Counter, defaultdict

import networkx as nx

from apps.factoids.atti import partecipazioni
from apps.factoids.attributi import fattoidi
from apps.factoids.models import Mention, Provenance
from apps.networks.services import aoristic_weight, build_graph, collect_units, period_bounds
from apps.prosopography.models import Entity
from apps.sources.models import Document, Source
from rfm import ufficio as regole

SENZA = "senza"
#: persone tenute o tolte a mano che si possono scrivere nell'indirizzo
MAX_A_MANO = 200
#: il motivo di chi non è riconosciuto dalle regole ma tolto da chi guarda
A_MANO = "mano"
#: le prime per legami da confrontare, con e senza
PRIMI = 10
#: pivot × (nodi + archi) per la betweenness del confronto: oltre è una stima, e lo si dice
LAVORO = 600_000


def _documenti(versioni, p: dict) -> dict[int, int]:
    """I documenti delle fonti non narrative che contano nel periodo → la loro versione."""
    docs = Document.objects.filter(version__in=[v for v in versioni if v.source.kind != Source.Kind.NARRATIVA])
    periodo = period_bounds(p)
    if periodo is None:
        return dict(docs.values_list("pk", "version_id"))
    eredi = {}
    if p["date"] == "ereditate":
        from apps.sources.datazione import per_documento
        eredi = per_documento(docs)
    out = {}
    for pk, versione, da, a in docs.values_list("pk", "version_id", "date_not_before", "date_not_after"):
        if da is None and a is None and eredi.get(pk):
            da, a = eredi[pk].da, eredi[pk].a
        if aoristic_weight(da, a, periodo):
            out[pk] = versione
    return out


def _riconosci(versioni, p: dict) -> list[dict]:
    documenti = _documenti(versioni, p)
    if not documenti:
        return []
    vista, titoli = p["vista"], {v.pk: v.source.title for v in versioni}
    esclusi, canonico = vista.esclusi_comuni(), {}

    def scheda(e: int) -> int | None:
        if e not in canonico:
            c = vista.canonico(e)
            canonico[e] = None if vista.esclusa_id(e, c, esclusi) else c
        return canonico[e]

    in_uso = set(documenti.values())
    menzioni = Mention.objects.filter(segment__document__version__in=in_uso, entity__kind=Entity.Kind.PERSON).nelle_reti()
    if not p["inferenze"]:                                 # le stesse menzioni che fanno la rete
        menzioni = menzioni.exclude(provenance=Provenance.INFERENCE)
    citate: dict[int, set[int]] = defaultdict(set)         # documento → persone
    for e, d in menzioni.order_by().values_list("entity_id", "segment__document_id").distinct().iterator(chunk_size=20000):
        if d in documenti and (c := scheda(e)) is not None:
            citate[d].add(c)
    totali = Counter(documenti[d] for d in citate)
    nominata: dict[int, Counter] = defaultdict(Counter)    # persona → edizione → documenti
    for d, persone in citate.items():
        for c in persone:
            nominata[c][documenti[d]] += 1
    ruoli: dict[int, dict[int, set[str]]] = defaultdict(lambda: defaultdict(set))
    for e, d, ruolo in (partecipazioni().filter(event__document__version__in=in_uso, subject__kind=Entity.Kind.PERSON)
                        .values_list("subject_id", "event__document_id", "role")):
        if d in documenti and ruolo and (c := scheda(e)) in nominata:
            ruoli[c][d].add(ruolo)
    titoli_di: dict[int, dict[int, set[str]]] = defaultdict(lambda: defaultdict(set))
    for e, d, titolo in (fattoidi("titolo").filter(segment__document__version__in=in_uso, value__in=regole.TITOLI,
                                                   subject__kind=Entity.Kind.PERSON).nelle_reti()
                         .values_list("subject_id", "segment__document_id", "value")):
        if d in documenti and (c := scheda(e)) in nominata:
            titoli_di[c][d].add(titolo)
    trovate = {c: x for c, quanti in nominata.items() if (x := regole.riconosci(ruoli.get(c, {}), quanti, totali, titoli_di.get(c)))}
    nomi = dict(Entity.objects.filter(pk__in=trovate).values_list("pk", "label"))
    righe = [{"id": c, "label": nomi.get(c, str(c)), "segno": x.motivo, "ruolo": x.ruolo, "atti": x.atti, "con_ruolo": x.con_ruolo,
              "edizione": titoli.get(x.edizione, ""), "documenti": x.documenti, "su": x.su, "quota": round(x.quota, 3),
              "nominata": sum(nominata[c].values())} for c, x in trovate.items()]
    return sorted(righe, key=lambda r: (-r["nominata"], r["label"], r["id"]))


def presenze(versioni, p: dict) -> list[dict]:
    """Le presenze d'ufficio dell'ambito, le più nominate per prime. Dalla cache: non dipendono da ciò che si disegna."""
    from apps.networks.cache import memorizza
    chiave = {"versioni": sorted((v.pk, v.sha256) for v in versioni), "dal": p["dal"], "al": p["al"], "date": p["date"],
              "inferenze": p["inferenze"], "soglie": regole.SOGLIE,
              "vista": None if p["vista"].vuota else p["vista"].impronta()}
    return memorizza("ufficio", chiave, lambda: _riconosci(versioni, p), una_volta=30)[0]


def _stato(r: dict, p: dict) -> str:
    """Che cosa succede a questa persona quando il comando è acceso."""
    return "scelta" if r["id"] in p["persone"] else "tenuta" if r["id"] in p["ufficio_tieni"] else "tolta"


def elenco(versioni, p: dict) -> list[dict]:
    """Le presenze riconosciute e quelle aggiunte a mano, ognuna con ciò che le succede."""
    righe = presenze(versioni, p)
    note = {r["id"] for r in righe}
    mano = {p["vista"].canonico(i) for i in p["ufficio_togli"]} - note
    nomi = Entity.objects.filter(pk__in=mano, kind=Entity.Kind.PERSON).order_by("label", "pk").values_list("pk", "label")
    aggiunte = [{"id": i, "label": nome, "segno": A_MANO, "ruolo": "", "atti": 0, "con_ruolo": 0, "edizione": "",
                 "documenti": 0, "su": 0, "quota": 0.0, "nominata": 0} for i, nome in nomi] if mano else []
    return [{**r, "stato": _stato(r, p)} for r in [*righe, *aggiunte]]


def filtri(p: dict) -> dict:
    """Da mettere nei filtri della specifica di rete; vuoto se il comando è spento (impronte di prima invariate)."""
    if p["ufficio"] != SENZA:
        return {}
    from apps.networks.explore import latest_versions, scope_sources
    if "_ufficio" not in p:                                # chi calcola passa di qui più volte con gli stessi parametri
        p["_ufficio"] = elenco(latest_versions(scope_sources(p)), p)

    def numeri(stato: str, a_mano: bool = False) -> list[int]:
        return sorted(r["id"] for r in p["_ufficio"] if r["stato"] == stato and (not a_mano or r["segno"] == A_MANO))
    return {"ufficio": {"tolte": numeri("tolta"), "a_mano": numeri("tolta", True), "tenute": numeri("tenuta"),
                        "soglie": dict(regole.SOGLIE)}}


def riassunto(p: dict) -> dict:
    """Per Esplora: se il comando è acceso, chi è stato tolto, chi è rimasto e perché."""
    if p["ufficio"] != SENZA:
        return {"attivo": False, "persone": []}
    return {"attivo": True, "persone": p["_ufficio"]}


# ------------------------------------------------------------------ la rete con e senza
def _posti(valori: dict[int, float]) -> dict[int, int]:
    """Il posto di ognuno; a pari valore lo stesso posto."""
    out, posto, prima = {}, 0, None
    for i, n in enumerate(sorted(valori, key=lambda n: (-valori[n], n)), 1):
        if valori[n] != prima:
            posto, prima = i, valori[n]
        out[n] = posto
    return out


def _misura(g: nx.Graph) -> dict:
    n = g.number_of_nodes()
    if not n:
        return {"riepilogo": {"nodi": 0, "legami": 0, "senza_legami": 0, "densita": 0.0, "componenti": 0, "principale": 0},
                "grado": {}, "posto": {}, "ponte": {}, "stima": False}
    grado = dict(g.degree())
    pivot = min(n, max(24, LAVORO // (n + g.number_of_edges())))
    btw = nx.betweenness_centrality(g, k=None if pivot == n else pivot, seed=42, weight="distanza", normalized=True)
    componenti = [len(c) for c in nx.connected_components(g)]
    return {"riepilogo": {"nodi": n, "legami": g.number_of_edges(), "senza_legami": sum(1 for d in grado.values() if not d),
                          "densita": round(nx.density(g), 5), "componenti": sum(1 for c in componenti if c > 1),
                          "principale": max(componenti)},
            "grado": grado, "posto": _posti({k: v for k, v in grado.items() if v}),
            "ponte": _posti({k: round(v, 9) for k, v in btw.items() if v > 1e-9}), "stima": pivot < n}


def _confronta(p: dict, versioni, persone: list[dict]) -> dict | None:
    from apps.networks.explore import spec_for

    tolte = {r["id"] for r in persone if r["stato"] == "tolta"}
    if not tolte:
        return None

    def rete(comando: str) -> nx.Graph:
        spec = spec_for({**p, "ufficio": comando, "_ufficio": persone})
        return build_graph(spec, versioni, collect_units(versioni, spec.kinds, spec.unit, spec.include_inferred, spec.filters))
    grafi = rete(""), rete(SENZA)
    con, senza = map(_misura, grafi)
    nomi = {n: d["label"] for g in grafi for n, d in g.nodes(data=True)}

    def primi(m: dict) -> list[int]:
        return sorted(m["posto"], key=lambda n: (-m["grado"][n], n))[:PRIMI]
    prima, dopo = primi(con), primi(senza)

    def riga(n: int) -> dict:
        return {"id": n, "label": nomi[n], "tolta": n in tolte,
                "con": {"legami": con["grado"].get(n, 0), "posto": con["posto"].get(n), "ponte": con["ponte"].get(n)},
                "senza": None if n in tolte else {"legami": senza["grado"].get(n, 0), "posto": senza["posto"].get(n),
                                                  "ponte": senza["ponte"].get(n)}}
    # chi resta senza legami li aveva solo con chi è stato tolto
    soli = sum(1 for n, d in senza["grado"].items() if not d and con["grado"].get(n))
    return {"con": con["riepilogo"], "senza": senza["riepilogo"], "soli": soli, "stima": con["stima"] or senza["stima"],
            "persone": [riga(n) for n in prima], "entrano": [riga(n) for n in dopo if n not in prima]}


def confronto(query, utente=None) -> dict:
    """Chi sono le presenze d'ufficio dell'esplorazione e che cosa cambia senza di loro, acceso o spento il comando. La
    rete è quella intera, con i livelli accesi, prima di ridurla ai nodi più legati."""
    from apps.networks import explore as ex
    from apps.networks.cache import memorizza
    p = ex.parse(query, utente)
    versioni = ex.latest_versions(ex.scope_sources(p))
    if not versioni:
        raise ex.ScopeError("nessuna edizione importata nell'ambito scelto")
    persone = elenco(versioni, p)
    chiave = {k: v for k, v in ex._chiave(p, versioni).items() if k not in ("ufficio", "limite")}
    return {"persone": persone, "soglie": dict(regole.SOGLIE),
            "narrative": sum(v.source.kind == Source.Kind.NARRATIVA for v in versioni), "edizioni": len(versioni),
            "confronto": memorizza("ufficio-confronto", chiave, lambda: _confronta(p, versioni, persone), una_volta=60)[0]}
