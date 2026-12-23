"""Pulizia notturna: elimina le schede che nessuna fonte cita e su cui nessuno ha lavorato (REQ-AGG-11).

«Senza menzioni» qui vuol dire senza menzioni in **nessuna** versione di nessuna fonte, anche scollegata, superata o in
quarantena. È più stretto del filtro omonimo delle Schede, che guarda solo le versioni in uso: eliminare una scheda
citata in una versione precedente cancellerebbe anche quelle menzioni, e tornare a quella versione (REQ-AGG-08) o
ricollegare la fonte (REQ-AGG-09) non la ridarebbe com'era.

Restano anche, pur senza menzioni:
- le schede con relazioni, eventi o documenti che le indicano (il luogo di redazione di un atto);
- quelle su cui qualcuno ha lavorato: riviste, corrette (storia, esclusione motivata, pannello di amministrazione),
  con decisioni personali, proposte, dati esterni, regole di corrispondenza, appartenenze, anomalie dell'intera base
  decise o segnalate, reti salvate intorno a loro;
- le schede unite a una che resta, e viceversa: un gruppo di schede unite resta o si elimina intero.

Ogni scheda eliminata si conserva in :class:`SchedaEliminata`, da cui :func:`ripristina` la rimette con lo stesso numero.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import defaultdict

from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone

from apps.prosopography.models import Entity, ExternalId, NameVariant, SchedaEliminata
from rfm.errori import DatiNonValidi

BLOCCO = 2000
#: i lavori che possono dare menzioni a una scheda, o farne nascere: mentre girano non si pulisce
LAVORI_SUI_DATI = ("importazione", "aggiornamento notturno", "eliminazione", "arricchimento", "decisioni", "controlli")


def _senza_citazioni() -> set[int]:
    """Schede senza menzioni, relazioni o eventi in nessuna versione di nessuna fonte."""
    from apps.factoids.models import Event, Factoid, Mention
    return set(Entity.objects.filter(
        ~Exists(Mention.objects.filter(entity=OuterRef("pk"))), ~Exists(Factoid.objects.filter(subject=OuterRef("pk"))),
        ~Exists(Factoid.objects.filter(obj=OuterRef("pk"))), ~Exists(Event.objects.filter(place=OuterRef("pk"))),
    ).values_list("pk", flat=True))


def _luoghi_dei_documenti() -> set[int]:
    """I luoghi di redazione: il documento li indica per numero nei suoi attributi, senza un vincolo nel database."""
    from apps.sources.models import Document
    luoghi = Document.objects.filter(attrs__has_key="luogo").order_by().values_list("attrs__luogo", flat=True).distinct()
    return {x for x in luoghi if isinstance(x, int)}


def _dalle_anomalie() -> set[int]:
    """Le schede di anomalie decise o segnalate da qualcuno che le indicano per numero.

    Le anomalie di una versione indicano la voce della fonte, non la scheda: la decisione resta e vale di nuovo se la
    voce torna, quindi non serve conservare la scheda."""
    from apps.quality.effetti import _ENTITA
    from apps.quality.models import Anomaly
    ids: set[int] = set()
    for target, prove in (Anomaly.objects.filter(Q(decision_status=Anomaly.DecisionStatus.REVIEWED)
                                                 | Q(segnalazioni__isnull=False))
                          .values_list("target", "evidence").iterator(chunk_size=5000)):
        ids |= {int(x) for m in _ENTITA.finditer(target or "") for x in m.groups() if x}
        entita = prove.get("entita") if isinstance(prove, dict) else None
        ids |= {x for x in entita if isinstance(x, int)} if isinstance(entita, list) else set()
    return ids


def _dalle_reti_salvate() -> set[int]:
    from apps.networks.models import NetworkSpec
    ids: set[int] = set()
    for filtri in NetworkSpec.objects.values_list("filters", flat=True):
        persona = (filtri or {}).get("persona")
        for x in persona if isinstance(persona, list) else [persona]:
            if str(x).isdecimal():
                ids.add(int(x))
    return ids


def _con_lavoro(ids: set[int]) -> set[int]:
    """Tra ``ids``, le schede su cui qualcuno ha lavorato."""
    from django.contrib.admin.models import LogEntry
    from django.contrib.contenttypes.models import ContentType

    from apps.factoids.models import PropostaMenzione
    from apps.sources.rimozione import _protette
    tenute = _protette(ids)
    tenute |= set(Entity.objects.filter(Q(provisional=False) | Q(attrs__has_key="storia")
                                        | Q(attrs__has_key="motivo_esclusione")).values_list("pk", flat=True))
    tenute |= set(PropostaMenzione.objects.filter(entita__isnull=False).values_list("entita_id", flat=True))
    tenute |= {int(x) for x in LogEntry.objects.filter(content_type=ContentType.objects.get_for_model(Entity))
               .values_list("object_id", flat=True).distinct() if str(x).isdecimal()}
    return (tenute | _dalle_anomalie() | _dalle_reti_salvate()) & ids


def _con_le_unite(eliminabili: set[int]) -> set[int]:
    """Toglie da ``eliminabili`` le schede unite, anche per passaggi, a una che resta."""
    vicine: dict[int, set[int]] = defaultdict(set)
    for figlia, madre in Entity.objects.filter(merged_into__isnull=False).values_list("pk", "merged_into_id"):
        vicine[figlia].add(madre)
        vicine[madre].add(figlia)
    da_vedere = [pk for pk in vicine if pk not in eliminabili]
    restano = set(eliminabili)
    while da_vedere:
        for altra in vicine[da_vedere.pop()]:
            if altra in restano:
                restano.discard(altra)
                da_vedere.append(altra)
    return restano


def inutili() -> tuple[set[int], int]:
    """Le schede da eliminare e quante, pur senza menzioni in nessuna versione, si conservano."""
    senza = _senza_citazioni()
    if not senza:
        return set(), 0
    via = _con_le_unite(senza - _luoghi_dei_documenti() - _con_lavoro(senza))
    return via, len(senza) - len(via)


def _conserva(ids: list[int]) -> None:
    identificativi, forme = defaultdict(list), defaultdict(list)
    for x in ExternalId.objects.filter(entity_id__in=ids).order_by("pk"):
        identificativi[x.entity_id].append({"scheme": x.scheme, "value": x.value, "cert": x.cert, "ignored": x.ignored})
    for x in NameVariant.objects.filter(entity_id__in=ids).order_by("pk"):
        forme[x.entity_id].append({"form": x.form, "lang": x.lang})
    SchedaEliminata.objects.bulk_create([SchedaEliminata(scheda=e.pk, kind=e.kind, label=e.label, dati={
        "attrs": e.attrs, "latitude": e.latitude, "longitude": e.longitude, "merged_into": e.merged_into_id,
        "identificativi": identificativi[e.pk], "forme": forme[e.pk]}) for e in Entity.objects.filter(pk__in=ids)])


def lavoro_in_corso(task_id: str = "") -> str:
    """Il titolo di un lavoro che sta cambiando i dati, se c'è; quelli senza notizie da ore non contano."""
    from apps.notifications.attivita import senza_notizie
    from apps.notifications.models import Attivita
    for a in Attivita.objects.filter(stato=Attivita.Stato.IN_CORSO, tipo__in=LAVORI_SUI_DATI):
        if not (task_id and a.task_id == task_id) and not senza_notizie(a):
            return a.titolo
    return ""


@transaction.atomic
def elimina_inutili() -> dict:
    via, conservate = inutili()
    # bloccate, così nessuno aggiunge una menzione mentre si eliminano; quelle già in uso altrove aspettano domani
    bloccate = set()
    elenco = sorted(via)
    for i in range(0, len(elenco), BLOCCO):
        bloccate |= set(Entity.objects.select_for_update(skip_locked=True).filter(pk__in=elenco[i:i + BLOCCO])
                        .values_list("pk", flat=True))
    if bloccate:                                          # ricontrollo dopo il blocco: qualcosa può essere cambiato
        ancora, conservate = inutili()
        bloccate = _con_le_unite(bloccate & ancora)
    elenco = sorted(bloccate)
    for i in range(0, len(elenco), BLOCCO):
        _conserva(elenco[i:i + BLOCCO])
    for i in range(0, len(elenco), BLOCCO):
        Entity.objects.filter(pk__in=elenco[i:i + BLOCCO]).delete()
    return {"eliminate": len(elenco), "conservate": conservate}


def pulisci(task_id: str = "") -> dict:
    """La pulizia intera: elimina, avvisa gli amministratori e rifà i controlli dell'intera base se è cambiata."""
    if altro := lavoro_in_corso(task_id):
        return {"saltata": f"è in corso «{altro}»; si riprova la notte dopo"}
    esito = elimina_inutili()
    if not esito["eliminate"]:
        return esito
    from apps.notifications.servizi import ad_amministratori
    from apps.quality.controls import validate_portal
    from apps.quality.models import ValidationRun
    n = esito["eliminate"]
    ad_amministratori("versione", "Eliminata 1 scheda senza menzioni" if n == 1 else f"Eliminate {n} schede senza menzioni",
                      testo=f"Nessuna versione di nessuna fonte le citava e nessuno ci aveva lavorato. "
                            f"{esito['conservate']} altre senza menzioni conservate.", collegamento="/schede")
    with transaction.atomic():                            # le anomalie sulle schede eliminate si chiudono
        esito["controlli"] = validate_portal(ValidationRun.Trigger.SCHEDULED).pk
    return esito


@transaction.atomic
def ripristina(numero: int) -> Entity:
    """Rimette una scheda eliminata con il numero di prima; resta nella sua storia, e la pulizia non la toglie più."""
    r = SchedaEliminata.objects.filter(scheda=numero).first()
    if r is None:
        raise DatiNonValidi(f"la scheda {numero} non è tra quelle eliminate")
    if Entity.objects.filter(pk=numero).exists():
        raise DatiNonValidi(f"la scheda {numero} esiste già")
    d = r.dati
    chiavi = [x["value"] for x in d.get("identificativi", []) if x["scheme"] == "source"]
    if altra := ExternalId.objects.filter(scheme="source", value__in=chiavi).first():
        raise DatiNonValidi(f"la stessa voce della fonte ha già una scheda nuova: {altra.entity_id}")
    attrs = dict(d.get("attrs") or {})
    attrs["storia"] = [*attrs.get("storia", []), {"ripristinata": True, "il": timezone.now().isoformat(timespec="seconds")}]
    madre = d.get("merged_into")
    e = Entity.objects.create(
        pk=numero, kind=r.kind, label=r.label, attrs=attrs, latitude=d.get("latitude"), longitude=d.get("longitude"),
        merged_into_id=madre if madre and Entity.objects.filter(pk=madre).exists() else None)
    ExternalId.objects.bulk_create([ExternalId(entity=e, **x) for x in d.get("identificativi", [])])
    NameVariant.objects.bulk_create([NameVariant(entity=e, **x) for x in d.get("forme", [])])
    r.delete()
    return e
