"""Eventi con più partecipanti che non sono atti: battaglie, assemblee, giuramenti, congiure (REQ-MOD-04).

Li registra uno studioso a partire da un passo, con chi vi partecipa, il ruolo e, dove ha senso, da che parte sta. Ogni
partecipazione è un fattoide del suo passo, come quelle degli atti (REQ-MOD-03): lo stesso evento può quindi essere
raccontato da più passi e da più fonti. L'evento non ha un documento: è ciò che lo distingue da un atto, e fa sì che una
versione nuova di una fonte porti con sé le partecipazioni senza raddoppiarlo.

Partecipare insieme a un evento non è appartenere a un gruppo, e non crea legami nelle reti.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from datetime import date

from django.db import transaction
from django.utils import timezone

from apps.factoids import date_dei_fatti
from apps.factoids.appartenenze import _scheda, _testo, accorcia, con_varianti, deve, dove, estremi, insieme, passo_in_uso, scheda_principale
from apps.factoids.models import FUORI_DALLE_RETI, Cert, Event, Factoid, Mention, Provenance, ReviewStatus
from apps.prosopography.models import Entity
from apps.sources.versioni import id_in_uso
from rfm import appartenenze as regole

MASSIMO_TROVATI = 20


def registrati():
    """Gli eventi registrati a mano: gli atti hanno un documento."""
    return Event.objects.filter(document__isnull=True, event_type__in=regole.etichette("eventi")).select_related("place")


def _metti_campi(e: Event, d: dict) -> None:
    if "tipo" in d:
        deve(d["tipo"] in regole.etichette("eventi"), "tipo di evento sconosciuto")
        e.event_type = d["tipo"]
    if "nome" in d:
        e.label = _testo(d, "nome", 300)
        deve(bool(e.label), "serve il nome dell'evento")
    if "luogo" in d:
        e.place = scheda_principale(d["luogo"], "luogo") if d["luogo"] else None
        deve(e.place is None or e.place.kind == Entity.Kind.PLACE, "il luogo dell'evento deve essere un luogo")
    if "da" in d or "a" in d:
        e.not_before, e.not_after = estremi(d.get("da"), d.get("a") or d.get("da"))
    if "certezza" in d:
        deve(d["certezza"] in Cert.values, f"certezza: {', '.join(Cert.values)}")
        e.cert = d["certezza"]


def _partecipante(e: Event, utente, d: dict) -> Factoid:
    s = passo_in_uso(d.get("segmento"))
    chi = scheda_principale(d.get("scheda"), "partecipante")
    deve(chi.kind != Entity.Kind.PLACE, "un luogo non partecipa a un evento: si indica come luogo dell'evento")
    ruolo = str(d.get("ruolo") or "partecipante")
    deve(ruolo in regole.etichette("ruoli_evento"), "ruolo sconosciuto")
    ids = con_varianti(chi.pk)
    deve(Mention.objects.filter(segment=s, entity_id__in=ids).exclude(status__in=FUORI_DALLE_RETI).exists(),
         f"il passo non cita «{chi.label}»")
    deve(not e.participations.filter(segment=s, subject_id__in=ids, role=ruolo).exists(),
         f"«{chi.label}» è già tra i partecipanti in questo passo, con lo stesso ruolo")
    f = Factoid(kind=Factoid.Kind.PARTICIPATION, segment=s, subject=chi, event=e, role=ruolo, value=_testo(d, "parte", 300),
                provenance=Provenance.INTERPRETATION, resp=f"studioso {utente.get_username()}", cert=e.cert,
                status=ReviewStatus.VALIDATED, nota=_testo(d, "nota"), decisa_da=utente, decisa_il=timezone.now())
    for campo, valore in zip(date_dei_fatti.CAMPI, date_dei_fatti.del_passo(s, date_dei_fatti.certezze_dei_passi([s.pk]))):
        setattr(f, campo, valore)
    f.save()
    return f


def _elenco(d: dict) -> list[dict]:
    voci = d.get("partecipanti")
    deve(isinstance(voci, list) and bool(voci) and all(isinstance(v, dict) for v in voci), "serve almeno un partecipante")
    return [{"segmento": d.get("segmento"), **v} for v in voci]


@transaction.atomic
def crea(utente, d: dict) -> Event:
    e = Event(provenance=Provenance.INTERPRETATION, resp=f"studioso {utente.get_username()}")
    _metti_campi(e, {"tipo": "", "nome": "", "certezza": "medium", **d})
    voci = _elenco(d)
    e.save()
    for v in voci:
        _partecipante(e, utente, v)
    return e


@transaction.atomic
def modifica(e: Event, d: dict) -> Event:
    _metti_campi(e, d)
    e.save()
    return e


@transaction.atomic
def aggiungi(e: Event, utente, d: dict) -> Event:
    for v in _elenco(d):
        _partecipante(e, utente, v)
    return e


@transaction.atomic
def togli(e: Event, partecipazione) -> Event | None:
    """Toglie una partecipazione. Con l'ultima, di qualunque versione, se ne va anche l'evento."""
    f = e.participations.filter(pk=partecipazione).first() if str(partecipazione or "").isdigit() else None
    deve(f is not None, "la partecipazione non è di questo evento")
    f.delete()
    if e.participations.exists():
        return e
    e.delete()
    return None


# ------------------------------------------------------------------ leggere
def voce(e: Event, versioni: set[int] | None = None, pubblica: bool = False) -> dict:
    """L'evento con i partecipanti attestati nelle versioni in uso."""
    versioni = set(id_in_uso()) if versioni is None else versioni
    ruoli = regole.etichette("ruoli_evento")
    righe, tempi = [], []
    ordine = {c: n for n, c in enumerate(ruoli)}
    ff = (e.participations.filter(segment__document__version_id__in=versioni).nelle_reti()
          .select_related("subject__merged_into", "segment__document__version__source"))
    for f in sorted(ff, key=lambda f: (f.value, ordine.get(f.role, 99), f.pk)):
        doc, chi = f.segment.document, f.subject.merged_into or f.subject
        tempi.append(date_dei_fatti.vale(f.date_origine, f.not_before, f.not_after, doc.date_not_before, doc.date_not_after))
        righe.append({"id": f.pk, "scheda": _scheda(chi), "ruolo": f.role, "ruolo_etichetta": ruoli.get(f.role, f.role), "parte": f.value,
                      "nota": "" if pubblica else f.nota, "passo": accorcia(f.segment.text), **dove(f.segment)})
    if pubblica:
        from config.pubblico import visibili
        mostrabili = visibili({r["scheda"]["id"] for r in righe})
        righe = [r for r in righe if r["scheda"]["id"] in mostrabili]
    propria = bool(e.not_before or e.not_after)
    da, a = (e.not_before, e.not_after) if propria else insieme(tempi)
    return {"id": e.pk, "tipo": e.event_type, "tipo_etichetta": regole.etichette("eventi").get(e.event_type, e.event_type), "nome": e.label,
            "luogo": _scheda(e.place) if e.place else None, "certezza": e.cert,
            "periodo": {"da": da, "a": a, "origine": "studioso" if propria else "passi"}, "partecipanti": righe}


def della_scheda(ids: list[int], pubblica: bool = False) -> list[dict]:
    """Gli eventi a cui una persona o un gruppo partecipa, o avvenuti in un luogo, in ordine di tempo."""
    versioni = set(id_in_uso())
    partecipa = Factoid.objects.filter(subject_id__in=ids, event__document__isnull=True, event__isnull=False,
                                       segment__document__version_id__in=versioni).nelle_reti().values("event_id")
    qs = registrati()
    voci = [voce(e, versioni, pubblica) for e in (qs.filter(pk__in=partecipa) | qs.filter(place_id__in=ids)).order_by("pk").distinct()]
    return sorted((v for v in voci if v["partecipanti"]), key=lambda v: (v["periodo"]["da"] or date.max, v["id"]))


def cerca(testo: str) -> list[dict]:
    """Gli eventi già registrati, per aggiungervi i partecipanti di un altro passo."""
    versioni = set(id_in_uso())
    return [voce(e, versioni) for e in registrati().filter(label__icontains=testo.strip()).order_by("label", "pk")[:MASSIMO_TROVATI]]
