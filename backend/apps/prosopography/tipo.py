"""Cambiare il tipo di una scheda della base comune: persona, luogo, gruppo (REQ-MOD-12).

La marcatura delle fonti a volte sbaglia il tipo: un toponimo marcato come persona («Napoli» in un ``persName``,
segnalato dalla validazione come ``marcatura_tipo_sospetto``), una famiglia o un ordine marcati come persona, un
gruppo che è in realtà un luogo. Un amministratore corregge il tipo dalla scheda, con il motivo; il passo resta nella
storia della scheda e si annulla rifacendo il cambio all'inverso.

Che cosa cambia e che cosa no:

- il tipo passa alla scheda principale e alle varianti ricondotte a lei (un'unione lega solo schede dello stesso
  tipo, ``unioni.unisci``); dalla variante non si cambia, perché la separerebbe di fatto dalla sua principale;
- le menzioni restano quelle che sono: il testo delle fonti non si tocca (REQ-CON-04); cambiano le reti, le
  faccette e la mappa, che leggono il tipo della scheda; la cache di Esplora si invalida da sé al salvataggio;
- una nuova versione della fonte riusa la scheda per la sua chiave e non le rimette il tipo della marcatura;
- coordinate e identificativi esterni restano: tornando al tipo di prima si ritrovano;
- le appartenenze (persona → gruppo) bloccano il cambio quando non avrebbero più senso: vanno ritirate prima, così
  nessun legame resta tra schede di tipo sbagliato senza che lo si veda.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later.
"""
from __future__ import annotations

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.prosopography.models import DecisionePersonale, Entity, Membership, Proposta
from rfm.errori import DatiNonValidi

#: tipi tra cui si può passare
TIPI = (Entity.Kind.PERSON, Entity.Kind.PLACE, Entity.Kind.GROUP)
NOMI = {Entity.Kind.PERSON: "persona", Entity.Kind.PLACE: "luogo", Entity.Kind.GROUP: "gruppo",
        Entity.Kind.INSTITUTION: "istituzione"}


def _nome(kind: str) -> str:
    return NOMI.get(kind, kind)


def problemi(entita: Entity, nuovo: str) -> list[str]:
    """Perché il cambio non si può fare (lista vuota: si può)."""
    if nuovo not in TIPI:
        return [f"tipo non previsto: «{nuovo}» (si sceglie tra {', '.join(_nome(t) for t in TIPI)})"]
    if entita.kind not in TIPI:
        return [f"le schede di tipo «{_nome(entita.kind)}» non si cambiano da qui"]
    if entita.kind == nuovo:
        return [f"la scheda è già di tipo «{_nome(nuovo)}»"]
    if entita.merged_into_id:
        principale = entita.merged_into
        return [f"la scheda è ricondotta a «{principale.label}»: il tipo si cambia dalla scheda principale"]
    ids = [entita.pk, *Entity.objects.filter(merged_into=entita).values_list("pk", flat=True)]
    out = []
    if nuovo != Entity.Kind.PERSON and (n := Membership.objects.filter(person_id__in=ids, stato=Membership.Stato.ATTIVA).count()):
        out.append(f"la scheda è membro di {n} grupp{'o' if n == 1 else 'i'}: un {_nome(nuovo)} non può esserlo; "
                   "ritirare prima le appartenenze")
    if nuovo != Entity.Kind.GROUP and (n := Membership.objects.filter(group_id__in=ids, stato=Membership.Stato.ATTIVA).count()):
        out.append(f"la scheda ha {n} membr{'o' if n == 1 else 'i'}: solo un gruppo ne ha; ritirare prima le appartenenze")
    return out


def avvisi(entita: Entity, nuovo: str, ids: list[int]) -> list[str]:
    """Che cosa conviene guardare dopo il cambio: non lo impedisce."""
    out = []
    altre = Q(entita_id__in=ids) & ~Q(bersaglio__kind=nuovo) | Q(bersaglio_id__in=ids) & ~Q(entita__kind=nuovo)
    unisci = Q(tipo=DecisionePersonale.Tipo.UNISCI)
    if n := DecisionePersonale.objects.filter(unisci & altre).exclude(entita_id__in=ids, bersaglio_id__in=ids).count():
        out.append(f"{n} decision{'e' if n == 1 else 'i'} personal{'e' if n == 1 else 'i'} riconduc"
                   f"{'e' if n == 1 else 'ono'} la scheda a una di altro tipo, o il contrario: chi le ha prese le vede "
                   "nella sua vista e può toglierle")
    if n := Proposta.objects.filter(unisci & altre, stato=Proposta.Stato.IN_ATTESA).count():
        out.append(f"{n} proposta{'' if n == 1 else 'e'} in attesa unisc{'e' if n == 1 else 'ono'} la scheda a una di "
                   "altro tipo: da rifiutare o da rivedere")
    if entita.kind == Entity.Kind.PLACE and entita.latitude is not None:
        out.append("le coordinate restano nella scheda, ma la mappa mostra solo i luoghi")
    if nuovo == Entity.Kind.PLACE and entita.latitude is None:
        out.append("il luogo non ha coordinate: compare sulla mappa quando lo si georeferenzia")
    return out


@transaction.atomic
def cambia_tipo(entita: Entity, nuovo: str, amministratore, motivo: str) -> tuple[Entity, list[str]]:
    """Cambia il tipo della scheda e delle sue varianti; restituisce la scheda e gli avvisi."""
    motivo = (motivo or "").strip()
    if not motivo:
        raise DatiNonValidi("serve il motivo")
    entita = Entity.objects.select_for_update().get(pk=entita.pk)
    if err := problemi(entita, nuovo):
        raise DatiNonValidi("; ".join(err))
    ids = [entita.pk, *Entity.objects.filter(merged_into=entita).values_list("pk", flat=True)]
    da = entita.kind
    chi = amministratore.get_username()
    note = avvisi(entita, nuovo, ids)
    il = timezone.now().isoformat(timespec="seconds")
    for e in Entity.objects.filter(pk__in=ids):
        voce = {"tipo": "cambia-tipo", "da_tipo": da, "a_tipo": nuovo, "da": chi, "motivo": motivo, "il": il}
        if e.pk != entita.pk:
            voce["con_scheda"] = entita.pk                      # cambiata insieme alla sua principale
        e.attrs.setdefault("storia", []).append(voce)
        e.kind = nuovo
        e.save()
    entita.refresh_from_db()
    return entita, note
