"""Importazione di una versione di fonte: connettore, diagnosi, validazione,
indicatori, esito, e salvataggio nell'archivio di lavoro.

La fonte non viene mai modificata: il file originale è copiato nell'archivio
delle fonti con la sua impronta, e tutto ciò che il portale aggiunge sta in
tabelle separate con provenienza e responsabile.
"""
from __future__ import annotations

import hashlib
import shutil
from collections import defaultdict
from pathlib import Path

from django.conf import settings
from django.db import transaction

from apps.factoids.models import Mention
from apps.prosopography.models import Entity, ExternalId
from apps.quality.models import Anomaly, MappingRule, Threshold, ThresholdProfile
from apps.sources.models import Document, Segment, Source, SourceVersion
from rfm import plugins
from rfm.diagnosis import diagnose
from rfm.quality import compute_indicators, evaluate, load_thresholds
from rfm.validation import Validator


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _wikidata(ids: list[str]) -> list[str]:
    return [x for x in ids if "wikidata.org" in x]


def current_thresholds(corpus_ids: list[int] | None = None) -> list[dict]:
    """Soglie del profilo predefinito, con eventuali deroghe per corpus; altrimenti i valori di sistema."""
    profile = ThresholdProfile.objects.filter(is_default=True).first()
    base = load_thresholds(settings.RFM_CONFIG_DIR / "thresholds.json")
    if not profile:
        return base
    by_code = {t["code"]: dict(t) for t in base}
    rows = Threshold.objects.filter(profile=profile, corpus__isnull=True)
    overrides = Threshold.objects.filter(profile=profile, corpus_id__in=corpus_ids or [])
    for row in list(rows) + list(overrides):
        t = by_code.setdefault(row.indicator, {"code": row.indicator, "label": row.indicator})
        t.update({k: v for k, v in {
            "direction": row.direction or t.get("direction"), "attention": row.attention,
            "critical": row.critical, "informative": row.informative,
            "publication_only": row.publication_only}.items() if v is not None})
    return list(by_code.values())


def _resolve_entity(e, connector: str, existing_by_source: dict, existing_by_wikidata: dict, ignored: set[str]):
    """Riusa un'entità già nel portale: stessa voce della fonte, regola di mappatura, poi Wikidata (adattare)."""
    if e.id in existing_by_source:
        return existing_by_source[e.id], False
    rule = MappingRule.objects.filter(connector=connector, source_key=e.id).select_related("entity").first()
    if rule:
        return rule.entity, False
    for qid in _wikidata(e.external_ids):
        if qid not in ignored and qid in existing_by_wikidata:
            return existing_by_wikidata[qid], False
    return Entity(kind=e.kind, label=e.label, attrs=dict(e.attrs)), True


@transaction.atomic
def import_version(source: Source, path: str | Path) -> SourceVersion:
    path = Path(path)
    sha = _sha256(path)
    existing = SourceVersion.objects.filter(source=source, sha256=sha).first()
    if existing:
        return existing

    store = Path(settings.SOURCE_STORE) / source.slug
    store.mkdir(parents=True, exist_ok=True)
    stored = store / f"{sha}{path.suffix or '.xml'}"
    if not stored.exists():
        shutil.copyfile(path, stored)

    connector = plugins.get("connector", source.connector).factory()
    corpus = connector.load(stored, source.slug)
    profile_rows = diagnose(corpus, str(stored))
    validator = Validator(settings.RFM_CONFIG_DIR / "policy.json").run(corpus)
    indicators = compute_indicators(corpus, validator, profile_rows)
    evaluation = evaluate(indicators, current_thresholds(list(source.corpora.values_list("id", flat=True))))

    version = SourceVersion.objects.create(
        source=source, label=corpus.meta.get("textor_version") or "", doi=corpus.meta.get("doi") or "",
        sha256=sha, file_path=str(stored), meta=corpus.meta, diagnosis=profile_rows,
        indicators=indicators, evaluation=evaluation, outcome=evaluation["esito"],
    )

    # entità: riuso o creazione, con identificativi esterni e scelte della validazione
    existing_by_source = {x.value: x.entity for x in ExternalId.objects.filter(scheme="source").select_related("entity")}
    existing_by_wikidata = {x.value: x.entity for x in
                            ExternalId.objects.filter(scheme="wikidata", ignored=False).select_related("entity")}
    entity_map: dict[str, Entity] = {}
    for e in corpus.entities.values():
        ignored = validator.ignored_ids.get(e.id, set())
        obj, created = _resolve_entity(e, source.connector, existing_by_source, existing_by_wikidata, ignored)
        if e.id in validator.excluded:
            obj.attrs["escluso_dalle_reti"] = True
        obj.save()
        entity_map[e.id] = obj
        ExternalId.objects.get_or_create(entity=obj, scheme="source", value=e.id)
        for x in e.external_ids:
            scheme = "wikidata" if "wikidata.org" in x else "uri"
            ext, _ = ExternalId.objects.get_or_create(entity=obj, scheme=scheme, value=x)
            if x in ignored and not ext.ignored:
                ext.ignored = True
                ext.save(update_fields=["ignored"])
    for child, parent in validator.canonical.items():
        a, b = entity_map[child], entity_map[validator.canonical_id(parent)]
        if a.pk != b.pk:
            a.merged_into = b
            a.save(update_fields=["merged_into"])

    # documenti e segmenti: una cronaca diventa un documento per sezione
    docs: dict[str, Document] = {}
    seg_map: dict[str, Segment] = {}
    segments_by_div = defaultdict(list)
    for s in corpus.segments:
        segments_by_div[s.div].append(s)
    for div, segs in segments_by_div.items():
        doc = Document.objects.create(version=version, xml_id=div, title=f"{corpus.meta.get('title', '')} – {div}",
                                      doc_type="cronaca" if source.kind == Source.Kind.NARRATIVA else "")
        docs[div] = doc
        created = Segment.objects.bulk_create([
            Segment(document=doc, level=s.level, division=div, paragraph=s.paragraph, index=s.index, text=s.text)
            for s in segs])
        seg_map.update({s.id: obj for s, obj in zip(segs, created)})

    Mention.objects.bulk_create([
        Mention(segment=seg_map[m.segment_id], entity=entity_map[m.entity_id], start=m.start, end=m.end,
                surface=m.surface[:500], source_key=m.key or "", provenance=m.provenance, resp=m.resp, cert=m.cert)
        for m in corpus.mentions if m.entity_id in entity_map], batch_size=2000)

    Anomaly.objects.bulk_create([
        Anomaly(version=version, code=a.id, level=a.level, rule=a.rule, severity=a.severity, target=a.target,
                message=a.message, evidence=a.evidence, decision=a.decision)
        for a in validator.anomalies])
    return version
