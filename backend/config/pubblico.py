"""Schede e fonti come le legge chi non ha un account, con il portale riservato (REQ-NF-23).

Gli indirizzi dell'API sono quelli dell'interfaccia; qui sta ciò che a un visitatore non si dice, e lo decide il server,
non l'interfaccia. Non escono le note di lavoro, la storia delle correzioni, i nomi di chi ha deciso o proposto, le
proposte non ancora decise, i dati rifiutati, lo stato della revisione, le versioni non in uso e le fonti disattivate.
Degli attributi di una scheda escono solo quelli dell'elenco ATTRIBUTI: uno nuovo resta interno finché non lo si aggiunge.

Il testo intero di un'edizione si legge solo se l'edizione dichiara una licenza che permette di ridistribuirlo (Creative
Commons o pubblico dominio): il portale lo mostra senza scopo di lucro, con curatore, licenza e rimando all'edizione.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import re

from django.http import Http404

from apps.factoids.models import Mention, Provenance
from apps.networks.cache import memorizza
from apps.prosopography import schede
from apps.prosopography.models import DatoEsterno, Entity
from apps.sources.models import Source, SourceVersion
from apps.sources.versioni import id_in_uso, versioni_in_uso

#: ciò che la scheda dice della persona o del luogo, e il segno «esclusa dalle reti» senza il motivo
ATTRIBUTI = ("categoria", "ruolo", "ruoli", "titolo", "escluso_dalle_reti")
#: di un dato esterno, ciò che riguarda la sua revisione
DELLA_REVISIONE = ("motivazione", "decisa_da", "decisa_il", "avvisi")
STATI_ESTERNI = (DatoEsterno.Stato.INFORMATIVO, DatoEsterno.Stato.ACCETTATO)
LICENZE_APERTE = re.compile(r"creativecommons\.org/(licenses|publicdomain)/|\bCC[ -](BY|0)\b|\bCC0\b", re.I)


# ------------------------------------------------------------------ schede
def filtri(p) -> dict:
    """I filtri dell'elenco per un visitatore: solo schede citate nelle fonti in uso."""
    return {**{k: p.get(k) for k in p}, "menzioni": "con"}


def faccette(conteggi: dict) -> dict:
    return {k: v for k, v in conteggi.items() if k != "menzioni"}


def visibili(ids) -> set[int]:
    """Quali schede si possono mostrare: quelle citate nelle fonti in uso, da sole o con le schede a cui sono unite."""
    ids = set(ids)
    if not ids:
        return set()
    versioni = id_in_uso()
    gruppo = {pk: {pk, padre} - {None} for pk, padre in
              Entity.objects.filter(pk__in=ids).values_list("pk", "merged_into_id")}
    for pk, padre in Entity.objects.filter(merged_into_id__in=ids).values_list("pk", "merged_into_id"):
        gruppo[padre].add(pk)
    citate = {pk for pk in set().union(*gruppo.values()) if
              Mention.objects.filter(entity_id=pk, segment__document__version_id__in=versioni).exists()} if gruppo else set()
    return {pk for pk, insieme in gruppo.items() if insieme & citate}


def controlla(e: Entity) -> None:
    if e.pk not in visibili([e.pk]):
        raise Http404


def scheda(dati: dict) -> dict:
    """I dati di una scheda senza i campi di lavoro, le chiavi della fonte e gli identificativi messi da parte."""
    return {**dati, "attrs": {k: v for k, v in (dati.get("attrs") or {}).items() if k in ATTRIBUTI},
            "external_ids": [x for x in dati["external_ids"]
                             if not x["ignored"] and x["scheme"] not in schede.SCHEMI_DELLA_FONTE]}


def esterni(dati: list[dict]) -> list[dict]:
    """I dati degli archivi esterni letti o accettati: senza proposte, rifiutati e revisione."""
    scelti = [{k: v for k, v in d.items() if k not in DELLA_REVISIONE} for d in dati if d["stato"] in STATI_ESTERNI]
    mostrabili = visibili(d["oggetto"] for d in scelti if d["oggetto"])
    return [d if not d["oggetto"] or d["oggetto"] in mostrabili else
            {**d, "etichetta": d["etichetta"] or d["oggetto_qid"], "oggetto": None, "oggetto_scheda": None} for d in scelti]


def presenze(voci: list[dict]) -> list[dict]:
    mostrabili = visibili(v["scheda_luogo"] for v in voci if v["scheda_luogo"])
    return [v if v["scheda_luogo"] in mostrabili else {**v, "scheda_luogo": None, "scheda_luogo_nome": ""} for v in voci]


# ------------------------------------------------------------------ fonti e lettore
def licenza(v: SourceVersion) -> str:
    """La licenza scritta nella scheda della fonte o, se manca, quella dichiarata dall'edizione."""
    return v.source.licence or str((v.meta or {}).get("licence") or "")


def testo_aperto(v: SourceVersion) -> bool:
    return bool(LICENZE_APERTE.search(licenza(v)))


def versioni_leggibili() -> list[SourceVersion]:
    """Le versioni in uso di fonti attive di cui un visitatore può leggere il testo."""
    return [v for v in versioni_in_uso() if testo_aperto(v)]


def leggibile(v: SourceVersion) -> bool:
    return v.source.attiva and testo_aperto(v) and v.pk in id_in_uso()


DELLA_FONTE = ("id", "slug", "nome", "titolo_portale", "nome_scelto", "portale", "indirizzo", "tipo", "curatori", "licenza",
               "corpus", "copertura", "redazione", "datazione", "gruppo", "ordine", "attiva", "contenuto", "testo_aperto")


def panoramica() -> dict:
    """L'elenco delle fonti attive e importate, senza lo stato della revisione. Resta in cache finché i dati non
    cambiano: conta tutte le menzioni, e chi non ha un account può chiederlo quanto vuole. I gruppi sono pochi e si
    leggono ogni volta, perché cambiarli non rinnova la cache."""
    from apps.sources.gruppi import gruppi_di, panoramica as intera

    def calcola() -> list[dict]:
        return [{**{k: f[k] for k in DELLA_FONTE},
                 "in_uso": {k: f["in_uso"][k] for k in ("id", "etichetta", "importata")}}
                for f in intera()["fonti"] if f["attiva"] and f["in_uso"]]
    fonti = memorizza("fonti-pubbliche", {"versioni": id_in_uso()}, calcola, una_volta=20)[0]
    posti = {pk: (gruppo, ordine) for pk, gruppo, ordine in Source.objects.values_list("pk", "gruppo_id", "ordine_nel_gruppo")}
    fonti = [{**f, "gruppo": posti[f["id"]][0], "ordine": posti[f["id"]][1]} for f in fonti if f["id"] in posti]
    return {"fonti": fonti, "gruppi": gruppi_di({f["gruppo"] for f in fonti} - {None})}


def documenti(voci: list[dict]) -> list[dict]:
    """I documenti del lettore senza attributi interni, menzioni rifiutate e nomi di chi ha proposto o accettato una marcatura."""
    aperte = {v.pk for v in versioni_leggibili()} if any(d["concordanze"] for d in voci) else set()
    return [{**{k: v for k, v in d.items() if k != "attrs"},
             "concordanze": [c for c in d["concordanze"] if c["versione"] in aperte],
             "segments": [{**s, "mentions": [_menzione(m) for m in s["mentions"]]} for s in d["segments"]]} for d in voci]


def _menzione(m: dict) -> dict:
    """Il responsabile resta se è il curatore o un modulo; per l'interpretazione di uno studioso è il nome di un account."""
    return {**m, "resp": ""} if m["provenance"] == Provenance.INTERPRETATION else m
