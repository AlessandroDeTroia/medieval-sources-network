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

from django.db.models import Count, Max, Min, Q

from apps.factoids.models import Mention, Provenance
from apps.networks.models import NetworkSpec
from apps.networks.ufficio import MAX_A_MANO, SENZA as SENZA_UFFICIO
from apps.networks.vita import MODI as MODI_VITA, riassunto as riassunto_vita, vite
from apps.prosopography.vista import Vista
from apps.networks.services import aoristic_weight, analyse, collect_units, period_bounds
from apps.prosopography.models import Entity
from apps.sources.models import Corpus, Document, GruppoFonti, Source, SourceVersion
from rfm.errori import DatiNonValidi

UNITS = ("sentence", "paragraph", "document")
SOURCE_KINDS = tuple(Source.Kind.values)          # documentaria, narrativa, epistolare
KINDS = ("person", "place", "group")
MAX_PERSONS = 500
MAX_PERSONS_EGO = 20                               # oltre, la rete ego smette di essere una rete «di qualcuno»
MAX_SEARCH = 15
LIMITE = 1500                                      # nodi mostrati per impostazione (REQ-NF-06)
LIMITI = (300, 5000)                               # scelta di chi esplora; 0 = tutti, solo fino a LIMITI[1]
PIVOT_ESPLORA = 24                                 # pivot delle stime nell'esplorazione: risposta in pochi secondi
SCOPE_KEYS = ("fonti", "portale", "raccolta", "tipo_fonte")


class ScopeError(DatiNonValidi):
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
    try:
        limite = int(query.get("limite") or LIMITE)
    except ValueError as exc:
        raise ScopeError("«limite» vuole un numero di nodi") from exc
    limite = LIMITI[1] if limite == 0 else max(LIMITI[0], min(limite, LIMITI[1]))
    tipo_fonte = (query.get("tipo_fonte") or "").strip()
    if tipo_fonte and tipo_fonte not in SOURCE_KINDS:
        raise ScopeError(f"tipo di fonte non previsto: {tipo_fonte}")
    vita = str(query.get("vita") or "").strip()
    if vita and vita not in MODI_VITA:
        raise ScopeError(f"«vita» vuole {' o '.join(MODI_VITA)}")
    ufficio = str(query.get("ufficio") or "").strip()
    if ufficio not in ("", SENZA_UFFICIO):
        raise ScopeError(f"«ufficio» vuole {SENZA_UFFICIO}")
    a_mano = {k: ints(k) for k in ("ufficio_tieni", "ufficio_togli")}
    if max(map(len, a_mano.values())) > MAX_A_MANO:
        raise ScopeError(f"al massimo {MAX_A_MANO} persone da tenere o da togliere a mano")
    from apps.networks import durata, livelli
    try:
        strati = livelli.leggi(query)               # livelli semantici accesi sopra la co-presenza (REQ-ANA-15)
        durate = durata.leggi(query)                # quanto dura un legame, per tipo (REQ-RET-10)
    except DatiNonValidi as exc:
        raise ScopeError(exc.messaggio) from exc
    if not strati["livelli"]:
        durate["legami"] = ""                       # la sola co-presenza è tutta di interazioni
    elif durate["legami"] == "potenziali":
        strati["copresenza"] = False                # essere citati insieme è un'interazione, non una parentela
        strati["pesi"].pop(livelli.COPRESENZA, None)
    return {
        "fonti": ints("fonti"), "portale": (query.get("portale") or "").strip(), "tipo_fonte": tipo_fonte,
        "raccolta": (query.get("raccolta") or "").strip(), "tipi": kinds, "unita": unit,
        "inferenze": str(query.get("inferenze", "")).lower() in ("1", "true", "sì", "si"),
        # date ereditate dalla fonte o dalla raccolta nel periodo (REQ-ARR-26): solo su richiesta
        "date": "ereditate" if str(query.get("date", "")) == "ereditate" else "proprie",
        # documenti concordanti contati come un atto solo (REQ-VAL-32), salvo chi li vuole separati
        "concordanze": "separate" if str(query.get("concordanze", "")) == "separate" else "unite",
        # solo chi poteva essere in vita, dalle date di Wikidata (REQ-ANA-35): «possibili» tiene chi non ha date
        "vita": vita,
        # senza chi compare negli atti per la sua funzione (REQ-RET-13), con le persone da tenere e da togliere a mano
        "ufficio": ufficio, **a_mano,
        "dal": year("dal"), "al": year("al"),
        # una persona resta un numero, come nelle reti salvate prima: stessa combinazione, stessa impronta
        "persona": (persone[0] if len(persone) == 1 else persone) or None, "raggio": radius,
        "persone": persone, "limite": limite, **strati, **durate,
        "vista": Vista.di_utente(utente) if str(query.get("vista", "")) == "personale" else Vista.comune(),
    }


def scope_sources(p: dict):
    qs = Source.objects.filter(attiva=True)                     # le disattivate non contano (REQ-AGG-09)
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
    """La versione in uso di ogni fonte: l'ultima importata, o quella fissata da un amministratore (REQ-AGG-08)."""
    from apps.sources.versioni import versioni_in_uso
    return versioni_in_uso(sources)


def spec_for(p: dict, name: str = "Esplorazione") -> NetworkSpec:
    filters = {k: p[k] for k in ("dal", "al", "persona") if p[k] is not None}
    if p["date"] == "ereditate" and (p["dal"] is not None or p["al"] is not None):
        filters["date"] = "ereditate"               # solo con un periodo e se richiesto: le impronte di prima restano
    if p["persone"]:
        filters["raggio"] = p["raggio"]
    if p["concordanze"] == "separate":
        filters["concordanze"] = "separate"         # solo se chiesto: le impronte di prima restano
    if p["vita"]:
        filters["vita"] = p["vita"]                 # solo se chiesto: le impronte di prima restano
    filters["ambito"] = {k: p[k] for k in SCOPE_KEYS if p[k]}       # nell'impronta: stessa rete, stesso ambito
    filters.update(p["vista"].filtri())                              # decisioni personali: nell'impronta anche loro
    from apps.networks import durata, livelli, ufficio
    filters.update(ufficio.filtri(p))                                # chi è tolto, per numero: nell'impronta anche lui
    filters.update(durata.filtri(p))                                 # quanto durano i legami, se il periodo li conta
    filters.update(livelli.filtri(p))                                # livelli accesi: vuoto con la sola co-presenza
    return NetworkSpec(name=name, unit=p["unita"], kinds=p["tipi"], include_inferred=p["inferenze"], filters=filters)


# ------------------------------------------------------------------ opzioni dell'ambito
def scope_options() -> dict:
    """Portali, edizioni e raccolte tra cui scegliere l'ambito."""
    sources = (Source.objects.filter(attiva=True)                 # le fonti disattivate non si propongono (REQ-AGG-09)
               .annotate(versioni=Count("versions")).filter(versioni__gt=0).order_by("portal", "title"))
    portals = defaultdict(list)
    for s in sources:
        portals[s.portal].append({"id": s.pk, "titolo": s.title, "tipo": s.kind, "gruppo": s.gruppo_id})
    gruppi = defaultdict(list)                                 # gruppi di fonti: si scelgono tutte insieme (REQ-UI-27)
    for s in sorted(sources, key=lambda s: (s.ordine_nel_gruppo or 0, s.title)):
        if s.gruppo_id:
            gruppi[s.gruppo_id].append(s.pk)
    kinds = dict(Source.Kind.choices)
    return {
        "tipi_fonte": [{"valore": k, "nome": kinds.get(k, k), "edizioni": n}
                       for k, n in sorted(Counter(s.kind for s in sources).items())],
        "portali": [{"nome": name, "edizioni": items} for name, items in sorted(portals.items())],
        "raccolte": [{"slug": c.slug, "nome": c.name, "edizioni": c.n}
                     for c in Corpus.objects.annotate(n=Count("sources", distinct=True, filter=Q(sources__attiva=True)))
                     .filter(n__gt=0).order_by("name")],
        "gruppi": [{"id": g.pk, "nome": g.nome, "edizioni": gruppi[g.pk]}
                   for g in GruppoFonti.objects.filter(pk__in=gruppi).order_by("nome")],
    }


# ------------------------------------------------------------------ filtri disponibili e linea del tempo
def timeline(documents) -> tuple[list[dict], dict]:
    """Documenti per anno con il peso aoristico: un atto datato a un intervallo si ripartisce tra gli anni.

    Accanto ai documenti con data propria, quelli che avrebbero solo una data ereditata dalla fonte o dalla
    raccolta (REQ-ARR-26), in una serie a parte: l'interfaccia li mostra distinti e non li somma.
    """
    from apps.sources.datazione import per_documento, riepilogo
    per_year: dict[int, float] = defaultdict(float)
    inherited: dict[int, float] = defaultdict(float)
    dated = undated = 0
    datazioni = per_documento(documents)
    for doc_id, d in datazioni.items():
        if d is None:
            undated += 1
            continue
        target = inherited if d.ereditata else per_year
        if d.ereditata:
            undated += 1
        else:
            dated += 1
        for y in range(d.da.year, d.a.year + 1):
            target[y] += aoristic_weight(d.da, d.a, (date(y, 1, 1), date(y, 12, 31)))
    anni = sorted(set(per_year) | set(inherited))
    series = [{"anno": y, "documenti": round(per_year.get(y, 0), 3), "ereditati": round(inherited.get(y, 0), 3)}
              for y in anni]
    return series, {"datati": dated, "non_datati": undated, "date_ereditate": riepilogo(datazioni.values())}


def _anni_serie(series: list[dict]) -> dict | None:
    anni = [x["anno"] for x in series if x["documenti"] or x["ereditati"]]
    return {"min": min(anni), "max": max(anni)} if anni else None


def facets(versions: list[SourceVersion], p: dict) -> dict:
    """Valori ammessi dai filtri dentro l'ambito: anni, persone, tipi di nodo."""
    docs = Document.objects.filter(version__in=versions)
    span = docs.aggregate(a=Min("date_not_before"), b=Max("date_not_after"), c=Min("date_not_after"), d=Max("date_not_before"))
    years = [d.year for d in (span["a"], span["b"], span["c"], span["d"]) if d]
    series, doc_counts = timeline(docs)
    mentions = Mention.objects.filter(segment__document__version__in=versions).nelle_reti()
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
        "anni_con_ereditate": _anni_serie(series),
        "documenti": {"totale": docs.count(), **doc_counts},
        "linea_del_tempo": series,
        "tipi": {r["entity__kind"]: r["n"] for r in kinds},
        "menzioni": {"totali": total, "inferite": inferred},
        "persone": sorted(({k: v for k, v in x.items() if k != "nomi"} for x in top), key=lambda x: x["label"]),
        "persone_totali": len(persons),
        "persone_con_date_di_vita": len(vite(p["vista"]).keys() & persons.keys()),
        "edizioni": [{"id": v.source_id, "titolo": v.source.title, "portale": v.source.portal,
                      "tipo": v.source.kind, "versione": v.pk, "etichetta": v.label} for v in versions],
    }


def _persone(counts: dict[int, int], vista: Vista) -> dict[int, dict]:
    """Menzioni per scheda canonica nella vista, con il nome canonico e le forme ricondotte.
    Si leggono solo numero e nome delle schede: con decine di migliaia di persone conta (REQ-NF-06)."""
    persons: dict[int, dict] = {}
    ids = list(counts)
    etichette: dict[int, str] = {}
    for i in range(0, len(ids), 20000):
        etichette.update(Entity.objects.filter(pk__in=ids[i:i + 20000]).values_list("pk", "label"))
    canonici = {pk: vista.canonico(pk) for pk in etichette}
    mancanti = set(canonici.values()) - set(etichette)
    nomi = {**etichette, **dict(Entity.objects.filter(pk__in=mancanti).values_list("pk", "label"))}
    esclusi = vista.esclusi_comuni()
    for pk, label in etichette.items():
        cid = canonici[pk]
        if vista.esclusa_id(pk, cid, esclusi):
            continue
        x = persons.setdefault(cid, {"id": cid, "label": nomi.get(cid, label), "menzioni": 0, "nomi": set()})
        x["menzioni"] += counts[pk]
        x["nomi"].add(label.casefold())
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
    """Menzioni per anno delle persone scelte (sommate), con il peso aoristico dei documenti.

    Le menzioni in documenti senza data propria entrano in una serie a parte con la data ereditata dalla fonte
    o dalla raccolta (REQ-ARR-26), da mostrare distinta.
    """
    if not p["persone"]:
        return []
    from apps.sources.datazione import per_documento
    ids = p["vista"].alias(p["persone"])
    per_year: dict[int, float] = defaultdict(float)
    inherited: dict[int, float] = defaultdict(float)
    mentions = Mention.objects.filter(segment__document__version__in=versions, entity_id__in=ids).nelle_reti()
    if not p["inferenze"]:
        mentions = mentions.exclude(provenance=Provenance.INFERENCE)
    rows = dict(mentions.values("segment__document").annotate(n=Count("pk")).values_list("segment__document", "n"))
    for doc_id, d in per_documento(ids=rows).items():
        if d is None:
            continue
        target = inherited if d.ereditata else per_year
        for y in range(d.da.year, d.a.year + 1):
            target[y] += rows[doc_id] * aoristic_weight(d.da, d.a, (date(y, 1, 1), date(y, 12, 31)))
    return [{"anno": y, "menzioni": round(per_year.get(y, 0), 3), "menzioni_ereditate": round(inherited.get(y, 0), 3)}
            for y in sorted(set(per_year) | set(inherited))]


# ------------------------------------------------------------------ esplorazione
def _chiave(p: dict, versions) -> dict:
    """Ciò che determina un'esplorazione: parametri, versioni in uso e decisioni della vista (REQ-NF-06)."""
    return {**{k: v for k, v in p.items() if k != "vista" and not k.startswith("_")}, "versioni": sorted((v.pk, v.sha256) for v in versions),
            "vista": None if p["vista"].vuota else p["vista"].impronta()}


def explore(query, utente=None) -> dict:
    """L'esplorazione, dalla cache se la stessa combinazione è già stata calcolata sugli stessi dati."""
    from apps.networks.cache import memorizza
    p = parse(query, utente)
    sources = scope_sources(p)
    versions = latest_versions(sources)
    if not versions:
        raise ScopeError("nessuna edizione importata nell'ambito scelto")
    risultato, in_cache = memorizza("rete", _chiave(p, versions), lambda: _explore(p, versions))
    return {**risultato, "dalla_cache": in_cache}


def _faccette(versions, p: dict) -> dict:
    """I filtri disponibili dipendono solo da ambito, menzioni inferite e vista: cambiando periodo o persone
    restano gli stessi e si leggono dalla cache."""
    from apps.networks.cache import memorizza
    chiave = {"versioni": sorted((v.pk, v.sha256) for v in versions), "inferenze": p["inferenze"],
              "vista": None if p["vista"].vuota else p["vista"].impronta()}
    return memorizza("faccette", chiave, lambda: facets(versions, p))[0]


def _livelli_disponibili(versions, p: dict, raccolta=None) -> list[dict]:
    """Quanti legami ha ogni livello nell'ambito (per accenderlo o dire perché resta spento), dalla cache: non
    dipendono da persone, raggio e limite."""
    from apps.networks import livelli
    from apps.networks.cache import memorizza
    spec = spec_for(p)
    chiave = {"versioni": sorted((v.pk, v.sha256) for v in versions), "tipi": p["tipi"], "inferenze": p["inferenze"],
              "dal": p["dal"], "al": p["al"], "ambito": bool(spec.filters.get("ambito")), "vita": p["vita"],
              "durate": p["durate"], "formato": 3,                  # 3: con la durata dei legami
              "ufficio": spec.filters.get("ufficio"),
              "vista": None if p["vista"].vuota else p["vista"].impronta()}

    def conta():
        r = raccolta or livelli.raccogli(versions, spec.kinds, spec.include_inferred, spec.filters, p["durate"])
        return livelli.disponibili(r, p["tipi"], [])
    righe = memorizza("livelli", chiave, conta)[0]
    return [{**x, "acceso": x["codice"] in p["livelli"]} for x in righe]


def _explore(p: dict, versions) -> dict:
    from apps.networks import durata, livelli, ufficio
    from apps.networks.luoghi import legami_luoghi
    spec = spec_for(p)
    u = collect_units(versions, spec.kinds, spec.unit, spec.include_inferred, spec.filters)
    grafo = r = None
    if p["livelli"]:
        from apps.networks.services import build_graph
        r = livelli.raccogli(versions, spec.kinds, spec.include_inferred, spec.filters)
        grafo = build_graph(spec, versions, u, relazioni=r)
    result = analyse(spec, versions, u, limite=p["limite"], pivot=PIVOT_ESPLORA, grafo=grafo)
    result["livelli"] = {
        "accesi": p["livelli"], "copresenza": p["copresenza"], "pesi": p["pesi"],
        "relazioni": {k: v["tipo"] for k, v in p["relazioni"].items()},
        "disponibili": _livelli_disponibili(versions, p, r),
        "avvertenze": result.get("strati", {}).pop("avvertenze", []),
    }
    result["durate"] = durata.riassunto(p, r.fuori_durata if r else Counter())
    in_rete = {n[0] for n in result["nodes"]}
    labels = dict(Entity.objects.filter(pk__in=p["persone"]).values_list("pk", "label"))
    persone = [{"id": i, "label": labels.get(i, str(i)), "nella_rete": i in in_rete} for i in p["persone"]]
    return {
        **result,
        "ambito": {k: p[k] for k in SCOPE_KEYS},
        "filtri": {k: p[k] for k in ("tipi", "unita", "inferenze", "dal", "al", "persona", "persone", "raggio", "date",
                                     "concordanze", "limite", "livelli", "copresenza", "pesi", "relazioni", "vita", "ufficio", "ufficio_tieni", "ufficio_togli")},
        "disponibili": _faccette(versions, p),
        "esclusi": {"documenti_non_datati": len(u.excluded["non_datati"]),
                    "documenti_fuori_periodo": len(u.excluded["fuori_periodo"]),
                    "periodo": period_bounds(spec.filters) is not None},
        "date": date_usate(u, p),
        "vita": riassunto_vita(u.vita, p["vista"], result["nodes"], set(u.counts) | in_rete),
        "ufficio": ufficio.riassunto(p),
        "persona": persone[0] if persone else None,      # la prima, per chi legge ancora un solo campo
        "persone": persone,
        "persona_nel_tempo": person_timeline(versions, p),
        "luoghi": places(versions, p),
        "legami_luoghi": legami_luoghi(versions, p),
        "vista": {"tipo": "comune" if p["vista"].vuota else "personale", "decisioni": p["vista"].numero(),
                  "impronta": None if p["vista"].vuota else p["vista"].impronta()},
    }


def date_usate(u, p: dict) -> dict:
    """Quanto dell'esplorazione poggia su date ereditate: documenti, quota del peso, origini (REQ-ARR-26)."""
    totale = sum(u.weight.get(k, 1) for k in u.units)
    ereditato = sum(u.weight.get(k, 1) for k in u.units if u.document.get(k) in u.ereditate)
    return {"modo": p["date"], "documenti_con_data_ereditata": len(u.ereditate),
            "origini": dict(Counter(u.ereditate.values())),
            "quota_peso_ereditato": round(ereditato / totale, 3) if totale else 0.0}


def search_persons(query, utente=None) -> list[dict]:
    """Persone dell'ambito il cui nome contiene il testo cercato, le più citate per prime."""
    text = str(query.get("q") or "").strip()
    if len(text) < 2:
        return []
    p = parse(query, utente)
    versions = latest_versions(scope_sources(p))
    mentions = Mention.objects.filter(segment__document__version__in=versions, entity__kind="person").nelle_reti()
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
