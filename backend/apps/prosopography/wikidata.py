"""Modulo Wikidata: legge i dati biografici delle schede identificate e prepara le proposte.

- Scheda identificata: persona del portale (non ricondotta) con un identificativo Wikidata non
  messo da parte da una decisione.
- Ogni dato letto diventa un ``DatoEsterno`` con elemento, revisione e data di lettura.
- Una parentela verso un'altra scheda del portale che il portale non conosce ancora diventa una
  proposta per gli amministratori (REQ-ARR-21); tutto il resto è informativo.
- Rileggere sostituisce i dati non decisi e conserva quelli accettati o rifiutati: una proposta
  già decisa non torna in coda (REQ-ARR-20).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import Counter

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.factoids.models import Factoid, ReviewStatus
from apps.prosopography.models import DatoEsterno, Entity, ExternalId
from rfm import geo
from rfm.avanzamento import ciclo
from rfm import wikidata as wd

# parentela di un archivio esterno → tipo di relazione del portale, con il verso: (codice, la scheda è soggetto?)
CORRISPONDENZE = {"P22": ("figlio-di", True), "P25": ("figlio-di", True), "P40": ("figlio-di", False),
                  "P26": ("coniuge-di", True), "P3373": ("fratello-di", True)}
CORRISPONDENZE |= {rapporto: CORRISPONDENZE[p] for p, rapporto in wd.PARENTI.items()}    # e con il nome del rapporto


def identificate() -> dict[str, int]:
    """QID → scheda canonica delle persone identificate."""
    out = {}
    for pk, value in (ExternalId.objects.filter(scheme__iexact="wikidata", ignored=False,
                                                entity__kind=Entity.Kind.PERSON, entity__merged_into__isnull=True)
                      .values_list("entity_id", "value")):
        q = geo.qid(value)
        if q:
            out.setdefault(q, pk)
    return out


def chiave_parentela(proprieta: str, entita: int, oggetto: int) -> tuple:
    codice, soggetto = CORRISPONDENZE[proprieta]
    s, o = (entita, oggetto) if soggetto else (oggetto, entita)
    return (codice, *sorted((s, o))) if codice in ("coniuge-di", "fratello-di") else (codice, s, o)


def gia_nota(entita: int, altra: int, codice: str, soggetto: bool) -> bool:
    """Il portale ha già la relazione tra le due schede (in qualunque verso se simmetrica), non rifiutata."""
    s, o = (entita, altra) if soggetto else (altra, entita)
    qs = Factoid.objects.filter(relation_type__code=codice).exclude(status=ReviewStatus.REJECTED)
    if codice in ("coniuge-di", "fratello-di"):
        return qs.filter(Q(subject_id=s, obj_id=o) | Q(subject_id=o, obj_id=s)).exists()
    return qs.filter(subject_id=s, obj_id=o).exists()


def parentele_viste(archivio: str) -> set[tuple]:
    """Parentele che ``archivio`` non deve riproporre: quelle già decise, da qualunque archivio vengano, e quelle
    che un altro archivio ha già in attesa (REQ-ARR-21, REQ-ARR-34)."""
    qs = DatoEsterno.objects.filter(tipo=DatoEsterno.Tipo.PARENTELA, oggetto__isnull=False).filter(
        Q(stato__in=[DatoEsterno.Stato.ACCETTATO, DatoEsterno.Stato.RIFIUTATO])
        | (Q(stato=DatoEsterno.Stato.PROPOSTA) & ~Q(archivio=archivio)))
    return {chiave_parentela(r, e, o) for r, e, o in qs.values_list("rapporto", "entita_id", "oggetto_id")
            if r in CORRISPONDENZE}


@transaction.atomic
def aggiorna(fetch=wd.http_fetch, pause: float = 1.0) -> dict:
    schede = identificate()
    letti = wd.leggi(schede, fetch=fetch, pause=pause)
    adesso = timezone.now()
    decisi = {d.chiave(): d for d in DatoEsterno.objects.filter(
        archivio="wikidata", stato__in=[DatoEsterno.Stato.ACCETTATO, DatoEsterno.Stato.RIFIUTATO])}
    DatoEsterno.objects.filter(archivio="wikidata", entita_id__in=schede.values()).exclude(
        stato__in=[DatoEsterno.Stato.ACCETTATO, DatoEsterno.Stato.RIFIUTATO]).delete()

    conteggi: Counter = Counter()
    nuovi = []
    # P22 sul figlio e P40 sul padre sono la stessa proposta; una parentela già decisa, o già proposta da un altro
    # archivio, non torna in coda da nessuna delle due schede
    proposte_viste = parentele_viste("wikidata")
    for q, entita in ciclo(list(schede.items()), fase="schede su Wikidata"):
        letto = letti.get(q)
        if letto is None:
            conteggi["elementi_mancanti"] += 1
            continue
        conteggi["schede_lette"] += 1
        for d in letto["dati"]:
            t = d.get("tempo") or d.get("inizio") or {}
            fine = d.get("fine") or d.get("tempo") or {}
            oggetto = schede.get(d.get("oggetto", ""))
            dato = DatoEsterno(
                entita_id=entita, elemento=q, revisione=letto["revisione"], letto_il=adesso,
                proprieta=d["proprieta"], tipo=d["tipo"], rapporto=d.get("rapporto", d["tipo"]),
                oggetto_qid=d.get("oggetto", ""), oggetto_id=oggetto, etichetta=d.get("etichetta", ""),
                anno_da=t.get("da"), anno_a=fine.get("a"),
                tempo={k: d[k] for k in ("tempo", "inizio", "fine") if k in d},
                rango=d["rango"], riferimenti=d["riferimenti"])
            chiave = None
            if d["tipo"] == "parentela" and oggetto and d["proprieta"] in CORRISPONDENZE:
                codice, soggetto = CORRISPONDENZE[d["proprieta"]]
                chiave = chiave_parentela(d["proprieta"], entita, oggetto)
            if dato.chiave() in decisi:
                conteggi["gia_decisi"] += 1
                continue
            if chiave:
                if chiave not in proposte_viste and not gia_nota(entita, oggetto, codice, soggetto):
                    dato.stato = DatoEsterno.Stato.PROPOSTA
                    conteggi["proposte"] += 1
                proposte_viste.add(chiave)
            nuovi.append(dato)
            conteggi[d["tipo"]] += 1
    DatoEsterno.objects.bulk_create(nuovi, batch_size=1000)
    from apps.networks.cache import invalida
    invalida(versioni=())                                       # bulk_create non manda i segnali
    return dict(conteggi)


@transaction.atomic
def decidi(dato: DatoEsterno, utente, accetta: bool, motivazione: str) -> DatoEsterno:
    dato.stato = DatoEsterno.Stato.ACCETTATO if accetta else DatoEsterno.Stato.RIFIUTATO
    dato.motivazione, dato.decisa_da, dato.decisa_il = motivazione, utente, timezone.now()
    dato.save(update_fields=["stato", "motivazione", "decisa_da", "decisa_il"])
    if accetta and dato.tipo == DatoEsterno.Tipo.LUOGO:          # GeoNames: identificativo e coordinate nella scheda
        from apps.prosopography.geonames import applica
        applica(dato, utente)
    return dato
