"""Unire due schede della base comune con un verso deciso da regole (REQ-ARR-28).

Quando un amministratore decide «unire» su un duplicato candidato, o quando l'unione automatica è accesa, una delle
due schede resta principale e l'altra le viene ricondotta. Quale, lo dicono i criteri del modulo
«abbinamento-persone», nell'ordine scelto nel pannello «Moduli»; il primo che distingue le due schede decide:

- **lingua**: il nome nella lingua preferita (per impostazione l'italiano: «Carlo I d'Angiò» e non «Karolus»);
- **identificativi**: la scheda con identificativi esterni (Wikidata, VIAF, GND…);
- **menzioni**: quella con più menzioni;
- **fonti**: quella che compare in più fonti;
- **anzianita**: quella creata prima.

La lingua di un nome si riconosce dalle tavole di ``config/nomi.json`` (forme italiane e latine dei nomi di
battesimo, particelle «di/da/d'» contro «de», titoli) e dalle desinenze latine; quando i segni non bastano il
criterio non decide. Ogni unione resta nella storia di entrambe le schede, con chi, quando, perché e con quale
criterio, e si annulla o si rovescia dalla scheda (REQ-MOD-11). Le varianti già ricondotte alla scheda che diventa
variante passano alla principale, così non restano catene.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later.
"""
from __future__ import annotations

import re

from django.db import transaction
from django.db.models import Count
from django.utils import timezone

from apps.prosopography.models import Entity, ExternalId
from rfm import abbinamento
from rfm.errori import DatiNonValidi

ESTERNI = ("wikidata", "viaf", "gnd", "geonames", "pleiades", "uri")
PARTICELLE_IT = {"di", "da", "d", "del", "della", "dello", "dei", "degli"}
PARTICELLE_LA = {"de", "filius", "filii", "filio", "dictus", "dicti", "quondam"}
DESINENZE_LA = ("us", "um", "is", "orum", "ibus", "ae", "em")


def lingua(etichetta: str) -> str:
    """«italiano», «latino» o «» quando i segni non bastano o si contraddicono."""
    cfg = abbinamento.carica()
    it = la = 0
    parole = [p for p in re.findall(r"[\w'’]+", (etichetta or "").lower().replace("’", "'"))]
    for i, p in enumerate(parole):
        nuda = p.rstrip("'")
        if nuda in PARTICELLE_IT or p.startswith("d'"):
            it += 1
        elif nuda in PARTICELLE_LA:
            la += 1
        elif p in cfg["nomi"]:                           # la chiave della tavola è la forma italiana
            it += 1
        elif any(p in vs for vs in cfg["nomi"].values()):
            la += 1 if p.endswith(DESINENZE_LA + ("i", "o")) else 0
        elif i == 0 and p.endswith(DESINENZE_LA):
            la += 1
    if it == la:
        return ""
    return "italiano" if it > la else "latino"


def _canonica(e: Entity) -> Entity:
    vista = set()
    while e.merged_into_id and e.pk not in vista:
        vista.add(e.pk)
        e = e.merged_into
    return e


def _conti(ids: list[int]) -> dict[int, dict]:
    men = dict(Entity.objects.filter(pk__in=ids).annotate(n=Count("mentions")).values_list("pk", "n"))
    fonti = dict(Entity.objects.filter(pk__in=ids)
                 .annotate(n=Count("mentions__segment__document__version__source", distinct=True)).values_list("pk", "n"))
    est = set(ExternalId.objects.filter(entity_id__in=ids, scheme__in=ESTERNI, ignored=False).values_list("entity_id", flat=True))
    return {i: {"menzioni": men.get(i, 0), "fonti": fonti.get(i, 0), "identificativi": i in est} for i in ids}


def principale(a: Entity, b: Entity, criteri: list[str], lingua_preferita: str = "italiano") -> tuple[Entity, Entity, str]:
    """(principale, variante, criterio che ha deciso)."""
    c = _conti([a.pk, b.pk])
    for criterio in criteri:
        if criterio == "lingua":
            la, lb = lingua(a.label), lingua(b.label)
            if la != lb and lingua_preferita in (la, lb):
                return (a, b, criterio) if la == lingua_preferita else (b, a, criterio)
        elif criterio == "identificativi" and c[a.pk]["identificativi"] != c[b.pk]["identificativi"]:
            return (a, b, criterio) if c[a.pk]["identificativi"] else (b, a, criterio)
        elif criterio in ("menzioni", "fonti") and c[a.pk][criterio] != c[b.pk][criterio]:
            return (a, b, criterio) if c[a.pk][criterio] > c[b.pk][criterio] else (b, a, criterio)
        elif criterio == "anzianita":
            return (a, b, criterio) if a.pk < b.pk else (b, a, criterio)
    return (a, b, "") if a.pk < b.pk else (b, a, "")


def _storia(e: Entity, **voce) -> None:
    e.attrs.setdefault("storia", []).append({**voce, "il": timezone.now().isoformat(timespec="seconds")})


@transaction.atomic
def unisci(a: Entity, b: Entity, chi: str, motivo: str, opzioni: dict | None = None) -> tuple[Entity, Entity, str]:
    """Unisce due schede nella base comune con il verso dei criteri; restituisce (principale, variante, criterio)."""
    if opzioni is None:
        from apps.sources.opzioni import valori
        opzioni = valori("rule", "abbinamento-persone")
    a, b = _canonica(a), _canonica(b)
    if a.pk == b.pk:
        raise DatiNonValidi("le due schede sono già la stessa")
    if a.kind != b.kind:
        raise DatiNonValidi("non si uniscono schede di tipo diverso")
    p, v, criterio = principale(a, b, list(opzioni.get("verso_unione") or []), opzioni.get("lingua_preferita", "italiano"))
    for altra in Entity.objects.filter(merged_into=v):
        _storia(altra, tipo="sposta", da_scheda=v.pk, bersaglio=p.pk, da=chi, motivo=motivo)
        altra.merged_into = p
        altra.save()
    forme = p.attrs.setdefault("forme", [])
    for f in [v.label, *v.attrs.get("forme", [])]:      # il nome della variante resta tra le forme della principale
        if f and f not in forme:
            forme.append(f)
    _storia(v, tipo="unisci", bersaglio=p.pk, da=chi, motivo=motivo, criterio=criterio)
    v.merged_into = p
    v.save()
    _storia(p, tipo="riceve", da_scheda=v.pk, da=chi, motivo=motivo, criterio=criterio)
    p.save()
    return p, v, criterio


def unioni_automatiche(findings) -> list[dict]:
    """Con l'opzione accesa, unisce le coppie di persone con nome pieno sopra la soglia; restituisce le unioni fatte.
    Le altre coppie restano duplicati candidati da decidere."""
    from apps.sources.opzioni import valori
    op = valori("rule", "abbinamento-persone")
    if not op.get("unione_automatica"):
        return []
    fatte = []
    for f in findings:
        ev = f.evidence or {}
        ids = ev.get("entita") or []
        if f.rule != "duplicato_candidato" or len(ids) != 2 or ev.get("probabilita", 0) < op["soglia_unione_automatica"]:
            continue
        if any(abbinamento.nudo(abbinamento.analizza(x)) for x in ev.get("etichette", [])):
            continue                                    # un nome nudo non si unisce mai da solo
        a, b = Entity.objects.filter(pk=ids[0]).first(), Entity.objects.filter(pk=ids[1]).first()
        if not a or not b or _canonica(a).pk == _canonica(b).pk:
            continue
        p, v, criterio = unisci(a, b, "regola", f"unione automatica: probabilità {ev['probabilita']:.3f}", op)
        fatte.append({"principale": p.pk, "variante": v.pk, "criterio": criterio, "probabilita": ev["probabilita"]})
    return fatte
