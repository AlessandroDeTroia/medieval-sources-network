"""Schede di persone, luoghi e gruppi: filtri, faccette, riassunti per l'elenco e profilo della singola scheda.

REQ-UI-24 (elenco a schede con faccette) e REQ-UI-25 (scheda come profilo). Il profilo segue il modello a fattoidi
della prosopografia: ogni cosa che si dice di una persona è un'affermazione di un passo di una fonte, con il suo
rimando (Bradley e Short 2005, doi:10.1093/llc/fqi022; Pasin e Bradley 2015, doi:10.1093/llc/fqt037). Per questo
i numeri del profilo sono conteggi di menzioni e di co-presenze nei passi, mai giudizi, e ogni voce porta al testo.

Contano solo le versioni delle fonti in uso (l'ultima, o quella fissata da un amministratore: REQ-AGG-08), così
una fonte importata due volte non raddoppia le menzioni. Le schede ricondotte a questa contano con lei.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
from __future__ import annotations

from collections import Counter, defaultdict

from django.db.models import Count, Exists, Max, Min, OuterRef, Q, QuerySet

from apps.factoids.models import Factoid, Mention, Provenance
from apps.networks.cache import memorizza
from apps.prosopography.models import Entity, ExternalId
from apps.sources.models import Source
from apps.sources.versioni import versioni_in_uso

#: chiavi della fonte stessa, non di un archivio di autorità: non contano come identificazione
SCHEMI_DELLA_FONTE = ("source",)
STATI = ("rivista", "non-rivista", "ricondotta", "esclusa", "tutte")
PRIMI_COMPAGNI = 12
PRIMI_LUOGHI = 10
PRIMI_GRUPPI = 6
PRIMI_FORME = 10
MASSIMO_RELAZIONI = 60
#: i parametri che scelgono le schede dell'elenco e le faccette (la pagina no: si taglia dopo)
FILTRI = ("q", "kind", "stato", "identificata", "fonte", "ordine")


def id_versioni_in_uso() -> list[int]:
    return [v.pk for v in versioni_in_uso()]


def menzioni_per_scheda(versioni: list[int]) -> dict[int, int]:
    """Quante menzioni ha ogni scheda nelle versioni in uso (le schede senza menzioni mancano).

    Un solo raggruppamento sulle menzioni, conservato nella cache finché i dati non cambiano: serve a tutti i filtri
    e a tutte le pagine dell'elenco."""
    def calcola() -> dict[int, int]:
        return dict(Mention.objects.filter(segment__document__version_id__in=versioni).order_by()
                    .values_list("entity_id").annotate(n=Count("pk")))
    return memorizza("schede-menzioni", {"versioni": versioni}, calcola)[0]


def solo_in_fonti_spente(versioni: list[int]) -> list[int]:
    """Le schede citate in fonti disattivate e in nessuna versione in uso (REQ-AGG-09), in ordine.

    Si calcola una volta e resta nella cache con i conteggi delle menzioni: prima ogni conteggio delle faccette
    ripeteva due sottoquery su tutte le schede (4 s su 43.000 schede, contro 0,2 s senza fonti spente)."""
    def calcola() -> list[int]:
        if not Source.objects.filter(attiva=False).exists():
            return []
        spente = set(Mention.objects.filter(segment__document__version__source__attiva=False).order_by()
                     .values_list("entity_id", flat=True).distinct())
        return sorted(spente - menzioni_per_scheda(versioni).keys())
    return memorizza("schede-spente", {"versioni": versioni}, calcola)[0]


def identificata() -> Exists:
    return Exists(ExternalId.objects.filter(entity=OuterRef("pk"), ignored=False).exclude(scheme__in=SCHEMI_DELLA_FONTE))


def filtra(qs: QuerySet, p, salta: str | None = None, versioni: list[int] | None = None) -> QuerySet:
    """Applica i filtri dell'elenco; `salta` toglie quello della faccetta che si sta contando."""
    if salta != "kind" and (kind := p.get("kind")):
        qs = qs.filter(kind=kind)
    if q := (p.get("q") or "").strip():                       # nome preferito o una delle forme lette nelle fonti
        qs = qs.filter(Q(label__icontains=q) | Q(attrs__forme__icontains=q))
    stato = p.get("stato") or ""
    if salta == "stato":                                       # contando gli stati, le varianti ricondotte a parte
        qs = qs.filter(merged_into=None)
    else:
        if stato == "ricondotta":
            qs = qs.exclude(merged_into=None)
        elif stato == "tutte":                                 # tutte, comprese le ricondotte (versione dimostrativa)
            pass
        else:                                                  # le varianti ricondotte stanno nella scheda principale
            qs = qs.filter(merged_into=None)
            if stato == "rivista":
                qs = qs.filter(provisional=False)
            elif stato == "non-rivista":
                qs = qs.filter(provisional=True)
            elif stato == "esclusa":
                qs = qs.filter(attrs__escluso_dalle_reti=True)
    if salta != "identificata" and (ident := p.get("identificata")) in ("si", "no"):
        qs = qs.filter(identificata()) if ident == "si" else qs.exclude(identificata())
    # le schede che compaiono solo in fonti disattivate non si mostrano (REQ-AGG-09)
    versioni = versioni if versioni is not None else id_versioni_in_uso()
    if nascoste := solo_in_fonti_spente(versioni):
        qs = qs.exclude(pk__in=nascoste)
    if salta != "fonte" and (fonte := p.get("fonte")):
        versioni = versioni if versioni is not None else id_versioni_in_uso()
        qs = qs.filter(pk__in=Mention.objects.filter(segment__document__version_id__in=versioni,
                                                     segment__document__version__source_id=fonte).values("entity_id"))
    return qs


def _chiave(p, versioni: list[int]) -> dict:
    filtri = {k: (p.get(k) or "").strip() for k in FILTRI}
    return {"filtri": {k: v for k, v in filtri.items() if v}, "versioni": versioni}


def elenco(p, versioni: list[int] | None = None) -> list[int]:
    """Gli id delle schede dell'elenco, nell'ordine scelto.

    Ordinare per numero di menzioni vuol dire contare le menzioni di tutte le schede: su una base grande (decine di
    migliaia di schede, centinaia di migliaia di menzioni) è il passo che costa. I conteggi e l'ordine si calcolano una
    volta e si conservano nella cache insieme a quella di Esplora (REQ-NF-06): la stessa generazione lo invalida quando cambiano
    schede, menzioni, fonti, versioni o identificativi. Le pagine successive e il ritorno all'elenco lo ritrovano.
    """
    versioni = versioni if versioni is not None else id_versioni_in_uso()

    def calcola() -> list[int]:
        ids = list(filtra(Entity.objects.all(), p, versioni=versioni).order_by("label", "pk").values_list("pk", flat=True))
        if p.get("ordine") != "nome":                          # per menzioni; a parità resta l'ordine per nome
            n = menzioni_per_scheda(versioni)                  # del database (l'ordinamento di Python è stabile)
            ids.sort(key=lambda pk: -n.get(pk, 0))
        return ids
    return memorizza("schede-elenco", _chiave(p, versioni), calcola)[0]


def faccette(p) -> dict:
    """Conteggi per tipo, stato, identificazione e fonte; ciascuno con gli altri filtri attivi (Yee et al. 2003).

    In cache come l'elenco: cambiano solo quando cambiano i dati."""
    p = dict(p.items())                                        # QueryDict: un valore per chiave
    versioni = id_versioni_in_uso()
    return memorizza("schede-faccette", _chiave(p, versioni), lambda: _faccette(p, versioni))[0]


def _faccette(p: dict, versioni: list[int]) -> dict:
    base = Entity.objects.all()
    tipi = dict(filtra(base, p, "kind", versioni).values_list("kind").annotate(n=Count("pk")))
    per_stato = filtra(base, {**p, "stato": ""}, "stato", versioni)
    stati = {
        "rivista": per_stato.filter(provisional=False).count(),
        "non-rivista": per_stato.filter(provisional=True).count(),
        "esclusa": per_stato.filter(attrs__escluso_dalle_reti=True).count(),
        "ricondotta": filtra(base, {**p, "stato": "ricondotta"}, None, versioni).count(),
    }
    per_ident = filtra(base, p, "identificata", versioni)
    ident = {"si": per_ident.filter(identificata()).count(), "no": per_ident.exclude(identificata()).count()}
    scelte = filtra(base, p, "fonte", versioni)
    # coppie distinte (fonte, scheda) contate qui: COUNT(DISTINCT) in PostgreSQL ordina tutte le menzioni ed è
    # più lento di un raggruppamento delle coppie
    coppie = (Mention.objects.filter(segment__document__version_id__in=versioni, entity__in=scelte).order_by()
              .values_list("segment__document__version__source_id", "entity_id").distinct())
    per_fonte = Counter(fonte for fonte, _ in coppie)
    titoli = dict(Source.objects.filter(pk__in=per_fonte).values_list("pk", "title"))
    return {"tipi": tipi, "stati": stati, "identificata": ident,
            "fonti": [{"id": f, "titolo": titoli[f], "n": n}
                      for f, n in sorted(per_fonte.items(), key=lambda x: (-x[1], titoli[x[0]]))]}


def riassunti(ids: list[int], versioni: list[int] | None = None) -> dict[int, dict]:
    """Per ogni scheda dell'elenco: in quali fonti compare e in che anni (date proprie dei documenti).

    In cache per pagina: le prime schede dell'elenco sono le più citate, e riassumerle è il passo che costa."""
    versioni = versioni if versioni is not None else id_versioni_in_uso()
    return memorizza("schede-riassunti", {"ids": ids, "versioni": versioni}, lambda: _riassunti(ids, versioni))[0]


def _riassunti(ids: list[int], versioni: list[int]) -> dict[int, dict]:
    canon = {pk: pk for pk in ids}
    for pk, verso in Entity.objects.filter(merged_into__in=ids).values_list("pk", "merged_into"):
        canon[pk] = verso
    men = Mention.objects.filter(entity_id__in=canon, segment__document__version_id__in=versioni)
    out: dict[int, dict] = {pk: {"fonti": [], "anni": None} for pk in ids}
    fonti: dict[int, Counter] = defaultdict(Counter)
    titoli = {}
    for eid, sid, tit, n in (men.values_list("entity_id", "segment__document__version__source_id",
                                             "segment__document__version__source__title")
                             .annotate(n=Count("pk"))):
        fonti[canon[eid]][sid] += n
        titoli[sid] = tit
    for pk, cont in fonti.items():
        out[pk]["fonti"] = [{"id": sid, "titolo": titoli[sid], "n": n} for sid, n in cont.most_common()]
    for eid, da, a, a2 in (men.values_list("entity_id").annotate(da=Min("segment__document__date_not_before"),
                                                                    a=Max("segment__document__date_not_before"),
                                                                    a2=Max("segment__document__date_not_after"))):
        if da is None:
            continue
        fine = max(x for x in (a, a2) if x is not None)
        prima = out[canon[eid]]["anni"]
        out[canon[eid]]["anni"] = {"da": min(da.year, prima["da"]) if prima else da.year,
                                   "a": max(fine.year, prima["a"]) if prima else fine.year}
    return out


def _vicini(segmenti: QuerySet, ids: list[int], kind: str, quanti: int) -> list[dict]:
    """Le schede di un tipo citate negli stessi passi, per numero di passi in comune."""
    rows = (Mention.objects.filter(segment_id__in=segmenti, entity__kind=kind).exclude(entity_id__in=ids)
            .values("entity_id", "entity__label", "entity__merged_into")
            .annotate(n=Count("segment_id", distinct=True)).order_by("-n", "entity__label")[:quanti * 2])
    uniti: dict[int, dict] = {}
    for r in rows:                                           # una variante ricondotta conta con la sua scheda
        pk = r["entity__merged_into"] or r["entity_id"]
        if pk in ids:
            continue
        uniti.setdefault(pk, {"id": pk, "label": "", "n": 0})["n"] += r["n"]
    for pk, label in Entity.objects.filter(pk__in=uniti).values_list("pk", "label"):
        uniti[pk]["label"] = label
    return sorted(uniti.values(), key=lambda v: (-v["n"], v["label"]))[:quanti]


def _dalle_menzioni(ids: list[int], versioni: list[int]) -> dict:
    """La parte del profilo che si ricava dalle menzioni: conteggi, forme, fonti, anni, compagni di passo."""
    men = Mention.objects.filter(entity_id__in=ids, segment__document__version_id__in=versioni)
    totale = men.count()
    per_prov = dict(men.values_list("provenance").annotate(n=Count("pk")))
    forme = [{"forma": f, "n": n} for f, n in men.values_list("surface").annotate(n=Count("pk")).order_by("-n", "surface")[:PRIMI_FORME]]
    fonti = [{"id": r["segment__document__version__source_id"], "titolo": r["segment__document__version__source__title"],
              "versione": r["segment__document__version_id"], "n": r["n"]}
             for r in (men.values("segment__document__version__source_id", "segment__document__version__source__title",
                                  "segment__document__version_id").annotate(n=Count("pk")).order_by("-n"))]
    anni: Counter = Counter()
    senza_data = 0
    for da, a in men.values_list("segment__document__date_not_before", "segment__document__date_not_after"):
        if da is None:
            senza_data += 1
            continue
        fine = a or da
        span = range(da.year, fine.year + 1)
        for anno in span:                                    # un atto datato a un intervallo pesa per la sua parte
            anni[anno] += 1 / len(span)
    segmenti = men.values("segment_id")
    return {
        "menzioni": {"totale": totale, "dal_testo": totale - per_prov.get(Provenance.INFERENCE, 0),
                     "inferite": per_prov.get(Provenance.INFERENCE, 0), "per_provenienza": per_prov},
        "forme": forme, "fonti": fonti,
        "anni": {"serie": [{"anno": k, "menzioni": round(v, 2)} for k, v in sorted(anni.items())],
                 "da": min(anni) if anni else None, "a": max(anni) if anni else None, "senza_data": senza_data},
        "persone": _vicini(segmenti, ids, Entity.Kind.PERSON, PRIMI_COMPAGNI),
        "luoghi": _vicini(segmenti, ids, Entity.Kind.PLACE, PRIMI_LUOGHI),
        "gruppi": _vicini(segmenti, ids, Entity.Kind.GROUP, PRIMI_GRUPPI),
    }


def profilo(entity: Entity) -> dict:
    """Riassunto della scheda per la pagina di profilo (REQ-UI-25).

    Ciò che viene dalle menzioni (per una persona citata in migliaia di passi è la parte che costa) sta nella cache
    finché i dati non cambiano; le relazioni, che si decidono una per una nella revisione, si leggono ogni volta."""
    versioni = id_versioni_in_uso()
    ids = [entity.pk, *Entity.objects.filter(merged_into=entity).values_list("pk", flat=True)]
    dalle_menzioni, _ = memorizza("schede-profilo", {"ids": ids, "versioni": versioni},
                                  lambda: _dalle_menzioni(ids, versioni))
    relazioni = []
    fatti = (Factoid.objects.filter(Q(subject_id__in=ids) | Q(obj_id__in=ids), kind=Factoid.Kind.RELATION,
                                    segment__document__version_id__in=versioni)
             .select_related("relation_type", "subject", "obj", "segment__document__version__source")
             .order_by("relation_type__label", "pk")[:MASSIMO_RELAZIONI])
    for f in fatti:
        soggetto = f.subject_id in ids
        altro = f.obj if soggetto else f.subject
        tipo = f.relation_type
        relazioni.append({
            "id": f.pk, "tipo": tipo.label if tipo else f.value,
            "lettura": (tipo.label if soggetto else (tipo.inverse_label or tipo.label)) if tipo else f.value,
            "categoria": tipo.core_category if tipo else "", "altro": {"id": altro.pk, "label": altro.label} if altro else None,
            "fonte": f.segment.document.version.source.title, "versione": f.segment.document.version_id,
            "documento": f.segment.document_id, "provenienza": f.provenance, "stato": f.status,
        })
    n_rel = (Factoid.objects.filter(Q(subject_id__in=ids) | Q(obj_id__in=ids), kind=Factoid.Kind.RELATION,
                                    segment__document__version_id__in=versioni).count())
    return {
        "scheda": entity.pk,
        "ricondotte": [{"id": pk, "label": lab} for pk, lab in Entity.objects.filter(pk__in=ids[1:]).order_by("label").values_list("pk", "label")],
        **dalle_menzioni,
        "relazioni": relazioni, "relazioni_totale": n_rel,
    }
