"""Controlli sull'intera base di dati e sulle reti (livello 5 della validazione).

Si eseguono dopo ogni importazione, su richiesta e ogni notte. Non correggono nulla: ogni
problema diventa un'anomalia con la decisione predefinita della politica.

- ``duplicato_candidato``: entità dello stesso tipo, da fonti diverse, forse la stessa. Le persone si
  confrontano su più campi con pesi (nome di battesimo secondo la sua rarità, cognome o origine,
  titolo, persone citate accanto: ``rfm.abbinamento``, modello di Fellegi e Sunter 1969); ogni anomalia
  porta la probabilità stimata e il peso di ogni campo. Luoghi e gruppi per somiglianza del nome
  (Jaro-Winkler, confronto per blocchi: Winkler 1990; Christen 2012), i luoghi solo se vicini quando
  hanno coordinate. Non si confrontano entità che hanno identificativi esterni diversi.
- ``doppione_stessa_fonte`` e ``identificativi_in_contrasto``: in ``apps.quality.doppioni``.
- ``arco_oltre_una_vita`` e ``attestazioni_separate``: in ``apps.quality.unite``.
- ``identificativo_condiviso_portale``: lo stesso identificativo esterno su entità distinte.
- ``riconduzione_ciclica`` e ``riconduzione_a_catena``: entità ricondotte in cerchio o a
  un'entità a sua volta ricondotta.
- ``entita_senza_menzioni_portale``: entità che non compaiono in nessun testo del portale.
- ``rete_su_versione_superata``: reti calcolate su una versione di fonte che ne ha una più recente.

Medieval Sources Network – opera di Alessandro De Troia
(alessandrodetroia@gmail.com, ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import math
import re
from collections import defaultdict
from collections.abc import Iterator

from django.db.models import Count

from apps.factoids.models import Mention
from apps.networks.models import NetworkRun
from apps.prosopography.divisioni import coppie_divise
from apps.prosopography.models import Entity, ExternalId
from apps.quality.controls import Finding
from apps.quality.deposito import Deposito
from apps.sources.models import SourceVersion
from rfm import abbinamento
from rfm.similarity import candidate_pairs

BASE = "base dati"
NETWORKS = "reti"
EXTERNAL_SCHEMES = ("wikidata", "geonames", "viaf", "gnd", "pleiades", "uri")


def _source_of(entity_ids) -> dict[int, set[str]]:
    """Fonti in cui ogni entità compare (dalle chiavi delle fonti e dalle menzioni).

    Si leggono tutte le righe e si tengono quelle delle entità chieste: con decine di migliaia di schede una lista
    ``IN`` lunga quanto la base costa più della lettura intera."""
    ids = set(entity_ids)
    out: dict[int, set[str]] = defaultdict(set)
    for eid, value in ExternalId.objects.filter(scheme="source").values_list("entity_id", "value").iterator(chunk_size=5000):
        if eid in ids:
            out[eid].add(value.split("#")[0])
    rows = (Mention.objects.values_list("entity_id", "segment__document__version__source__slug")
            .distinct().iterator(chunk_size=5000))
    for eid, slug in rows:
        if slug and eid in ids:
            out[eid].add(slug)
    return out


def _distanza_km(a: Entity, b: Entity) -> float | None:
    """Distanza sul grande cerchio tra due luoghi con coordinate (formula dell'emisenoverso)."""
    if None in (a.latitude, a.longitude, b.latitude, b.longitude):
        return None
    p1, p2 = math.radians(a.latitude), math.radians(b.latitude)
    dp, dl = p2 - p1, math.radians(b.longitude - a.longitude)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371 * math.asin(min(1.0, math.sqrt(h)))


def _vicini(person_ids) -> dict[int, set[int]]:
    """Persone citate nella stessa frase di ciascuna persona."""
    per_frase: dict[int, set[int]] = defaultdict(set)
    ids = set(person_ids)
    for eid, sid in (Mention.objects.filter(entity__kind=Entity.Kind.PERSON).values_list("entity_id", "segment_id")
                     .iterator(chunk_size=5000)):
        if eid in ids:
            per_frase[sid].add(eid)
    out: dict[int, set[int]] = defaultdict(set)
    for membri in per_frase.values():
        for e in membri:
            out[e] |= membri - {e}
    return out


def _persone(entities, sources, ext, params) -> Iterator[Finding]:
    persone = [e for e in entities if e.kind == "person"]
    nomi = {e.pk: abbinamento.analizza(e.label) for e in persone}
    chiavi = {pk: n.chiave for pk, n in nomi.items()}
    vicini = _vicini([e.pk for e in persone])
    schede = [abbinamento.scheda(e.pk, sources.get(e.pk) or {"?"}, e.label,
                                 {chiavi[v] for v in vicini.get(e.pk, ()) if v in chiavi}, nome=nomi[e.pk])
              for e in persone]
    giudizi, modello = abbinamento.giudizi(
        schede, float(params.get("soglia_probabile", .9)), float(params.get("soglia_possibile", .5)),
        abbinamento.stima(schede, params.get("m")), params.get("nomi_nudi", "esclusi"))
    divise = coppie_divise()
    for g in giudizi:
        a, b = sorted((g.a.id, g.b.id))
        if frozenset((a, b)) in divise:
            continue                                     # nate da una scheda divisa: persone diverse (REQ-VAL-22)
        if ext.get(a) and ext.get(b) and not (ext[a] & ext[b]):
            continue                                     # identificativi esterni diversi: persone diverse
        la, lb = (g.a.etichetta, g.b.etichetta) if g.a.id == a else (g.b.etichetta, g.a.etichetta)
        yield Finding(
            rule="duplicato_candidato", level=BASE, target=f"entita-{a}, entita-{b}",
            severity="media" if g.esito == "probabile" else "",
            message=f"Forse la stessa persona: «{la}» e «{lb}» ({abbinamento.descrivi(g)}; fonti "
                    f"{', '.join(sorted(sources[a]))} / {', '.join(sorted(sources[b]))})",
            evidence={"entita": [a, b], "etichette": [la, lb], "probabilita": g.probabilita, "esito": g.esito,
                      "peso": g.peso, "campi": g.campi, "modulo": f"{abbinamento.MODULO} {abbinamento.VERSIONE}",
                      "a_priori": round(modello.a_priori(g.a, g.b), 5)})


def duplicates(params: dict) -> list[Finding]:
    return list(duplicati(params))


def duplicati(params: dict) -> Iterator[Finding]:
    """I duplicati candidati, uno alla volta: con le omonimie di molte fonti sono decine di migliaia."""
    threshold = float(params.get("soglia_jaro_winkler", 0.92))
    block = int(params.get("blocco", 3))
    distanza_massima = float(params.get("distanza_massima_km", 50))
    entities = list(Entity.objects.filter(merged_into__isnull=True)
                    .only("pk", "kind", "label", "latitude", "longitude"))
    sources = _source_of([e.pk for e in entities])
    ext: dict[int, set[str]] = defaultdict(set)
    for eid, value in (ExternalId.objects.filter(entity__merged_into__isnull=True, ignored=False, scheme__in=EXTERNAL_SCHEMES)
                       .values_list("entity_id", "value")):
        ext[eid].add(value)
    by_id = {e.pk: e for e in entities}
    yield from _persone(entities, sources, ext, params)
    for kind in sorted({e.kind for e in entities} - {"person"}):
        # un elemento per ogni fonte dell'entità: si confrontano solo entità di fonti diverse
        items = [(e.pk, src, e.label) for e in entities if e.kind == kind for src in sorted(sources.get(e.pk) or {"?"})]
        pairs = {}
        for a, b, score in candidate_pairs(items, threshold, block):
            if a == b or (sources.get(a, set()) & sources.get(b, set())):
                continue                                 # stessa fonte: le voci distinte dell'indice sono volute
            if ext.get(a) and ext.get(b) and not (ext[a] & ext[b]):
                continue                                 # identificativi esterni diversi: entità diverse
            pair = tuple(sorted((a, b)))
            pairs[pair] = max(score, pairs.get(pair, 0))
        for (a, b), score in sorted(pairs.items()):
            ea, eb = by_id[a], by_id[b]
            km = _distanza_km(ea, eb) if kind == "place" else None
            if km is not None and km > distanza_massima:
                continue                                 # omonimi lontani: luoghi diversi
            dove = f", a {km:.0f} km" if km is not None else ""
            yield Finding(
                rule="duplicato_candidato", level=BASE, target=f"entita-{a}, entita-{b}",
                message=f"Possibile stesso {'luogo' if kind == 'place' else 'gruppo'}: «{ea.label}» e «{eb.label}» "
                        f"(somiglianza del nome {score:.2f}{dove}, fonti {', '.join(sorted(sources[a]))} / {', '.join(sorted(sources[b]))})",
                evidence={"entita": [a, b], "etichette": [ea.label, eb.label], "somiglianza": score,
                          "soglia": threshold, **({"distanza_km": round(km, 1)} if km is not None else {})})


def shared_identifiers() -> list[Finding]:
    rows = (ExternalId.objects.filter(ignored=False, scheme__in=EXTERNAL_SCHEMES, entity__merged_into__isnull=True)
            .values("scheme", "value").annotate(n=Count("entity", distinct=True)).filter(n__gt=1))
    out = []
    for row in rows.order_by("scheme", "value"):
        ents = list(Entity.objects.filter(external_ids__scheme=row["scheme"], external_ids__value=row["value"],
                                          external_ids__ignored=False, merged_into__isnull=True)
                    .distinct().order_by("pk"))
        out.append(Finding(
            rule="identificativo_condiviso_portale", level=BASE,
            target=", ".join(f"entita-{e.pk}" for e in ents),
            message=f"Lo stesso identificativo {row['value']} è attribuito a entità distinte: "
                    f"{' / '.join(e.label for e in ents)}",
            evidence={"identificativo": row["value"], "entita": [e.pk for e in ents]}))
    return out


def merge_chains() -> list[Finding]:
    out = []
    parent = dict(Entity.objects.filter(merged_into__isnull=False).values_list("pk", "merged_into"))
    for start in sorted(parent):
        path, node = [start], parent[start]
        while node in parent and node not in path:
            path.append(node)
            node = parent[node]
        if node in path:
            if start == min(path[path.index(node):]):   # un ciclo si segnala una volta sola
                cycle = path[path.index(node):]
                out.append(Finding(rule="riconduzione_ciclica", level=BASE,
                                   target=", ".join(f"entita-{i}" for i in cycle),
                                   message=f"Riconduzioni in cerchio tra {len(cycle)} entità: nessuna è la forma canonica",
                                   evidence={"entita": cycle}))
        elif len(path) > 1:
            out.append(Finding(rule="riconduzione_a_catena", level=BASE, target=f"entita-{start}",
                               message=f"L'entità {start} è ricondotta a {path[1]}, a sua volta ricondotta: "
                                       f"la forma canonica è {node}",
                               evidence={"percorso": path + [node], "canonica": node}))
    return out


def without_mentions() -> list[Finding]:
    rows = (Entity.objects.filter(merged_into__isnull=True)
            .annotate(n=Count("mentions") + Count("merged__mentions"))
            .filter(n=0).order_by("kind", "label").values_list("pk", "kind", "label"))
    return [Finding(rule="entita_senza_menzioni_portale", level=BASE, target=f"entita-{pk}",
                    message=f"«{label}» non compare in nessun testo del portale",
                    evidence={"tipo": kind}) for pk, kind, label in rows]


def stale_networks() -> list[Finding]:
    from apps.sources.versioni import versioni_in_uso          # l'ultima, o quella fissata da un amministratore
    newest: dict[int, SourceVersion] = {v.source_id: v for v in versioni_in_uso()}
    out = []
    for run in NetworkRun.objects.prefetch_related("versions__source").select_related("spec").order_by("pk"):
        # una fonte disattivata o con le sole versioni rifiutate non ha una versione in uso: niente con cui confrontare
        old = [v for v in run.versions.all() if v.source_id in newest and newest[v.source_id].pk != v.pk]
        if old:
            out.append(Finding(
                rule="rete_su_versione_superata", level=NETWORKS, target=f"rete-{run.pk}",
                message=f"La rete «{run.spec.name}» usa versioni superate: "
                        + ", ".join(f"{v.source.title} {v.label or v.sha256[:8]} (ora {newest[v.source_id].label or newest[v.source_id].sha256[:8]})"
                                    for v in old),
                evidence={"rete": run.pk, "versioni_superate": [v.pk for v in old],
                          "versioni_correnti": [newest[v.source_id].pk for v in old]}))
    return out


def _canonica(pk: int, parent: dict[int, int]) -> int:
    visti = set()
    while pk in parent and pk not in visti:
        visti.add(pk)
        pk = parent[pk]
    return pk


def incoherent_relations() -> list[Finding]:
    """Relazioni impossibili dopo le riconduzioni: con se stessi, o parentela in cerchio (A figlio di B e B di A)."""
    from apps.factoids.models import Factoid, ReviewStatus
    parent = dict(Entity.objects.filter(merged_into__isnull=False).values_list("pk", "merged_into"))
    from apps.prosopography.schede import id_versioni_in_uso
    in_uso = id_versioni_in_uso()                 # le fonti disattivate non contano nei controlli (REQ-AGG-09)
    rel = (Factoid.objects.filter(kind=Factoid.Kind.RELATION, obj__isnull=False, relation_type__isnull=False,
                                  segment__document__version_id__in=in_uso)
           .exclude(status=ReviewStatus.REJECTED)
           .values_list("pk", "subject_id", "obj_id", "relation_type__code", "relation_type__symmetric"))
    out, filiazione = [], {}
    for pk, s, o, code, symmetric in rel:
        cs, co = _canonica(s, parent), _canonica(o, parent)
        if cs == co:
            out.append(Finding(rule="relazione_con_se_stessa", level=BASE, target=f"fattoide-{pk}",
                               message=f"Relazione «{code}» di un'entità con se stessa (entità {cs})",
                               evidence={"fattoide": pk, "entita": cs, "tipo": code}))
        elif code == "figlio-di":
            filiazione.setdefault((cs, co), []).append(pk)
    for (a, b), pks in sorted(filiazione.items()):
        if a < b and (b, a) in filiazione:
            out.append(Finding(rule="parentela_circolare", level=BASE, target=f"entita-{a}-{b}",
                               message=f"Le entità {a} e {b} risultano ciascuna figlia dell'altra",
                               evidence={"fattoidi": sorted(pks + filiazione[(b, a)])}))
    return out


POSTUMO = re.compile(r"\b(quondam|condam|quond\.|qd\.|q\.|olim|bone memorie|bonae memoriae|felicis recordationis|"
                     r"dive memorie|divae memoriae|clare memorie|recolende memorie)\s*(\w+\s+){0,3}$", re.I)
VICINI = 40


def wikidata_coherence() -> list[Finding]:
    """Coerenza tra le fonti e Wikidata (REQ-VAL-G7): menzioni datate fuori dalla vita, parentele in contrasto.

    Le menzioni precedute da «quondam», «olim», «bone memorie» e simili parlano di un defunto e non
    contano. Il dato della fonte non cambia: l'anomalia chiede di controllare identificazione o data.
    """
    from apps.factoids.models import Factoid, Mention, ReviewStatus
    from apps.prosopography.gerarchia import date_di_vita
    from apps.prosopography.models import DatoEsterno
    from rfm.gerarchia import ARCHIVI
    from apps.prosopography.schede import id_versioni_in_uso
    in_uso = id_versioni_in_uso()                 # le fonti disattivate non contano nei controlli (REQ-AGG-09)
    vivi, archivi = {}, {}
    for e, per_tipo in date_di_vita().items():     # se gli archivi non concordano vale il primo nell'ordine (REQ-ARR-35)
        nascite = [da for _, _, da, _ in per_tipo.get("nascita", []) if da is not None]
        morti = [a for _, _, _, a in per_tipo.get("morte", []) if a is not None]
        vivi[e] = {**({"nascita": min(nascite)} if nascite else {}), **({"morte": max(morti)} if morti else {})}
        archivi[e] = {t: ARCHIVI.get(righe[0][0], righe[0][0]) for t, righe in per_tipo.items()}
    out = []
    parent = dict(Entity.objects.filter(merged_into__isnull=False).values_list("pk", "merged_into"))
    menzioni = (Mention.objects.filter(segment__document__date_not_before__isnull=False,
                                       segment__document__version_id__in=in_uso)
                .exclude(status=ReviewStatus.REJECTED)
                .values_list("entity_id", "start", "segment__text", "segment__document_id",
                             "segment__document__date_not_before", "segment__document__date_not_after"))
    dopo, prima = defaultdict(list), defaultdict(list)
    for eid, start, testo, doc, da, a in menzioni.iterator(chunk_size=5000):
        e = _canonica(eid, parent)
        v = vivi.get(e)
        if not v:
            continue
        if "morte" in v and da.year > v["morte"] + 1 and not POSTUMO.search(testo[max(0, start - VICINI):start]):
            dopo[e].append((doc, da.year))
        if "nascita" in v and (a or da).year < v["nascita"]:
            prima[e].append((doc, (a or da).year))
    for regola, gruppi, chiave, frase in (("menzione_dopo_la_morte", dopo, "morte", "dopo la morte ({})"),
                                         ("menzione_prima_della_nascita", prima, "nascita", "prima della nascita ({})")):
        for e, casi in sorted(gruppi.items()):
            out.append(Finding(rule=regola, level=BASE, target=f"entita-{e}",
                               message=f"{len(casi)} menzioni in documenti datati {frase.format(vivi[e][chiave])} "
                                       f"secondo {archivi[e][chiave]} (es. documento {casi[0][0]}, anno {casi[0][1]})",
                               evidence={"wikidata": vivi[e], "documenti": sorted({c[0] for c in casi})[:20]}))
    genitori = defaultdict(set)
    for e, p, q in DatoEsterno.objects.filter(proprieta__in=["P22", "P25"]).exclude(
            stato=DatoEsterno.Stato.RIFIUTATO).values_list("entita_id", "proprieta", "oggetto_qid"):
        genitori[e].add((p, q))
    qid_di = {}
    for pk, value in ExternalId.objects.filter(scheme__iexact="wikidata", ignored=False).values_list("entity_id", "value"):
        qid_di.setdefault(_canonica(pk, parent), value.rsplit("/", 1)[-1])
    for pk, s, o in (Factoid.objects.filter(relation_type__code="figlio-di", obj__isnull=False,
                                            segment__document__version_id__in=in_uso)
                     .exclude(status=ReviewStatus.REJECTED).values_list("pk", "subject_id", "obj_id")):
        cs, co = _canonica(s, parent), _canonica(o, parent)
        g = genitori.get(cs, set())
        noti = {p for p, _ in g}
        if {"P22", "P25"} <= noti and co in qid_di and qid_di[co] not in {q for _, q in g}:
            out.append(Finding(rule="parentela_in_contrasto_con_wikidata", level=BASE, target=f"fattoide-{pk}",
                               message=f"La fonte dice l'entità {cs} figlia dell'entità {co}, che Wikidata non indica "
                                       "tra padre e madre",
                               evidence={"fattoide": pk, "genitori_wikidata": sorted(q for _, q in g)}))
    return out


def portal_findings(policy: dict) -> Deposito:
    """Tutti i controlli dell'intera base. Le opzioni del modulo «abbinamento-persone» (pannello «Moduli», REQ-UI-30)
    prevalgono sui parametri della politica; con l'unione automatica accesa, le coppie molto probabili si uniscono
    prima di diventare anomalie (REQ-ARR-28). I risultati si scrivono su disco man mano (``Deposito``)."""
    from apps.prosopography.unioni import unioni_automatiche
    from apps.sources.opzioni import valori
    params = {**policy.get("parametri", {}).get("duplicati", {}), **valori("rule", "abbinamento-persone")}
    trovate = Deposito(duplicati(params))
    if unioni_automatiche(trovate):                    # dopo le unioni le coppie si ricalcolano sulle schede rimaste
        trovate = Deposito(duplicati(params))
    from apps.quality.doppioni import identificativi_in_contrasto, stessa_fonte
    trovate.aggiungi(stessa_fonte(params))
    from apps.quality.unite import piu_persone
    trovate.aggiungi(piu_persone(params))
    for controllo in (shared_identifiers, identificativi_in_contrasto, merge_chains, without_mentions, stale_networks,
                      incoherent_relations, wikidata_coherence):
        trovate.aggiungi(controllo())
    return trovate
