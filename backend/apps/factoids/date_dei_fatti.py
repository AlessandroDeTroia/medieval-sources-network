"""Le tre date di un'affermazione: del fatto, del documento che lo attesta, della redazione dell'opera (REQ-MOD-06).

Sono tre tempi diversi, ciascuno con il suo intervallo (notBefore/notAfter), la sua certezza e la sua origine:

- il **fatto**: quando è vero ciò che il passo dice. Il fattoide ne ha una propria se un passo ne porta una accettata
  (``Segment.date_not_before``, REQ-ARR-32), se chi legge le formule sa che si parla del passato, o se la scrive uno
  studioso; altrimenti vale quella del documento, e lo si dice (``Factoid.date_origine``);
- il **documento**: quando è stato scritto l'atto, o a che tempo appartiene la sezione di cronaca;
- la **redazione** dell'opera che lo contiene: quando fu scritta o compilata. Si mostra, non si eredita mai.

Una data scritta da uno studioso non si tocca; le altre si rifanno quando cambia ciò da cui vengono (``ridata``).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections.abc import Iterable
from datetime import date

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.factoids.models import FUORI_DALLE_RETI, Cert, DateOrigine, Factoid, ReviewStatus
from apps.sources.models import DataNelTesto, Document, Segment
from rfm.dates import parse_w3c
from rfm.errori import DatiNonValidi

CAMPI = ["not_before", "not_after", "date_cert", "date_origine"]


def vale(origine: str, nb, na, dnb, dna) -> tuple[date | None, date | None]:
    """L'intervallo del fatto: il suo, oppure quello che il documento ha adesso. Un estremo mancante resta mancante: non si
    completa mai la data del fatto con quella del documento."""
    return (nb, na) if origine != DateOrigine.DOCUMENTO and (nb or na) else (dnb, dna)


def certezze_dei_passi(segmenti) -> dict[int, str]:
    """La certezza della data propria dei passi, da chi l'ha letta; ``segmenti`` è un insieme di numeri o una query."""
    return dict(DataNelTesto.objects.filter(segmento__in=segmenti, stato=DataNelTesto.Stato.ACCETTATA, del_passo=True)
                .values_list("segmento_id", "certezza"))


def del_passo(seg: Segment, certezze: dict[int, str], passato: bool = False) -> tuple:
    """I valori di ``CAMPI`` per un fatto detto in ``seg``. ``passato``: il passo ne parla come di cosa già finita."""
    doc = seg.document
    propria = bool(seg.date_not_before or seg.date_not_after)
    nb, na, cert = ((seg.date_not_before, seg.date_not_after, certezze.get(seg.pk, "")) if propria
                    else (doc.date_not_before, doc.date_not_after, doc.date_cert or ""))
    if passato and (nb or na):
        return None, na or nb, cert, DateOrigine.PRIMA
    return nb, na, cert, DateOrigine.PASSO if propria else DateOrigine.DOCUMENTO


def assegna(f: Factoid, certezze: dict[int, str]) -> None:
    """La data di una relazione o di un titolo appena letti da un modulo. Chi la crea le dà quella del documento; se le ha tolto l'inizio
    vuol dire che il passo parla del passato."""
    doc = f.segment.document
    passato = f.date_origine == DateOrigine.PRIMA or bool(
        f.not_before is None and f.not_after and doc.date_not_before and f.not_after == doc.date_not_after)
    f.not_before, f.not_after, f.date_cert, f.date_origine = del_passo(f.segment, certezze, passato)


def ridata(**dove) -> int:
    """Rifà le date che vengono dai passi, dopo che un passo o un documento ha cambiato la sua. ``dove`` sono filtri sui
    fattoidi (``segment=…``, ``segment__document__in=…``). Le date scritte da uno studioso restano; i fattoidi di
    partecipazione a un atto hanno la data dell'atto, quelli a un altro evento la data del loro passo (REQ-MOD-04)."""
    qs = (Factoid.objects.exclude(kind=Factoid.Kind.PARTICIPATION, event__document__isnull=False).filter(**dove).exclude(date_origine=DateOrigine.STUDIOSO)
          .filter(Q(segment__date_not_before__isnull=False) | Q(segment__date_not_after__isnull=False)
                  | ~Q(date_origine=DateOrigine.DOCUMENTO)).select_related("segment__document"))
    certezze = certezze_dei_passi(qs.values("segment_id"))
    cambiati = []
    for f in qs.defer("segment__text"):
        prima = tuple(getattr(f, c) for c in CAMPI)
        ora = del_passo(f.segment, certezze, passato=f.date_origine == DateOrigine.PRIMA)
        if ora != prima:
            for c, v in zip(CAMPI, ora):
                setattr(f, c, v)
            cambiati.append(f)
    Factoid.objects.bulk_update(cambiati, CAMPI, batch_size=2000)
    return len(cambiati)


# ------------------------------------------------------------------ la data scritta da uno studioso
def leggi(da: str, a: str = "") -> tuple[date, date]:
    """Un intervallo scritto AAAA, AAAA-MM o AAAA-MM-GG; senza ``a`` vale il solo ``da``."""
    prima, ultima = parse_w3c(str(da or "")), parse_w3c(str(a or da or ""))
    if prima is None or ultima is None:
        raise DatiNonValidi("data non valida: si scrive AAAA, AAAA-MM o AAAA-MM-GG")
    if prima[0] > ultima[1]:
        raise DatiNonValidi("la fine dell'intervallo viene prima dell'inizio")
    return prima[0], ultima[1]


def scrivi(f: Factoid, utente, da: str, a: str, certezza: str, nota: str) -> None:
    """Mette in ``f``, senza salvare, la data data da ``utente``."""
    f.not_before, f.not_after = leggi(da, a)
    if certezza not in Cert.values:
        raise DatiNonValidi(f"certezza: {', '.join(Cert.values)}")
    f.date_cert, f.date_origine = certezza, DateOrigine.STUDIOSO
    f.date_nota, f.date_da, f.date_il = (nota or "").strip(), utente, timezone.now()


@transaction.atomic
def data_a_mano(f: Factoid, utente, da: str = "", a: str = "", certezza: str = "medium", nota: str = "",
                togli: bool = False) -> Factoid:
    """La data propria di una relazione scritta da uno studioso, o tolta per tornare a quella del passo o del documento.

    Chi data una relazione l'ha letta: se non era ancora rivista, la convalida; così la data resta anche quando il modulo
    si riapplica o la fonte si rilegge."""
    if f.kind != Factoid.Kind.RELATION:
        raise DatiNonValidi("si datano qui solo le relazioni")
    if f.status in FUORI_DALLE_RETI:
        raise DatiNonValidi(f"la relazione è {'rifiutata' if f.status == ReviewStatus.REJECTED else 'rinviata'}: prima si decide")
    if togli:
        if f.date_origine != DateOrigine.STUDIOSO:
            raise DatiNonValidi("la relazione non ha una data scritta a mano")
        f.date_nota, f.date_da, f.date_il = "", None, None
        for c, v in zip(CAMPI, del_passo(f.segment, certezze_dei_passi([f.segment_id]))):
            setattr(f, c, v)
    else:
        if not (nota or "").strip():
            raise DatiNonValidi("serve una nota: da dove viene la data")
        scrivi(f, utente, da, a, certezza, nota)
        if f.status == ReviewStatus.UNREVIEWED:
            f.status, f.decisa_da, f.decisa_il = ReviewStatus.VALIDATED, utente, timezone.now()
    f.save(update_fields=[*CAMPI, "date_nota", "date_da", "date_il", "status", "decisa_da", "decisa_il"])
    from apps.networks.cache import invalida
    invalida(versioni=())
    return f


# ------------------------------------------------------------------ le tre date insieme
def _data(da, a, certezza: str, **altro) -> dict:
    return {"da": da, "a": a, "certezza": certezza or "", **altro}


def del_documento(doc: Document) -> dict:
    return _data(doc.date_not_before, doc.date_not_after, doc.date_cert)


def della_redazione(fonte) -> dict:
    return _data(fonte.redazione_da, fonte.redazione_a, fonte.redazione_cert, origine=fonte.redazione_origine)


def avvisi(fatto: dict, documento: dict, redazione: dict) -> list[str]:
    """Le date che non stanno in ordine: un testo non può attestare un fatto che viene dopo. Si dice, e non si corregge."""
    comincia = fatto["da"] or fatto["a"]
    if fatto["origine"] == DateOrigine.DOCUMENTO or not comincia:
        return []
    return [codice for codice, d in (("dopo_il_documento", documento), ("dopo_la_redazione", redazione))
            if (finisce := d["a"] or d["da"]) and comincia > finisce]


def tre_date(f: Factoid) -> dict:
    """Fatto, documento e redazione di un fattoide, da mostrare insieme. Vuole ``segment__document__version__source``."""
    doc = f.segment.document
    nb, na = vale(f.date_origine, f.not_before, f.not_after, doc.date_not_before, doc.date_not_after)
    propria = f.date_origine != DateOrigine.DOCUMENTO and bool(f.not_before or f.not_after)
    fatto = _data(nb, na, f.date_cert if propria else doc.date_cert,
                  origine=f.date_origine if propria else DateOrigine.DOCUMENTO)
    documento, redazione = del_documento(doc), della_redazione(doc.version.source)
    return {"fatto": fatto, "documento": documento, "redazione": redazione, "avvisi": avvisi(fatto, documento, redazione)}
