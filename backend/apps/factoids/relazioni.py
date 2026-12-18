"""Modulo delle relazioni: applica le regole di ``rfm.relazioni`` a una versione importata.

Produce fattoidi di relazione (parentela, uffici e signorie, origine) e, per i documenti, l'atto
come evento con il luogo di emissione e il destinatario. Tutto ciò che produce è un'inferenza
(provenienza «prov-inference»), con il modulo e la sua versione come responsabile, la regola e la
certezza; non tocca le menzioni né i dati della fonte.

Si può riapplicare: toglie ciò che il modulo (in qualunque sua versione) aveva prodotto e non è
ancora stato rivisto, conserva ciò che uno studioso ha convalidato, corretto o rifiutato e non lo
ricrea. Usa solo le menzioni che vengono dalla fonte (anche quelle che la fonte stessa dichiara
inferite dalla sua procedura), non quelle aggiunte dai moduli del portale, per non costruire
inferenze del portale su altre inferenze del portale.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path

from django.db import transaction

from apps.factoids.models import Event, Factoid, Provenance, RelationType, ReviewStatus
from apps.prosopography.models import Entity
from apps.sources.models import Document, Segment, SourceVersion
from rfm import relazioni as regole
from rfm.avanzamento import ciclo

TIPO_ATTO = "atto"


def resp_di(cfg: dict) -> str:
    return f"{cfg['module']} v{cfg['version']}"


def assicura_vocabolario(cfg: dict) -> dict[str, RelationType]:
    """Tipi di relazione con livelli, lettura inversa e tipo d'oggetto (idempotente)."""
    out = {}
    for t in cfg["tipi"]:
        out[t["code"]], _ = RelationType.objects.update_or_create(code=t["code"], defaults={
            "label": t["label"], "inverse_label": t["inverso"], "livelli": t["livelli"],
            "core_category": t["livelli"][0], "symmetric": t["simmetrico"], "oggetto": t["oggetto"],
            "area": "comune"})
    return out


def _chiave(segment_id, kind, subject_id, obj_id, type_id, role, value) -> tuple:
    return (segment_id, kind, subject_id, obj_id, type_id, role or "", value or "")


@transaction.atomic
def applica(version: SourceVersion, path: str | Path = regole.CONFIG) -> dict:
    cfg = regole.carica(path)
    resp = resp_di(cfg)
    tipi = assicura_vocabolario(cfg)

    modulo = f"{cfg['module']} v"                    # ogni versione del modulo: la nuova sostituisce le vecchie
    prodotti = Factoid.objects.filter(segment__document__version=version, resp__startswith=modulo)
    rivisti = {_chiave(f.segment_id, f.kind, f.subject_id, f.obj_id, f.relation_type_id, f.role, f.value): f
               for f in prodotti.exclude(status=ReviewStatus.UNREVIEWED)}
    prodotti.filter(status=ReviewStatus.UNREVIEWED).delete()
    eventi_tenuti = set(Factoid.objects.filter(event__document__version=version, event__resp__startswith=modulo)
                        .values_list("event_id", flat=True))
    Event.objects.filter(document__version=version, resp__startswith=modulo).exclude(pk__in=eventi_tenuti).delete()

    kinds = dict(Entity.objects.filter(mentions__segment__document__version=version)
                 .values_list("pk", "kind").distinct())
    conteggi: Counter = Counter()
    nuovi: list[Factoid] = []

    def aggiungi(f: Factoid, regola: str) -> None:
        k = _chiave(f.segment_id, f.kind, f.subject_id, f.obj_id, f.relation_type_id, f.role, f.value)
        if k in rivisti:
            conteggi["gia_rivisti"] += 1
            return
        nuovi.append(f)
        conteggi[regola] += 1

    segmenti = (Segment.objects.filter(document__version=version).select_related("document")
                .prefetch_related("mentions").order_by("document_id", "index"))
    per_documento: dict[int, list[tuple[Segment, list[regole.M]]]] = {}
    for seg in ciclo(segmenti.iterator(chunk_size=2000), totale=segmenti.count(), fase="frasi"):
        ms = [regole.M(m.start, m.end, kinds.get(m.entity_id, ""), m.entity_id) for m in seg.mentions.all()
              if not m.resp.startswith("rfm.") and m.status != ReviewStatus.REJECTED]
        per_documento.setdefault(seg.document_id, []).append((seg, ms))
        doc = seg.document
        for a in regole.asserzioni_segmento(seg.text, ms, cfg):
            aggiungi(Factoid(kind=Factoid.Kind.RELATION, segment=seg, subject_id=a.soggetto, obj_id=a.oggetto,
                             relation_type=tipi[a.tipo], value=a.valore, not_before=doc.date_not_before,
                             not_after=doc.date_not_after, date_cert=doc.date_cert or "",
                             provenance=Provenance.INFERENCE, resp=resp, cert=a.certezza), a.regola)

    luoghi = set(Entity.objects.filter(kind=Entity.Kind.PLACE).values_list("pk", flat=True))
    atti_esistenti = {e.document_id: e for e in Event.objects.filter(document__version=version, resp__startswith=modulo)}
    for doc in ciclo(list(Document.objects.filter(version=version).order_by("pk")), fase="atti"):
        luogo = (doc.attrs or {}).get("luogo")
        luogo = luogo if luogo in luoghi else None
        dest = None
        for seg, ms in per_documento.get(doc.pk, []):
            d = regole.destinatario(seg.text, ms, cfg["atto"])
            if d:
                dest = (seg, d)
                break
        if luogo is None and dest is None:
            continue
        ev = atti_esistenti.get(doc.pk)
        if ev is None:
            ev = Event.objects.create(event_type=TIPO_ATTO, label=doc.title[:300], place_id=luogo,
                                      not_before=doc.date_not_before, not_after=doc.date_not_after, document=doc,
                                      provenance=Provenance.INFERENCE, resp=resp, cert=cfg["atto"]["certezza_luogo"])
        conteggi["atti"] += 1
        if luogo:
            conteggi["luogo_di_emissione"] += 1
        if dest:
            seg, d = dest
            aggiungi(Factoid(kind=Factoid.Kind.PARTICIPATION, segment=seg, subject_id=d.soggetto, event=ev,
                             role="destinatario", not_before=doc.date_not_before, not_after=doc.date_not_after,
                             date_cert=doc.date_cert or "", provenance=Provenance.INFERENCE, resp=resp,
                             cert=d.certezza), "destinatario")

    Factoid.objects.bulk_create(nuovi, batch_size=2000)
    from apps.networks.cache import invalida
    invalida()                                       # bulk_create non manda i segnali
    version.meta = {**(version.meta or {}), "relazioni": {"modulo": resp, **dict(conteggi)}}
    version.save(update_fields=["meta"])
    return {"modulo": resp, **dict(conteggi)}
