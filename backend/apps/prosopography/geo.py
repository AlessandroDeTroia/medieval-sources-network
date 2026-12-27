"""Arricchimento geografico delle entità luogo (REQ-ARR-16).

Riempie le coordinate dei luoghi che hanno un identificativo Wikidata e nessuna coordinata. Non
sovrascrive mai le coordinate venute dalla fonte (per esempio da ``luoghi.xml`` di Mezzogiorno
medievale). Ogni coordinata aggiunta dichiara in ``attrs["coordinate"]`` modulo e versione, fonte,
QID, precisione, data e certezza (REQ-ARR-02); resta un'inferenza finché uno studioso non la convalida
(REQ-ARR-03). Rieseguire il modulo aggiorna solo le coordinate che il modulo stesso aveva scritto.

Medieval Sources Network – opera di Alessandro De Troia
(alessandrodetroia@gmail.com, ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from datetime import date

from django.db import transaction

from apps.prosopography.decisioni import identificativi
from apps.prosopography.models import Entity
from rfm import geo

MODULE = "geo-wikidata"
VERSION = "0.1.0"


def candidates():
    """Luoghi con QID senza coordinate, o con coordinate scritte da questo modulo e non ancora convalidate."""
    out = []
    noti = identificativi(["wikidata"])                 # anche quelli delle schede unite (REQ-ARR-38)
    for e in Entity.objects.filter(kind="place", merged_into__isnull=True):
        scritte = e.attrs.get("coordinate") or {}
        mine = scritte.get("modulo", "").startswith(MODULE) and not scritte.get("convalidate_da")
        if e.latitude is not None and not mine:
            continue                                    # coordinate della fonte: non si toccano
        qids = [geo.qid(x.value) for x in noti.get(e.pk, ())]
        qids = [q for q in qids if q]
        if qids:
            out.append((e, qids[0]))
    return out


@transaction.atomic
def enrich(fetch: geo.Fetch = geo.http_fetch, today: date | None = None, pause: float = 1.0) -> dict:
    todo = candidates()
    found = geo.lookup([q for _, q in todo], fetch, pause)
    stats = {"candidati": len(todo), "con_coordinate": 0, "senza_P625": 0}
    for e, q in todo:
        c = found.get(q)
        if not c:
            stats["senza_P625"] += 1
            if (e.attrs.get("coordinate") or {}).get("modulo", "").startswith(MODULE):
                e.latitude = e.longitude = None          # Wikidata non le ha più: si tolgono le nostre
                e.attrs.pop("coordinate", None)
                e.save(update_fields=["latitude", "longitude", "attrs"])
            continue
        e.latitude, e.longitude = c["lat"], c["lon"]
        e.attrs = {**e.attrs, "coordinate": {
            "modulo": f"{MODULE} v{VERSION}", "fonte": "wikidata", "qid": q, "proprieta": "P625",
            "precisione": c["precisione"], "data": (today or date.today()).isoformat(), "certezza": "medium",
            "provenienza": "prov-inference",
        }}
        e.save(update_fields=["latitude", "longitude", "attrs"])
        stats["con_coordinate"] += 1
    return stats
