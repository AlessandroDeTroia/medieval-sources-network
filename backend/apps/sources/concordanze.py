"""Concordanze tra documenti di edizioni diverse (REQ-VAL-32): tavole importate, proposte, decisioni.

- ``importa_tavola``: righe di una tavola di concordanza pubblicata (CSV con fonte e identificativo di
  ciascun documento); accettate per l'autorità della tavola, citata in ogni riga.
- ``proponi``: coppie proposte dal portale con ``rfm.concordanze`` sulle versioni più recenti di ogni
  fonte; le decisioni prese restano, le coppie rifiutate non si ripropongono.
- ``decidi``: un amministratore accetta o rifiuta una proposta, con una motivazione.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

from django.db import transaction
from django.utils import timezone

from apps.factoids.models import Mention
from apps.sources.models import Concordanza, Document, Segment, Source
from rfm import abbinamento, concordanze
from rfm.avanzamento import ciclo, fasi


class TavolaNonValida(ValueError):
    pass


def _ultime_versioni() -> list[int]:
    """Le versioni in uso delle fonti attive (REQ-AGG-08, REQ-AGG-09)."""
    from apps.sources.versioni import versioni_in_uso
    return [v.pk for v in versioni_in_uso()]


def _documento(fonte: str, xml_id: str) -> Document:
    v = Source.objects.get(slug=fonte).versions.order_by("-retrieved_at", "-pk").first()
    return Document.objects.get(version=v, xml_id=xml_id)


def _ordinati(a: Document, b: Document) -> tuple[Document, Document]:
    return (a, b) if a.pk < b.pk else (b, a)


@transaction.atomic
def importa_tavola(percorso: str | Path, nome: str, relazione: str = Concordanza.Relazione.STESSO_ATTO) -> dict:
    """Colonne: fonte_a, documento_a, fonte_b, documento_b; facoltative relazione e nota."""
    righe = list(csv.DictReader(Path(percorso).read_text(encoding="utf-8-sig").splitlines()))
    mancano = {"fonte_a", "documento_a", "fonte_b", "documento_b"} - set(righe[0] if righe else {})
    if mancano:
        raise TavolaNonValida(f"mancano le colonne: {', '.join(sorted(mancano))}")
    esito = {"importate": 0, "gia_presenti": 0, "non_trovate": []}
    for n, r in enumerate(righe, start=2):
        try:
            a, b = _ordinati(_documento(r["fonte_a"], r["documento_a"]), _documento(r["fonte_b"], r["documento_b"]))
        except (Source.DoesNotExist, Document.DoesNotExist):
            esito["non_trovate"].append(n)
            continue
        rel = r.get("relazione") or relazione
        if rel not in Concordanza.Relazione.values:
            raise TavolaNonValida(f"riga {n}: relazione sconosciuta «{rel}»")
        _, nuova = Concordanza.objects.update_or_create(
            documento_a=a, documento_b=b, relazione=rel,
            defaults={"origine": Concordanza.Origine.TAVOLA, "tavola": nome, "stato": Concordanza.Stato.ACCETTATA,
                      "motivazione": r.get("nota") or f"dalla tavola «{nome}»", "evidenza": {"riga": n}})
        esito["importate" if nuova else "gia_presenti"] += 1
    return esito


def _atti(versioni: list[int]) -> list[concordanze.Atto]:
    docs = list(Document.objects.filter(version_id__in=versioni).select_related("version__source"))
    persone: dict[int, set[str]] = defaultdict(set)
    chiavi: dict[str, str] = {}
    menzioni = (Mention.objects.filter(segment__document__in=docs, entity__kind="person")
                .values_list("segment__document_id", "entity__label"))
    for doc_id, label in ciclo(menzioni.iterator(chunk_size=5000), totale=menzioni.count(), fase="persone negli atti"):
        if label not in chiavi:                       # lo stesso nome torna in molte menzioni: si analizza una volta
            chiavi[label] = abbinamento.analizza(label).chiave
        persone[doc_id].add(chiavi[label])
    testi: dict[int, list[str]] = defaultdict(list)
    frasi = Segment.objects.filter(document__in=docs).order_by("document", "index").values_list("document_id", "text")
    for doc_id, testo in ciclo(frasi.iterator(chunk_size=5000), totale=frasi.count(), fase="testi degli atti"):
        testi[doc_id].append(testo)
    return [concordanze.Atto(d.pk, d.version.source.slug, d.date_not_before, d.date_not_after,
                             str(d.attrs.get("luogo") or ""), frozenset(persone[d.pk]), " ".join(testi[d.pk]))
            for d in docs]


@transaction.atomic
def proponi(**soglie) -> dict:
    """Nuove proposte sulle versioni più recenti; le coppie già decise o già proposte non cambiano."""
    with fasi("lettura degli atti", "ricerca delle concordanze", pesi=(2, 3)) as fase:
        atti = _atti(_ultime_versioni())
        fase("ricerca delle concordanze")
        proposte = concordanze.proponi(atti, **soglie)
    # una coppia già proposta o decisa non torna, in qualunque ordine sia stata registrata; un altro documento sì
    gia = {tuple(sorted(c)) for c in Concordanza.objects.values_list("documento_a_id", "documento_b_id")}
    narrative = set(Document.objects.filter(version__source__kind=Source.Kind.NARRATIVA).values_list("pk", flat=True))
    nuove = 0
    for p in proposte:
        a, b = sorted((p.a.id, p.b.id))
        if (a, b) in gia:
            continue
        # tra cronache lo stesso testo è una ripresa (copia o inserto), non lo stesso atto
        relazione = Concordanza.Relazione.COPIA if {a, b} & narrative else Concordanza.Relazione.STESSO_ATTO
        Concordanza.objects.create(documento_a_id=a, documento_b_id=b, origine=Concordanza.Origine.PROPOSTA,
                                   relazione=relazione, tavola=f"{concordanze.MODULO} {concordanze.VERSIONE}",
                                   evidenza=p.evidenza())
        gia.add((a, b))
        nuove += 1
    return {"coppie": len(proposte), "nuove": nuove}


def decidi(c: Concordanza, utente, accetta: bool, motivazione: str, relazione: str | None = None) -> Concordanza:
    c.stato = Concordanza.Stato.ACCETTATA if accetta else Concordanza.Stato.RIFIUTATA
    c.motivazione, c.decisa_da, c.decisa_il = motivazione, utente, timezone.now()
    if relazione:
        c.relazione = relazione
    c.save()
    return c
