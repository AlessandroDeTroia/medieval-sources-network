"""Recuperare le decisioni rimaste indietro prima che seguissero il testo (REQ-ARR-05).

Due cose, per le fonti attive:

- **decisioni su versioni vecchie** (:func:`dalle_versioni_vecchie`): ciò che è stato deciso su una versione più vecchia
  di quella in uso vi si riporta, con le regole di ``conservazione.riporta``;
- **date già inviate a Textor** (:func:`date_inviate`): una data accettata e poi cancellata da una rilettura si
  ricostruisce dalla voce inviata, che ne porta testo, periodo, riferimento del passo e motivazione, e la voce torna a
  puntare a lei. Così la data vale di nuovo e non si propone a Textor una seconda volta.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date

from django.db import transaction
from django.db.models import Q
from lxml import etree

from apps.factoids.models import Factoid, Mention, PropostaMenzione, Provenance, ReviewStatus
from apps.networks.cache import invalida
from apps.quality.models import Anomaly
from apps.sources.models import Concordanza, DataNelTesto, LavoroNonRitrovato, Segment, SourceVersion, VoceTextor
from rfm import date_nel_testo
from rfm import textor_passi as tp
from rfm.errori import DatiNonValidi


# ------------------------------------------------------------------ decisioni prese su versioni più vecchie
@dataclass
class Riportate:
    da: SourceVersion
    a: SourceVersion
    aggiunte: list[str] = field(default_factory=list)
    non_ritrovate: list[str] = field(default_factory=list)


def _decisioni(v: SourceVersion) -> Counter:
    """Che cosa è stato deciso su una versione, in parole."""
    out: Counter = Counter()
    decise = [int(n) for t in Anomaly.objects.filter(
        target__startswith="fattoide-", decision_status=Anomaly.DecisionStatus.REVIEWED).values_list("target", flat=True)
        if (n := t.removeprefix("fattoide-")).isdigit()]
    for f in Factoid.objects.filter(~Q(status=ReviewStatus.UNREVIEWED) | Q(provenance=Provenance.INTERPRETATION) | Q(pk__in=decise),
                                    segment__document__version=v).select_related("subject", "obj", "relation_type", "segment__document"):
        tipo = f.relation_type.label if f.relation_type else f.role or f.kind
        out[f"relazione «{f.subject.label} – {tipo} – {f.obj.label if f.obj else f.value}»: {f.get_status_display()} "
            f"({_dove(f.segment)})"] += 1
    for m in Mention.objects.filter(~Q(status=ReviewStatus.UNREVIEWED) | Q(provenance=Provenance.INTERPRETATION),
                                    segment__document__version=v).select_related("entity", "segment__document"):
        out[f"menzione «{m.surface}» → {m.entity.label}: {m.get_status_display()} ({_dove(m.segment)})"] += 1
    for d in DataNelTesto.objects.exclude(stato=DataNelTesto.Stato.PROPOSTA).filter(
            segmento__document__version=v).select_related("segmento__document"):
        out[f"data «{d.testo}» = {_periodo(d.not_before, d.not_after)}: {d.stato} ({_dove(d.segmento)})"] += 1
    for c in Concordanza.objects.exclude(stato=Concordanza.Stato.PROPOSTA).filter(
            Q(documento_a__version=v) | Q(documento_b__version=v)).select_related("documento_a", "documento_b"):
        out[f"concordanza {c.documento_a.xml_id} – {c.documento_b.xml_id}: {c.stato}"] += 1
    for p in PropostaMenzione.objects.filter(versione=v):
        out[f"proposta di marcatura «{p.testo}»: {p.get_stato_display()}"] += 1
    return out


def _dove(s: Segment) -> str:
    return f"{s.document.xml_id}, passo {s.index + 1}"


def _periodo(da: date, a: date) -> str:
    return str(da) if da == a else f"{da} – {a}"


def dalle_versioni_vecchie() -> list[Riportate]:
    """Porta sulla versione in uso di ogni fonte le decisioni prese su quelle più vecchie, dalla più recente alla più
    vecchia: dove due versioni non concordano e le decisioni non hanno una data, vale la versione più recente."""
    from apps.sources.conservazione import riporta
    from apps.sources.versioni import versioni_in_uso
    out = []
    for a in versioni_in_uso():
        vecchie = SourceVersion.objects.select_related("source").filter(source_id=a.source_id).filter(
            Q(retrieved_at__lt=a.retrieved_at) | Q(retrieved_at=a.retrieved_at, pk__lt=a.pk)).order_by("-retrieved_at", "-pk")
        for da in vecchie:
            if not _decisioni(da):
                continue
            prima = _decisioni(a)
            ultimo = LavoroNonRitrovato.objects.order_by("-pk").values_list("pk", flat=True).first() or 0
            riporta(da, a)
            r = Riportate(da, a, sorted((_decisioni(a) - prima).elements()), [
                f"{x.tipo} {x.descrizione} ({x.motivo})" for x in LavoroNonRitrovato.objects.filter(
                    versione=a, dalla_versione=da, pk__gt=ultimo).order_by("pk")])
            if r.aggiunte or r.non_ritrovate:
                out.append(r)
    return out


# ------------------------------------------------------------------ date già inviate a Textor
_NOTA = re.compile(
    r"^Data scritta nel testo: «(?P<testo>.*?)» = (?P<da>\d{4}-\d\d-\d\d)(?: – (?P<a>\d{4}-\d\d-\d\d))? "
    r"\(precisione: (?P<precisione>\w+), certezza (?P<certezza>\w+)(?:, (?P<metodo>.*?))?\)(?:; indizione citata .*?)?"
    r"\. Trovata da (?P<resp>.*?)(?P<corretta>, corretta)? e accettata nel portale(?:: (?P<motivazione>.*?)|\.)"
    r" Si suggerisce di marcarla con date/", re.S)
_CERTEZZE = {"alta": "high", "media": "medium", "bassa": "low"}


@dataclass
class Data:
    voce: VoceTextor
    esito: str               # ricostruita, collegata o da rifare
    dove: str = ""
    motivo: str = ""


class _DaRifare(Exception):
    """La data non si può ricostruire da sola, con il perché."""


def date_inviate() -> list[Data]:
    """Ricostruisce le date già inviate a Textor che nella base non ci sono più, e vi ricollega le voci."""
    from apps.sources.verso_textor import Contesto
    voci = list(VoceTextor.objects.filter(origine="data").select_related("invio").order_by("invio_id", "posizione"))
    vive = set(DataNelTesto.objects.filter(pk__in=[v.origine_id for v in voci]).values_list("pk", flat=True))
    orfane = [v for v in voci if v.origine_id not in vive]
    if not orfane:
        return []
    ctx = Contesto()
    versioni = {ctx.edizione(v): v for v in ctx.versioni if ctx.edizione(v)}
    out = []
    for voce in orfane:
        try:
            with transaction.atomic():
                out.append(_ricostruisci(ctx, versioni.get(voce.edizione), voce))
        except _DaRifare as exc:
            out.append(Data(voce, "da rifare", motivo=str(exc)))
    invalida()                                   # le date dei passi entrano in Esplora e nei profili
    return out


def _posto(ctx, versione: SourceVersion, voce: dict, testo: str) -> tuple[Segment, int]:
    """Il passo e la posizione della data: il riferimento della voce e, se lì la data è scritta più volte, il conto delle
    occorrenze che la voce porta."""
    chiave = voce["document"].split("/", 1)[-1]
    posti = []
    for s in Segment.objects.filter(document__version=versione, riferimento__ref=voce["ref"]).select_related(
            "document").order_by("pk"):
        if (s.riferimento.get("testo") or "") == chiave:
            posti += [(s, m.start()) for m in re.finditer(f"(?={re.escape(testo)})", s.text)]
    if not posti:
        raise _DaRifare("queste parole non sono più nel passo")
    if len(posti) > 1:
        try:
            posti = [(s, i) for s, i in posti if _frammento(ctx, versione, s, i, testo) == (voce.get("find"), voce.get("occurrence"))]
        except (OSError, etree.XMLSyntaxError, tp.PassoNonTrovato):
            posti = []
        if len(posti) != 1:
            raise _DaRifare("nel passo queste parole ci sono più volte e non si sa quale sia")
    return posti[0]


def _frammento(ctx, versione, s: Segment, i: int, testo: str) -> tuple:
    try:
        f = tp.frammento(ctx.connettore, ctx.radice(versione), s.riferimento, i, i + len(testo), testo)
    except tp.NonMarcabile:
        return None, None                        # anche la voce, allora, è partita senza
    return f.find, f.occurrence


def _ricostruisci(ctx, versione: SourceVersion | None, voce: VoceTextor) -> Data:
    from apps.sources.non_marcate import NOME, leggi_correzione
    from apps.sources.opzioni import valori
    S = DataNelTesto.Stato
    if versione is None:
        raise _DaRifare("l'edizione non ha una versione in uso nel portale")
    n = _NOTA.match(voce.voce.get("note") or "")
    if n is None or n["certezza"] not in _CERTEZZE or not {"document", "ref"} <= set(voce.voce):
        raise _DaRifare("la voce inviata non si legge")
    testo, da = n["testo"], date.fromisoformat(n["da"])
    a = date.fromisoformat(n["a"]) if n["a"] else da
    s, inizio = _posto(ctx, versione, voce.voce, testo)
    fine, dove = inizio + len(testo), _dove(s)

    presenti = list(DataNelTesto.objects.filter(segmento=s))
    stessa = next((d for d in presenti if (d.start, d.end, d.not_before, d.not_after) == (inizio, fine, da, a)), None)
    if stessa is not None and stessa.stato == S.RIFIUTATA:
        raise _DaRifare("nel frattempo la stessa data è stata rifiutata")
    if stessa is not None and stessa.stato == S.ACCETTATA:         # già accettata di nuovo a mano: basta la voce
        _collega(voce, stessa)
        return Data(voce, "collegata", dove)
    if any(d.stato == S.ACCETTATA for d in presenti):
        raise _DaRifare("il passo ha già un'altra data accettata")

    # le proposte del modulo sulle stesse parole cedono il posto alla decisione; la sua lettura si rifà
    DataNelTesto.objects.filter(pk__in=[d.pk for d in presenti if d.stato == S.PROPOSTA and d.start < fine and inizio < d.end]).delete()
    op = valori("enricher", NOME)
    letta = next((x for x in date_nel_testo.trova(s.text, int(op["anno_minimo"]), int(op["anno_massimo"]), op["stile_indizione"])
                  if x.start < fine and inizio < x.end), None)
    evidenza = {}
    if letta and n["corretta"]:
        modulo = DataNelTesto(segmento=s, **{**letta.come_dict(), "not_before": date.fromisoformat(str(letta.not_before)),
                                             "not_after": date.fromisoformat(str(letta.not_after))})
        try:
            evidenza = leggi_correzione(modulo, {"start": inizio, "end": fine, "da": str(da), "a": str(a)})["evidenza"]
        except DatiNonValidi:                    # oggi il modulo legge da sé la data corretta
            evidenza = letta.evidenza
    elif letta and (str(letta.not_before), str(letta.not_after)) == (str(da), str(a)):
        evidenza = letta.evidenza
    # chi l'aveva accettata e quando la voce non lo dice: restano vuoti
    d = DataNelTesto.objects.create(
        segmento=s, start=inizio, end=fine, testo=testo, not_before=da, not_after=a, precisione=n["precisione"],
        certezza=_CERTEZZE[n["certezza"]], metodo=n["metodo"] or "", resp=n["resp"], stato=S.ACCETTATA,
        motivazione=n["motivazione"] or "", evidenza={**evidenza, "ricostruita_da": f"invio a Textor {voce.invio.id_esterno}"})
    Segment.objects.filter(pk=s.pk).update(date_not_before=da, date_not_after=a)
    _collega(voce, d)
    return Data(voce, "ricostruita", dove)


def _collega(voce: VoceTextor, d: DataNelTesto) -> None:
    if VoceTextor.objects.filter(origine="data", origine_id=d.pk, edizione=voce.edizione).exists():
        raise _DaRifare("la data è già stata inviata di nuovo a Textor: non c'è altro da fare")
    voce.origine_id = d.pk
    voce.save(update_fields=["origine_id"])
