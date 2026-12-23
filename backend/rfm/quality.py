"""Indicatori di qualità di un corpus ed esito (accettato, riserva, quarantena).

Riferimenti: Wang e Strong 1996; Pipino, Lee e Wang 2002; Heinrich et al. 2018.
Gli indicatori sono rapporti tra 0 e 1 o numeri con soglia; quelli che il
prototipo non misura ancora valgono None e non incidono sull'esito.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from rfm.validation import metadati_mancanti

ACCETTATO = "accettato"
RISERVA = "accettato con riserva"
QUARANTENA = "in quarantena"
RIFIUTATO = "rifiutato"

DUP_RULES = {"voce_di_rinvio", "identificativo_condiviso_persone",
             "identificativo_condiviso_luoghi", "identificativo_condiviso_luoghi_variante"}


def _ratio(num: int, den: int) -> float | None:
    return round(num / den, 4) if den else None


def compute_indicators(corpus, validator, profile_rows: list[dict]) -> dict:
    ents = corpus.entities
    persons = [e for e in ents.values() if e.kind == "person" and e.id not in validator.excluded]
    places = [e for e in ents.values() if e.kind == "place"]

    def identified(e):
        return any(x not in validator.ignored_ids.get(e.id, set()) for x in e.external_ids)

    mentions = corpus.mentions
    traceable = sum(1 for m in mentions if m.segment_id and m.provenance and m.resp)
    valid = sum(1 for m in mentions if m.entity_id in ents)
    high_open = sum(1 for a in validator.anomalies
                    if a.severity == "alta" and a.decision_status != "rivista")
    dup_entities = set()
    for a in validator.anomalies:
        if a.rule in DUP_RULES:
            dup_entities.update(t.strip() for t in a.target.split(","))
            if "rinvio" in a.evidence:
                dup_entities.add(a.evidence["rinvio"])
    hi_med = [a for a in validator.anomalies if a.severity in ("alta", "media")]
    meta = corpus.meta
    fair = sum(1 for k in ("doi", "licence", "version") if k not in metadati_mancanti(meta)) / 3
    delay = None
    if meta.get("generated_on") and meta.get("imported_on"):
        delay = (date.fromisoformat(meta["imported_on"]) - date.fromisoformat(meta["generated_on"])).days

    return {
        "tracciabilita": _ratio(traceable, len(mentions)),
        "integrita": _ratio(valid, len(mentions)),
        "persone_identificate": _ratio(sum(1 for e in persons if identified(e)), len(persons)),
        "luoghi_identificati": _ratio(sum(1 for e in places if identified(e)), len(places)),
        "copertura_profilo": _ratio(sum(1 for r in profile_rows if r["stato"] != "assente"), len(profile_rows)),
        "precisione_moduli": None,
        "errori_fonte": None,
        "anomalie_alte_per_mille": round(high_open / len(mentions) * 1000, 2) if mentions else None,
        "duplicati_sospetti": _ratio(len(dup_entities), len(ents)),
        "conformita_schema": None,
        "ritardo_giorni": delay,
        "decisioni_riviste": _ratio(sum(1 for a in hi_med if a.decision_status == "rivista"), len(hi_med)),
        "metadati_fair": round(fair, 4),
    }


def load_thresholds(path: str | Path) -> list[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8"))["indicators"]


def evaluate(indicators: dict, thresholds: list[dict]) -> dict:
    """Confronta gli indicatori con le soglie e ricava l'esito del corpus."""
    details = []
    for t in thresholds:
        v = indicators.get(t["code"])
        level = "ok"
        if v is None:
            level = "non misurato"
        elif t.get("informative"):
            level = "informativo"
        else:
            bad = (lambda x, s: x < s) if t["direction"] == "min" else (lambda x, s: x > s)
            if "critical" in t and not t.get("publication_only") and bad(v, t["critical"]):
                level = "critico"
            elif bad(v, t["attention"]):
                level = "attenzione"
        details.append({"code": t["code"], "label": t["label"], "valore": v, "livello": level,
                        "solo_pubblicazione": bool(t.get("publication_only"))})
    corpus_levels = [d["livello"] for d in details if not d["solo_pubblicazione"]]
    if "critico" in corpus_levels:
        outcome = QUARANTENA
    elif "attenzione" in corpus_levels:
        outcome = RISERVA
    else:
        outcome = ACCETTATO
    publishable = outcome == ACCETTATO and all(d["livello"] in ("ok", "informativo", "non misurato") for d in details)
    return {"esito": outcome, "pubblicabile": publishable, "indicatori": details}
