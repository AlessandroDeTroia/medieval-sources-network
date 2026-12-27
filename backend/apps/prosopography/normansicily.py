"""Modulo Norman Sicily Project: date, titoli e parentele delle schede identificate (REQ-ARR-34).

- Una scheda è coperta se il suo identificativo Wikidata è anche quello di una persona del progetto.
- Ogni dato letto diventa un ``DatoEsterno`` con archivio ``norman-sicily``, distinto da quelli di Wikidata.
- Una parentela tra due schede del portale che il portale non conosce diventa una proposta, se un altro archivio
  non l'ha già proposta e nessuno l'ha già decisa; date e titoli sono informativi.
- Rileggere sostituisce i dati non decisi e conserva quelli accettati o rifiutati.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import Counter, defaultdict

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.prosopography.models import DatoEsterno, ExternalId
from apps.prosopography.wikidata import (CORRISPONDENZE, chiave_parentela, gia_nota, identificate, parentele_viste,
                                          scheda_principale)
from rfm import normansicily as ns
from rfm.avanzamento import ciclo

ARCHIVIO = "norman-sicily"
DECISI = [DatoEsterno.Stato.ACCETTATO, DatoEsterno.Stato.RIFIUTATO]


def identificativi(ids: list[int]) -> dict[int, list[dict]]:
    """Scheda → identificativi nel progetto, nella forma di ``ExternalId`` (REQ-UI-47).

    Si ricavano dai dati già letti, senza copiarli tra gli identificativi: il riconoscimento passa da Wikidata, quindi
    ne porta la certezza (anche di quello portato da una scheda unita a questa), e se l'identificativo Wikidata è messo da parte non vale più neanche questo."""
    codici: dict[int, set[str]] = defaultdict(set)
    for pk, codice in (DatoEsterno.objects.filter(archivio=ARCHIVIO, entita_id__in=ids).order_by()
                       .values_list("entita_id", "elemento").distinct()):
        codici[pk].add(codice)
    certezze = {}
    for e, principale, cert in (ExternalId.objects.filter(
            Q(entity_id__in=codici) | Q(entity__merged_into__in=codici), scheme__iexact="wikidata", ignored=False)
            .order_by("-pk").values_list("entity_id", "entity__merged_into_id", "cert")):
        if e in codici:
            certezze[e] = cert
        else:
            certezze.setdefault(principale, cert)
    return {pk: [{"scheme": ARCHIVIO, "value": c, "cert": certezze[pk], "ignored": False} for c in sorted(codici[pk])]
            for pk in certezze}


@transaction.atomic
def aggiorna(fetch: ns.Fetch = ns.http_fetch) -> dict:
    schede = identificate()
    persone = ns.leggi(fetch())
    adesso = timezone.now()
    scheda = scheda_principale()
    decisi = {d.chiave(scheda) for d in DatoEsterno.objects.filter(archivio=ARCHIVIO, stato__in=DECISI)}
    DatoEsterno.objects.filter(archivio=ARCHIVIO).exclude(stato__in=DECISI).delete()
    viste = parentele_viste(ARCHIVIO, scheda)

    conteggi: Counter = Counter(persone_con_wikidata=len(persone), schede_identificate=len(schede), schede_coperte=0)
    nuovi = []
    for q, entita in ciclo(list(schede.items()), fase="schede nel Norman Sicily Project"):
        persona = persone.get(q)
        if persona is None:
            continue
        conteggi["schede_coperte"] += 1
        for d in persona["dati"]:
            t = d.get("tempo") or {}
            oggetto = schede.get(d.get("oggetto", ""))
            dato = DatoEsterno(
                entita_id=entita, archivio=ARCHIVIO, elemento=persona["codice"], letto_il=adesso,
                proprieta=d["proprieta"], tipo=d["tipo"], rapporto=d.get("rapporto", d["tipo"]),
                oggetto_qid=d.get("oggetto", ""), oggetto_id=oggetto, etichetta=d.get("etichetta", "")[:300],
                anno_da=t.get("da"), anno_a=t.get("a"), tempo={"tempo": t} if t else {})
            if dato.chiave(scheda) in decisi:
                conteggi["gia_decisi"] += 1
                continue
            if d["tipo"] == "parentela" and oggetto and oggetto != entita:
                codice, soggetto = CORRISPONDENZE[d["rapporto"]]
                chiave = chiave_parentela(d["rapporto"], entita, oggetto)
                if chiave not in viste and not gia_nota(entita, oggetto, codice, soggetto):
                    dato.stato = DatoEsterno.Stato.PROPOSTA
                    conteggi["proposte"] += 1
                viste.add(chiave)
            nuovi.append(dato)
            conteggi[d["tipo"]] += 1
    DatoEsterno.objects.bulk_create(nuovi, batch_size=1000)
    from apps.networks.cache import invalida
    invalida(versioni=())                                       # bulk_create non manda i segnali
    return dict(conteggi)
