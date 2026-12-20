"""Riferimenti dei passi nelle edizioni d'origine (REQ-CON-10), per le versioni importate prima che il connettore li
conservasse.

Si rilegge l'originale conservato con il connettore e si abbinano i passi per posizione (``index``), controllando che
il testo sia lo stesso: se il connettore oggi legge il testo in un altro modo, il passo non si tocca e si conta tra
quelli «diversi». Una versione così va rielaborata (``rielabora_versione``) per avere tutti i riferimenti.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path

from django.conf import settings

from apps.sources.models import Segment, SourceVersion

CONNETTORI = ("textor",)


def riempi(fonte: str | None = None, rifai: bool = False) -> dict:
    """Per ogni versione Textor (di una fonte, se data) i riferimenti mancanti; con ``rifai`` anche quelli presenti."""
    from apps.sources import opzioni
    esito: Counter = Counter()
    errori: list[str] = []
    versioni = SourceVersion.objects.filter(source__connector__in=CONNETTORI).select_related("source").order_by("pk")
    if fonte:
        versioni = versioni.filter(source__slug=fonte)
    for v in versioni:
        passi = Segment.objects.filter(document__version=v)
        if not rifai and not passi.filter(riferimento={}).exists():
            esito["versioni_complete"] += 1
            continue
        try:
            corpus = opzioni.connettore(v.source.connector).load(Path(settings.SOURCE_STORE) / v.file_path, v.source.slug)
        except Exception as exc:  # noqa: BLE001 — originale mancante o illeggibile: si dice e si va avanti
            esito["versioni_illeggibili"] += 1
            errori.append(f"{v.source.slug} (versione {v.pk}): {type(exc).__name__}: {exc}"[:300])
            continue
        letti = {s.index: s for s in corpus.segments}
        cambiati = []
        for p in passi.only("pk", "index", "text", "riferimento").iterator(chunk_size=5000):
            s = letti.get(p.index)
            if s is None or s.text.strip() != p.text.strip():
                esito["passi_diversi"] += 1
                continue
            if s.rif and s.rif != p.riferimento:
                p.riferimento = s.rif
                cambiati.append(p)
        Segment.objects.bulk_update(cambiati, ["riferimento"], batch_size=2000)
        esito["passi_aggiornati"] += len(cambiati)
        esito["versioni_lette"] += 1
    return {**esito, "errori": errori}
