"""Datazione ereditata dei documenti e dei segmenti nella base di dati (REQ-ARR-26).

``per_documento`` dà, per ogni documento, la data propria o quella ereditata dalla fonte o dalla raccolta, con
l'origine; ``per_segmento`` aggiunge la data propria del segmento, quando c'è. ``coperture_dal_catalogo``
riempie il periodo coperto delle fonti importate da un portale con il periodo dichiarato dal catalogo, se la
fonte non ne ha già uno; non tocca mai un periodo scritto a mano.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Iterable

from apps.sources.models import Document, Edizione, Segment, Source
from rfm import datazione as dz


def _coperture_raccolte(fonte: Source) -> tuple:
    intervalli, note = [], []
    for c in fonte.corpora.all():
        i = dz.intervallo(c.copertura_da, c.copertura_a)
        if i:
            intervalli.append(i)
            note.append(f"{c.name}: {c.datazione_nota}".strip(": "))
    u = dz.unione(intervalli)
    nota = "; ".join(note) + (" (più raccolte: l'intervallo che le contiene tutte)" if len(intervalli) > 1 else "")
    return (u[0], u[1], nota) if u else (None, None, "")


def livelli_della_fonte(fonte: Source) -> list[tuple]:
    da, a, nota = _coperture_raccolte(fonte)
    return [("fonte", fonte.copertura_da, fonte.copertura_a, fonte.datazione_nota), ("raccolta", da, a, nota)]


def per_documento(documenti: Iterable[Document] | None = None, ids: Iterable[int] | None = None) -> dict[int, dz.Datazione | None]:
    qs = documenti if documenti is not None else Document.objects.filter(pk__in=list(ids or []))
    if not hasattr(qs, "values_list"):                  # un elenco di documenti già letti
        qs = Document.objects.filter(pk__in=[d.pk for d in qs])
    righe = list(qs.values_list("pk", "date_not_before", "date_not_after", "version__source_id"))
    fonti = {s.pk: livelli_della_fonte(s) for s in
             Source.objects.filter(pk__in={r[3] for r in righe}).prefetch_related("corpora")}
    return {pk: dz.eredita([("documento", dnb, dna, ""), *fonti[sid]]) for pk, dnb, dna, sid in righe}


def per_segmento(segmento: Segment) -> dz.Datazione | None:
    d = segmento.document
    return dz.eredita([("segmento", segmento.date_not_before, segmento.date_not_after, ""),
                       ("documento", d.date_not_before, d.date_not_after, ""),
                       *livelli_della_fonte(d.version.source)])


def riepilogo(datazioni: Iterable[dz.Datazione | None]) -> dict:
    """Quanti documenti per origine della data, e l'ampiezza media in anni delle date ereditate."""
    origini: Counter = Counter()
    ampiezze = []
    for x in datazioni:
        origini[x.origine if x else "nessuna"] += 1
        if x and x.ereditata:
            ampiezze.append(x.anni)
    return {"origini": dict(origini),
            "ampiezza_media_ereditate_anni": round(sum(ampiezze) / len(ampiezze), 1) if ampiezze else None}


def coperture_dal_catalogo() -> dict:
    """Periodo coperto delle fonti dal campo «periodo» del catalogo del portale (solo dove manca)."""
    esito: Counter = Counter()
    for ed in Edizione.objects.filter(fonte__isnull=False).select_related("fonte"):
        f = ed.fonte
        if f.copertura_da or f.copertura_a:
            esito["gia_presenti"] += 1
            continue
        p = dz.periodo(ed.periodo)
        if not p:
            esito["senza_periodo_leggibile"] += 1
            continue
        f.copertura_da, f.copertura_a = p
        f.datazione_nota = (f"periodo «{ed.periodo}» dichiarato nel catalogo del portale {ed.portale} "
                            f"per l'edizione {ed.codice}")
        f.save(update_fields=["copertura_da", "copertura_a", "datazione_nota"])
        esito["aggiornate"] += 1
    return dict(esito)
