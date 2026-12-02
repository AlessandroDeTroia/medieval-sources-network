"""Verifiche delle reti calcolate: robustezza delle misure e modello nullo (REQ-VAL-51).

Metodi e riferimenti in ``rfm/robustness.py``.

Medieval Sources Network – opera di Alessandro De Troia
(alessandrodetroia@gmail.com, ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from apps.networks.models import NetworkCheck, NetworkRun
from collections import defaultdict

from apps.networks.services import Units, collect_units, ego_filter, graph_from_units
from rfm.network import measures
from rfm.robustness import REFERENCES, compare, null_model

UNIT_LABEL = {"sentence": "frase", "paragraph": "paragrafo", "document": "documento"}
ALTERNATIVE = {"sentence": "paragraph", "paragraph": "sentence", "document": "paragraph"}
MAX_SECTIONS = 30          # oltre, togliere una sezione alla volta costa troppo: si toglie una fonte alla volta


def _params(run: NetworkRun) -> tuple[list[str], str, bool]:
    p = run.params
    return p.get("tipi") or ["person"], p.get("unita", "sentence"), bool(p.get("include_inferenze"))


def _collect(run: NetworkRun, versions, kinds, unit, inferred) -> Units:
    """Unità con gli stessi filtri della rete (periodo e persona con la sua rete ego)."""
    filters = run.params.get("filtri") or {}
    u = collect_units(versions, kinds, unit, inferred, filters)
    persona = filters.get("persona")
    if persona:                                         # solo le entità della rete ego
        ego = set(ego_filter(graph_from_units(u), int(persona), int(filters.get("raggio") or 1)).nodes)
        u.units = defaultdict(set, {k: m & ego for k, m in u.units.items() if m & ego})
        u.counts = defaultdict(int, {e: c for e, c in u.counts.items() if e in ego})
    return u


def _measures(u: Units) -> dict:
    g = graph_from_units(u)
    return measures(g) if g.number_of_edges() else {}


def robustness(run: NetworkRun, k: int = 10) -> NetworkCheck:
    """Ricalcola la rete cambiando una scelta alla volta e confronta le classifiche con quella di partenza."""
    versions = list(run.versions.select_related("source"))
    kinds, unit, inferred = _params(run)
    base = {int(n): m for n, m in run.measures.items()}
    variants = []

    other = _collect(run, versions, kinds, unit, not inferred)
    if sum(other.inferred.values()) or inferred:                 # esistono menzioni inferite da togliere o aggiungere
        variants.append({"variante": "senza le menzioni inferite" if inferred else "con le menzioni inferite",
                         **compare(base, _measures(other), k=k)})
    alt = ALTERNATIVE[unit]
    variants.append({"variante": f"unità {UNIT_LABEL[alt]} invece di {UNIT_LABEL[unit]}",
                     **compare(base, _measures(_collect(run, versions, kinds, alt, inferred)), k=k)})

    current = _collect(run, versions, kinds, unit, inferred)
    sources = sorted(set(current.source.values()))
    sections = sorted(set(current.section.values()))
    leave_one_out, removed = [], "sezione"
    if len(sources) > 1:                    # più fonti: si toglie una fonte alla volta (sbilanciamenti tra fonti)
        removed = "fonte"
        names = {v.pk: f"{v.source.title} {v.label}".strip() for v in versions}
        for vid in sources:
            leave_one_out.append({"sezione": names.get(vid, str(vid)),
                                  **compare(base, _measures(current.without_source(vid)), k=k)})
    elif 1 < len(sections) <= MAX_SECTIONS:
        for s in sections:
            leave_one_out.append({"sezione": s, **compare(base, _measures(current.without_section(s)), k=k)})
    worst = min(leave_one_out, key=lambda r: r["betweenness"]["tau"] if r["betweenness"]["tau"] is not None else 1,
                default=None)
    result = {"varianti": variants, "senza_una_sezione": leave_one_out, "tolta": removed,
              "sezioni": len(sections), "fonti": len(sources),
              "sezione_piu_influente": worst["sezione"] if worst else None,
              "primi_k": k, "riferimenti": REFERENCES[:2]}
    return NetworkCheck.objects.create(run=run, kind=NetworkCheck.Kind.ROBUSTNESS, params={"k": k}, result=result)


def null_check(run: NetworkRun, samples: int = 100, seed: int = 42) -> NetworkCheck:
    """Confronta la rete con reti casuali che conservano menzioni per persona e persone per unità."""
    kinds, unit, inferred = _params(run)
    u = _collect(run, list(run.versions.all()), kinds, unit, inferred)
    result = null_model(list(u.units.values()), samples=samples, seed=seed)
    return NetworkCheck.objects.create(run=run, kind=NetworkCheck.Kind.NULL_MODEL,
                                       params={"campioni": samples, "seme": seed}, result=result)


def verify(run: NetworkRun, samples: int = 100, seed: int = 42) -> list[NetworkCheck]:
    run.checks.all().delete()                                   # una verifica per tipo: la più recente
    return [robustness(run), null_check(run, samples, seed)]
