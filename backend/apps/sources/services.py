"""Importazione di una versione di fonte: connettore, diagnosi, validazione,
indicatori, esito, e salvataggio nell'archivio di lavoro.

La fonte non viene mai modificata: il file originale è copiato nell'archivio
delle fonti con la sua impronta, e tutto ciò che il portale aggiunge sta in
tabelle separate con provenienza e responsabile.
"""
from __future__ import annotations

import hashlib
import json
import shutil
from collections import defaultdict
from datetime import date
from pathlib import Path

from django.conf import settings
from django.db import transaction

from apps.factoids.models import Mention
from apps.networks.cache import invalida
from apps.prosopography.models import Entity, ExternalId
from apps.quality.controls import findings_from_validator, start_run, sync
from apps.quality.models import MappingRule, Threshold, ThresholdProfile, ValidationRun
from apps.sources import conflitti, conservazione, mirata, opzioni, versioni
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


def _stesso_tipo(a: str, b: str) -> bool:
    """Un'istituzione può essere un luogo o un gruppo per un'altra edizione (un'abbazia, una curia); una persona, un
    luogo e un gruppo non sono mai la stessa scheda, anche se l'edizione dà loro lo stesso elemento Wikidata."""
    return a == b or {a, b} in ({"institution", "place"}, {"institution", "group"})


def _resolve_entity(e, connector: str, existing_by_source: dict, existing_by_wikidata: dict, ignored: set[str]):
    """Riusa un'entità già nel portale: stessa voce della fonte, regola di mappatura, poi Wikidata (adattare).

    Con Wikidata conta anche il tipo (REQ-ARR-37): i «Greci», gruppo, con l'elemento dell'Impero bizantino non
    finiscono sul luogo. Tra più schede con lo stesso elemento si preferisce quella dello stesso tipo."""
    if e.id in existing_by_source:
        return existing_by_source[e.id], False
    rule = MappingRule.objects.filter(connector=connector, source_key=e.id).select_related("entity").first()
    if rule:
        return rule.entity, False
    for qid in _wikidata(e.external_ids):
        if qid in ignored:
            continue
        schede = [x for x in existing_by_wikidata.get(qid, ()) if _stesso_tipo(x.kind, e.kind)]
        if schede:
            return next((x for x in schede if x.kind == e.kind), schede[0]), False
    return Entity(kind=e.kind, label=e.label, attrs=dict(e.attrs)), True


@transaction.atomic
def import_version(source: Source, path: str | Path) -> SourceVersion:
    path = Path(path)
    connector = opzioni.connettore(source.connector)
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
    version = SourceVersion(source=source, sha256=sha, file_path=str(stored.relative_to(settings.SOURCE_STORE)))
    in_uso_prima = versioni.in_uso(source)
    _costruisci(version, corpus, connector, stored, ValidationRun.Trigger.IMPORT)
    if in_uso_prima is not None:                 # ciò che è stato deciso sulla versione di prima vale anche in questa
        conservazione.riporta(in_uso_prima, version)
    return version


def _analizza(version: SourceVersion, corpus, connector, stored: Path):
    """Diagnosi, validazione, indicatori ed esito del corpus letto dal connettore."""
    source = version.source
    # diagnosi propria del connettore se c'è (fonti documentarie, archivi zip), altrimenti quella generale
    profile_rows = connector.diagnose(corpus, stored) if hasattr(connector, "diagnose") else diagnose(corpus, str(stored))
    # schema dichiarato e confronto con la versione precedente: le loro segnalazioni passano dalla politica
    schema, conf = versioni.prepara(version, corpus, connector, stored)
    validator = Validator(settings.RFM_CONFIG_DIR / "policy.json").run(corpus)
    indicators = compute_indicators(corpus, validator, profile_rows)
    indicators["conformita_schema"] = schema.get("conformita")
    thresholds = current_thresholds(list(source.corpora.values_list("id", flat=True)))
    versioni.regressioni_indicatori(version, indicators, thresholds, validator, conf,
                                    validator.policy.get("parametri", {}).get("confronto_versioni"))
    evaluation = evaluate(indicators, thresholds)
    version.schema, version.confronto = schema, conf
    return profile_rows, validator, indicators, evaluation


def _decisa_a_mano(e: Entity, tipi: set[str]) -> str:
    """L'ultima decisione di una persona sulla scheda, tra quelle dei tipi dati (la storia della scheda la ricorda)."""
    return next((v["tipo"] for v in reversed(e.attrs.get("storia") or []) if v.get("tipo") in tipi), "")


def _costruisci(version: SourceVersion, corpus, connector, stored: Path, trigger: str, letto=None,
                solo_cambiati: bool = False) -> dict | None:
    """Salva (o risalva) una versione: metadati e indicatori, entità, documenti, segmenti, menzioni e il
    primo controllo. Serve all'importazione e alla rielaborazione (rielabora_versione), che con ``letto`` porta le
    decisioni sui passi nuovi prima dei controlli: restituisce ciò che ``letto`` restituisce. ``letto`` riceve i
    documenti rimasti dov'erano: con ``solo_cambiati`` quelli in cui la lettura non cambia niente (REQ-AGG-04)."""
    source = version.source
    profile_rows, validator, indicators, evaluation = _analizza(version, corpus, connector, stored)
    version.label = corpus.meta.get("version") or corpus.meta.get("textor_version") or ""
    version.doi = corpus.meta.get("doi") or ""
    version.meta, version.diagnosis = corpus.meta, profile_rows
    version.indicators, version.evaluation = indicators, evaluation
    # un esito cambiato a mano (con motivazione) resta; altrimenti segue la valutazione
    if not (version.pk and (version.outcome_reason or "").strip()):
        version.outcome = evaluation["esito"]
    version.save()


    # entità: riuso o creazione, con identificativi esterni e scelte della validazione
    existing_by_source = {x.value: x.entity for x in ExternalId.objects.filter(scheme="source").select_related("entity")}
    existing_by_wikidata = defaultdict(list)                         # la più recente per prima
    for x in ExternalId.objects.filter(scheme="wikidata", ignored=False).select_related("entity").order_by("-pk"):
        existing_by_wikidata[x.value].append(x.entity)
    entity_map: dict[str, Entity] = {}
    for e in corpus.entities.values():
        ignored = validator.ignored_ids.get(e.id, set())
        obj, created = _resolve_entity(e, source.connector, existing_by_source, existing_by_wikidata, ignored)
        # chi ha rimesso la scheda nelle reti, o ne ha deciso le unioni, prevale sulla regola che la rilegge
        if e.id in validator.excluded and _decisa_a_mano(obj, {"includi", "escludi"}) != "includi":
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
            ext, _ = ExternalId.objects.get_or_create(entity=obj, scheme=scheme, value=x, defaults={"cert": e.ids_cert.get(x, cert_ids)})
            # la certezza dichiarata dalla fonte vale anche sull'identificativo già nel portale (REQ-CON-03)
            if ext.cert != e.ids_cert.get(x, ext.cert):
                ext.cert = e.ids_cert[x]
                ext.save(update_fields=["cert"])
            if x in ignored and not ext.ignored:
                ext.ignored = True
                ext.save(update_fields=["ignored"])
    for child, parent in validator.canonical.items():
        a, b = entity_map[child], entity_map[validator.canonical_id(parent)]
        if a.pk != b.pk and a.merged_into_id != b.pk and not _decisa_a_mano(a, {"unisci", "separa", "inverti", "sposta"}):
            a.merged_into = b
            a.save(update_fields=["merged_into"])

    # documenti e segmenti: una cronaca diventa un documento per sezione; una fonte documentaria
    # porta le sue unità (carte, lettere, registrazioni) con tipologia, date e attributi
    docs: dict[str, Document] = {}
    seg_map: dict[str, Segment] = {}
    segments_by_div = defaultdict(list)
    for s in corpus.segments:
        segments_by_div[s.div].append(s)
    lette = mirata.impronte(corpus, entity_map, set(validator.dates_held))
    chiavi = {div: (corpus.documents.get(div) or {}).get("xml_id") or div for div in lette}
    tenuti = mirata.da_tenere(version, chiavi, lette) if solo_cambiati else {}
    if tenuti:
        mirata.riallinea(version, {pk: segments_by_div[div][0].index for div, pk in tenuti.items() if segments_by_div.get(div)})
    for div, d in corpus.documents.items():
        if div in tenuti:
            continue
        attrs = dict(d.get("attrs", {}))
        if attrs.get("luogo") in entity_map:
            attrs["luogo"] = entity_map[attrs["luogo"]].pk
        held = div in validator.dates_held
        if held:
            attrs["data_esclusa"] = "decisione della validazione"
            # la data letta si conserva: «Va bene» sull'anomalia la rimette (REQ-VAL-G9)
            attrs["date_originali"] = [d.get("not_before"), d.get("not_after")]
            attrs["date_cert_originale"] = (d.get("date_cert") or "")[:10]
        docs[div] = Document.objects.create(
            version=version, xml_id=d.get("xml_id") or div, title=(d.get("title") or div)[:500],
            doc_type=(d.get("doc_type") or "")[:50], attrs=attrs, impronta=lette[div],
            date_not_before=None if held or not d.get("not_before") else date.fromisoformat(d["not_before"]),
            date_not_after=None if held or not d.get("not_after") else date.fromisoformat(d["not_after"]),
            date_cert=(d.get("date_cert") or "")[:10] if not held else "")
    for div, segs in segments_by_div.items():
        if div in tenuti:
            continue
        doc = docs.get(div)
        if doc is None:
            doc = Document.objects.create(version=version, xml_id=div, impronta=lette[div],
                                          title=f"{corpus.meta.get('title', '')} – {div}",
                                          doc_type="cronaca" if source.kind == Source.Kind.NARRATIVA else "")
            docs[div] = doc
        created = Segment.objects.bulk_create([
            Segment(document=doc, level=s.level, division=div, paragraph=s.paragraph, index=s.index, text=s.text,
                    riferimento=getattr(s, "rif", None) or {})
            for s in segs])
        seg_map.update({s.id: obj for s, obj in zip(segs, created)})

    uguali = {s.id for div in tenuti for s in segments_by_div.get(div, ())}
    Mention.objects.bulk_create([
        Mention(segment=seg_map[m.segment_id], entity=entity_map[m.entity_id], start=m.start, end=m.end,
                surface=m.surface[:500], source_key=m.key or "", provenance=m.provenance, resp=m.resp, cert=m.cert)
        for m in corpus.mentions if m.entity_id in entity_map and m.segment_id not in uguali], batch_size=2000)
    from apps.factoids.relazioni import crea_dalla_fonte
    crea_dalla_fonte(corpus, seg_map, entity_map)                    # le relazioni che la fonte ha già marcato (REQ-ARR-17)
    esito = letto(list(tenuti.values())) if letto else None
    invalida(versioni=[version.pk])                                  # bulk_create non manda i segnali: le cache vanno rifatte

    # primo controllo della versione: registrato, con le anomalie e le decisioni predefinite
    run = start_run(ValidationRun.Scope.VERSION, trigger, version)
    sync(version, findings_from_validator(validator), run)
    # le decisioni già prese su questa versione o sulla precedente valgono anche ora, con il loro effetto (REQ-VAL-G9)
    from apps.quality.effetti import eredita, riapplica
    riapplica(version)
    eredita(version)
    _avvisa_se_trattenuta(version)
    # periodo coperto e redazione della fonte inferiti dal connettore (REQ-ARR-30), se è la versione in uso
    from apps.sources.datazione import dalla_versione
    dalla_versione(version)
    return esito


# ------------------------------------------------------------------ rielaborazione (REQ-ARR-05)
@transaction.atomic
def rielabora_versione(version: SourceVersion, completa: bool = False) -> dict:
    """Rilegge l'originale conservato con il connettore attuale e rifà documenti, segmenti e menzioni dove la lettura è
    cambiata: gli altri documenti restano dove sono (REQ-AGG-04). Con ``completa`` si rifanno tutti.

    Restano: la versione (stessa impronta, stesso originale), le anomalie con le decisioni prese (la
    chiave è regola + bersaglio e il nuovo controllo le ritrova), l'esito cambiato a mano, le entità del portale con le
    loro unioni, e tutto ciò che è stato deciso sui passi: relazioni riviste o aggiunte, menzioni riviste, date,
    concordanze, proposte (``apps.sources.conservazione``). Le regole di coreferenza e il modulo delle relazioni, se la
    versione li aveva, si riapplicano. Le reti già calcolate restano come sono state calcolate: la versione registra
    quando è stata rielaborata.
    """
    from apps.factoids import relazioni as modulo_relazioni
    from apps.factoids.citazioni import riapplica as riapplica_proposte
    from apps.factoids.models import Provenance
    from apps.sources.enrichment import apply_coreference_rule

    source = version.source
    connector = opzioni.connettore(source.connector)
    stored = version.stored_path
    mentions = Mention.objects.filter(segment__document__version=version)
    vecchi = list(version.documents.values_list("pk", flat=True))
    in_conflitto = conflitti.aperti(version).count()
    prima = {"documenti": len(vecchi), "menzioni": mentions.count(),
             "entita": mentions.values("entity").distinct().count()}
    regole = set(mentions.filter(provenance=Provenance.INFERENCE, resp__startswith="rfm.coref")
                 .values_list("resp", flat=True).distinct())
    relazioni_applicate = (version.meta or {}).get("relazioni")

    corpus = connector.load(stored, source.slug)
    for k in ("file", "imported_on", "lavoro_riportato", "mirata", "relazioni"):  # dati della prima importazione e dei moduli
        if version.meta.get(k):
            corpus.meta[k] = version.meta[k]
    storia = list(version.meta.get("rielaborazioni", []))
    tenuti: list[int] = []

    def porta(rimasti: list[int]) -> dict:
        tenuti.extend(rimasti)
        # i documenti di prima si tolgono solo quando le decisioni sono passate ai nuovi
        return conservazione.sposta(version, sorted(set(vecchi) - set(rimasti)), rimasti)
    lavoro = _costruisci(version, corpus, connector, stored, ValidationRun.Trigger.REPROCESS, letto=porta,
                         solo_cambiati=not completa)
    rifatti = None if completa else list(version.documents.exclude(pk__in=tenuti).values_list("pk", flat=True))

    proposte = riapplica_proposte(version, tenuti)              # le marcature accettate dagli amministratori (REQ-MOD-13)
    riapplicate = {}
    for path in sorted(Path(settings.RFM_CONFIG_DIR).glob("coref_*.json")):
        rule = json.loads(path.read_text(encoding="utf-8"))
        if f"{rule['module']} v{rule['version']}" in regole:
            riapplicate[path.name] = apply_coreference_rule(version, path, rifatti)

    relazioni = {}
    if relazioni_applicate:
        # se il modulo è cambiato rilegge tutto, anche i documenti rimasti uguali
        relazioni = modulo_relazioni.applica(
            version, documenti=rifatti if modulo_relazioni.e_attuale(relazioni_applicate) else None)
        relazioni["stati_ripristinati"] = lavoro["conservati"].get("relazioni", 0)

    nuove = Mention.objects.filter(segment__document__version=version)
    dopo = {"documenti": version.documents.count(), "menzioni": nuove.count(),
            "entita": nuove.values("entity").distinct().count()}
    plugin = plugins.get("connector", source.connector)
    voce = {"quando": date.today().isoformat(), "connettore": f"{plugin.name} {plugin.version}",
            "opzioni": opzioni.valori("connector", plugin.name) if plugin.opzioni else {}, "prima": prima,
            "documenti_rifatti": dopo["documenti"] - len(tenuti), "documenti_uguali": len(tenuti),
            "dopo": dopo, "coreferenza": riapplicate, "relazioni": relazioni,
            "stati_ripristinati": lavoro["conservati"].get("menzioni", 0),
            "stati_non_ritrovati": lavoro["non_ritrovati"].get("menzione", 0), "proposte_citazioni": proposte,
            "lavoro": lavoro}
    version.meta = {**version.meta, "rielaborazioni": storia + [voce], "rielaborata_il": voce["quando"]}
    version.save(update_fields=["meta"])
    conflitti.chiudi_superati(versione=version)
    if conflitti.aperti(version).count() > in_conflitto:
        conflitti.avvisa(version)
    return voce


def _lettura(connector, stored: Path, slug: str) -> tuple:
    """Ciò che una lettura cambia nel portale: identificativi e coordinate delle voci, menzioni, luoghi di redazione
    e segnalazioni (non quelle che riguardano l'indice intero, che cambiano a ogni nuova voce)."""
    c = connector.load(stored, slug)
    indici = {f.name for f in connector.authority_used(stored)}
    voci = {e.id: (e.kind, tuple(e.external_ids), e.attrs.get("lat"), e.attrs.get("lon")) for e in c.entities.values()}
    return (voci, [(m.id, m.entity_id) for m in c.mentions],
            {k: d.get("attrs", {}).get("luogo") for k, d in c.documents.items()},
            sorted((i["rule"], i["target"]) for i in c.issues if i["target"] not in indici))


def aggiorna_indici(version: SourceVersion, cartella: str | Path) -> dict | None:
    """Rilegge una versione già importata con gli indici (authority file) appena scaricati in ``cartella`` (REQ-CON-15).

    Serve quando l'archivio dell'edizione è lo stesso ma l'indice dei luoghi o delle persone è cambiato. Se per questa
    edizione la lettura non cambia non si tocca nulla e si restituisce None. Altrimenti la copia di prima resta
    accanto, con la sua impronta nel nome, e la versione si rielabora: valgono le garanzie di ``rielabora_versione``.
    Il portale non toglie da sé un identificativo che l'indice ha corretto: le voci sono in ``identificativi_cambiati``.
    """
    connector = opzioni.connettore(version.source.connector)
    if not hasattr(connector, "authority_used"):
        return None
    stored = version.stored_path
    companion = connector.companion_dir(stored)
    nomi = connector.authority_names()
    nuovi = {n: (Path(cartella) / n).read_bytes() for n in nomi if (Path(cartella) / n).is_file()}
    vecchi = {n: (companion / n).read_bytes() if (companion / n).is_file() else None for n in nuovi}
    cambiati = [n for n in sorted(nuovi) if nuovi[n] != vecchi[n]]
    if not cambiati:
        return None

    def scrivi(contenuti):
        companion.mkdir(exist_ok=True)
        for n in cambiati:
            if contenuti[n] is None:
                (companion / n).unlink(missing_ok=True)
            else:
                (companion / n).write_bytes(contenuti[n])

    prima = _lettura(connector, stored, version.source.slug) if all(vecchi[n] is not None for n in cambiati) else None
    try:
        scrivi(nuovi)
        dopo = _lettura(connector, stored, version.source.slug)
        if prima == dopo:
            scrivi(vecchi)
            return None
        with transaction.atomic():
            voce = rielabora_versione(version)
            voce["indici"] = {n: {"da": hashlib.sha256(vecchi[n]).hexdigest() if vecchi[n] is not None else None,
                                  "a": hashlib.sha256(nuovi[n]).hexdigest()} for n in cambiati}
            voce["identificativi_cambiati"] = sorted(
                k for k, v in (prima[0] if prima else {}).items() if k in dopo[0] and set(v[1]) - set(dopo[0][k][1]))
            version.save(update_fields=["meta"])            # «voce» è l'ultima di meta.rielaborazioni
    except Exception:
        scrivi(vecchi)
        raise
    for n in cambiati:
        if vecchi[n] is not None:
            f = Path(n)
            (companion / f"{f.stem}-{hashlib.sha256(vecchi[n]).hexdigest()[:12]}{f.suffix}").write_bytes(vecchi[n])
    return voce


def _avvisa_se_trattenuta(version: SourceVersion) -> None:
    """Una versione nuova ferma al cancello dell'esito (REQ-VAL-G8): gli amministratori lo sanno subito."""
    from apps.notifications.servizi import ad_amministratori
    from apps.sources.versioni import DA_DECIDERE, in_uso
    uso = in_uso(version.source)
    if uso is None or uso == version or version.outcome not in DA_DECIDERE or uso.retrieved_at > version.retrieved_at:
        return
    ad_amministratori("versione", f"Nuova versione di «{version.source.title}» trattenuta",
                      testo=f"Esito «{version.outcome}»: resta in uso la versione {uso.label or uso.pk} finché non "
                            f"la accetti o la rifiuti in Revisione.",
                      collegamento=f"/revisione?versione={version.pk}")
