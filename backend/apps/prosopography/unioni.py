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

Nella revisione «adattare» riconduce una scheda a quella che il controllo indica (:func:`riconduci`, verso già deciso)
e «tenere entrambi» annulla un'unione (:func:`tieni_distinte`): le varianti passate alla principale tornano alla loro
scheda, e la storia fa sì che un'importazione non rifaccia l'unione (REQ-VAL-D1).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later.
"""
from __future__ import annotations

import re

from django.db import transaction
from django.db.models import Count, Q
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
    _riconduci(v, p, chi, motivo, criterio=criterio)
    return p, v, criterio


def _riconduci(v: Entity, p: Entity, chi: str, motivo: str, **voce) -> None:
    for altra in Entity.objects.filter(merged_into=v).exclude(pk=p.pk):
        _storia(altra, tipo="sposta", da_scheda=v.pk, bersaglio=p.pk, da=chi, motivo=motivo)
        altra.merged_into = p
        altra.save()
    forme = p.attrs.setdefault("forme", [])
    nuove = []
    for f in [v.label, *v.attrs.get("forme", [])]:      # il nome della variante resta tra le forme della principale
        if f and f not in forme:
            forme.append(f)
            nuove.append(f)
    _storia(v, tipo="unisci", bersaglio=p.pk, da=chi, motivo=motivo, **voce)
    v.merged_into = p
    v.save()
    _storia(p, tipo="riceve", da_scheda=v.pk, da=chi, motivo=motivo, forme=nuove, **voce)
    p.save()
    from apps.sources.conflitti import schede_unite
    schede_unite(p, motivo)


def _sotto(x: Entity, y: Entity) -> bool:
    """``x`` è ricondotta a ``y``, direttamente o attraverso altre schede."""
    visti: set[int] = set()
    n = x.merged_into_id
    while n is not None and n not in visti:
        if n == y.pk:
            return True
        visti.add(n)
        n = Entity.objects.filter(pk=n).values_list("merged_into_id", flat=True).first()
    return False


@transaction.atomic
def riconduci(v: Entity, p: Entity, chi: str, motivo: str) -> bool:
    """Riconduce ``v`` alla forma canonica di ``p``. Falso se lo è già, senza schede in mezzo."""
    if v.kind != p.kind:
        raise DatiNonValidi("non si uniscono schede di tipo diverso")
    if p.merged_into_id == v.pk:                        # unite nel verso opposto (per esempio con «unire»): si rovescia
        _stacca(p, chi, motivo)
        p.refresh_from_db()
        v.refresh_from_db()
    p = _canonica(p)
    if p.pk == v.pk:
        raise DatiNonValidi(f"unione circolare: la scheda principale è già ricondotta a «{v.label}»")
    if v.merged_into_id == p.pk:
        return False
    _riconduci(v, p, chi, motivo)
    return True


def _stacca(v: Entity, chi: str, motivo: str) -> None:
    """``v`` torna una scheda a sé, con le varianti che l'unione aveva spostato alla principale; dalla principale si
    tolgono le forme arrivate con lei, se nessun'altra variante le porta."""
    p = v.merged_into
    _storia(v, tipo="separa", bersaglio=p.pk, da=chi, motivo=motivo)
    v.merged_into = None
    v.save()
    rimaste = []
    for altra in Entity.objects.filter(merged_into=p):
        ultima = next((x for x in reversed(altra.attrs.get("storia") or [])
                       if x.get("tipo") in ("unisci", "separa", "inverti", "sposta")), {})
        if ultima.get("tipo") == "sposta" and (ultima.get("da_scheda"), ultima.get("bersaglio")) == (v.pk, p.pk):
            _storia(altra, tipo="sposta", da_scheda=p.pk, bersaglio=v.pk, da=chi, motivo=motivo)
            altra.merged_into = v
            altra.save()
        else:
            rimaste.append(altra)
    p = Entity.objects.get(pk=p.pk)
    ricevuta = next((x for x in reversed(p.attrs.get("storia") or [])
                     if x.get("tipo") == "riceve" and x.get("da_scheda") == v.pk), {})
    altrui = {f for e in rimaste for f in [e.label, *e.attrs.get("forme", [])]}
    if via := set(ricevuta.get("forme") or []) - altrui:
        p.attrs["forme"] = [f for f in p.attrs.get("forme", []) if f not in via]
        p.save()


@transaction.atomic
def tieni_distinte(v: Entity, p: Entity, chi: str, motivo: str, unione: dict | None = None,
                   variante_nota: bool = False) -> bool:
    """Le due schede sono distinte: se una è ricondotta all'altra si separano. Falso se lo erano già.

    ``unione`` è ciò che «unire» ha scritto sull'anomalia: dice quale legame annullare quando l'unione ha riguardato le
    forme canoniche delle due schede. Con ``variante_nota`` si sa che la variante è ``v``: si stacca lei anche se ormai
    entrambe stanno sotto una terza scheda. Altrimenti in quel caso non si sceglie: lo decide chi conosce le schede."""
    sotto, sopra = _sotto(v, p), _sotto(p, v)
    if sotto and sopra:                                 # riconduzioni in cerchio: si sciolgono tutte e due
        _stacca(v, chi, motivo)
        p.refresh_from_db()
        if p.merged_into_id:
            _stacca(p, chi, motivo)
        return True
    if _canonica(v).pk != _canonica(p).pk:
        return False
    legame = None
    if unione:
        x = Entity.objects.filter(pk=unione.get("variante")).first()
        y = Entity.objects.filter(pk=unione.get("principale")).first()
        if x and y:
            legame = x if x.merged_into_id == y.pk else y if y.merged_into_id == x.pk else None
    if legame is None:
        legame = v if sotto or (variante_nota and not sopra) else p if sopra else None
    if legame is not None:
        _stacca(legame, chi, motivo)
        v.refresh_from_db()
        p.refresh_from_db()
    if legame is None or _canonica(v).pk == _canonica(p).pk:
        raise DatiNonValidi("le due schede sono entrambe ricondotte a una terza: separare dalla scheda quella sbagliata")
    return True


def _tenute_distinte() -> set[frozenset[int]]:
    """Le coppie che un amministratore ha rivisto senza unirle, o ha tenuto distinte per qualunque anomalia: l'unione
    automatica non le tocca."""
    from apps.quality.models import Anomaly
    D = Anomaly.Decision
    prove = (Anomaly.objects.filter(decision_status=Anomaly.DecisionStatus.REVIEWED)
             .filter(Q(decision=D.KEEP_BOTH) | Q(rule__in=["duplicato_candidato", "doppione_stessa_fonte"]))
             .exclude(decision=D.MERGE).values_list("evidence", flat=True))
    coppie = [ids for ev in prove if len(ids := (ev or {}).get("entita") or []) == 2]
    schede = Entity.objects.select_related("merged_into").in_bulk({i for c in coppie for i in c})
    return {frozenset(_canonica(schede[i]).pk for i in c) for c in coppie if all(i in schede for i in c)}


def unioni_automatiche(findings) -> list[dict]:
    """Con l'opzione accesa, unisce le coppie di persone con nome pieno sopra la soglia; restituisce le unioni fatte.
    Le altre coppie restano duplicati candidati da decidere."""
    from apps.sources.opzioni import valori
    op = valori("rule", "abbinamento-persone")
    if not op.get("unione_automatica"):
        return []
    fatte = []
    distinte: set[frozenset[int]] | None = None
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
        if distinte is None:                            # dopo ogni unione le forme canoniche cambiano: si rilegge
            distinte = _tenute_distinte()
        if frozenset((_canonica(a).pk, _canonica(b).pk)) in distinte:
            continue
        p, v, criterio = unisci(a, b, "regola", f"unione automatica: probabilità {ev['probabilita']:.3f}", op)
        distinte = None
        fatte.append({"principale": p.pk, "variante": v.pk, "criterio": criterio, "probabilita": ev["probabilita"]})
    return fatte
