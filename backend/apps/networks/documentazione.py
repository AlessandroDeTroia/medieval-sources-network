"""La documentazione accanto alla rete di Esplora (REQ-CMP-13, REQ-QUA-10).

Sullo stesso ambito, filtri e vista dell'esplorazione: per ogni periodo gli atti, i loro tipi, le persone per atto, i
fondi di provenienza e la durata, accanto alla rete di co-presenza di quel periodo; per l'insieme, quanto rete e persone
più legate dipendono dal fondo principale, con la stessa rete rifatta senza quel fondo. Le menzioni si leggono una volta
sola: i periodi si ottengono ripesando le stesse unità. Le regole sono in ``rfm.documentazione``.

Medieval Sources Network – opera di Alessandro De Troia
(alessandrodetroia@gmail.com, ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date

from apps.networks import explore as ex
from apps.networks.services import (
    Units, aoristic_weight, atti_concordanti, collect_units, ego_filter, graph_from_units, period_bounds)
from apps.networks.vita import filtro
from apps.sources.models import Document
from rfm import documentazione as regole

PRIMI = 10
MAX_PERIODI = 6


@dataclass
class Atto:
    tipo: str
    fondo: str
    da: date | None
    a: date | None
    quota: float                 # 1 diviso i documenti concordanti: un atto in due edizioni conta una volta


def leggi_confini(query) -> list[int]:
    raw = query.get("confini")
    try:
        confini = sorted({int(x) for x in str(raw or "").split(",") if x.strip()})
    except ValueError as exc:
        raise ex.ScopeError("«confini» vuole anni separati da virgole") from exc
    if len(confini) >= MAX_PERIODI:
        raise ex.ScopeError(f"al massimo {MAX_PERIODI} periodi")
    return confini


def _atti(versions, p: dict) -> tuple[dict[int, Atto], dict[str, str]]:
    """I documenti dell'ambito con tipo, fondo e data, e l'origine di ogni fondo."""
    titoli = {v.pk: v.source.title for v in versions}
    eredi = {}
    docs = Document.objects.filter(version__in=versions)
    if p["date"] == "ereditate":
        from apps.sources.datazione import per_documento
        eredi = per_documento(docs)
    atti, origini = {}, {}
    for pk, ver, tipo, da, a, trad in docs.values_list("pk", "version_id", "doc_type", "date_not_before", "date_not_after",
                                                       "attrs__tradizione").iterator(chunk_size=5000):
        fondo, origine = regole.fondo_di({"tradizione": trad}, titoli[ver])
        origini.setdefault(fondo, origine)
        if da is None and a is None and eredi.get(pk):
            da, a = eredi[pk].da, eredi[pk].a
        atti[pk] = Atto(tipo or "non indicato", fondo, da, a, 1.0)
    if p["concordanze"] != "separate":
        gruppi = defaultdict(list)
        for doc, capo in atti_concordanti(set(atti))[0].items():
            gruppi[capo].append(doc)
        for membri in gruppi.values():
            # un atto ha un fondo solo: quello di un'edizione che lo dichiara, se c'è
            noto = next((atti[d].fondo for d in sorted(membri) if origini[atti[d].fondo] != "edizione"), atti[min(membri)].fondo)
            for d in membri:
                atti[d].fondo, atti[d].quota = noto, 1 / len(membri)
    return atti, origini


def _ripesa(u: Units, pesi: dict[int, float]) -> Units:
    """Le stesse unità con il peso del loro documento; fuori quelle dei documenti che non pesano."""
    out = Units(labels=u.labels, kinds=u.kinds, atto=u.atto, concordanze=u.concordanze)
    for k, membri in u.units.items():
        doc = u.document[k]
        w = pesi.get(doc, 0)
        if w > 0:
            out.units[k], out.weight[k], out.document[k] = membri, w, doc
            for e in membri:
                out.counts[e] += 1
    return out


def _in_vita(u: Units, atti: dict[int, Atto], p: dict, limiti) -> Units:
    """Con «solo persone in vita» (REQ-ANA-35), le unità senza chi non poteva essere in vita negli anni del documento
    che cadono nei limiti: gli stessi della rete di Esplora, periodo per periodo."""
    vivi = filtro({"vita": p["vita"]}, p["vista"], limiti)
    if vivi is None:
        return u
    out = Units(labels=u.labels, kinds=u.kinds, atto=u.atto, concordanze=u.concordanze)
    for k, membri in u.units.items():
        doc = u.document[k]
        x = atti.get(doc)
        if x is None:
            continue
        restano = {e for e in membri if u.kinds.get(e) != "person" or vivi.ammette(e, x.da, x.a)}
        if restano:
            out.units[k], out.document[k] = restano, doc
    return out


def _rete(u: Units, p: dict):
    g = ego_filter(graph_from_units(u), p["persone"], p["raggio"])
    gradi = {n: d for n, d in g.degree() if d}
    primi = sorted(gradi, key=lambda n: (-gradi[n], n))
    return g, gradi, primi


def _quote(conteggio: dict[str, float], origini: dict[str, str]) -> list[dict]:
    totale = sum(conteggio.values())
    return [{"nome": k, "origine": origini[k], "atti": round(n, 2), "quota": round(n / totale, 3)}
            for k, n in sorted(conteggio.items(), key=lambda x: (-x[1], x[0]))]


def _legami_per_fondo(u: Units, g, atti: dict[int, Atto]) -> dict[int, Counter]:
    """Per ogni entità della rete, il peso dei suoi legami secondo il fondo degli atti che li attestano."""
    per_fondo: dict[int, Counter] = defaultdict(Counter)
    for k, membri in u.units.items():
        qui = [e for e in membri if e in g]
        if len(qui) < 2:
            continue
        a = atti[u.document[k]]
        for e in qui:
            per_fondo[e][a.fondo] += u.weight[k] * a.quota * (len(qui) - 1)
    return per_fondo


def _descrivi(atti: dict[int, Atto], pesi: dict[int, float], u: Units, p: dict, origini) -> tuple[dict, dict, tuple]:
    """La documentazione che pesa (``pesi``: documento → quota nel periodo) e la rete che ne viene; in più i
    legami di ognuno per fondo e la rete, per chi ne ha ancora bisogno."""
    tipi: Counter = Counter()
    fondi: Counter = Counter()
    totale = 0.0
    for d, w in pesi.items():
        q = w * atti[d].quota
        tipi[atti[d].tipo] += q
        fondi[atti[d].fondo] += q
        totale += q
    parziale = _ripesa(u, pesi)
    persone = defaultdict(set)
    for k, membri in parziale.units.items():
        persone[parziale.document[k]] |= {e for e in membri if u.kinds.get(e) == "person"}
    nominate = sum(len(x) * pesi[d] * atti[d].quota for d, x in persone.items())
    rete = g, gradi, primi = _rete(parziale, p)
    per_fondo = _legami_per_fondo(parziale, g, atti)
    legami = sum(per_fondo.values(), Counter())
    peso = sum(legami.values())
    quote = [{**f, "quota_legami": round(legami[f["nome"]] / peso, 3) if peso else 0.0} for f in _quote(fondi, origini)]
    voci = {"atti": round(totale, 2), "persone_per_atto": round(nominate / totale, 2) if totale else 0.0,
            "tipi": {k: round(n, 2) for k, n in tipi.most_common()}, "fondi": quote,
            "nodi": len(gradi), "legami": g.number_of_edges(),
            "primi": [{"id": n, "label": u.labels[n], "grado": gradi[n]} for n in primi[:PRIMI]]}
    return voci, per_fondo, rete


def _concentrazione(atti, pesi, u: Units, p: dict, origini, insieme: dict, per_fondo, rete: tuple) -> dict | None:
    """Quanto la rete viene dal fondo principale, da quale fondo viene ciascuna delle persone più legate, e la rete senza
    il fondo principale."""
    if not insieme["fondi"]:
        return None
    fondo = insieme["fondi"][0]
    g, gradi, primi = rete
    senza_g, senza_gradi, senza_primi = _rete(_ripesa(u, {d: w for d, w in pesi.items() if atti[d].fondo != fondo["nome"]}), p)
    posto = {n: i for i, n in enumerate(senza_primi, 1)}
    quota_legami = fondo["quota_legami"]
    persone = []
    for i, n in enumerate(primi[:PRIMI], 1):
        suo, peso = min(per_fondo[n].items(), key=lambda x: (-x[1], x[0]))
        q = peso / sum(per_fondo[n].values())
        persone.append({"id": n, "label": u.labels[n], "posto": i, "grado": gradi[n],
                        "fondo": {"nome": suo, "origine": origini[suo]}, "quota": round(q, 3),
                        "posto_senza": posto.get(n), "grado_senza": senza_gradi.get(n, 0),
                        "dipende": q >= regole.QUOTA_NIDO})
    return {"fondo": fondo, "fondi": len(insieme["fondi"]), "quota_legami": quota_legami,
            "nido": fondo["quota"] >= regole.QUOTA_NIDO or quota_legami >= regole.QUOTA_NIDO, "persone": persone,
            "senza": {"nodi": len(senza_gradi), "legami": senza_g.number_of_edges(),
                      "primi": [{"id": n, "label": u.labels[n], "grado": senza_gradi[n]} for n in senza_primi[:PRIMI]]}}


def calcola(p: dict, versions, confini: list[int]) -> dict:
    spec = ex.spec_for(p)
    atti, origini = _atti(versions, p)
    periodo = period_bounds(spec.filters)
    # le menzioni di tutto l'ambito, senza pesi: ogni periodo li ricalcola dalle date dei documenti
    filtri = {k: v for k, v in spec.filters.items() if k not in ("dal", "al", "date", "livelli", "vita", "durate")}
    tutte = collect_units(versions, spec.kinds, spec.unit, spec.include_inferred, filtri)
    u = _in_vita(tutte, atti, p, periodo)
    if p["persone"]:                                  # rete ego: contano gli atti che citano le persone scelte
        scelte = set(p["persone"])
        citano = {u.document[k] for k, m in u.units.items() if m & scelte}
        atti = {d: x for d, x in atti.items() if d in citano}

    def pesi(limiti) -> dict[int, float]:
        w = {d: aoristic_weight(x.da, x.a, limiti) for d, x in atti.items()}
        return {d: v for d, v in w.items() if v}
    tutti = pesi(periodo) if periodo else {d: 1.0 for d in atti}
    insieme, per_fondo, rete = _descrivi(atti, tutti, u, p, origini)
    datati = [atti[d] for d in tutti if atti[d].da or atti[d].a]
    periodi = []
    if datati:
        da = max(min((x.da or x.a).year for x in datati), periodo[0].year if periodo else 1)
        a = min(max((x.a or x.da).year for x in datati), periodo[1].year if periodo else 9999)
        # l'anno di mezzo della datazione, dentro il periodo scelto
        anni = [min(max(((x.da or x.a).year + (x.a or x.da).year) // 2, da), a) for x in datati]
        for x, y in regole.dividi(anni, da, a, confini):
            limiti = (date(x, 1, 1), date(y, 12, 31))
            periodi.append({"dal": x, "al": y, "anni": y - x + 1, **_descrivi(atti, pesi(limiti), _in_vita(tutte, atti, p, limiti), p, origini)[0]})
    return {
        "insieme": insieme, "periodi": periodi,
        "confronti": [regole.confronta(a, b) for a, b in zip(periodi, periodi[1:])],
        "concentrazione": _concentrazione(atti, tutti, u, p, origini, insieme, per_fondo, rete),
        "non_datati": sum(1 for x in atti.values() if x.da is None and x.a is None),
        "senza_archivio": round(sum(f["quota"] for f in insieme["fondi"] if f["origine"] == "edizione"), 3),
        "soglie": {"nido": regole.QUOTA_NIDO, "simile": regole.SOGLIA_SIMILE, "minimo_atti": regole.MINIMO_ATTI},
    }


def documentazione(query, utente=None) -> dict:
    """La documentazione dell'esplorazione, dalla cache se già calcolata. ``confini``: primi anni dei periodi."""
    from apps.networks.cache import memorizza
    p = ex.parse(query, utente)
    confini = leggi_confini(query)
    versions = ex.latest_versions(ex.scope_sources(p))
    if not versions:
        raise ex.ScopeError("nessuna edizione importata nell'ambito scelto")
    chiave = {**ex._chiave(p, versions), "confini": confini}
    return memorizza("documentazione", chiave, lambda: calcola(p, versions, confini), una_volta=30)[0]
