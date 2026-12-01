"""Modulo di coreferenza a regole (prototipo).

Aggiunge menzioni inferite per i riferimenti non marcati (es. 'princeps'
per Manfredi). Le menzioni prodotte sono annotazioni separate: provenienza
'prov-inference', responsabile il modulo con la sua versione, certezza
dichiarata. Non tocca le menzioni della fonte.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from rfm.model import Mention


def apply_rule(corpus, rule_path: str | Path) -> list[Mention]:
    rule = json.loads(Path(rule_path).read_text(encoding="utf-8"))
    target = next(e.id for e in corpus.entities.values() if e.label == rule["target_key"])
    pat = re.compile(rule["pattern"], re.I)
    divisions = set(rule["divisions"])
    resp = f"{rule['module']} v{rule['version']}"

    spans_by_seg: dict[str, list[tuple[int, int]]] = {}
    for m in corpus.mentions:
        spans_by_seg.setdefault(m.segment_id, []).append((m.start, m.end))

    added = []
    for seg in corpus.segments:
        if seg.div not in divisions:
            continue
        spans = spans_by_seg.get(seg.id, [])
        for hit in pat.finditer(seg.text):
            # salta le parole che fanno gia' parte di un nome marcato
            if any(a <= hit.start() < b for a, b in spans):
                continue
            added.append(Mention(
                id=f"{corpus.source_id}#inf{len(added)}", entity_id=target, segment_id=seg.id,
                start=hit.start(), end=hit.end(), surface=hit.group(0),
                provenance=rule["provenance"], resp=resp, cert=rule["cert"],
            ))
    return added
