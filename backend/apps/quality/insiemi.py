"""Indicatori dell'intero portale e aggregati di raccolte e gruppi, sulle versioni in uso (REQ-QUA-08).

Due letture, perché rispondono a domande diverse:

- **per edizione**: gli indicatori già calcolati per ogni edizione, riassunti da ``rfm.aggregati`` (media pesata ed
  edizione peggiore, con le stesse soglie per tutte);
- **nell'insieme**: ciò che si vede solo mettendo insieme le edizioni. La stessa persona citata in tre edizioni pesa tre
  volte nella media e qui conta una volta sola, con le schede unite ricondotte alla principale; e si vede quante schede
  collegano davvero più edizioni e quanto l'insieme dipende da una sola (Düring 2016,
  doi:10.1093/oso/9780198748519.003.0011: le misure di rete su fonti frammentarie riflettono anzitutto le fonti).

I conti che passano per tutte le menzioni restano in cache per versione, finché la versione non cambia (REQ-NF-20);
esiti, anomalie, soglie e composizione degli insiemi si leggono ogni volta, perché cambiano senza avvisare la cache.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field

from django.core.cache import cache
from django.db.models import Count, Max, Min, Q

from apps.factoids.models import Mention, Provenance, ReviewStatus
from apps.networks.cache import CHIAVE_MENZIONI, di_versione, generazioni, memorizza
from apps.prosopography.models import Entity, ExternalId
from apps.prosopography.schede import DURATA_CONTI, SCHEMI_DELLA_FONTE, conti, indice
from apps.quality.models import Anomaly
from apps.sources.models import Corpus, Document, GruppoFonti, Segment, Source, SourceVersion
from apps.sources.services import current_thresholds
from apps.sources.versioni import DA_DECIDERE, id_in_uso
from rfm.aggregati import aggrega, quota

GRAVITA = ("alta", "media", "bassa", "info")
TIPI = {"person": "persone", "place": "luoghi", "group": "gruppi", "institution": "gruppi"}


@dataclass
class Insieme:
    """Un insieme di edizioni: il portale, una raccolta, un gruppo o una scelta di fonti."""
    tipo: str
    nome: str = ""
    id: int | None = None
    slug: str = ""
    descrizione: str = ""
    versioni: list[int] = field(default_factory=list)
    corpora: list[int] = field(default_factory=list)          # le deroghe alle soglie valgono solo per una raccolta


def insiemi() -> list[Insieme]:
    """Il portale, poi le raccolte e i gruppi con almeno un'edizione in uso, in ordine di nome."""
    in_uso = id_in_uso()
    fonte_di = dict(SourceVersion.objects.filter(pk__in=in_uso).values_list("source_id", "pk"))
    per_corpus, per_gruppo = defaultdict(list), defaultdict(list)
    for corpus, fonte in Source.corpora.through.objects.filter(source_id__in=fonte_di).values_list("corpus_id", "source_id"):
        per_corpus[corpus].append(fonte_di[fonte])
    for fonte, gruppo in Source.objects.filter(pk__in=fonte_di, gruppo__isnull=False).values_list("pk", "gruppo_id"):
        per_gruppo[gruppo].append(fonte_di[fonte])
    return [
        Insieme("portale", versioni=sorted(in_uso)),
        *(Insieme("raccolta", c.name, c.pk, c.slug, c.description, sorted(per_corpus[c.pk]), [c.pk])
          for c in Corpus.objects.filter(pk__in=per_corpus).order_by("name")),
        *(Insieme("gruppo", g.nome, g.pk, g.slug, g.descrizione, sorted(per_gruppo[g.pk]))
          for g in GruppoFonti.objects.filter(pk__in=per_gruppo).order_by("nome")),
    ]


# ---------------------------------------------------------------- conti per versione
def testi(versioni: list[int]) -> dict[int, dict]:
    """Per ogni versione: documenti (anche datati), segmenti, anni, menzioni per provenienza, certezza e stato."""
    g = generazioni([CHIAVE_MENZIONI, *map(di_versione, versioni)])
    chiavi = {v: f"qualita-testi:{v}:{g[CHIAVE_MENZIONI]}:{g[di_versione(v)]}" for v in versioni}
    pronti = cache.get_many(chiavi.values())
    out = {v: pronti[k] for v, k in chiavi.items() if k in pronti}
    mancano = [v for v in versioni if v not in out]
    if not mancano:
        return out
    nuovi: dict[int, dict] = {v: {"documenti": 0, "datati": 0, "segmenti": 0, "dal": None, "al": None, "menzioni": 0,
                                  "provenienza": Counter(), "certezza": Counter(), "riviste": 0} for v in mancano}
    datato = Q(date_not_before__isnull=False) | Q(date_not_after__isnull=False)
    for v, n, datati, da, a, a2 in (Document.objects.filter(version__in=mancano).order_by().values_list("version_id")
                                    .annotate(n=Count("pk"), datati=Count("pk", filter=datato), da=Min("date_not_before"),
                                              a=Max("date_not_after"), a2=Max("date_not_before"))):
        fine = max((x for x in (a, a2) if x is not None), default=None)
        nuovi[v].update(documenti=n, datati=datati, dal=da and da.year, al=fine and fine.year)
    for v, n in (Segment.objects.filter(document__version__in=mancano).order_by().values_list("document__version_id")
                 .annotate(n=Count("pk"))):
        nuovi[v]["segmenti"] = n
    for v, prov, cert, stato, n in (
            Mention.objects.filter(segment__document__version__in=mancano).order_by()
            .values_list("segment__document__version_id", "provenance", "cert", "status").annotate(n=Count("pk"))):
        d = nuovi[v]
        d["menzioni"] += n
        d["provenienza"][prov] += n
        d["certezza"][cert] += n
        d["riviste"] += n if stato != ReviewStatus.UNREVIEWED else 0
    cache.set_many({chiavi[v]: d for v, d in nuovi.items()}, DURATA_CONTI)
    out.update(nuovi)
    return out


def _schede(gruppi: list[list[int]]) -> list[dict]:
    """Per ogni insieme di versioni le schede distinte, e per ogni versione quante schede di ciascun tipo cita.

    Una lettura sola per tutti gli insiemi: l'indice delle schede (chi è unita a chi, chi è identificata) e i conti di
    ogni versione, che le Schede tengono già in cache."""
    tutte = sorted(set().union(*map(set, gruppi))) if gruppi else []
    righe = {r[0]: r for r in indice(id_in_uso())["righe"]}

    def principale(pk: int) -> int:
        visti = {pk}
        while pk in righe and (padre := righe[pk][5]) is not None and padre in righe and padre not in visti:
            visti.add(padre)
            pk = padre
        return pk
    capo = {pk: principale(pk) for pk in righe}
    membri: dict[int, list[int]] = defaultdict(list)
    for pk, c in capo.items():
        membri[c].append(pk)
    identificate = {c for c, mm in membri.items() if any(righe[m][4] for m in mm)}
    archivi_di: dict[int, set[str]] = defaultdict(set)
    for pk, schema in (ExternalId.objects.filter(ignored=False).exclude(scheme__in=SCHEMI_DELLA_FONTE)
                       .values_list("entity_id", "scheme")):
        if pk in capo:
            archivi_di[capo[pk]].add(schema)
    sul_posto = {capo[pk] for pk in Entity.objects.filter(kind=Entity.Kind.PLACE, latitude__isnull=False,
                                                          longitude__isnull=False).values_list("pk", flat=True) if pk in capo}
    per_versione: dict[int, Counter] = {}
    for v, sue in conti(tutte).items():
        c = per_versione[v] = Counter()
        for eid, (n, _, _) in sue.items():
            if eid in capo and not (righe[eid][3] or righe[capo[eid]][3]):       # fuori le schede escluse dalle reti
                c[capo[eid]] += n

    out = []
    for versioni in gruppi:
        menzioni: Counter = Counter()
        edizioni: Counter = Counter()
        for v in versioni:
            menzioni.update(per_versione[v])
            edizioni.update(per_versione[v].keys())
        archivi: Counter = Counter()
        tipi: dict[str, dict] = {t: Counter() for t in ("persone", "luoghi", "gruppi")}
        for pk, n in menzioni.items():
            t = tipi.get(TIPI.get(righe[pk][1], ""))
            if t is None:
                continue
            t["schede"] += 1
            t["identificate"] += pk in identificate
            t["in_piu_edizioni"] += edizioni[pk] > 1
            t["citate_una_volta"] += n == 1
            t["provvisorie"] += bool(righe[pk][2])
            t["con_coordinate"] += pk in sul_posto
            archivi.update(archivi_di.get(pk, ()))
        out.append({
            "tipi": {t: {k: c[k] for k in ("schede", "identificate", "in_piu_edizioni", "citate_una_volta", "provvisorie",
                                          *(("con_coordinate",) if t == "luoghi" else ()))} for t, c in tipi.items()},
            "archivi": dict(sorted(archivi.items(), key=lambda x: (-x[1], x[0]))),
            "per_versione": {v: dict(Counter(TIPI.get(righe[pk][1], "") for pk in per_versione[v])) for v in versioni},
            "identificate_per_versione": {v: len(identificate & per_versione[v].keys()) for v in versioni}})
    return out


def _nell_insieme(versioni: list[int], schede: dict, testo: dict[int, dict]) -> dict:
    """Le misure di un insieme preso come un corpus solo: numeri assoluti, da cui l'interfaccia ricava le quote."""
    tt = [testo[v] for v in versioni]
    prov, cert = Counter(), Counter()
    for t in tt:
        prov.update(t["provenienza"])
        cert.update(t["certezza"])
    menzioni = sum(t["menzioni"] for t in tt)
    return {
        "documenti": sum(t["documenti"] for t in tt), "datati": sum(t["datati"] for t in tt),
        "segmenti": sum(t["segmenti"] for t in tt),
        "dal": min((t["dal"] for t in tt if t["dal"] is not None), default=None),
        "al": max((t["al"] for t in tt if t["al"] is not None), default=None),
        "menzioni": menzioni, "inferite": prov[Provenance.INFERENCE],
        "provenienza": {p: prov[p] for p in Provenance.values if prov[p]},
        "certezza": {k: cert[k] for k in ("high", "medium", "low")}, "riviste": sum(t["riviste"] for t in tt),
        # quanto l'insieme dipende dall'edizione con più menzioni
        "quota_edizione_maggiore": quota(max((t["menzioni"] for t in tt), default=0), menzioni),
        **schede["tipi"], "archivi": schede["archivi"],
    }


# ---------------------------------------------------------------- anomalie e versioni ferme
def anomalie(versioni: list[int]) -> dict[int | None, Counter]:
    """Le anomalie che i controlli rilevano ancora, per versione (``None``: del portale) e per (gravità, rivista)."""
    out: dict[int | None, Counter] = defaultdict(Counter)
    for v, gravita, stato, n in (Anomaly.objects.filter(Q(version__in=versioni) | Q(version__isnull=True), active=True)
                                 .order_by().values_list("version_id", "severity", "decision_status").annotate(n=Count("pk"))):
        out[v][gravita, stato == Anomaly.DecisionStatus.REVIEWED] += n
    return out


def _anomalie(chi: list[int | None], tutte: dict) -> dict:
    somma: Counter = Counter()
    for v in chi:
        somma.update(tutte.get(v, {}))
    return {"da_rivedere": {g: somma[g, False] for g in GRAVITA if somma[g, False]},
            "riviste": sum(n for (_, rivista), n in somma.items() if rivista), "totale": sum(somma.values())}


def _trattenute(versioni: list[SourceVersion]) -> Counter:
    """Per fonte, le versioni più recenti di quella in uso ferme al cancello dell'esito."""
    uso = {v.source_id: v for v in versioni}
    return Counter(s for pk, s, quando in SourceVersion.objects.filter(source__in=uso, outcome__in=DA_DECIDERE)
                   .values_list("pk", "source_id", "retrieved_at") if pk != uso[s].pk and quando >= uso[s].retrieved_at)


# ---------------------------------------------------------------- il riassunto
def riassumi(quali: list[Insieme]) -> list[dict]:
    """Per ogni insieme: indicatori delle edizioni aggregati, misure dell'insieme, esiti, versioni ferme, anomalie."""
    tutte = sorted({v for i in quali for v in i.versioni})
    versioni = {v.pk: v for v in SourceVersion.objects.filter(pk__in=tutte).select_related("source")
                .defer("meta", "diagnosis", "confronto", "schema", "evaluation")}
    gruppi = [i.versioni for i in quali]
    schede = memorizza("qualita-insiemi", {"gruppi": gruppi, "in_uso": id_in_uso()}, lambda: _schede(gruppi))[0]
    testo, difetti, ferme = testi(tutte), anomalie(tutte), _trattenute(list(versioni.values()))
    out = []
    for i, s in zip(quali, schede, strict=True):
        edizioni = []
        for pk in i.versioni:
            per_tipo = s["per_versione"][pk]
            edizioni.append({
                "id": pk, "titolo": versioni[pk].source.title, "indicatori": versioni[pk].indicators or {},
                "popolazioni": {"menzioni": testo[pk]["menzioni"], "persone": per_tipo.get("persone", 0),
                                "luoghi": per_tipo.get("luoghi", 0), "schede": sum(per_tipo.values()),
                                "anomalie": sum(n for (g, _), n in difetti.get(pk, {}).items() if g in ("alta", "media"))}})
        out.append({
            "tipo": i.tipo, "id": i.id, "slug": i.slug, "nome": i.nome, "edizioni": len(i.versioni),
            "indicatori": aggrega(edizioni, current_thresholds(i.corpora)),
            "insieme": _nell_insieme(i.versioni, s, testo),
            "esiti": dict(Counter(versioni[pk].outcome for pk in i.versioni)),
            "per_versione": s["per_versione"], "identificate_per_versione": s["identificate_per_versione"],
            "trattenute": sum(ferme[versioni[pk].source_id] for pk in i.versioni),
            # le anomalie dell'intera base di dati (schede doppie tra edizioni, reti) contano solo per il portale
            "anomalie": _anomalie([*i.versioni, None] if i.tipo == "portale" else list(i.versioni), difetti),
        })
    return out
