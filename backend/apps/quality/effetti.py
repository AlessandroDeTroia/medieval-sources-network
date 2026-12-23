"""Che cosa fa una decisione su un'anomalia (REQ-VAL-G9).

Le decisioni sono tre, e ciascuna dice che cosa succede al dato:

- **Va bene** (``accettare``): il dato resta com'è e conta; l'anomalia è rivista. Se prima era stato escluso (da
  una decisione o, per le date, dalla politica all'importazione), torna a contare;
- **Escludi** (``rifiutare``): quel dato non conta più. Per una scheda: fuori da reti, Esplora e analisi, resta
  visibile con il segno «esclusa»; per la data di un documento: la data si mette da parte e il documento eredita
  quella della fonte; per un'affermazione (fattoide): segnata come rifiutata, fuori dalle relazioni;
- **Unire** (``unire``): per una coppia di schede che sono la stessa persona o lo stesso luogo (REQ-ARR-28).

Quali decisioni si offrono dipende da che cosa indica l'anomalia (:func:`oggetto`): una scheda, una coppia di
schede, un documento, un'affermazione, oppure nulla di preciso (un'osservazione sull'edizione o sulla base, che si
può solo segnare come vista). Ogni effetto si annulla cambiando la decisione: l'oggetto ricorda quale anomalia
l'ha escluso. Le decisioni passano alle versioni successive della stessa fonte, con il loro effetto (``eredita``).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import re
from datetime import date

from django.db.models import Q

from apps.quality.models import Anomaly
from rfm.errori import DatiNonValidi

D = Anomaly.Decision
VA_BENE, ESCLUDI, UNIRE = D.ACCEPT, D.REJECT, D.MERGE
ETICHETTE = {VA_BENE: "va bene", ESCLUDI: "escludi", UNIRE: "unire"}
_ENTITA = re.compile(r"entita-(\d+)(?:-(\d+))?")
_FATTOIDE = re.compile(r"^fattoide-(\d+)$")

SPIEGAZIONI = {
    ("scheda", VA_BENE): "la scheda resta e conta",
    ("scheda", ESCLUDI): "la scheda non conta più in reti, Esplora e analisi; resta visibile come «esclusa»",
    ("coppia", VA_BENE): "sono due schede diverse: restano separate",
    ("coppia", UNIRE): "sono la stessa: le due schede si uniscono subito (si annulla dalla scheda)",
    ("documento", VA_BENE): "la data del documento resta e conta",
    ("documento", ESCLUDI): "la data del documento si mette da parte: eredita quella della fonte",
    ("fattoide", VA_BENE): "l'affermazione resta",
    ("fattoide", ESCLUDI): "l'affermazione è rifiutata e non conta nelle relazioni",
    ("nessuno", VA_BENE): "presa visione: nulla da cambiare nei dati",
}


def oggetto(a: Anomaly) -> dict:
    """Che cosa indica l'anomalia: ``{"tipo": scheda | coppia | documento | fattoide | nessuno, "ids": [...]}``."""
    from apps.prosopography.models import Entity, ExternalId
    from apps.sources.models import Document
    t = (a.target or "").strip()
    if m := _FATTOIDE.match(t):
        return {"tipo": "fattoide", "ids": [int(m.group(1))]}
    if t.startswith(("rete-", "schema:", "voce:")):
        return {"tipo": "nessuno", "ids": []}
    ids: list[int] = []
    for m in _ENTITA.finditer(t):
        ids += [int(x) for x in m.groups() if x]
    if not ids:
        parti = [p.strip() for p in t.split(",") if p.strip()]
        trovate = dict(ExternalId.objects.filter(scheme="source", value__in=parti).values_list("value", "entity_id"))
        ids = [trovate[p] for p in parti if p in trovate]
    ids = [i for i in dict.fromkeys(ids) if Entity.objects.filter(pk=i).exists()]
    if len(ids) == 1:
        return {"tipo": "scheda", "ids": ids}
    if len(ids) == 2:
        return {"tipo": "coppia", "ids": ids}
    if ids:
        return {"tipo": "nessuno", "ids": ids}               # tre o più schede: si guarda, si decide scheda per scheda
    if a.version_id and t:
        doc = (Document.objects.filter(version_id=a.version_id).filter(Q(xml_id=t) | Q(segments__division=t))
               .distinct().first())
        if doc:
            return {"tipo": "documento", "ids": [doc.pk]}
    return {"tipo": "nessuno", "ids": []}


def scelte(a: Anomaly, ogg: dict | None = None) -> list[str]:
    tipo = (ogg or oggetto(a))["tipo"]
    if tipo == "coppia":
        return [VA_BENE, UNIRE]
    if tipo == "nessuno":
        return [VA_BENE]
    return [VA_BENE, ESCLUDI]


def spiega(tipo: str) -> dict[str, str]:
    return {d: SPIEGAZIONI[(tipo, d)] for d in (VA_BENE, ESCLUDI, UNIRE) if (tipo, d) in SPIEGAZIONI}


def applica(a: Anomaly, decisione: str, motivo: str, autore: str = "", ogg: dict | None = None) -> dict:
    """Mette in pratica la decisione sui dati (e toglie l'effetto di una decisione precedente). Non salva l'anomalia."""
    from apps.factoids.models import Factoid, ReviewStatus
    from apps.prosopography.models import Entity
    from apps.sources.models import Document
    ogg = ogg or oggetto(a)
    tipo, ids = ogg["tipo"], ogg["ids"]
    if decisione not in scelte(a, ogg):
        raise DatiNonValidi(f"«{ETICHETTE.get(decisione, decisione)}» non si applica a questa anomalia")
    esito: dict = {"tipo": tipo, "ids": ids, "cambiati": 0}
    if tipo == "scheda":
        for e in Entity.objects.filter(pk__in=ids):
            if decisione == ESCLUDI:
                e.attrs.update(escluso_dalle_reti=True, motivo_esclusione=f"anomalia {a.code}: {motivo}".strip(),
                               esclusa_da_anomalia=a.pk)
            elif e.attrs.get("esclusa_da_anomalia") == a.pk:
                for k in ("escluso_dalle_reti", "motivo_esclusione", "esclusa_da_anomalia"):
                    e.attrs.pop(k, None)
            else:
                continue
            e.save(update_fields=["attrs"])
            esito["cambiati"] += 1
    elif tipo == "documento":
        for d in Document.objects.filter(pk__in=ids):
            if decisione == ESCLUDI and (d.date_not_before or d.date_not_after):
                d.attrs["date_originali"] = [x.isoformat() if x else None for x in (d.date_not_before, d.date_not_after)]
                d.attrs["date_cert_originale"] = d.date_cert
                d.attrs["data_esclusa"] = f"anomalia {a.code}: {motivo}".strip()
                d.date_not_before = d.date_not_after = None
                d.date_cert = ""
            elif decisione == VA_BENE and d.attrs.get("date_originali"):
                nb, na = d.attrs.pop("date_originali")
                d.date_not_before = date.fromisoformat(nb) if nb else None
                d.date_not_after = date.fromisoformat(na) if na else None
                d.date_cert = d.attrs.pop("date_cert_originale", "") or ""
                d.attrs.pop("data_esclusa", None)
            else:
                continue
            d.save(update_fields=["attrs", "date_not_before", "date_not_after", "date_cert"])
            esito["cambiati"] += 1
    elif tipo == "fattoide":
        for f in Factoid.objects.filter(pk__in=ids):
            if decisione == ESCLUDI and f.status != ReviewStatus.REJECTED:
                a.evidence = {**(a.evidence or {}), "stato_precedente": f.status}
                f.status = ReviewStatus.REJECTED
            elif decisione == VA_BENE and f.status == ReviewStatus.REJECTED and "stato_precedente" in (a.evidence or {}):
                f.status = a.evidence.pop("stato_precedente")
            else:
                continue
            f.save(update_fields=["status"])
            esito["cambiati"] += 1
    elif tipo == "coppia" and decisione == UNIRE:
        from apps.prosopography.unioni import unisci
        schede = {e.pk: e for e in Entity.objects.filter(pk__in=ids)}
        if len(schede) != 2:
            raise DatiNonValidi("una delle due schede non esiste più")
        p, v, criterio = unisci(schede[ids[0]], schede[ids[1]], autore, motivo)
        a.evidence = {**(a.evidence or {}), "unione": {"principale": p.pk, "variante": v.pk, "criterio": criterio}}
        esito["cambiati"] = 1
    return esito


def decidi(a: Anomaly, decisione: str, motivo: str, user=None) -> dict:
    """Decisione di un amministratore: effetto sui dati, poi l'anomalia rivista con chi, quando e perché."""
    from django.utils import timezone
    esito = applica(a, decisione, motivo, user.get_username() if user else "")
    a.decision, a.reason = decisione, motivo
    a.decision_status = Anomaly.DecisionStatus.REVIEWED
    a.decided_by = user if getattr(user, "is_authenticated", False) else None
    a.decided_at = timezone.now()
    a.save()
    return esito


def riapplica(version) -> int:
    """Dopo una rielaborazione i documenti si ricreano: gli effetti delle decisioni già prese si rimettono."""
    n = 0
    for a in Anomaly.objects.filter(version=version, decision_status=Anomaly.DecisionStatus.REVIEWED,
                                    decision__in=[VA_BENE, ESCLUDI]):
        try:
            if applica(a, a.decision, a.reason)["cambiati"]:
                a.save(update_fields=["evidence"])
                n += 1
        except ValueError:
            continue
    return n


def eredita(version) -> int:
    """Le decisioni prese sulla versione precedente della stessa fonte passano alle anomalie uguali (stessa chiave)
    di questa, con il loro effetto. Restituisce quante."""
    if version is None:
        return 0
    from apps.sources.models import SourceVersion
    prima = (SourceVersion.objects.filter(source_id=version.source_id, retrieved_at__lte=version.retrieved_at)
             .exclude(pk=version.pk).order_by("-retrieved_at", "-pk").first())
    if prima is None:
        return 0
    decise = {a.key: a for a in Anomaly.objects.filter(version=prima, decision_status=Anomaly.DecisionStatus.REVIEWED)}
    n = 0
    for a in Anomaly.objects.filter(version=version, decision_status=Anomaly.DecisionStatus.AUTO, key__in=list(decise)):
        p = decise[a.key]
        if p.decision == UNIRE:                        # le schede sono già unite: si ricorda e basta
            a.evidence = {**(a.evidence or {}), "unione": (p.evidence or {}).get("unione")}
        elif p.decision in (VA_BENE, ESCLUDI):
            try:
                applica(a, p.decision, p.reason)
            except ValueError:                         # l'oggetto è cambiato: resta da rivedere
                continue
        # le decisioni di prima di REQ-VAL-G9 (adattare, rinviare, tenere entrambi) passano com'erano, senza effetto
        a.decision, a.reason = p.decision, f"dalla versione {prima.pk}: {p.reason}".strip()
        a.decision_status, a.decided_by, a.decided_at = Anomaly.DecisionStatus.REVIEWED, p.decided_by, p.decided_at
        a.save()
        n += 1
    return n


def decidi_molte(ids: list[int], decisione: str, motivo: str, utente, *, prova: bool = False,
                 campione: int | None = None) -> dict:
    """La stessa decisione (amministratori) o segnalazione (gli altri) su molte anomalie (REQ-UI-35).

    Ogni anomalia la riceve solo se è tra le sue scelte; le altre si saltano e si contano, per tipo. Con ``prova``
    non cambia nulla: dice che cosa succederebbe. Con ``campione`` la prova guarda solo le prime N e stima il resto
    in proporzione (``stima: true``), perché riconoscere l'oggetto di ogni anomalia costa una lettura del database."""
    from collections import Counter

    from apps.quality.models import Segnalazione
    from rfm.avanzamento import ciclo
    guardate = ids[:campione] if prova and campione else ids
    per_tipo: Counter = Counter()
    saltate: Counter = Counter()
    fatte = 0
    amministratore = bool(getattr(utente, "is_staff", False))
    per_id = Anomaly.objects.in_bulk(guardate)
    for pk in ciclo(guardate, fase="decisioni"):
        a = per_id.get(pk)
        if a is None:
            continue
        ogg = oggetto(a)
        if decisione not in scelte(a, ogg):
            saltate[ogg["tipo"]] += 1
            continue
        per_tipo[ogg["tipo"]] += 1
        if prova:
            continue
        if amministratore:
            decidi(a, decisione, motivo, utente)
        else:
            Segnalazione.objects.update_or_create(anomaly=a, autore=utente,
                                                  defaults={"decision": decisione, "reason": motivo})
        fatte += 1
    fattore = len(ids) / len(guardate) if guardate else 1
    stima = lambda n: round(n * fattore)
    return {
        "totale": len(ids), "azione": "decide" if amministratore else "segnala", "prova": prova,
        "stima": fattore != 1, "fatte": fatte, "saltate": stima(sum(saltate.values())),
        "per_tipo": [{"tipo": t, "n": stima(n), "effetto": SPIEGAZIONI.get((t, decisione), "")}
                     for t, n in per_tipo.most_common()],
        "saltate_per_tipo": [{"tipo": t, "n": stima(n)} for t, n in saltate.most_common()],
        "etichetta": ETICHETTE.get(decisione, decisione),
    }
