"""Dividere una scheda che riunisce più persone (REQ-VAL-22): l'opposto di ``apps.prosopography.unioni``.

I gruppi di attestazioni li trova ``apps.quality.unite``; decide un amministratore. Il gruppo con più menzioni resta sulla
scheda, ogni altro gruppo va a una scheda sua:

- se nel gruppo ci sono varianti intere, cioè schede unite a questa e citate solo lì, si annulla la loro unione: tornano
  la scheda che erano;
- le altre menzioni passano a quella scheda o, se non c'è, a una nuova, con lo stesso nome e gli anni («Iohannes Citus
  (1232–1279)»). Lo stato «corretto» le conserva quando la fonte si rilegge o arriva una versione nuova
  (``apps.sources.conservazione``); le relazioni lette negli stessi passi le seguono.

Identificativi e dati degli archivi esterni restano sulla scheda di partenza: dire a chi dei due appartengono è un'altra
decisione. Le schede divise ricordano da quale vengono, così nessun confronto ripropone o rifà l'unione
(:func:`coppie_divise`). Annullare la divisione riunisce le schede (:func:`riunisci`).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from itertools import combinations

from django.db import transaction
from django.db.models import Count

from apps.prosopography.models import Entity
from apps.prosopography.unioni import _canonica, _storia
from rfm.errori import DatiNonValidi

#: attributo delle schede nate da una divisione: il numero della scheda di partenza
DIVISA_DA = "divisa_da"


@transaction.atomic
def dividi(scheda: Entity, gruppi: list[dict], chi: str, motivo: str) -> dict:
    """Divide la scheda. ``gruppi``: ``{"da", "a", "menzioni": [id, …]}``, almeno due. Dice che cosa è nato da che cosa."""
    from apps.factoids.models import Mention
    from apps.networks.cache import invalida
    if len(gruppi) < 2:
        raise DatiNonValidi("non si sa dove dividere la scheda: correggere le citazioni una per una dal Lettore")
    if scheda.merged_into_id:
        raise DatiNonValidi("la scheda è ricondotta a un'altra: si divide la scheda principale")
    resta = max(gruppi, key=lambda g: len(g["menzioni"]))
    varianti = {e.pk: e for e in Entity.objects.filter(merged_into__isnull=False) if _canonica(e).pk == scheda.pk}
    nuove = []
    versioni: set[int] = set()
    for g in gruppi:
        if g is resta:
            continue
        menzioni = list(Mention.objects.filter(pk__in=g["menzioni"]).select_related("segment__document"))
        versioni |= {m.segment.document.version_id for m in menzioni}
        intere = _intere(menzioni, varianti)
        if intere:
            nuova = varianti[intere[0]]
        else:
            anni = str(g["da"]) if g["da"] == g["a"] else f"{g['da']}–{g['a']}"
            coda = f" ({anni})"
            nuova = Entity(kind=scheda.kind, label=scheda.label[:300 - len(coda)] + coda, provisional=True)
        nuova.merged_into = None
        nuova.attrs[DIVISA_DA] = scheda.pk
        _storia(nuova, tipo="dividi", da_scheda=scheda.pk, da=chi, motivo=motivo)
        nuova.save()
        for pk in intere[1:]:
            v = varianti[pk]
            _storia(v, tipo="sposta", da_scheda=scheda.pk, bersaglio=nuova.pk, da=chi, motivo=motivo)
            v.merged_into = nuova
            v.save()
        for pk in intere:
            varianti.pop(pk)
        _sposta([m for m in menzioni if m.entity_id not in intere], {m.segment_id for m in menzioni},
                {scheda.pk, *varianti}, nuova)
        nuove.append({"scheda": nuova.pk, "etichetta": nuova.label, "da": g["da"], "a": g["a"],
                      "menzioni": len(menzioni), "separate": intere})
    _storia(scheda, tipo="divisa", in_schede=[n["scheda"] for n in nuove], da=chi, motivo=motivo)
    scheda.save()
    invalida(versioni=versioni)                          # le scritture in blocco non mandano segnali
    return {"scheda": scheda.pk, "nuove": nuove}


def _intere(menzioni: list, varianti: dict[int, Entity]) -> list[int]:
    """Le varianti citate solo in queste menzioni, dalla più citata."""
    qui = Counter(m.entity_id for m in menzioni if m.entity_id in varianti)
    tutte = dict(Entity.objects.filter(pk__in=qui).annotate(n=Count("mentions")).values_list("pk", "n"))
    # una variante a cui altre sono ricondotte porterebbe con sé anche quelle: le sue menzioni si spostano e basta
    con_altre = {e.merged_into_id for e in varianti.values()}
    return sorted((pk for pk, n in qui.items() if n == tutte[pk] and pk not in con_altre), key=lambda pk: (-qui[pk], pk))


def _sposta(menzioni: list, passi: set[int], da: set[int], a: Entity) -> None:
    from apps.factoids.models import Factoid, Mention, PropostaMenzione, Provenance, ReviewStatus
    for m in menzioni:
        m.entity = a
        if m.provenance != Provenance.INTERPRETATION:    # quella di uno studioso si conserva già da sé
            m.status = ReviewStatus.CORRECTED
    Mention.objects.bulk_update(menzioni, ["entity", "status"], batch_size=1000)
    # una proposta accettata si rimette dopo una rilettura: deve rimettere la scheda giusta
    PropostaMenzione.objects.filter(menzione_creata__in=menzioni).update(entita=a)
    Factoid.objects.filter(segment__in=passi, subject__in=da).update(subject=a)
    Factoid.objects.filter(segment__in=passi, obj__in=da).update(obj=a)


@transaction.atomic
def riunisci(divisione: dict, chi: str, motivo: str) -> int:
    """Annulla una divisione: le schede nate da lei tornano alla scheda di partenza, come varianti. Dice quante."""
    prima = Entity.objects.filter(pk=divisione["scheda"]).first()
    if prima is None:
        raise DatiNonValidi("la scheda di partenza non esiste più")
    n = 0
    for e in Entity.objects.filter(pk__in=[x["scheda"] for x in divisione["nuove"]]):
        principale = _canonica(prima)
        e.attrs.pop(DIVISA_DA, None)
        if _canonica(e).pk == principale.pk:             # già riunite in un altro modo
            e.save()
            continue
        if e.merged_into_id is None:
            for v in Entity.objects.filter(merged_into=e):
                _storia(v, tipo="sposta", da_scheda=e.pk, bersaglio=principale.pk, da=chi, motivo=motivo)
                v.merged_into = principale
                v.save()
            _storia(e, tipo="unisci", bersaglio=principale.pk, da=chi, motivo=motivo)
            e.merged_into = principale
            n += 1
        e.save()                                         # unita nel frattempo a un'altra: quella decisione resta
    return n


def coppie_divise() -> set[frozenset[int]]:
    """Le coppie di schede principali che qualcuno ha diviso: sono persone diverse, e nessun confronto le ripropone."""
    padri = dict(Entity.objects.filter(merged_into__isnull=False).values_list("pk", "merged_into"))

    def canonica(pk: int) -> int:
        visti = set()
        while pk in padri and pk not in visti:
            visti.add(pk)
            pk = padri[pk]
        return pk

    famiglie: dict[int, set[int]] = defaultdict(set)
    for pk, origine in Entity.objects.filter(attrs__has_key=DIVISA_DA).values_list("pk", f"attrs__{DIVISA_DA}"):
        famiglie[origine] |= {canonica(pk), canonica(origine)}
    return {frozenset(c) for f in famiglie.values() for c in combinations(sorted(f), 2)}
