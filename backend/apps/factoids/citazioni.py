"""Proposte di marcatura su un passo (REQ-MOD-13): proporre, decidere, ritrovare dopo una rielaborazione.

Un esempio: la fonte scrive «Federicus Lancee» e l'edizione ha marcato solo «Federicus», ricondotto a Federico II.
Chi legge sceglie le due parole e propone di ricondurle a Federico Lancia. Se un amministratore accetta, le
menzioni toccate dal tratto si tolgono (fotografate nella proposta) e al loro posto entra una menzione sola, con la
provenienza «interpretazione dello studioso» e chi l'ha proposta e decisa. Nulla cambia prima della decisione.

Il testo della fonte non si corregge mai: si propone solo che cosa è marcato e a quale scheda rimanda (REQ-CON-04).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from django.db import transaction
from django.utils import timezone

from apps.factoids.models import Cert, Mention, PropostaMenzione, Provenance, ReviewStatus
from apps.prosopography.models import Entity
from apps.sources.models import Segment
from rfm.errori import DatiNonValidi

TIPI = {"person": "persona", "place": "luogo", "group": "gruppo", "institution": "istituzione"}
MASSIMO = 500                                    # come Mention.surface


class PropostaError(DatiNonValidi):
    """Una proposta che non si può fare o decidere, con il motivo da mostrare."""


def principale(e: Entity) -> Entity:
    """La scheda principale: una variante ricondotta rimanda a quella in cui è unita (al più 20 passi)."""
    visti = 0
    while e.merged_into_id and visti < 20:
        e = e.merged_into
        visti += 1
    return e


def toccate(segmento: Segment, start: int, end: int):
    """Le menzioni del passo che hanno almeno un carattere nel tratto."""
    return segmento.mentions.filter(start__lt=end, end__gt=start).select_related("entity").order_by("start")


def foto(m: Mention) -> dict:
    return {"id": m.pk, "start": m.start, "end": m.end, "surface": m.surface, "entita": m.entity_id,
            "label": m.entity.label, "kind": m.entity.kind, "provenance": m.provenance, "resp": m.resp,
            "cert": m.cert, "status": m.status, "source_key": m.source_key}


def _tratto(testo: str, start: int, end: int) -> tuple[int, int]:
    """Il tratto senza spazi ai bordi, nei limiti del passo."""
    if not (0 <= start < end <= len(testo)):
        raise PropostaError(f"il tratto {start}–{end} è fuori dal passo (lungo {len(testo)} caratteri)")
    while start < end and testo[start].isspace():
        start += 1
    while end > start and testo[end - 1].isspace():
        end -= 1
    if start == end:
        raise PropostaError("il tratto scelto è vuoto")
    if end - start > MASSIMO:
        raise PropostaError(f"il tratto è più lungo di {MASSIMO} caratteri: si marca un nome, non un periodo")
    return start, end


def valuta(utente, segmento: Segment, start: int, end: int, entita: Entity | None = None,
           nuova: dict | None = None, menzione: Mention | None = None) -> dict:
    """Controlla la proposta senza salvarla: il tratto ripulito, la scheda e gli avvisi da mostrare prima di inviare."""
    start, end = _tratto(segmento.text, int(start), int(end))
    testo = segmento.text[start:end]
    if (entita is None) == (not nuova):
        raise PropostaError("serve una scheda: una esistente oppure una nuova, con nome e tipo")
    if nuova:
        label = str(nuova.get("label") or "").strip()
        kind = str(nuova.get("kind") or "")
        if not label or kind not in TIPI:
            raise PropostaError("la scheda nuova vuole un nome e un tipo (persona, luogo, gruppo o istituzione)")
        nuova = {"label": label[:300], "kind": kind}
    else:
        entita = principale(entita)
    if menzione is not None and (menzione.segment_id != segmento.pk or menzione.end <= start or menzione.start >= end):
        raise PropostaError("la menzione di partenza non sta nel tratto scelto")
    presenti = list(toccate(segmento, start, end))
    if entita is not None and any(m.start == start and m.end == end and principale(m.entity).pk == entita.pk for m in presenti):
        raise PropostaError(f"«{testo}» è già marcato così")
    simile = PropostaMenzione.objects.filter(segmento=segmento, start=start, end=end, stato=PropostaMenzione.Stato.IN_ATTESA)
    simile = simile.filter(entita=entita) if entita is not None else simile.filter(nuova_label__iexact=nuova["label"])
    if simile.exists():
        raise PropostaError("c'è già una proposta uguale in attesa di decisione")

    avvisi = []
    for m in presenti:
        dentro = m.start >= start and m.end <= end
        avvisi.append({"codice": "sostituisce" if dentro else "in-parte", "livello": "info" if dentro else "attenzione",
                       "messaggio": f"«{m.surface}» ora è marcato come {m.entity.label} ({TIPI.get(m.entity.kind, m.entity.kind)}): "
                                    + ("accettando, la sua marcatura lascia il posto a quella proposta."
                                       if dentro else "esce in parte dal tratto, e accettando si toglie per intero.")})
    kind = entita.kind if entita is not None else nuova["kind"]
    if any(m.entity.kind != kind for m in presenti):
        avvisi.append({"codice": "tipo", "livello": "info",
                       "messaggio": f"Il tratto passa a una scheda di tipo {TIPI.get(kind, kind)}."})
    if nuova:
        uguali = Entity.objects.filter(label__iexact=nuova["label"], kind=nuova["kind"], merged_into__isnull=True)
        if uguali.exists():
            avvisi.append({"codice": "omonima", "livello": "attenzione",
                           "messaggio": f"Esiste già una scheda «{uguali.first().label}» dello stesso tipo: forse è quella."})
    elif entita.attrs.get("escluso_dalle_reti"):
        avvisi.append({"codice": "esclusa", "livello": "attenzione",
                       "messaggio": f"{entita.label} è esclusa dalle reti: la menzione non entrerà nelle reti."})
    return {"start": start, "end": end, "testo": testo, "entita": entita, "nuova": nuova,
            "prima": [foto(m) for m in presenti], "avvisi": avvisi}


def proponi(utente, segmento: Segment, start: int, end: int, entita: Entity | None = None, nuova: dict | None = None,
            menzione: Mention | None = None, nota: str = "") -> PropostaMenzione:
    v = valuta(utente, segmento, start, end, entita, nuova, menzione)
    doc = segmento.document
    return PropostaMenzione.objects.create(
        autore=utente, versione_id=doc.version_id, segmento=segmento, documento_xml_id=doc.xml_id,
        indice_segmento=segmento.index, start=v["start"], end=v["end"], testo=v["testo"], entita=v["entita"],
        nuova_label=(v["nuova"] or {}).get("label", ""), nuova_kind=(v["nuova"] or {}).get("kind", ""),
        menzione=menzione, prima=v["prima"], avvisi=v["avvisi"], nota=str(nota or "").strip())


def ritrova(p: PropostaMenzione) -> Segment | None:
    """Il passo della proposta: lo stesso oggetto o, dopo una rielaborazione, lo stesso documento e indice."""
    if p.segmento_id:
        return p.segmento
    return Segment.objects.filter(document__version_id=p.versione_id, document__xml_id=p.documento_xml_id,
                                  index=p.indice_segmento).first()


def _marca(p: PropostaMenzione, segmento: Segment, amministratore_nome: str) -> tuple[Mention, list[dict]]:
    """Toglie le menzioni toccate dal tratto e mette quella proposta; restituisce anche la foto delle tolte."""
    if segmento.text[p.start:p.end] != p.testo:
        raise PropostaError(f"il passo non contiene più «{p.testo}» in quel punto: la proposta va rifatta sul testo attuale")
    tolte = list(toccate(segmento, p.start, p.end))
    fotografate = [foto(m) for m in tolte]
    Mention.objects.filter(pk__in=[m.pk for m in tolte]).delete()
    if p.menzione_id in {m.pk for m in tolte}:
        p.menzione = None                         # tolta: resta la sua foto in «prima» e «sostituite»
    return Mention.objects.create(
        segment=segmento, entity=p.entita, start=p.start, end=p.end, surface=p.testo,
        provenance=Provenance.INTERPRETATION, cert=Cert.HIGH, status=ReviewStatus.VALIDATED,
        resp=f"proposta {p.pk} di {p.autore.get_username()}, accettata da {amministratore_nome}"[:200]), fotografate


def _stesso_gruppo(p: PropostaMenzione) -> None:
    """La scheda di gruppo nata dalla prima citazione accettata vale per le altre proposte del modulo «tipo-citazioni» con
    lo stesso gruppo (REQ-ARR-36): cento citazioni dei Francesi danno una scheda, non cento."""
    da = next((a["da_scheda"] for a in p.avvisi if a.get("codice") == "tipo-citazioni" and a.get("da_scheda")), None)
    if da is None:
        return
    p.entita.attrs["popolo_di"] = da                       # la scheda da cui vengono le citazioni: serve a ritrovare il gruppo
    p.entita.save(update_fields=["attrs"])
    PropostaMenzione.objects.filter(
        stato=PropostaMenzione.Stato.IN_ATTESA, entita__isnull=True, nuova_label=p.nuova_label, nuova_kind=p.nuova_kind,
        avvisi__contains=[{"codice": "tipo-citazioni", "da_scheda": da}]).exclude(pk=p.pk).update(entita=p.entita)


@transaction.atomic
def decidi(p: PropostaMenzione, amministratore, accetta: bool, motivazione: str = "") -> PropostaMenzione:
    """Esito della proposta. Rifiutare chiede il motivo, che chi ha proposto legge. Accettando, se la scheda è
    nuova la si crea (provvisoria, da rivedere come quelle delle importazioni) e la marcatura cambia."""
    from apps.networks.cache import invalida

    p = PropostaMenzione.objects.select_for_update().filter(pk=p.pk).first()
    if p is None:
        raise PropostaError("la proposta non c'è più: una decisione presa nel frattempo l'ha superata")
    if p.stato != PropostaMenzione.Stato.IN_ATTESA:
        raise PropostaError(f"la proposta è già {p.stato}")
    motivazione = str(motivazione or "").strip()
    if not accetta and not motivazione:
        raise PropostaError("per rifiutare serve una motivazione")
    if accetta:
        segmento = ritrova(p)
        if segmento is None:
            raise PropostaError("il passo non c'è più in questa versione: la proposta si può solo rifiutare")
        if p.entita_id is None:
            p.entita = Entity.objects.create(kind=p.nuova_kind, label=p.nuova_label, provisional=True,
                                             attrs={"storia": [{"creata_da_proposta": p.pk, "da": p.autore.get_username(),
                                                                "accettata_da": amministratore.get_username(),
                                                                "il": timezone.now().isoformat(timespec="seconds")}]})
            _stesso_gruppo(p)
        else:
            p.entita = principale(p.entita)
        p.segmento = segmento
        p.menzione_creata, p.sostituite = _marca(p, segmento, amministratore.get_username())
        from apps.sources.conflitti import chiudi_superati
        chiudi_superati(amministratore, motivazione, segmento=segmento)      # il punto è a posto: niente più da scegliere
        transaction.on_commit(invalida)              # menzioni cambiate: reti e schede si ricalcolano
    p.stato = PropostaMenzione.Stato.ACCETTATA if accetta else PropostaMenzione.Stato.RIFIUTATA
    p.motivazione = motivazione
    p.decisa_da = amministratore
    p.decisa_il = timezone.now()
    p.save()
    return p


def riapplica(versione, tenuti=()) -> dict:
    """Dopo una rielaborazione i passi si rifanno: le proposte accettate della versione tornano sul nuovo testo.
    Quelle il cui passo non c'è più, o non contiene più lo stesso tratto, si contano e restano da guardare.
    Nei documenti ``tenuti``, che la rilettura non ha rifatto, le marcature ci sono già."""
    from apps.sources.conflitti import basi_della_rilettura, rimarcata
    fatte, perse, basi = 0, [], None
    for p in (PropostaMenzione.objects.filter(versione=versione, stato=PropostaMenzione.Stato.ACCETTATA)
              .exclude(segmento__document__in=list(tenuti))
              .select_related("autore", "decisa_da", "entita").order_by("decisa_il", "pk")):
        segmento = ritrova(p)                                       # la rilettura l'ha già portata sul passo nuovo
        if segmento is None or p.entita_id is None:
            perse.append(p.pk)
            p.save(update_fields=["segmento"])
            continue
        try:
            p.menzione_creata, tolte = _marca(p, segmento, p.decisa_da.get_username() if p.decisa_da else "amministratore")
        except PropostaError:
            perse.append(p.pk)
            p.save(update_fields=["segmento"])
            continue
        p.segmento = segmento
        p.save(update_fields=["segmento", "menzione_creata"])       # le «sostituite» restano quelle della decisione
        basi = basi or basi_della_rilettura(versione)
        rimarcata(p, p.menzione_creata, tolte, basi)                # la fonte ora marca altro? (REQ-AGG-05)
        fatte += 1
    return {"riapplicate": fatte, "non_ritrovate": perse}


def da_decidere() -> dict:
    """Quante proposte aspettano un amministratore, per tipo: il numero sulla voce del menu (REQ-UI-32)."""
    from apps.prosopography.models import Proposta
    from apps.sources.models import DataNelTesto
    from apps.sources.versioni import id_in_uso

    out = {"schede": Proposta.objects.filter(stato=Proposta.Stato.IN_ATTESA).count(),
           "citazioni": PropostaMenzione.objects.filter(stato=PropostaMenzione.Stato.IN_ATTESA).count(),
           "date": DataNelTesto.objects.filter(stato=DataNelTesto.Stato.PROPOSTA,
                                               segmento__document__version_id__in=id_in_uso()).count()}
    return {**out, "totale": sum(out.values())}
