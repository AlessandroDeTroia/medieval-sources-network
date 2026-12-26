"""Livelli semantici sovrapposti nella rete di Esplora (REQ-ANA-15, REQ-ANA-17).

La rete di Esplora nasce dalla co-presenza nel testo (chi è citato con chi). Sopra si possono accendere i livelli
delle relazioni dichiarate (parentela, politico, feudale…, dal vocabolario comune): la rete diventa la somma dei
livelli accesi, una rete *multiplex* letta come rete aggregata (Kivelä et al. 2014, doi:10.1093/comnet/cnu016).
Il peso di un legame è la combinazione lineare dei pesi dei livelli:

    w(a, b) = Σ_l  p_l · w_l(a, b)

con ``w_copresenza`` il peso della co-presenza (unità di testo in comune, pesate col periodo) e, per gli altri
livelli, il numero delle attestazioni (passi o dati esterni) di relazioni di quel livello tra le due schede. I pesi
``p_l`` valgono 1 se non li si cambia (modalità avanzata). Su questa rete si calcolano le stesse misure di sempre,
quindi misure, comunità, «In evidenza» e dimensioni dei nodi seguono i livelli accesi.

Sommare livelli di natura diversa è una scelta, non un dato: la rete aggregata perde l'informazione su quale livello
regge un legame (sull'aggregazione delle reti multiplex: Kivelä et al. 2014; Battiston, Nicosia e Latora 2014,
doi:10.1103/PhysRevE.89.032804), e la co-presenza, molto più numerosa, può coprire le relazioni dichiarate. Per questo
ogni legame conserva il suo peso per livello, i tipi, le origini e la certezza, e il portale avverte quando la
co-presenza è accesa insieme ad altri livelli.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field

import networkx as nx

from apps.networks.durata import descrivi as descrivi_durata, impronta, interazioni, prolunga
from rfm import durata
from rfm import multilivello as mm
from rfm import tipi_relazione
from rfm.errori import DatiNonValidi

COPRESENZA = mm.COPRESENZA
PESO_MASSIMO = 10.0
#: il livello delle opposizioni: legami negativi, da non sommare agli altri (Rosé 2016, REQ-RET-15)
CONFLITTO = "conflitto"
OSTILI = ("Il livello «giudiziario e conflittuale» contiene opposizioni: sommate ad altri legami, nelle misure due nemici risultano "
          "vicini come due alleati. Per leggerle, accendi quel livello da solo.")
#: archi con relazioni descritti uno per uno nella risposta (colore, tipi, prove); oltre, si dice quanti sono
ELENCO_ARCHI = 20000
#: quanti passi in comune si restituiscono per un legame di co-presenza
PASSI = 20
#: quante durate diverse si restituiscono per un legame, al più
DURATE = 10
PASSO_MASSIMO = 300                       # caratteri di un passo mostrato come prova


class LivelliError(DatiNonValidi):
    pass


def etichette() -> dict[str, str]:
    """I livelli delle relazioni (senza la co-presenza), nell'ordine del vocabolario."""
    from apps.factoids.multilivello import vocabolario
    e, _ = vocabolario()
    return {k: v for k, v in e.items() if k != COPRESENZA}


def leggi(query) -> dict:
    """Livelli accesi, co-presenza e pesi da una richiesta: ``livelli=parentela,feudale``, ``copresenza=0``,
    ``pesi=copresenza:0.5,parentela:2``. Senza livelli la rete è quella della sola co-presenza, come prima."""
    noti = etichette()
    raw = query.get("livelli") or ""
    scelti = {x.strip() for x in (raw if isinstance(raw, list) else str(raw).split(",")) if x.strip()}
    ignoti = sorted(scelti - set(noti) - {COPRESENZA})
    if ignoti:
        raise LivelliError(f"livelli non previsti: {', '.join(ignoti)}")
    livelli = [k for k in noti if k in scelti]
    copresenza = not livelli or str(query.get("copresenza", "1")).lower() not in ("0", "false", "no")
    pesi: dict[str, float] = {}
    raw = query.get("pesi") or ""
    for voce in (raw if isinstance(raw, list) else str(raw).split(",")):
        if not voce.strip():
            continue
        k, _, v = voce.partition(":")
        k = k.strip()
        if k not in noti and k != COPRESENZA:
            raise LivelliError(f"peso per un livello non previsto: {k}")
        try:
            w = round(float(v), 2)
        except ValueError as exc:
            raise LivelliError("«pesi» vuole livello:numero, separati da virgole") from exc
        if not 0 < w <= PESO_MASSIMO:
            raise LivelliError(f"il peso di un livello va da più di 0 a {PESO_MASSIMO:g}")
        accesi = k in livelli or (k == COPRESENZA and copresenza)
        if livelli and accesi and w != 1:               # solo i pesi che contano: stessa rete, stessa chiave
            pesi[k] = w
    return {"livelli": livelli, "copresenza": copresenza, "pesi": dict(sorted(pesi.items())),
            "relazioni": _relazioni(query.get("relazioni") or "", noti, livelli)}


def _relazioni(raw, noti: dict[str, str], accesi: list[str]) -> dict[str, dict]:
    """Il tipo a cui si restringe un livello acceso (REQ-MOD-05): ``relazioni=parentela:consanguineo-di,luoghi:autorita-su``.

    Con il tipo scelto si tengono i tipi che comprende: la rete salvata dice da sé che cosa conta, anche se poi la
    gerarchia cambia."""
    from apps.factoids.multilivello import vocabolario
    _, tipi = vocabolario()
    out: dict[str, dict] = {}
    for voce in (raw if isinstance(raw, list) else str(raw).split(",")):
        if not voce.strip():
            continue
        k, _, tipo = (x.strip() for x in voce.partition(":"))
        if k not in noti:
            raise LivelliError(f"relazioni per un livello non previsto: {k}")
        if tipo not in tipi or k not in tipi[tipo]["livelli"]:
            raise LivelliError(f"tipo di relazione non previsto nel livello {k}: {tipo}")
        if k in accesi:                                 # solo i livelli accesi contano: stessa rete, stessa chiave
            out[k] = {"tipo": tipo, "compresi": sorted(tipi_relazione.compresi(tipo, tipi_relazione.padri(tipi)))}
    return dict(sorted(out.items()))


def filtri(p: dict) -> dict:
    """Da mettere nei filtri della specifica di rete; vuoto senza livelli (impronte di prima invariate)."""
    if not p.get("livelli"):
        return {}
    out = {"accesi": list(p["livelli"]), "copresenza": bool(p["copresenza"]), "pesi": dict(p["pesi"])}
    if p.get("relazioni"):                              # solo se chiesto: le impronte di prima restano
        out["relazioni"] = dict(p["relazioni"])
    if p.get("legami"):                                 # solo i rapporti attivi, o le sole parentele (REQ-RET-10)
        out["legami"] = p["legami"]
    return {"livelli": out}


# ------------------------------------------------------------------ raccolta
@dataclass
class Raccolta:
    legami: list[mm.Legame] = field(default_factory=list)
    tipo_scheda: dict[int, str] = field(default_factory=dict)
    fuori_livelli: Counter = field(default_factory=Counter)
    fuori_durata: Counter = field(default_factory=Counter)      # (motivo, tipo) → relazioni che il periodo esclude (REQ-RET-10)


def raccogli(versions, kinds: list[str], include_inferred: bool, filters: dict | None, durate: dict | None = None) -> Raccolta:
    """Le relazioni dichiarate nell'ambito di una specifica: stesse versioni, tipi di scheda, periodo e vista.

    La durata dei legami (REQ-RET-10) è quella dei filtri, o ``durate``. Con un periodo e senza durata, come nelle reti
    salvate prima, contano gli anni attestati; senza un periodo serve solo a dire da quando a quando vale un legame."""
    from apps.factoids import multilivello
    from apps.networks.services import period_bounds
    from apps.prosopography.vista import Vista
    from apps.networks.vita import filtro
    filters = filters or {}
    vista, periodo = Vista.da_filtri(filters), period_bounds(filters)
    durate = filters.get("durate") or durate or (None if periodo else {})
    r = Raccolta()
    r.legami, r.tipo_scheda = multilivello.dichiarate(
        versions, kinds or ["person"], include_inferred, periodo, vista, "accettati", bool(filters.get("ambito")),
        fuori_livelli=r.fuori_livelli, vivi=filtro(filters, vista, periodo), durate=durate, fuori_durata=r.fuori_durata)
    return r


def disponibili(r: Raccolta, kinds: list[str], accesi: list[str]) -> list[dict]:
    """Per ogni livello: quante coppie lega nell'ambito, in tutto e per tipo di relazione in gerarchia (REQ-MOD-05), e,
    se nessuna, perché il livello resta spento."""
    from apps.factoids.multilivello import vocabolario
    _, tipi = vocabolario()
    coppie: dict[str, set] = {k: set() for k in etichette()}
    per_tipo: dict[str, dict[str, set]] = {k: defaultdict(set) for k in coppie}
    for x in r.legami:
        for liv in x.livelli:
            if liv in coppie and x.a != x.b:
                coppie[liv].add((min(x.a, x.b), max(x.a, x.b)))
                per_tipo[liv][x.tipo].add((min(x.a, x.b), max(x.a, x.b)))
    out = []
    for k, nome in etichette().items():
        n = len(coppie[k])
        motivo = None
        if not n:
            del_livello = [t for t in tipi.values() if k in (t.get("livelli") or [])]
            if not del_livello:
                motivo = "Il vocabolario non ha ancora tipi di relazione per questo livello."
            elif "place" not in kinds and all(t.get("oggetto") == "luogo" for t in del_livello):
                motivo = "Lega persone e luoghi: si accende aggiungendo i luoghi ai nodi della rete."
            elif r.fuori_livelli.get(k):
                motivo = "Le relazioni di questo livello legano tipi di nodo che la rete non mostra."
            else:
                motivo = ("Nessuna relazione di questo livello nelle fonti scelte: il livello non le riguarda, o le "
                          "relazioni non sono ancora state raccolte o riviste.")
        out.append({"codice": k, "etichetta": nome, "coppie": n, "acceso": k in accesi, "motivo": motivo,
                    "tipi": tipi_relazione.albero(per_tipo[k], tipi)})
    return out


# ------------------------------------------------------------------ rete sovrapposta
def sovrapponi(g: nx.Graph, units, r: Raccolta, conf: dict) -> nx.Graph:
    """La rete dei livelli accesi: la co-presenza ``g`` (se accesa) più le relazioni, con i pesi combinati.

    Gli archi con relazioni tengono in ``strati`` il peso per livello (co-presenza compresa), tipi, origini, certezze e
    se almeno una relazione è dichiarata o convalidata; gli archi senza ``strati`` sono di sola co-presenza. La rete
    della co-presenza si modifica sul posto: con centinaia di migliaia di archi copiarla costerebbe secondi.
    Con la co-presenza spenta restano solo le schede legate da relazioni."""
    from apps.prosopography.models import Entity
    accesi = list(conf.get("accesi") or [])
    copresenza = bool(conf.get("copresenza", True))
    pesi = {k: float(v) for k, v in (conf.get("pesi") or {}).items()}
    pc = pesi.get(COPRESENZA, 1.0)
    rel: dict[tuple[int, int], dict] = {}
    solo = conf.get("legami") or ""
    anni: set[tuple] = set()
    for x in tipi_relazione.restringi(r.legami, conf.get("relazioni")):
        livelli = [liv for liv in x.livelli if liv in accesi]
        if x.a == x.b or not livelli or not durata.scegli([x.tipo], solo):
            continue
        k = (min(x.a, x.b), max(x.a, x.b))
        d = rel.setdefault(k, {"strati": {}, "tipi": set(), "origini": Counter(), "certezze": set(), "validato": False, "durate": []})
        for liv in livelli:
            d["strati"][liv] = d["strati"].get(liv, 0) + x.peso
        d["tipi"].add(x.tipo)
        d["origini"][x.origine] += 1
        d["certezze"].add(x.certezza)
        d["validato"] = d["validato"] or x.validato
        if x.durata is not None:
            anni.add((x.tipo, x.a, x.b, x.durata.primo, x.durata.fino))
            voce = descrivi_durata(x.tipo, x.durata)
            if voce not in d["durate"]:
                d["durate"].append(voce)
    out = g if copresenza else nx.Graph(**g.graph)
    for (a, b), d in rel.items():
        strati = {k: _arrotonda(v) for k, v in d["strati"].items()}
        if out.has_edge(a, b):
            strati[COPRESENZA] = out[a][b]["weight"]           # il peso del testo, prima di pesarlo
        w = _arrotonda(sum(pesi.get(liv, 1.0) * v for liv, v in strati.items()))
        out.add_edge(a, b, weight=w, distanza=1.0 / w, strati=dict(sorted(strati.items())), tipi=sorted(d["tipi"]),
                     origini=dict(sorted(d["origini"].items())), certezze=[c for c in mm.CERTEZZE if c in d["certezze"]],
                     validato=d["validato"], durate=d["durate"],
                     potenziale=COPRESENZA not in strati and all(durata.potenziale(t) for t in d["tipi"]))
    if anni:
        out.graph["anni_dei_legami"] = impronta(anni)
    if copresenza and pc != 1:                                  # gli archi di sola co-presenza, col loro peso
        for _, _, d in out.edges(data=True):
            if "strati" not in d:
                d["weight"] = _arrotonda(d["weight"] * pc)
                d["distanza"] = 1.0 / d["weight"]
    nuovi = [n for n in out if "label" not in out.nodes[n]]
    if nuovi:
        nomi = {}
        for i in range(0, len(nuovi), 20000):
            nomi.update(Entity.objects.filter(pk__in=nuovi[i:i + 20000]).values_list("pk", "label"))
        for n in nuovi:
            out.nodes[n].update(label=nomi.get(n, str(n)), tipo=r.tipo_scheda.get(n, units.kinds.get(n, "person")),
                                menzioni=units.counts.get(n, 0), menzioni_inferite=units.inferred.get(n, 0))
    return out


def _arrotonda(w: float):
    w = round(w, 4)
    return int(w) if float(w).is_integer() else w


def archi(g: nx.Graph) -> tuple[list[dict], int]:
    """Gli archi con almeno una relazione, descritti per livello (al più ``ELENCO_ARCHI``), e quanti sono in tutto."""
    righe = []
    for a, b, d in g.edges(data=True):
        s = d.get("strati")
        if not s:                                       # sola co-presenza
            continue
        righe.append({"a": min(a, b), "b": max(a, b), "strati": dict(s), "tipi": d.get("tipi", []),
                      "origini": d.get("origini", {}), "certezze": d.get("certezze", []),
                      "validato": bool(d.get("validato")), "potenziale": bool(d.get("potenziale")),
                      "durate": sorted(d.get("durate", []), key=lambda x: (x["tipo"], x["da"] or x["fino"], x["fino"]))[:DURATE]})
    righe.sort(key=lambda r: (r["a"], r["b"]))
    return righe[:ELENCO_ARCHI], len(righe)


def avvertenze(g: nx.Graph, conf: dict, nomi: dict[str, str]) -> list[str]:
    """Quando la co-presenza è accesa insieme ad altri livelli, quanto pesa sugli altri nella rete mostrata; e quando un livello di
    opposizioni è sommato ad altri."""
    accesi = list(conf.get("accesi") or [])
    ostili = []
    if CONFLITTO in accesi and (len(accesi) > 1 or conf.get("copresenza", True)):
        ostili = [OSTILI]
    if not accesi or not conf.get("copresenza", True):
        return ostili
    solo_testo = con_relazioni = 0
    peso_testo = peso_relazioni = 0.0
    pesi = conf.get("pesi") or {}
    for _, _, d in g.edges(data=True):
        s = d.get("strati")
        if not s:                                       # sola co-presenza: il peso è già quello pesato
            solo_testo += 1
            peso_testo += d["weight"]
            continue
        con_relazioni += 1
        peso_testo += pesi.get(COPRESENZA, 1.0) * s.get(COPRESENZA, 0)
        peso_relazioni += sum(pesi.get(k, 1.0) * v for k, v in s.items() if k != COPRESENZA)
    elenco = ", ".join(f"«{nomi.get(k, k)}»" for k in accesi)
    def n(x: int) -> str:
        return f"{x:,}".replace(",", ".")                 # come si scrivono i numeri in italiano

    testo = (f"La co-presenza è accesa insieme a {elenco}: {n(solo_testo)} legami vengono solo dal testo, {n(con_relazioni)} "
             "hanno relazioni dichiarate. Sommata alle relazioni, la co-presenza può nascondere la loro struttura")
    if peso_testo + peso_relazioni:
        quota = round(100 * peso_testo / (peso_testo + peso_relazioni))
        quota = "più del 99" if quota == 100 and peso_relazioni else str(quota)
        testo += f" (qui porta {'il ' if quota[0].isdigit() else ''}{quota}% del peso)"
    return [testo + ": per leggere le relazioni da sole spegni la co-presenza, o abbassane il peso nella modalità "
                    "avanzata.", *ostili]


# ------------------------------------------------------------------ prove di un legame (REQ-ANA-17)
def estratto(testo: str, tratti: list[tuple[int, int, int]], massimo: int = PASSO_MASSIMO) -> str:
    """Il passo, accorciato se è lungo in modo che si leggano le due menzioni che lo rendono una prova (REQ-CMP-10).

    ``tratti``: inizio, fine e lato (0 o 1) delle menzioni. Si tengono le due di lato diverso più vicine tra loro; se
    sono troppo lontane per stare in un pezzo solo, un pezzo attorno a ognuna."""
    if len(testo) <= massimo:
        return testo
    x, y = ([t for t in tratti if t[2] == lato and 0 <= t[0] < t[1] <= len(testo)] for lato in (0, 1))
    if x and y:
        prima, dopo = sorted(min(((i, j) for i in x for j in y), key=lambda c: (abs(c[0][0] - c[1][0]), c[0][0])))
    elif x or y:
        prima = dopo = min(x or y)
    else:
        return testo[:massimo] + "…"

    def pezzo(da: int, a: int, largo: int) -> tuple[int, int]:
        margine = max(0, largo - (a - da)) // 2
        da, a = max(0, da - margine), min(len(testo), a + margine)
        while 0 < da < len(testo) and not testo[da - 1].isspace():      # parole intere
            da -= 1
        while a < len(testo) and not testo[a].isspace():
            a += 1
        return da, a
    fine = max(prima[1], dopo[1])
    pezzi = [pezzo(prima[0], fine, massimo)] if fine - prima[0] <= massimo else \
        [pezzo(prima[0], prima[1], massimo // 2), pezzo(dopo[0], dopo[1], massimo // 2)]
    out = " … ".join(testo[da:a].strip() for da, a in pezzi)
    return ("…" if pezzi[0][0] else "") + out + ("…" if pezzi[-1][1] < len(testo) else "")


def passi_insieme(query, utente=None) -> dict:
    """I passi in cui due schede sono citate nella stessa unità (frase, paragrafo, documento), nell'ambito e nel
    periodo di Esplora: le prove di un legame di co-presenza. Le schede si leggono con i loro alias nella vista."""
    from apps.factoids.models import Mention, Provenance
    from apps.networks import explore
    from apps.networks.services import aoristic_weight, period_bounds
    from apps.prosopography.models import Entity
    from apps.sources.models import Segment
    try:
        a, b = int(query.get("a")), int(query.get("b"))
    except (TypeError, ValueError) as exc:
        raise explore.ScopeError("«a» e «b» vogliono il numero di due schede") from exc
    p = explore.parse(query, utente)
    versions = explore.latest_versions(explore.scope_sources(p))
    vista = p["vista"]
    lato = {e: 0 for e in vista.alias({a})}
    lato.update({e: 1 for e in vista.alias({b})})
    qs = Mention.objects.filter(segment__document__version__in=versions, entity_id__in=list(lato)).nelle_reti()
    if not p["inferenze"]:
        qs = qs.exclude(provenance=Provenance.INFERENCE)
    periodo = period_bounds({k: p[k] for k in ("dal", "al") if p[k] is not None})
    eredi = None
    if periodo and p["date"] == "ereditate":
        from apps.sources.datazione import per_documento
        from apps.sources.models import Document
        eredi = per_documento(Document.objects.filter(version__in=versions))
    pesi: dict[int, float | None] = {}
    quante = interazioni(explore.spec_for(p).filters)             # la co-presenza dura quanto nella rete (REQ-RET-10)
    largo = durata.allarga(periodo, quante)
    from apps.networks.vita import filtro
    vivi = filtro({"vita": p["vita"]}, vista, periodo)            # le stesse menzioni che conta la rete (REQ-ANA-35)
    persone = set(Entity.objects.filter(pk__in={a, b}, kind="person").values_list("pk", flat=True)) if vivi else set()
    unita: dict[str, list[set]] = {}
    primo: dict[str, int] = {}
    for ent, seg, par, doc, dnb, dna in qs.values_list("entity_id", "segment_id", "segment__paragraph",
                                                         "segment__document_id", "segment__document__date_not_before",
                                                         "segment__document__date_not_after").iterator(chunk_size=5000):
        if periodo:
            if doc not in pesi:
                pesi[doc] = aoristic_weight(dnb, dna, largo)
                d = eredi.get(doc) if eredi is not None and pesi[doc] is None else None
                if d is not None:
                    pesi[doc] = aoristic_weight(d.da, d.a, largo)
            if not pesi[doc]:
                continue
        chi = (a, b)[lato[ent]]
        if vivi and chi in persone:
            d = eredi.get(doc) if eredi is not None and dnb is None and dna is None else None
            da, al = (d.da, d.a) if d is not None else (dnb, dna)
            if not vivi.ammette(chi, da, prolunga(al or da, quante)):
                continue
        k = f"d{doc}" if p["unita"] == "document" else str(seg) if p["unita"] == "sentence" else f"{doc}|{par}"
        unita.setdefault(k, [set(), set()])[lato[ent]].add(seg)
        primo[k] = min(primo.get(k, seg), seg)
    comuni = sorted((k for k, (x, y) in unita.items() if x and y), key=lambda k: primo[k])
    segmenti = [min(unita[k][0] | unita[k][1]) for k in comuni[:PASSI]]
    righe = {s.pk: s for s in Segment.objects.filter(pk__in=segmenti).select_related("document__version__source")}
    tratti: dict[int, list[tuple[int, int, int]]] = {}
    for sid, da, al, ent in qs.filter(segment_id__in=segmenti).values_list("segment_id", "start", "end", "entity_id"):
        tratti.setdefault(sid, []).append((da, al, lato[ent]))
    passi = []
    for sid in segmenti:
        s = righe[sid]
        passi.append({"segmento": s.pk, "testo": estratto(s.text, tratti.get(sid, [])), "documento": str(s.document), "documento_id": s.document_id,
                      "versione": s.document.version_id, "fonte": s.document.version.source.title})
    return {"a": a, "b": b, "unita": p["unita"], "totale": len(comuni), "passi": passi}
