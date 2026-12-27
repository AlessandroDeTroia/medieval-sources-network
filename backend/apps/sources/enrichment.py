"""Moduli di arricchimento applicati a una versione già importata.

Coreferenza a regole: aggiunge menzioni inferite per i riferimenti non marcati
(es. «princeps» per Manfredi). Le menzioni prodotte restano separate da quelle
della fonte: provenienza «prov-inference», responsabile il modulo con la sua
versione, certezza dichiarata. Riapplicare la regola sostituisce le menzioni
che la stessa regola aveva prodotto e nessuno ha rivisto, senza toccare le altre.

Riferimento: Lee et al. 2013 (coreferenza deterministica a regole ordinate per precisione).

Medieval Sources Network – opera di Alessandro De Troia
(alessandrodetroia@gmail.com, ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from django.db import transaction

from apps.factoids.models import Mention, Provenance, ReviewStatus
from apps.networks.cache import invalida
from apps.sources.models import Segment, SourceVersion


@transaction.atomic
def apply_coreference_rule(version: SourceVersion, rule_path: str | Path, documenti: list[int] | None = None) -> int:
    """Quante menzioni aggiunge. Con ``documenti`` si guarda solo in quelli (REQ-AGG-04)."""
    rule = json.loads(Path(rule_path).read_text(encoding="utf-8"))
    resp = f"{rule['module']} v{rule['version']}"
    source_mentions = Mention.objects.filter(segment__document__version=version)
    # la scheda si cerca dove la marcatura vale ancora: una menzione rifiutata o spostata porterebbe a un'altra (REQ-ARR-38)
    buone = source_mentions.exclude(status__in=(ReviewStatus.REJECTED, ReviewStatus.CORRECTED))
    target = next((e for qs in (buone, source_mentions) for filtro in ("source_key", "entity__label")
                   if (e := qs.filter(**{filtro: rule["target_key"]}).values_list("entity", flat=True).first())), None)
    if target is None:
        raise ValueError(f"Entità «{rule['target_key']}» non trovata nella versione {version.pk}")

    # la regola si può riapplicare; ciò che uno studioso ha già rivisto resta, e lì sotto non si ripropone
    qui = {"document__version": version} if documenti is None else {"document__in": documenti}
    source_mentions.filter(resp=resp, status=ReviewStatus.UNREVIEWED, segment__in=Segment.objects.filter(**qui)).delete()
    pattern = re.compile(rule["pattern"], re.I)
    segments = (Segment.objects.filter(**qui, document__xml_id__in=rule["divisions"])
                .prefetch_related("mentions"))
    new = []
    for seg in segments.iterator(chunk_size=2000):
        spans = [(m.start, m.end) for m in seg.mentions.all()]
        for hit in pattern.finditer(seg.text):
            if any(a <= hit.start() < b for a, b in spans):     # parola già dentro un nome marcato
                continue
            new.append(Mention(segment=seg, entity_id=target, start=hit.start(), end=hit.end(),
                               surface=hit.group(0), source_key="", provenance=Provenance.INFERENCE,
                               resp=resp, cert=rule["cert"]))
    Mention.objects.bulk_create(new, batch_size=2000)
    invalida(versioni=[version.pk])                                  # bulk_create non manda i segnali: le cache vanno rifatte
    return len(new)
