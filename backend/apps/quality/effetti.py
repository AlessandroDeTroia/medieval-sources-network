"""Che cosa fa una decisione su un'anomalia (REQ-VAL-G9).

Ciascuna decisione dice che cosa succede al dato:

- **Va bene** (``accettare``): il dato resta com'è e conta (una coppia di schede resta unita o separata com'è); l'anomalia è rivista. Se prima era stato escluso (da
  una decisione o, per le date, dalla politica all'importazione), torna a contare;
- **Rinvia** (``rinviare``): non si sa ancora. Il dato resta fuori come con «escludi», ma in sospeso: l'anomalia si
  ritrova tra le rinviate, un'affermazione è «rinviata» e non «rifiutata» (REQ-VAL-D7);
- **Escludi** (``rifiutare``): quel dato non conta più. Per una scheda: fuori da reti, Esplora e analisi, resta
  visibile con il segno «esclusa»; per la data di un documento: la data si mette da parte e il documento eredita
  quella della fonte; per un'affermazione (fattoide): segnata come rifiutata, fuori dalle relazioni;
- **Unire** (``unire``): per una coppia di schede che sono la stessa persona o lo stesso luogo (REQ-ARR-28);
- **Dividi** (``dividere``): per una scheda che riunisce più persone, se il controllo ha trovato dove (REQ-VAL-22).
- **Adattare** (``adattare``): si applica la correzione che il controllo propone (:func:`correzione`): la voce di rinvio,
  la variante di un luogo o la scheda in fondo a una catena si riconduce alla principale (REQ-VAL-D1);
- **Tenere entrambi** (``tenere entrambi``): le schede sono distinte. Se l'importazione, «adattare» o «unire» le aveva
  unite si separano, e nessuna regola le riunisce da sola (REQ-VAL-D1).

Quali decisioni si offrono dipende da che cosa indica l'anomalia (:func:`oggetto`): una scheda, una coppia di
schede, un documento, un'affermazione, oppure nulla di preciso (un'osservazione sull'edizione o sulla base, che si
può solo segnare come vista). Ogni effetto si annulla cambiando la decisione: l'oggetto ricorda quale anomalia
l'ha escluso. Se più anomalie tengono fuori lo stesso dato, rientra solo quando nessuna lo trattiene più
(:func:`trattenuto_da`), e chi decide sa quali restano. Le decisioni passano alle versioni successive della stessa fonte, con il loro effetto (``eredita``).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import re
from datetime import date

from django.db.models import Q

from apps.quality.models import Anomaly
from rfm.errori import DatiNonValidi

D = Anomaly.Decision
VA_BENE, RINVIA, ESCLUDI, UNIRE = D.ACCEPT, D.DEFER, D.REJECT, D.MERGE
ADATTA, ENTRAMBI, DIVIDI = D.ADAPT, D.KEEP_BOTH, D.SPLIT
#: le decisioni che tengono il dato fuori dalle reti (REQ-VAL-D7)
TENGONO_FUORI = (RINVIA, ESCLUDI)
ETICHETTE = {VA_BENE: "va bene", RINVIA: "rinvia", ESCLUDI: "escludi", UNIRE: "unire",
             ADATTA: "adattare", ENTRAMBI: "tenere entrambi", DIVIDI: "dividi"}
REGOLE_UNITE = ("arco_oltre_una_vita", "attestazioni_separate")
_ENTITA = re.compile(r"entita-(\d+)(?:-(\d+))?")
_FATTOIDE = re.compile(r"^fattoide-(\d+)$")

SPIEGAZIONI = {
    ("scheda", VA_BENE): "la scheda resta e conta",
    ("scheda", ESCLUDI): "la scheda non conta più in reti, Esplora e analisi; resta visibile come «esclusa»",
    ("scheda", RINVIA): "la scheda resta fuori da reti, Esplora e analisi finché non si decide",
    ("scheda", DIVIDI): "ogni gruppo di attestazioni diventa una scheda sua; quello con più menzioni resta su questa, con gli "
                        "identificativi (si annulla cambiando decisione)",
    ("coppia", VA_BENE): "le due schede restano come sono ora",
    ("coppia", UNIRE): "sono la stessa: le due schede si uniscono subito (si annulla dalla scheda)",
    ("documento", VA_BENE): "la data del documento resta e conta",
    ("documento", ESCLUDI): "la data del documento si mette da parte: eredita quella della fonte",
    ("documento", RINVIA): "la data del documento resta da parte finché non si decide: intanto eredita quella della fonte",
    ("fattoide", VA_BENE): "l'affermazione resta",
    ("fattoide", ESCLUDI): "l'affermazione è rifiutata e non conta nelle relazioni",
    ("fattoide", RINVIA): "l'affermazione resta in sospeso e non conta nelle relazioni finché non si decide",
    ("nessuno", VA_BENE): "presa visione: nulla da cambiare nei dati",
}
#: valgono per una coppia di schede o per una correzione proposta, qualunque cosa indichi l'anomalia
SPIEGAZIONI_SCHEDE = {
    ADATTA: "la scheda che il controllo indica come variante si riconduce alla principale (si annulla con «tenere entrambi»)",
    ENTRAMBI: "sono schede diverse: se sono unite si separano, e nessuna regola le riunisce da sola",
}


def oggetto(a: Anomaly) -> dict:
    """Che cosa indica l'anomalia: ``{"tipo": scheda | coppia | documento | fattoide | nessuno, "ids": [...]}``."""
    return oggetti([a])[0]


def oggetti(anomalie: list[Anomaly]) -> list[dict]:
    """Che cosa indica ciascuna anomalia, nello stesso ordine. Le letture sono sempre le stesse poche, quante che siano le
    anomalie: con una lettura per anomalia l'elenco verso Textor superava il tempo massimo di una richiesta."""
    from apps.prosopography.models import Entity, ExternalId
    from apps.sources.models import Document
    esiti: list[dict | None] = [None] * len(anomalie)
    citate: dict[int, list[int]] = {}
    parti: dict[int, list[str]] = {}
    for i, a in enumerate(anomalie):
        t = (a.target or "").strip()
        if m := _FATTOIDE.match(t):
            esiti[i] = {"tipo": "fattoide", "ids": [int(m.group(1))]}
        elif t.startswith(("rete-", "schema:", "voce:")):
            esiti[i] = {"tipo": "nessuno", "ids": []}
        else:
            citate[i] = [int(x) for m in _ENTITA.finditer(t) for x in m.groups() if x]
            if not citate[i]:
                parti[i] = [p.strip() for p in t.split(",") if p.strip()]
    if chiavi := {p for x in parti.values() for p in x}:
        trovate = dict(ExternalId.objects.filter(scheme="source", value__in=chiavi).values_list("value", "entity_id"))
        for i, x in parti.items():
            citate[i] = [trovate[p] for p in x if p in trovate]
    tutte = {e for x in citate.values() for e in x}
    esistono = set(Entity.objects.filter(pk__in=tutte).values_list("pk", flat=True)) if tutte else set()
    da_cercare: dict[int, set[str]] = {}                       # versione -> documenti o partizioni da riconoscere
    for i, x in citate.items():
        ids = [e for e in dict.fromkeys(x) if e in esistono]
        if ids:                                 # tre o più schede: si guarda, si decide scheda per scheda
            esiti[i] = {"tipo": {1: "scheda", 2: "coppia"}.get(len(ids), "nessuno"), "ids": ids}
        elif anomalie[i].version_id and (t := (anomalie[i].target or "").strip()):
            da_cercare.setdefault(anomalie[i].version_id, set()).add(t)
    documenti: dict[tuple[int, str], int] = {}
    for v, nomi in da_cercare.items():
        trovati = [*Document.objects.filter(version=v, xml_id__in=nomi).values_list("xml_id", "pk"),
                   *Document.objects.filter(version=v, segments__division__in=nomi).values_list("segments__division", "pk").distinct()]
        for nome, pk in trovati:
            documenti[v, nome] = min(pk, documenti.get((v, nome), pk))
    for i, a in enumerate(anomalie):
        if esiti[i] is None:
            doc = documenti.get((a.version_id, (a.target or "").strip()))
            esiti[i] = {"tipo": "documento", "ids": [doc]} if doc else {"tipo": "nessuno", "ids": []}
    return esiti


def _dalla_fonte(chiavi: list[str]) -> dict:
    from apps.prosopography.models import ExternalId
    return {x.value: x.entity for x in ExternalId.objects.filter(scheme="source", value__in=chiavi).select_related("entity")}


def correzione(a: Anomaly, ogg: dict | None = None) -> list[tuple]:
    """La correzione che il controllo propone, come coppie (variante, principale): le stesse che l'importazione applica
    quando la decisione predefinita è «adattare» (``rfm.validation``). Vuota se la regola non ne propone."""
    from apps.prosopography.models import Entity
    prove = a.evidence or {}
    coppie: list[tuple] = []
    if a.rule == "voce_di_rinvio":
        voce, rinvio = (a.target or "").strip(), prove.get("rinvio") or ""
        schede = _dalla_fonte([voce, rinvio])
        coppie = [(schede.get(voce), schede.get(rinvio))]
    elif a.rule == "identificativo_condiviso_luoghi_variante":
        chiavi = [x.strip() for x in (a.target or "").split(",") if x.strip()]
        voci = prove.get("voci") or []
        tiene = next((k for k, voce in zip(chiavi, voci) if "oggi" not in voce), None)
        if tiene and len(voci) == len(chiavi):
            schede = _dalla_fonte(chiavi)
            coppie = [(schede.get(k), schede.get(tiene)) for k in chiavi if k != tiene]
    elif a.rule == "riconduzione_a_catena":
        ids = (ogg or oggetto(a))["ids"]
        schede = Entity.objects.in_bulk([*ids, prove.get("canonica") or 0])
        coppie = [(schede.get(i), schede.get(prove.get("canonica"))) for i in ids]
    return [(v, p) for v, p in coppie if v and p and v.pk != p.pk]


def scelte(a: Anomaly, ogg: dict | None = None) -> list[str]:
    ogg = ogg or oggetto(a)
    tipo = ogg["tipo"]
    corregge = bool(correzione(a, ogg))
    if tipo == "coppia":
        return [VA_BENE, ENTRAMBI, *([ADATTA] if corregge else []), UNIRE]
    divisibile = tipo == "scheda" and a.rule in REGOLE_UNITE and len((a.evidence or {}).get("gruppi") or []) > 1
    return [VA_BENE, *([ADATTA, ENTRAMBI] if corregge else []), *([DIVIDI] if divisibile else []),
            *([] if tipo == "nessuno" else [RINVIA, ESCLUDI])]


def spiega(tipo: str, decisione: str, a: Anomaly | None = None) -> str:
    """L'effetto di una decisione; con l'anomalia ``a``, anche ciò che si annulla di una divisione già fatta."""
    out = SPIEGAZIONI.get((tipo, decisione)) or SPIEGAZIONI_SCHEDE.get(decisione, "")
    if a is not None and (a.evidence or {}).get("divisione") and decisione != DIVIDI:
        out = f"le schede divise tornano una sola; {out}"
    return out


def trattenuto_da(a: Anomaly, tipo: str, pk: int) -> list[Anomaly]:
    """Le altre anomalie che tengono fuori dalle reti lo stesso dato di ``a``, per decisione presa o predefinita.

    La stessa anomalia in un'altra versione della fonte non conta: vale la decisione che si prende ora. Una decisione
    predefinita conta solo se l'anomalia è aperta e la versione è in uso (o è quella di ``a``)."""
    from apps.prosopography.models import ExternalId
    from apps.sources.models import Document
    from apps.sources.versioni import id_in_uso
    qs = Anomaly.objects.exclude(pk=a.pk)
    if tipo == "scheda":
        bersagli = [f"entita-{pk}", *ExternalId.objects.filter(entity_id=pk, scheme="source").values_list("value", flat=True)]
    elif tipo == "documento":
        d = Document.objects.get(pk=pk)
        bersagli = [d.xml_id, *d.segments.values_list("division", flat=True).distinct()]
        qs = qs.filter(version_id=d.version_id)
    else:
        bersagli = [f"fattoide-{pk}"]

    def chiave(x: Anomaly) -> tuple:
        return (x.version.source_id if x.version_id else None, x.key or Anomaly.make_key(x.rule, x.target))

    in_uso = None
    ultime: dict[tuple, Anomaly] = {}
    for x in qs.filter(target__in=bersagli).select_related("version").order_by("version_id", "pk"):
        if tipo != "documento" and x.version_id != a.version_id and chiave(x) == chiave(a):
            continue
        if x.decision_status == Anomaly.DecisionStatus.AUTO:
            if not (x.active and x.tiene_fuori):
                continue
            if x.version_id not in (None, a.version_id):
                in_uso = set(id_in_uso()) if in_uso is None else in_uso
                if x.version_id not in in_uso:
                    continue
        ultime[chiave(x)] = x                          # tra le versioni vale la decisione più recente
    return [x for x in ultime.values() if x.tiene_fuori and x.decision in TENGONO_FUORI]


def _motivo(a: Anomaly, decisione: str, motivo: str) -> str:
    return f"anomalia {a.code}{', rinviata' if decisione == RINVIA else ''}: {motivo}".strip()


def _su_scheda(a: Anomaly, e, decisione: str, motivo: str, altre) -> bool:
    prima = dict(e.attrs)
    if decisione in TENGONO_FUORI:
        # già esclusa per un altro motivo dichiarato (una proposta accettata, un'altra anomalia): quel motivo resta
        if e.attrs.get("esclusa_da_anomalia") == a.pk or not (
                e.attrs.get("escluso_dalle_reti") and e.attrs.get("motivo_esclusione")):
            e.attrs.update(escluso_dalle_reti=True, motivo_esclusione=_motivo(a, decisione, motivo),
                           esclusa_da_anomalia=a.pk)
    elif a.tiene_fuori or e.attrs.get("esclusa_da_anomalia") == a.pk:
        if rimaste := altre():
            x = rimaste[0]
            if e.attrs.get("esclusa_da_anomalia") == a.pk:
                e.attrs.update(motivo_esclusione=_motivo(x, x.decision, x.reason), esclusa_da_anomalia=x.pk)
        else:
            e.attrs.pop("esclusa_da_anomalia", None)
            if not (e.attrs.get("motivo_esclusione") or "").startswith("proposta "):
                for k in ("escluso_dalle_reti", "motivo_esclusione"):
                    e.attrs.pop(k, None)
    if e.attrs == prima:
        return False
    e.save(update_fields=["attrs"])
    return True


def _su_documento(a: Anomaly, d, decisione: str, motivo: str, altre) -> bool:
    if decisione in TENGONO_FUORI and (d.date_not_before or d.date_not_after):
        d.attrs["date_originali"] = [x.isoformat() if x else None for x in (d.date_not_before, d.date_not_after)]
        d.attrs["date_cert_originale"] = d.date_cert
        d.attrs["data_esclusa"] = _motivo(a, decisione, motivo)
        d.date_not_before = d.date_not_after = None
        d.date_cert = ""
    elif decisione == VA_BENE and d.attrs.get("date_originali") and not altre():
        nb, na = d.attrs.pop("date_originali")
        d.date_not_before = date.fromisoformat(nb) if nb else None
        d.date_not_after = date.fromisoformat(na) if na else None
        d.date_cert = d.attrs.pop("date_cert_originale", "") or ""
        d.attrs.pop("data_esclusa", None)
    else:
        return False
    d.save(update_fields=["attrs", "date_not_before", "date_not_after", "date_cert"])
    from apps.factoids.date_dei_fatti import ridata
    ridata(segment__document=d.pk)                         # le relazioni «prima del documento» ne seguono la data
    from apps.sources.conflitti import chiudi_superati
    chiudi_superati(None, f"anomalia {a.code}", data__segmento__document=d)
    return True


def _su_fattoide(a: Anomaly, f, decisione: str, altre) -> bool:
    """Lo stato di prima si ricorda su ogni anomalia che tiene fuori l'affermazione. Chi l'ha rifiutata altrove (nella
    coda delle relazioni) non l'ha fatto per un'anomalia: quel rifiuto resta."""
    from apps.factoids.models import FUORI_DALLE_RETI, ReviewStatus
    prove = dict(a.evidence or {})
    fuori = f.status in FUORI_DALLE_RETI
    rimaste = altre()
    ricordato = prove.get("stato_precedente") or next(
        (x.evidence["stato_precedente"] for x in rimaste if (x.evidence or {}).get("stato_precedente")), None)
    if decisione in TENGONO_FUORI:
        if not fuori:
            ricordato = f.status
        if ricordato is None:
            return False
        a.evidence = {**prove, "stato_precedente": ricordato}
        decisioni = {decisione, *(x.decision for x in rimaste)}
    else:
        prove.pop("stato_precedente", None)
        a.evidence = prove
        if not fuori or ricordato is None:
            return False
        decisioni = {x.decision for x in rimaste}
    nuovo = (ReviewStatus.REJECTED if ESCLUDI in decisioni else ReviewStatus.DEFERRED if decisioni else ricordato)
    if nuovo == f.status:
        return False
    f.status = nuovo
    f.save(update_fields=["status"])
    from apps.sources.conflitti import chiudi_superati
    chiudi_superati(None, f"anomalia {a.code}", fattoide=f)
    return True


def _divisione(a: Anomaly, pk: int, decisione: str, motivo: str, autore: str) -> bool:
    """Divide la scheda (REQ-VAL-22), o la riunisce se una decisione precedente l'aveva divisa.

    Si divide sui dati di adesso, e solo se dicono ancora ciò che chi decide ha visto."""
    from apps.prosopography.divisioni import dividi, riunisci
    from apps.prosopography.models import Entity
    prove = dict(a.evidence or {})
    if decisione != DIVIDI:
        if not (fatta := prove.pop("divisione", None)):
            return False
        riunisci(fatta, autore, motivo)
        a.evidence = prove
        return True
    from apps.quality.unite import caso_di, riassunto
    caso = caso_di(pk)
    visti = [{k: g.get(k) for k in ("da", "a", "documenti", "menzioni")} for g in prove.get("gruppi") or []]
    if caso is None or riassunto(caso) != visti:
        raise DatiNonValidi("le attestazioni della scheda sono cambiate dall'ultimo controllo: rieseguire i controlli "
                            "e decidere sui gruppi nuovi")
    gruppi = [{"da": v["da"], "a": v["a"], "menzioni": [m for x in g for m in caso.menzioni[x.documento]]}
              for v, g in zip(visti, caso.esito.gruppi)]
    fatta = dividi(Entity.objects.get(pk=pk), gruppi, autore, motivo)
    if gia := prove.get("divisione"):                    # divisa un'altra volta: si annullano insieme
        fatta["nuove"] = [*gia["nuove"], *fatta["nuove"]]
    a.evidence = {**prove, "divisione": fatta}
    return True


def _su_unioni(a: Anomaly, ogg: dict, decisione: str, motivo: str, autore: str) -> int:
    """«Adattare» e «tenere entrambi» (REQ-VAL-D1): quante schede si riconducono o si separano."""
    from apps.prosopography.models import Entity
    from apps.prosopography.unioni import riconduci, tieni_distinte
    coppie = correzione(a, ogg)
    n = 0
    if decisione == ADATTA:
        for v, p in coppie:
            v.refresh_from_db()                        # la coppia di prima può averla appena cambiata
            p.refresh_from_db()
            n += riconduci(v, p, autore, motivo)
        return n
    prove = dict(a.evidence or {})
    unione = prove.pop("unione", None)
    nota = bool(coppie)
    if not coppie:
        schede = Entity.objects.in_bulk(ogg["ids"])
        coppie = [tuple(schede[i] for i in ogg["ids"])]
    for v, p in coppie:
        v.refresh_from_db()
        p.refresh_from_db()
        n += tieni_distinte(v, p, autore, motivo, unione, variante_nota=nota)
    a.evidence = prove
    return n


def applica(a: Anomaly, decisione: str, motivo: str, autore: str = "", ogg: dict | None = None) -> dict:
    """Mette in pratica la decisione sui dati (e toglie l'effetto di una decisione precedente). Non salva l'anomalia.

    Quando il dato torna a contare, ``trattenuto_da`` elenca i codici delle altre anomalie che tengono ancora fuori il dato."""
    from apps.factoids.models import Factoid
    from apps.prosopography.models import Entity
    from apps.sources.models import Document
    ogg = ogg or oggetto(a)
    tipo, ids = ogg["tipo"], ogg["ids"]
    if decisione not in scelte(a, ogg):
        raise DatiNonValidi(f"«{ETICHETTE.get(decisione, decisione)}» non si applica a questa anomalia")
    esito: dict = {"tipo": tipo, "ids": ids, "cambiati": 0, "trattenuto_da": []}
    if tipo == "scheda":
        esito["cambiati"] += _divisione(a, ids[0], decisione, motivo, autore)
    if tipo in ("scheda", "documento", "fattoide"):
        for o in {"scheda": Entity, "documento": Document, "fattoide": Factoid}[tipo].objects.filter(pk__in=ids):
            trovate: list[Anomaly] | None = None

            def altre(pk=o.pk) -> list[Anomaly]:
                nonlocal trovate
                if trovate is None:
                    trovate = trattenuto_da(a, tipo, pk)
                return trovate

            if tipo == "scheda":
                cambiato = _su_scheda(a, o, decisione, motivo, altre)
            elif tipo == "documento":
                cambiato = _su_documento(a, o, decisione, motivo, altre)
            else:
                cambiato = _su_fattoide(a, o, decisione, altre)
            esito["cambiati"] += cambiato
            if decisione not in TENGONO_FUORI and trovate:
                esito["trattenuto_da"] = [x.code for x in trovate]
        a.tiene_fuori = decisione in TENGONO_FUORI
    if decisione in (ADATTA, ENTRAMBI):
        esito["cambiati"] += _su_unioni(a, ogg, decisione, motivo, autore)
    elif tipo == "coppia" and decisione == UNIRE:
        from apps.prosopography.unioni import unisci
        schede = {e.pk: e for e in Entity.objects.filter(pk__in=ids)}
        if len(schede) != 2:
            raise DatiNonValidi("una delle due schede non esiste più")
        varianti = {i: sorted(Entity.objects.filter(merged_into=i).values_list("pk", flat=True)) for i in ids}
        p, v, criterio = unisci(schede[ids[0]], schede[ids[1]], autore, motivo)
        a.evidence = {**(a.evidence or {}), "unione": {"principale": p.pk, "variante": v.pk, "criterio": criterio,
                                                       "spostate": varianti.get(v.pk, [])}}
        esito["cambiati"] = 1
    return esito


def decidi(a: Anomaly, decisione: str, motivo: str, user=None) -> dict:
    """Decisione di un amministratore: effetto sui dati, poi l'anomalia rivista con chi, quando e perché."""
    from django.db import transaction
    from django.utils import timezone
    with transaction.atomic():                         # una decisione che non si può applicare non lascia metà effetto
        esito = applica(a, decisione, motivo, user.get_username() if user else "")
    a.decision, a.reason = decisione, motivo
    a.decision_status = Anomaly.DecisionStatus.REVIEWED
    a.decided_by = user if getattr(user, "is_authenticated", False) else None
    a.decided_at = timezone.now()
    a.save()
    return esito


def conferma(anomalie, motivo: str, user=None) -> int:
    """Conferma in blocco la decisione predefinita di ciascuna: i dati restano come l'importazione li ha messi. Solo
    un'affermazione, che l'importazione non tocca, esce ora dalle reti se la decisione è di rinviarla o rifiutarla."""
    from django.utils import timezone
    fatte = []
    for a in anomalie.filter(target__startswith="fattoide-", decision__in=TENGONO_FUORI, tiene_fuori=False):
        if a.decision in scelte(a):
            decidi(a, a.decision, motivo, user)
            fatte.append(a.pk)
    return len(fatte) + anomalie.exclude(pk__in=fatte).update(
        reason=motivo, decision_status=Anomaly.DecisionStatus.REVIEWED, decided_by=user, decided_at=timezone.now())


def _ha_effetto(a: Anomaly) -> bool:
    """Le decisioni di prima di REQ-VAL-G9 restano senza effetto; «rinviare» ne ha uno se il dato è tenuto fuori."""
    return a.decision in (VA_BENE, ESCLUDI) or (a.decision == RINVIA and a.tiene_fuori)


def riapplica(version) -> int:
    """Dopo una rielaborazione i documenti si ricreano: gli effetti delle decisioni già prese si rimettono. Le unioni e
    le separazioni no: stanno sulle schede, che restano, e rimetterle annullerebbe ciò che si è deciso dopo."""
    n = 0
    for a in Anomaly.objects.filter(version=version, decision_status=Anomaly.DecisionStatus.REVIEWED,
                                    decision__in=[VA_BENE, RINVIA, ESCLUDI]):
        if not _ha_effetto(a):
            continue
        try:
            if applica(a, a.decision, a.reason)["cambiati"]:
                a.save(update_fields=["evidence", "tiene_fuori"])
                n += 1
        except ValueError:
            continue
    return n


def _data_cambiata(prima: Anomaly, ora: Anomaly) -> dict | None:
    """La data del documento indicato dalle due anomalie, se la fonte l'ha cambiata da una versione all'altra."""
    from apps.sources.models import Document
    ogg = oggetto(ora)
    vecchio = oggetto(prima) if ogg["tipo"] == "documento" else ogg
    if ogg["tipo"] != "documento" or vecchio["tipo"] != "documento":
        return None
    date_ = []
    for pk in (vecchio["ids"][0], ogg["ids"][0]):
        d = Document.objects.only("attrs", "date_not_before", "date_not_after").get(pk=pk)
        letta = d.attrs.get("date_originali") or [d.date_not_before, d.date_not_after]     # anche se è tenuta da parte
        date_.append([str(x) if x else None for x in letta])
    return {"data_prima": date_[0], "data_ora": date_[1]} if date_[0] != date_[1] else None


def eredita(version) -> int:
    """Le decisioni prese sulla versione precedente della stessa fonte passano alle anomalie uguali (stessa chiave)
    di questa, con il loro effetto. Restituisce quante.

    Se l'anomalia riguarda la data di un documento e la fonte intanto l'ha cambiata, la decisione valeva per un'altra data
    (REQ-AGG-05): non passa, l'anomalia resta da rivedere e ricorda che cosa si era deciso."""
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
        if cambio := _data_cambiata(p, a):
            a.evidence = {**(a.evidence or {}), "decisa_prima": {
                "decisione": p.decision, "motivo": p.reason, "da": p.decided_by.get_username() if p.decided_by else None, **cambio}}
            a.save(update_fields=["evidence"])
            continue
        if p.decision == UNIRE:                        # le schede sono già unite: si ricorda e basta
            a.evidence = {**(a.evidence or {}), "unione": (p.evidence or {}).get("unione")}
        elif _ha_effetto(p):
            try:
                applica(a, p.decision, p.reason)
            except ValueError:                         # l'oggetto è cambiato: resta da rivedere
                continue
        # «adattare» e «tenere entrambi» hanno già cambiato le schede, che sono le stesse; «rinviare» di prima di
        # REQ-VAL-G9 passa com'era, senza effetto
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
            try:
                decidi(a, decisione, motivo, utente)
            except DatiNonValidi:                      # per esempio due schede già unite: non ferma le altre
                per_tipo[ogg["tipo"]] -= 1
                saltate[ogg["tipo"]] += 1
                continue
        else:
            Segnalazione.objects.update_or_create(anomaly=a, autore=utente,
                                                  defaults={"decision": decisione, "reason": motivo})
        fatte += 1
    if fatte and amministratore:
        from apps.prosopography.decisioni import togli_superate
        togli_superate()
    fattore = len(ids) / len(guardate) if guardate else 1
    stima = lambda n: round(n * fattore)
    return {
        "totale": len(ids), "azione": "decide" if amministratore else "segnala", "prova": prova,
        "stima": fattore != 1, "fatte": fatte, "saltate": stima(sum(saltate.values())),
        "per_tipo": [{"tipo": t, "n": stima(n), "effetto": spiega(t, decisione)}
                     for t, n in per_tipo.most_common() if n],
        "saltate_per_tipo": [{"tipo": t, "n": stima(n)} for t, n in saltate.most_common()],
        "etichetta": ETICHETTE.get(decisione, decisione),
    }
