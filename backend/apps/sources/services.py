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
from datetime import date
from pathlib import Path

from django.conf import settings
from django.db import transaction

from apps.factoids.models import Mention
from apps.prosopography.models import Entity, ExternalId
from apps.quality.controls import findings_from_validator, start_run, sync
from apps.quality.models import MappingRule, Threshold, ThresholdProfile, ValidationRun
from apps.sources.models import Document, Segment, Source, SourceVersion
from rfm import plugins
from rfm.diagnosis import diagnose
from rfm.quality import compute_indicators, evaluate, load_thresholds
from rfm.validation import Validator


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _sha256(path: Path) -> str:
    """Impronta di un file così come distribuito; per una cartella, dell'elenco ordinato dei suoi file."""
    if path.is_file():
        return _file_sha256(path)
    h = hashlib.sha256()
    for f in sorted(p for p in path.rglob("*") if p.is_file()):
        h.update(f"{f.relative_to(path).as_posix()}\0{_file_sha256(f)}\n".encode())
    return h.hexdigest()


SCHEMES = (("wikidata.org", "wikidata"), ("geonames.org", "geonames"), ("pleiades.stoa.org", "pleiades"),
           ("viaf.org", "viaf"), ("d-nb.info/gnd", "gnd"))


def _scheme(value: str) -> str:
    return next((name for pattern, name in SCHEMES if pattern in value), "uri")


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
    connector = plugins.get("connector", source.connector).factory()
    file_sha = _sha256(path)
    # il connettore può dare un'impronta del contenuto che ignora le parti rigenerate a ogni esportazione
    sha = (connector.content_fingerprint(path) if hasattr(connector, "content_fingerprint") and path.is_file()
           else file_sha)
    existing = (SourceVersion.objects.filter(source=source, sha256=sha).first()
                or SourceVersion.objects.filter(source=source, sha256=file_sha).first())
    if existing:
        return existing

    store = Path(settings.SOURCE_STORE) / source.slug
    store.mkdir(parents=True, exist_ok=True)
    if path.is_dir():                      # l'originale si conserva con l'impronta del file così come scaricato
        stored = store / file_sha
        if not stored.exists():
            shutil.copytree(path, stored)
    else:
        stored = store / f"{file_sha}{path.suffix or '.xml'}"
        if not stored.exists():
            shutil.copyfile(path, stored)

    # gli authority file (luoghi, persone) si conservano con l'originale: ricontrolli e ripristini li ritrovano
    if hasattr(connector, "authority_used"):
        companion = stored.parent / f"{stored.name}-autorita"
        for f in connector.authority_used(path):
            companion.mkdir(exist_ok=True)
            if not (companion / f.name).exists():
                shutil.copyfile(f, companion / f.name)
    corpus = connector.load(stored, source.slug)
    corpus.meta["file"] = path.name
    # diagnosi propria del connettore se c'è (fonti documentarie, archivi zip), altrimenti quella generale
    profile_rows = connector.diagnose(corpus, stored) if hasattr(connector, "diagnose") else diagnose(corpus, str(stored))
    validator = Validator(settings.RFM_CONFIG_DIR / "policy.json").run(corpus)
    indicators = compute_indicators(corpus, validator, profile_rows)
    evaluation = evaluate(indicators, current_thresholds(list(source.corpora.values_list("id", flat=True))))

    version = SourceVersion.objects.create(
        source=source, label=corpus.meta.get("version") or corpus.meta.get("textor_version") or "",
        doi=corpus.meta.get("doi") or "",
        sha256=sha, file_path=str(stored.relative_to(settings.SOURCE_STORE)), meta=corpus.meta, diagnosis=profile_rows,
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
        if obj.latitude is None and e.attrs.get("lat") is not None:
            obj.latitude, obj.longitude = e.attrs["lat"], e.attrs["lon"]
        obj.save()
        entity_map[e.id] = obj
        ExternalId.objects.get_or_create(entity=obj, scheme="source", value=e.id)
        # un'identificazione dedotta da un modulo porta la sua certezza anche sugli identificativi esterni
        cert_ids = (e.attrs.get("identificazione") or {}).get("cert", "high")
        for x in e.external_ids:
            scheme = _scheme(x)
            ext, _ = ExternalId.objects.get_or_create(entity=obj, scheme=scheme, value=x, defaults={"cert": cert_ids})
            if x in ignored and not ext.ignored:
                ext.ignored = True
                ext.save(update_fields=["ignored"])
    for child, parent in validator.canonical.items():
        a, b = entity_map[child], entity_map[validator.canonical_id(parent)]
        if a.pk != b.pk:
            a.merged_into = b
            a.save(update_fields=["merged_into"])

    # documenti e segmenti: una cronaca diventa un documento per sezione; una fonte documentaria
    # porta le sue unità (carte, lettere, registrazioni) con tipologia, date e attributi
    docs: dict[str, Document] = {}
    seg_map: dict[str, Segment] = {}
    segments_by_div = defaultdict(list)
    for s in corpus.segments:
        segments_by_div[s.div].append(s)
    for div, d in corpus.documents.items():
        attrs = dict(d.get("attrs", {}))
        if attrs.get("luogo") in entity_map:
            attrs["luogo"] = entity_map[attrs["luogo"]].pk
        held = div in validator.dates_held
        if held:
            attrs["data_esclusa"] = "decisione della validazione"
        docs[div] = Document.objects.create(
            version=version, xml_id=d.get("xml_id") or div, title=(d.get("title") or div)[:500],
            doc_type=(d.get("doc_type") or "")[:50], attrs=attrs,
            date_not_before=None if held or not d.get("not_before") else date.fromisoformat(d["not_before"]),
            date_not_after=None if held or not d.get("not_after") else date.fromisoformat(d["not_after"]),
            date_cert=(d.get("date_cert") or "")[:10] if not held else "")
    for div, segs in segments_by_div.items():
        doc = docs.get(div)
        if doc is None:
            doc = Document.objects.create(version=version, xml_id=div,
                                          title=f"{corpus.meta.get('title', '')} – {div}",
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

    # primo controllo della versione: registrato, con le anomalie e le decisioni predefinite
    run = start_run(ValidationRun.Scope.VERSION, ValidationRun.Trigger.IMPORT, version)
    sync(version, findings_from_validator(validator), run)
    return version
