"""Statistiche di un'edizione per capirne la qualità nella revisione (REQ-VAL-G6).

Che cosa c'è (documenti, menzioni, persone, luoghi, relazioni) e quanto è affidabile: datazione dei documenti,
provenienza e certezza delle menzioni, schede identificate con un archivio di autorità, luoghi con coordinate,
schede citate una sola volta, rete di co-presenza. Sono descrittive e si leggono accanto agli indicatori della
valutazione e alle anomalie: una fonte con poche persone identificate, molte inferenze o molte schede citate una
volta sola dà reti più fragili. Riferimenti: Wang, Strong 1996, doi:10.1080/07421222.1996.11518099 (dimensioni
della qualità dei dati); Düring 2016, doi:10.1093/oso/9780198748519.003.0011 (affidabilità delle misure di
centralità con fonti storiche frammentarie).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from __future__ import annotations

from collections import Counter

import networkx as nx
from django.core.cache import cache
from django.db.models import Count, Max, Min, Q

from apps.factoids.models import Factoid, Mention, Provenance, ReviewStatus
from apps.prosopography.models import Entity, ExternalId
from apps.sources.models import Document, Segment, SourceVersion

PRIMI = 5
#: chiavi della fonte stessa, non di un archivio di autorità: non contano come identificazione
SCHEMI_DELLA_FONTE = ("source",)


def _quota(parte: int, tutto: int) -> float | None:
    return round(parte / tutto, 4) if tutto else None


def _rete(versione: SourceVersion) -> dict:
    """Rete delle persone per co-presenza nella frase, con le menzioni inferite (sono spesso le sole identificazioni)."""
    from apps.networks.services import collect_units, graph_from_units
    u = collect_units([versione], ["person"], "sentence", include_inferred=True)
    g = graph_from_units(u)
    persone = len(u.counts)
    comps = sorted((len(c) for c in nx.connected_components(g)), reverse=True) if g.number_of_nodes() else []
    con_legami = sum(1 for n in g.nodes if g.degree(n) > 0)
    return {
        "persone": persone, "legami": g.number_of_edges(),
        "densita": round(nx.density(g), 4) if g.number_of_nodes() > 1 else 0,
        "componenti": len(comps), "quota_componente_principale": _quota(comps[0] if comps else 0, persone),
        "persone_senza_legami": persone - con_legami,
    }


def calcola(versione: SourceVersion) -> dict:
    docs = Document.objects.filter(version=versione)
    n_docs = docs.count()
    datati = docs.filter(Q(date_not_before__isnull=False) | Q(date_not_after__isnull=False)).count()
    span = docs.aggregate(a=Min("date_not_before"), b=Max("date_not_after"))
    menzioni = Mention.objects.filter(segment__document__version=versione)
    n_men = menzioni.count()
    per_tipo = dict(menzioni.values_list("entity__kind").annotate(n=Count("pk")))
    per_prov = dict(menzioni.values_list("provenance").annotate(n=Count("pk")))
    per_cert = dict(menzioni.values_list("cert").annotate(n=Count("pk")))
    riviste = menzioni.exclude(status=ReviewStatus.UNREVIEWED).count()

    entita = Counter(dict(menzioni.values_list("entity_id").annotate(n=Count("pk"))))
    schede = {e.pk: e for e in Entity.objects.filter(pk__in=entita)}
    ids_esterni = ExternalId.objects.filter(entity_id__in=entita, ignored=False).exclude(scheme__in=SCHEMI_DELLA_FONTE)
    con_id = set(ids_esterni.values_list("entity_id", flat=True))
    archivi = dict(ids_esterni.values_list("scheme").annotate(n=Count("entity_id", distinct=True)))

    def per(kind: str) -> dict:
        ids = [pk for pk, e in schede.items() if e.kind == kind]
        primi = sorted(ids, key=lambda pk: (-entita[pk], schede[pk].label))[:PRIMI]
        out = {
            "schede": len(ids), "menzioni": per_tipo.get(kind, 0),
            "identificate": _quota(sum(1 for pk in ids if pk in con_id), len(ids)),
            "citate_una_volta": _quota(sum(1 for pk in ids if entita[pk] == 1), len(ids)),
            "provvisorie": _quota(sum(1 for pk in ids if schede[pk].provisional), len(ids)),
            "ricondotte": sum(1 for pk in ids if schede[pk].merged_into_id),
            "piu_citate": [{"id": pk, "label": schede[pk].label, "menzioni": entita[pk]} for pk in primi],
        }
        if kind == "place":
            out["con_coordinate"] = _quota(sum(1 for pk in ids if schede[pk].latitude is not None), len(ids))
        return out

    fattoidi = Factoid.objects.filter(segment__document__version=versione)
    tipi_rel = (fattoidi.filter(kind=Factoid.Kind.RELATION, relation_type__isnull=False)
                .values_list("relation_type__label").annotate(n=Count("pk")).order_by("-n")[:PRIMI])
    return {
        "versione": versione.pk,
        "documenti": {"totale": n_docs, "datati": datati, "quota_datati": _quota(datati, n_docs),
                      "segmenti": Segment.objects.filter(document__version=versione).count(),
                      "dal": span["a"].year if span["a"] else None, "al": span["b"].year if span["b"] else None},
        "menzioni": {
            "totale": n_men, "per_documento": round(n_men / n_docs, 2) if n_docs else None,
            "per_tipo": per_tipo,
            "dal_testo": _quota(per_prov.get(Provenance.EDITION, 0), n_men),
            "inferite": _quota(per_prov.get(Provenance.INFERENCE, 0), n_men),
            "per_provenienza": per_prov,
            "certezza": {k: _quota(per_cert.get(k, 0), n_men) for k in ("high", "medium", "low")},
            "riviste": _quota(riviste, n_men),
        },
        "persone": per("person"), "luoghi": per("place"), "gruppi": per("group"),
        "archivi_di_autorita": archivi,
        "relazioni": {
            "fattoidi": dict(fattoidi.values_list("kind").annotate(n=Count("pk"))),
            "tipi_piu_frequenti": [{"tipo": t, "n": n} for t, n in tipi_rel],
            "rete_persone": _rete(versione),
        },
        "dal_connettore": (versione.meta or {}).get("statistiche", {}),
    }


def statistiche(versione: SourceVersion) -> dict:
    """Con una cache: cambiano solo se l'edizione si rielabora."""
    chiave = f"statistiche-edizione:{versione.pk}:{(versione.meta or {}).get('rielaborata_il', '')}"
    if (s := cache.get(chiave)) is None:
        s = calcola(versione)
        cache.set(chiave, s, 24 * 3600)
    return s
