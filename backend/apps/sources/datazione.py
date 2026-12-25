"""Datazione ereditata dei documenti e dei segmenti nella base di dati (REQ-ARR-26).

``per_documento`` dà, per ogni documento, la data propria o quella ereditata dalla fonte o dalla raccolta, con
l'origine; ``per_segmento`` aggiunge la data propria del segmento, quando c'è.

Il periodo coperto e la redazione della fonte arrivano da più parti (REQ-ARR-30), ciascuna con la sua origine:
scritti a mano, intestazione TEI, catalogo del portale, date dei documenti, date marcate nel testo. ``applica``
li aggiorna dopo ogni importazione o rielaborazione della versione in uso, con quest'ordine di affidabilità:

- una data **scritta a mano** non si tocca mai (per tornare all'automatico si cancella l'origine nell'admin);
- un'origine più affidabile sostituisce una meno affidabile, mai il contrario: TEI > catalogo > documenti > testo;
- la stessa origine si aggiorna (una nuova versione con più documenti allarga il periodo);
- se la nuova versione non dà nulla, resta quello che c'era.

``coperture_dal_catalogo`` passa dalla stessa regola con l'origine «catalogo».

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from datetime import date
from pathlib import Path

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


AFFIDABILITA = {"": 0, "testo": 1, "documenti": 2, "catalogo": 3, "tei": 4}
ETICHETTE = {"copertura": "Periodo coperto", "redazione": "Redazione"}


def _riga(campo: str, origine: str, nota: str) -> str:
    return f"{ETICHETTE[campo]} ({Source.OrigineData(origine).label}): {nota}"


def _nota(fonte: Source, campo: str, riga: str) -> str:
    """Sostituisce la riga automatica di quel campo nella nota, lasciando com'è tutto ciò che è stato scritto a mano."""
    prefisso = f"{ETICHETTE[campo]} ("
    righe, posto = [], None
    for r in (fonte.datazione_nota or "").splitlines():
        if not r.strip():
            continue
        if r.startswith(prefisso) or (campo == "copertura" and r.startswith("periodo «")):
            posto = len(righe) if posto is None else posto      # la riga nuova prende il posto della vecchia
            continue
        righe.append(r)
    righe.insert(len(righe) if posto is None else posto, riga)
    return "\n".join(righe)


def applica(fonte: Source, datazione: dict | None, salva: bool = True) -> list[str]:
    """Copertura e redazione inferite (``corpus.meta["datazione"]`` o il catalogo) secondo le regole sopra.
    Restituisce i campi cambiati."""
    cambiati: list[str] = []
    for campo in ("copertura", "redazione"):
        nuovo = (datazione or {}).get(campo)
        if not nuovo:
            continue
        attuale = getattr(fonte, f"{campo}_origine") or ""
        if attuale == Source.OrigineData.MANUALE:
            continue
        if AFFIDABILITA.get(nuovo["origine"], 0) < AFFIDABILITA.get(attuale, 0):
            continue
        da, a = date.fromisoformat(nuovo["da"]), date.fromisoformat(nuovo["a"])
        cert = (nuovo.get("certezza") or "") if campo == "redazione" else ""
        nota = _nota(fonte, campo, _riga(campo, nuovo["origine"], nuovo.get("nota") or ""))
        if (getattr(fonte, f"{campo}_da"), getattr(fonte, f"{campo}_a"), attuale, getattr(fonte, f"{campo}_cert", ""),
            fonte.datazione_nota) == (da, a, nuovo["origine"], cert, nota):
            continue
        setattr(fonte, f"{campo}_da", da)
        setattr(fonte, f"{campo}_a", a)
        setattr(fonte, f"{campo}_origine", nuovo["origine"])
        fonte.datazione_nota = nota
        cambiati += [f"{campo}_da", f"{campo}_a", f"{campo}_origine", "datazione_nota"]
        if campo == "redazione":
            fonte.redazione_cert = cert
            cambiati.append("redazione_cert")
    if cambiati and salva:
        fonte.save(update_fields=sorted(set(cambiati)))
    return cambiati


def dalla_versione(versione) -> list[str]:
    """Dopo un'importazione o una rielaborazione: vale solo se è la versione in uso della fonte."""
    from apps.sources.versioni import in_uso
    fonte = versione.source
    if in_uso(fonte) != versione:
        return []
    return applica(fonte, (versione.meta or {}).get("datazione"))


def dalle_versioni_in_uso(rileggi: bool = False) -> dict:
    """Per ogni fonte attiva, la datazione inferita dal connettore sulla versione in uso. Le versioni importate
    prima di REQ-ARR-30 non l'hanno nei metadati: si rilegge il file conservato (o sempre, con ``rileggi``)."""
    from django.conf import settings

    from apps.sources import opzioni
    from apps.sources.versioni import versioni_in_uso
    esito: Counter = Counter()
    for v in versioni_in_uso():
        meta = v.meta or {}
        if rileggi or "datazione" not in meta:
            try:
                corpus = opzioni.connettore(v.source.connector).load(Path(settings.SOURCE_STORE) / v.file_path, v.source.slug)
            except Exception as exc:                 # file mancante o connettore cambiato: si dice e si va avanti
                esito["file_non_leggibili"] += 1
                esito.setdefault("errori", []).append(f"{v.source.slug}: {type(exc).__name__}: {exc}"[:300])
                continue
            v.meta = {**meta, "datazione": corpus.meta.get("datazione")}
            v.save(update_fields=["meta"])
            esito["rilette"] += 1
        esito["aggiornate" if applica(v.source, v.meta.get("datazione")) else "invariate"] += 1
    return dict(esito)


def coperture_dal_catalogo() -> dict:
    """Periodo coperto delle fonti dal campo «periodo» del catalogo del portale, con l'origine «catalogo»: riempie
    dove manca e sostituisce date dei documenti o del testo, mai l'intestazione TEI o una data scritta a mano."""
    esito: Counter = Counter()
    for ed in Edizione.objects.filter(fonte__isnull=False).select_related("fonte"):
        f = ed.fonte
        p = dz.periodo(ed.periodo)
        if not p:
            esito["senza_periodo_leggibile"] += 1
            continue
        nota = f"«{ed.periodo}» dichiarato nel catalogo del portale {ed.portale} per l'edizione {ed.codice}"
        if applica(f, {"copertura": {"da": p[0].isoformat(), "a": p[1].isoformat(), "origine": "catalogo", "nota": nota}}):
            esito["aggiornate"] += 1
        else:
            esito["gia_presenti"] += 1
    return dict(esito)
