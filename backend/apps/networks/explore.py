"""Esplorazione: ambito, filtri che dipendono dall'ambito e calcolo al volo (REQ-ANA-09, 10, 11).

L'ambito è un insieme di edizioni (fonti), scelto per edizione, per portale di provenienza, per
raccolta o come intero portale; di ogni edizione si usa la versione più recente. I filtri disponibili
si ricavano dall'ambito: il periodo dagli anni coperti dai documenti datati, le persone e i tipi di
nodo da quelli presenti. Il periodo pesa le unità con il peso aoristico (Ratcliffe 2000); una o più
persone riducono la rete all'unione delle loro reti ego (Crossley et al. 2015). Le persone si cercano per
nome (``search_persons``): l'elenco completo dell'ambito può contare migliaia di nomi.

Il calcolo usa lo stesso codice delle reti salvate (``services.analyse``): salvare una combinazione
esplorata ne fa una rete riproducibile, con parametri, versioni e impronta.

Medieval Sources Network – opera di Alessandro De Troia
(alessandrodetroia@gmail.com, ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date

from django.db.models import Count, Max, Min

from apps.factoids.models import Mention, Provenance
from apps.networks.models import NetworkSpec
from apps.prosopography.vista import Vista
from apps.networks.services import aoristic_weight, analyse, collect_units, period_bounds, persone_dei_filtri
from apps.prosopography.models import Entity
from apps.sources.models import Corpus, Document, Source, SourceVersion

UNITS = ("sentence", "paragraph", "document")
SOURCE_KINDS = tuple(Source.Kind.values)          # documentaria, narrativa, epistolare
KINDS = ("person", "place", "group")
MAX_PERSONS = 500
MAX_PERSONS_EGO = 20                               # oltre, la rete ego smette di essere una rete «di qualcuno»
MAX_SEARCH = 15
SCOPE_KEYS = ("fonti", "portale", "raccolta", "tipo_fonte")


class ScopeError(ValueError):
    pass


# ------------------------------------------------------------------ parametri
def parse(query, utente=None) -> dict:
    """Parametri di esplorazione da una richiesta (query string o JSON).

    ``vista=personale`` applica le decisioni personali di chi ha fatto l'accesso (REQ-MOD-09); senza accesso,
    o senza decisioni, resta la vista comune.
    """
    def ints(name):
        raw = query.get(name)
        if raw in (None, "", []):
            return []
        items = raw if isinstance(raw, list) else str(raw).split(",")
        try:
            return sorted({int(x) for x in items if str(x).strip()})
        except ValueError as exc:
            raise ScopeError(f"«{name}» vuole numeri separati da virgole") from exc

    def year(name):
        raw = query.get(name)
        if raw in (None, ""):
            return None
        try:
            return int(raw)
        except ValueError as exc:
            raise ScopeError(f"«{name}» vuole un anno") from exc

    kinds = query.get("tipi") or "person"
    kinds = sorted(set(kinds if isinstance(kinds, list) else str(kinds).split(",")) & set(KINDS)) or ["person"]
    unit = query.get("unita") or "sentence"
    if unit not in UNITS:
        raise ScopeError(f"unità non prevista: {unit}")
    try:
        persone = ints("persona")
        radius = max(1, min(int(query.get("raggio") or 1), 2))
    except ValueError as exc:
        raise ScopeError("«persona» e «raggio» vogliono numeri") from exc
    if len(persone) > MAX_PERSONS_EGO:
        raise ScopeError(f"al massimo {MAX_PERSONS_EGO} persone nella rete ego")
    tipo_fonte = (query.get("tipo_fonte") or "").strip()
    if tipo_fonte and tipo_fonte not in SOURCE_KINDS:
        raise ScopeError(f"tipo di fonte non previsto: {tipo_fonte}")
    return {
        "fonti": ints("fonti"), "portale": (query.get("portale") or "").strip(), "tipo_fonte": tipo_fonte,
        "raccolta": (query.get("raccolta") or "").strip(), "tipi": kinds, "unita": unit,
        "inferenze": str(query.get("inferenze", "")).lower() in ("1", "true", "sì", "si"),
        "dal": year("dal"), "al": year("al"),
        # una persona resta un numero, come nelle reti salvate prima: stessa combinazione, stessa impronta
        "persona": (persone[0] if len(persone) == 1 else persone) or None, "raggio": radius,
        "persone": persone,
        "vista": Vista.di_utente(utente) if str(query.get("vista", "")) == "personale" else Vista.comune(),
    }


def scope_sources(p: dict):
    qs = Source.objects.all()
    if p["fonti"]:
        qs = qs.filter(pk__in=p["fonti"])
    if p["portale"]:
        qs = qs.filter(portal=p["portale"])
    if p["raccolta"]:
        qs = qs.filter(corpora__slug=p["raccolta"])
    if p["tipo_fonte"]:
        qs = qs.filter(kind=p["tipo_fonte"])
    return qs.distinct().order_by("title")


def latest_versions(sources) -> list[SourceVersion]:
    latest: dict[int, SourceVersion] = {}
    for v in SourceVersion.objects.filter(source__in=sources).order_by("source_id", "retrieved_at", "pk"):
        latest[v.source_id] = v
    return list(latest.values())


def spec_for(p: dict, name: str = "Esplorazione") -> NetworkSpec:
    filters = {k: p[k] for k in ("dal", "al", "persona") if p[k] is not None}
    if p["persone"]:
        filters["raggio"] = p["raggio"]
    filters["ambito"] = {k: p[k] for k in SCOPE_KEYS if p[k]}       # nell'impronta: stessa rete, stesso ambito
    filters.update(p["vista"].filtri())                              # decisioni personali: nell'impronta anche loro
    return NetworkSpec(name=name, unit=p["unita"], kinds=p["tipi"], include_inferred=p["inferenze"], filters=filters)


# ------------------------------------------------------------------ opzioni dell'ambito
def scope_options() -> dict:
    """Portali, edizioni e raccolte tra cui scegliere l'ambito."""
    sources = Source.objects.annotate(versioni=Count("versions")).filter(versioni__gt=0).order_by("portal", "title")
    portals = defaultdict(list)
    for s in sources:
        portals[s.portal].append({"id": s.pk, "titolo": s.title, "tipo": s.kind})
    kinds = dict(Source.Kind.choices)
    return {
        "tipi_fonte": [{"valore": k, "nome": kinds.get(k, k), "edizioni": n}
                       for k, n in sorted(Counter(s.kind for s in sources).items())],
        "portali": [{"nome": name, "edizioni": items} for name, items in sorted(portals.items())],
        "raccolte": [{"slug": c.slug, "nome": c.name, "edizioni": c.n}
                     for c in Corpus.objects.annotate(n=Count("sources", distinct=True)).filter(n__gt=0).order_by("name")],
    }


# ------------------------------------------------------------------ filtri disponibili e linea del tempo
def timeline(documents) -> tuple[list[dict], dict]:
    """Documenti per anno con il peso aoristico: un atto datato a un intervallo si ripartisce tra gli anni."""
    per_year: dict[int, float] = defaultdict(float)
    dated = undated = 0
    for nb, na in documents.values_list("date_not_before", "date_not_after"):
        if nb is None and na is None:
            undated += 1
            continue
        dated += 1
        a, b = nb or na, na or nb
        a, b = min(a, b), max(a, b)
        for y in range(a.year, b.year + 1):
            per_year[y] += aoristic_weight(a, b, (date(y, 1, 1), date(y, 12, 31)))
    series = [{"anno": y, "documenti": round(w, 3)} for y, w in sorted(per_year.items())]
    return series, {"datati": dated, "non_datati": undated}


def facets(versions: list[SourceVersion], p: dict) -> dict:
    """Valori ammessi dai filtri dentro l'ambito: anni, persone, tipi di nodo."""
    docs = Document.objects.filter(version__in=versions)
    span = docs.aggregate(a=Min("date_not_before"), b=Max("date_not_after"), c=Min("date_not_after"), d=Max("date_not_before"))
    years = [d.year for d in (span["a"], span["b"], span["c"], span["d"]) if d]
    series, doc_counts = timeline(docs)
    mentions = Mention.objects.filter(segment__document__version__in=versions)
    inferred = mentions.filter(provenance=Provenance.INFERENCE).count()
    total = mentions.count()
    if not p["inferenze"]:
        mentions = mentions.exclude(provenance=Provenance.INFERENCE)
    kinds = mentions.values("entity__kind").annotate(n=Count("pk")).order_by("entity__kind")
    rows = (mentions.filter(entity__kind="person").values("entity_id").annotate(n=Count("pk")))
    counts = {r["entity_id"]: r["n"] for r in rows}
    persons = _persone(counts, p["vista"])
    top = sorted(persons.values(), key=lambda x: (-x["menzioni"], x["label"]))[:MAX_PERSONS]
    return {
        "anni": {"min": min(years), "max": max(years)} if years else None,
        "documenti": {"totale": docs.count(), **doc_counts},
        "linea_del_tempo": series,
        "tipi": {r["entity__kind"]: r["n"] for r in kinds},
        "menzioni": {"totali": total, "inferite": inferred},
        "persone": sorted(({k: v for k, v in x.items() if k != "nomi"} for x in top), key=lambda x: x["label"]),
        "persone_totali": len(persons),
        "edizioni": [{"id": v.source_id, "titolo": v.source.title, "portale": v.source.portal,
                      "tipo": v.source.kind, "versione": v.pk, "etichetta": v.label} for v in versions],
    }


def _persone(counts: dict[int, int], vista: Vista) -> dict[int, dict]:
    """Menzioni per scheda canonica nella vista, con il nome canonico e le forme ricondotte."""
    persons: dict[int, dict] = {}
    entita = {e.pk: e for e in Entity.objects.filter(pk__in=counts)}
    canonici = {pk: vista.canonico(pk) for pk in entita}
    nomi = dict(Entity.objects.filter(pk__in=set(canonici.values())).values_list("pk", "label"))
    for pk, e in entita.items():
        cid = canonici[pk]
        if vista.esclusa(e, cid):
            continue
        x = persons.setdefault(cid, {"id": cid, "label": nomi.get(cid, e.label), "menzioni": 0, "nomi": set()})
        x["menzioni"] += counts[pk]
        x["nomi"].add(e.label.casefold())
    return persons


# ------------------------------------------------------------------ luoghi e persona nel tempo
def places(versions, p: dict) -> list[dict]:
    """Luoghi georiferiti nell'ambito e nel periodo; con una persona, solo quelli citati insieme a lei."""
    chosen = set(p["persone"])
    u = collect_units(versions, ["place", "person"] if chosen else ["place"], p["unita"], p["inferenze"],
                      spec_for(p).filters)
    weight: dict[int, float] = defaultdict(float)
    for key, members in u.units.items():
        if chosen and not chosen & members:
            continue
        for e in members:
            if u.kinds.get(e) == "place":
                weight[e] += u.weight.get(key, 1)
    coords = {e.pk: e for e in Entity.objects.filter(pk__in=weight, latitude__isnull=False, longitude__isnull=False)}
    return [{"id": e.pk, "label": e.label, "lat": e.latitude, "lon": e.longitude, "weight": round(weight[e.pk], 3)}
            for e in sorted(coords.values(), key=lambda x: -weight[x.pk])]


def person_timeline(versions, p: dict) -> list[dict]:
    """Menzioni per anno delle persone scelte (sommate), con il peso aoristico dei documenti."""
    if not p["persone"]:
        return []
    ids = p["vista"].alias(p["persone"])
    per_year: dict[int, float] = defaultdict(float)
    mentions = Mention.objects.filter(segment__document__version__in=versions, entity_id__in=ids)
    if not p["inferenze"]:
        mentions = mentions.exclude(provenance=Provenance.INFERENCE)
    rows = (mentions.values("segment__document").annotate(n=Count("pk"))
            .values_list("segment__document__date_not_before", "segment__document__date_not_after", "n"))
    for nb, na, n in rows:
        if nb is None and na is None:
            continue
        a, b = min(nb or na, na or nb), max(nb or na, na or nb)
        for y in range(a.year, b.year + 1):
            per_year[y] += n * aoristic_weight(a, b, (date(y, 1, 1), date(y, 12, 31)))
    return [{"anno": y, "menzioni": round(w, 3)} for y, w in sorted(per_year.items())]


# ------------------------------------------------------------------ esplorazione
def explore(query, utente=None) -> dict:
    p = parse(query, utente)
    sources = scope_sources(p)
    versions = latest_versions(sources)
    if not versions:
        raise ScopeError("nessuna edizione importata nell'ambito scelto")
    spec = spec_for(p)
    u = collect_units(versions, spec.kinds, spec.unit, spec.include_inferred, spec.filters)
    result = analyse(spec, versions, u)
    in_rete = {n[0] for n in result["nodes"]}
    labels = dict(Entity.objects.filter(pk__in=p["persone"]).values_list("pk", "label"))
    persone = [{"id": i, "label": labels.get(i, str(i)), "nella_rete": i in in_rete} for i in p["persone"]]
    return {
        **result,
        "ambito": {k: p[k] for k in SCOPE_KEYS},
        "filtri": {k: p[k] for k in ("tipi", "unita", "inferenze", "dal", "al", "persona", "persone", "raggio")},
        "disponibili": facets(versions, p),
        "esclusi": {"documenti_non_datati": len(u.excluded["non_datati"]),
                    "documenti_fuori_periodo": len(u.excluded["fuori_periodo"]),
                    "periodo": period_bounds(spec.filters) is not None},
        "persona": persone[0] if persone else None,      # la prima, per chi legge ancora un solo campo
        "persone": persone,
        "persona_nel_tempo": person_timeline(versions, p),
        "luoghi": places(versions, p),
        "vista": {"tipo": "comune" if p["vista"].vuota else "personale", "decisioni": p["vista"].numero(),
                  "impronta": None if p["vista"].vuota else p["vista"].impronta()},
    }


def search_persons(query, utente=None) -> list[dict]:
    """Persone dell'ambito il cui nome contiene il testo cercato, le più citate per prime."""
    text = str(query.get("q") or "").strip()
    if len(text) < 2:
        return []
    p = parse(query, utente)
    versions = latest_versions(scope_sources(p))
    mentions = Mention.objects.filter(segment__document__version__in=versions, entity__kind="person")
    if not p["inferenze"]:
        mentions = mentions.exclude(provenance=Provenance.INFERENCE)
    counts = dict(mentions.values("entity_id").annotate(n=Count("pk")).values_list("entity_id", "n"))
    persons = _persone(counts, p["vista"])
    needle = text.casefold()
    hits = [x for x in persons.values() if needle in x["label"].casefold() or any(needle in n for n in x["nomi"])]
    hits.sort(key=lambda x: (-x["menzioni"], x["label"]))
    return [{"id": x["id"], "label": x["label"], "menzioni": x["menzioni"]} for x in hits[:MAX_SEARCH]]


def save(query, name: str, utente=None) -> tuple[NetworkSpec, list[int]]:
    """Salva la combinazione esplorata come specifica di rete; il calcolo (in coda) la rende riproducibile.
    Con la vista personale, le decisioni usate restano scritte nei filtri della specifica."""
    p = parse(query, utente)
    versions = latest_versions(scope_sources(p))
    if not versions:
        raise ScopeError("nessuna edizione importata nell'ambito scelto")
    if not name.strip():
        raise ScopeError("dare un nome alla rete")
    spec = spec_for(p, name.strip()[:200])
    spec.save()
    return spec, [v.pk for v in versions]
