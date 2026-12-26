"""Gli atti con i loro partecipanti, ognuno con il suo ruolo (REQ-ARR-12, REQ-ARR-14).

Un atto è un evento legato al suo documento: dove è dato, quando, e chi vi partecipa. I partecipanti sono i fattoidi di
partecipazione del modulo delle relazioni (``rfm.ruoli``) o corretti da uno studioso, senza i rifiutati e i rinviati. Le
altre persone citate nell'atto restano a parte, come nominate: comparire in un atto non vuol dire parteciparvi.

Di un testimone si può dire se è della cerchia dell'autore o del beneficiario. Il modulo lo scrive solo se il testo lo
dichiara; un amministratore può scriverlo o tornare a «non noto», e questo convalida la partecipazione.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable

from django.db.models import Q
from django.utils import timezone

from apps.factoids.appartenenze import _scheda, deve
from apps.factoids.attributi import vocabolario
from apps.factoids.models import FUORI_DALLE_RETI, Event, Factoid, Mention, ReviewStatus
from apps.prosopography.models import Entity
from apps.sources.versioni import id_in_uso
from rfm import ruoli as regole

PER_PAGINA = 20
#: l'ordine in cui si leggono i partecipanti: prima le parti, poi chi fa l'atto e chi vi assiste
ORDINE = ("autore", "destinatario", "beneficiario", "intermediario", "esecutore", "giudice", "scrittore", "datario", "testimone")
NON_NOTA = "cerchia non nota"


def cerchia(f: Factoid) -> tuple[str, str]:
    """Di chi è la cerchia di un testimone e come si dice; per gli altri ruoli niente."""
    if f.role != regole.TESTIMONE:
        return "", ""
    return (f.value, regole.CERCHIE[f.value]) if f.value in regole.CERCHIE else ("", NON_NOTA)


def partecipazioni():
    """Le partecipazioni agli atti che valgono: né rifiutate né rinviate."""
    return Factoid.objects.filter(kind=Factoid.Kind.PARTICIPATION, event__document__isnull=False).nelle_reti()


def voci(atti: Iterable[Event], pubblica: bool = False) -> list[dict]:
    """Gli atti con luogo, partecipanti per ruolo e nominati. ``pubblica``: per chi non ha un account (REQ-NF-23)."""
    atti = list(atti)
    etichette, posto = vocabolario("partecipazione"), {r: n for n, r in enumerate(ORDINE)}
    per_atto: dict[int, list[Factoid]] = defaultdict(list)
    for f in partecipazioni().filter(event__in=atti).select_related("subject__merged_into", "segment").order_by("segment__index", "pk"):
        per_atto[f.event_id].append(f)
    citate: dict[int, dict[int, Entity]] = defaultdict(dict)
    menzioni = (Mention.objects.filter(segment__document__in={e.document_id for e in atti}, entity__kind=Entity.Kind.PERSON)
                .nelle_reti().select_related("entity__merged_into", "segment").order_by("segment__index", "start"))
    for m in menzioni:
        chi = m.entity.merged_into or m.entity
        citate[m.segment.document_id].setdefault(chi.pk, chi)

    out = []
    for e in atti:
        righe, presi = [], set()
        for f in sorted(per_atto[e.pk], key=lambda f: posto.get(f.role, 99)):       # a parità di ruolo, nell'ordine del testo
            chi = f.subject.merged_into or f.subject
            presi.add(chi.pk)
            di, come = cerchia(f)
            righe.append({"id": f.pk, "scheda": _scheda(chi), "ruolo": f.role, "etichetta": etichette.get(f.role, f.role),
                          "cerchia": di, "cerchia_etichetta": come, "provenienza": f.provenance, "certezza": f.cert,
                          "stato": f.status, "segmento": f.segment_id})
        out.append({"id": e.pk, "documento": e.document_id, "versione": e.document.version_id, "titolo": str(e.document),
                    "fonte": e.document.version.source.title, "da": e.not_before, "a": e.not_after,
                    "luogo": _scheda(e.place.merged_into or e.place) if e.place else None, "partecipanti": righe,
                    "nominati": [_scheda(x) for pk, x in citate[e.document_id].items() if pk not in presi]})
    return _per_visitatori(out) if pubblica else out


def _per_visitatori(atti: list[dict]) -> list[dict]:
    """Senza lo stato della revisione e senza le schede che un visitatore non può aprire."""
    from config.pubblico import visibili
    schede = [p["scheda"]["id"] for a in atti for p in a["partecipanti"]] + [n["id"] for a in atti for n in a["nominati"]]
    si = visibili(schede + [a["luogo"]["id"] for a in atti if a["luogo"]])
    return [{**a, "luogo": a["luogo"] if a["luogo"] and a["luogo"]["id"] in si else None,
             "partecipanti": [{k: v for k, v in p.items() if k != "stato"} for p in a["partecipanti"] if p["scheda"]["id"] in si],
             "nominati": [n for n in a["nominati"] if n["id"] in si]} for a in atti]


def _atti():
    return Event.objects.filter(document__isnull=False).select_related("place__merged_into", "document__version__source")


def dei_documenti(ids: list[int], pubblica: bool = False) -> dict[int, dict]:
    """L'atto di ogni documento, per il Lettore: solo dove si conosce il luogo o almeno un partecipante."""
    trovati = voci(_atti().filter(document__in=ids).order_by("pk"), pubblica)
    return {a["documento"]: a for a in reversed(trovati) if a["luogo"] or a["partecipanti"]}


def _numero(p, chiave: str) -> int | None:
    v = p.get(chiave)
    if v in (None, ""):
        return None
    deve(str(v).isascii() and str(v).isdecimal() and len(str(v)) <= 12, f"«{chiave}» vuole un numero")
    return int(v)


def cerca(p, pubblica: bool = False) -> dict:
    """Gli atti delle versioni in uso, per pagine: di una ``versione``, a cui partecipa una ``scheda``, con quel ``ruolo``, o
    con ``q`` nel titolo. ``per_ruolo`` conta gli atti per ruolo (della scheda, se c'è), senza il filtro del ruolo."""
    in_uso, versione, chi = id_in_uso(), _numero(p, "versione"), _numero(p, "scheda")
    ruolo, testo, pagina = p.get("ruolo") or "", (p.get("q") or "").strip(), max(1, _numero(p, "pagina") or 1)
    deve(not ruolo or ruolo in vocabolario("partecipazione"), "ruolo sconosciuto")
    qs = _atti().filter(document__version_id__in=in_uso)
    if pubblica and chi:
        from config.pubblico import visibili
        qs = qs if visibili([chi]) else qs.none()
    if versione:
        qs = qs.filter(document__version_id=versione)
    if testo:
        qs = qs.filter(Q(document__title__icontains=testo) | Q(document__xml_id__icontains=testo))
    parti = partecipazioni().filter(event__in=qs)
    if chi:
        parti = parti.filter(Q(subject_id=chi) | Q(subject__merged_into_id=chi))
    per_ruolo = Counter(r for _, r in set(parti.values_list("event_id", "role")))
    if chi or ruolo:
        qs = qs.filter(pk__in=(parti.filter(role=ruolo) if ruolo else parti).values("event_id"))
    totale = qs.count()
    pagine = max(1, -(-totale // PER_PAGINA))
    pagina = min(pagina, pagine)
    scelti = qs.order_by("not_before", "document_id", "pk")[(pagina - 1) * PER_PAGINA:pagina * PER_PAGINA]
    etichette = vocabolario("partecipazione")
    return {"atti": voci(scelti, pubblica), "totale": totale, "pagina": pagina, "pagine": pagine,
            "per_ruolo": [{"ruolo": r, "etichetta": etichette[r], "atti": per_ruolo[r]} for r in ORDINE if per_ruolo[r]]}


def scrivi_cerchia(partecipazione: int, utente, quale) -> dict:
    """La cerchia di un testimone detta da uno studioso; vuota, non è nota. Vale come convalida della partecipazione."""
    f = Factoid.objects.filter(pk=partecipazione, kind=Factoid.Kind.PARTICIPATION, event__document__isnull=False,
                               segment__document__version_id__in=id_in_uso()).first()
    deve(f is not None, "partecipazione inesistente o di una fonte non in uso")
    deve(f.status not in FUORI_DALLE_RETI, "la partecipazione è rifiutata o rinviata: prima si decide")
    deve(f.role == regole.TESTIMONE, "la cerchia si dice solo di un testimone")
    deve(quale == "" or quale in regole.CERCHIE, "cerchia: autore, beneficiario o vuota se non è nota")
    f.value, f.decisa_da, f.decisa_il = quale, utente, timezone.now()
    if f.status == ReviewStatus.UNREVIEWED:
        f.status = ReviewStatus.VALIDATED
    f.save(update_fields=["value", "decisa_da", "decisa_il", "status"])
    return voci([_atti().get(pk=f.event_id)])[0]
