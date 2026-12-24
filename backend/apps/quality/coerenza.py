"""Controlli di coerenza su relazioni, date di vita e luoghi dell'intera base (REQ-VAL-21).

Le regole sono in ``rfm.coerenza``; qui si leggono i dati e si scrivono le anomalie:

- ``relazione_con_se_stessa``: una relazione tra una scheda e se stessa, dopo le riconduzioni;
- ``relazione_tra_tipi_sbagliati``: «figlio di» un luogo, «signore di» una persona, per esempio dopo un cambio di tipo;
- ``parentela_circolare`` (due persone) e ``genealogia_in_cerchio`` (tre o più);
- ``relazioni_incompatibili``: tra le stesse due persone, tipi che si escludono («figlio di» e «coniuge di»);
- ``genitori_in_eccesso``: più padri per la stessa persona, quasi sempre omonimi in una scheda sola;
- ``eta_incompatibili``: le date di vita dei due parenti escludono la relazione;
- ``date_di_vita_impossibili``: nascita dopo la morte, o una vita oltre i cento anni;
- ``luogo_fuori_posto``: coordinate lontane da dove il nome o i passi mettono il luogo.

Contano le relazioni dei passi delle versioni in uso, tranne le rifiutate, e le parentele di un archivio esterno solo se
un amministratore le ha accettate. Memoria: di ogni relazione si tengono pochi numeri, dei luoghi un riquadro
ciascuno; nessuna struttura cresce con le coppie di schede (REQ-NF-19).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import groupby
from textwrap import shorten

from apps.factoids.models import Factoid, Mention, ReviewStatus
from apps.prosopography.models import DatoEsterno, Entity
from apps.quality.controls import Finding
from rfm import coerenza as regole
from rfm import relazioni as formule
from rfm.gerarchia import ARCHIVI

BASE = "base dati"
FILIAZIONE = "figlio-di"
MATRIMONIO = ("coniuge-di", "vedova-di")
PERSONE = (Entity.Kind.PERSON, Entity.Kind.GROUP, Entity.Kind.INSTITUTION)


@dataclass(frozen=True, slots=True)
class Relazione:
    """Una relazione tra due schede canoniche: da un passo (``fattoide``) o accettata da un archivio (``dato``)."""
    a: int
    b: int
    tipo: str
    pk: int
    archivio: str = ""

    @property
    def dal_passo(self) -> bool:
        return not self.archivio

    @property
    def oggetto(self) -> str:
        return f"fattoide-{self.pk}" if self.dal_passo else f"dato-{self.pk}"


class Lettura:
    """Relazioni e schede dell'intera base, lette una volta per tutti i controlli."""

    def __init__(self):
        from apps.prosopography.schede import id_versioni_in_uso
        from apps.quality.portal import _canonica
        self.padri = dict(Entity.objects.filter(merged_into__isnull=False).values_list("pk", "merged_into"))
        self.canonica = lambda pk: _canonica(pk, self.padri)
        self.in_uso = id_versioni_in_uso()             # le fonti disattivate non contano nei controlli (REQ-AGG-09)
        self.relazioni = [*self._dei_passi(), *self._esterne()]

    def _dei_passi(self) -> Iterator[Relazione]:
        for pk, s, o, tipo in (Factoid.objects.filter(kind=Factoid.Kind.RELATION, obj__isnull=False,
                                                      relation_type__isnull=False,
                                                      segment__document__version_id__in=self.in_uso)
                               .exclude(status=ReviewStatus.REJECTED).order_by("pk")
                               .values_list("pk", "subject_id", "obj_id", "relation_type__code").iterator(chunk_size=5000)):
            yield Relazione(self.canonica(s), self.canonica(o), tipo, pk)

    def _esterne(self) -> Iterator[Relazione]:
        from apps.factoids.multilivello import WIKIDATA
        for pk, e, o, rapporto, archivio in (
                DatoEsterno.objects.filter(tipo=DatoEsterno.Tipo.PARENTELA, stato=DatoEsterno.Stato.ACCETTATO,
                                           oggetto__isnull=False, rapporto__in=WIKIDATA).order_by("pk")
                .values_list("pk", "entita_id", "oggetto_id", "rapporto", "archivio")):
            tipo, soggetto = WIKIDATA[rapporto]
            a, b = (e, o) if soggetto else (o, e)
            yield Relazione(self.canonica(a), self.canonica(b), tipo, pk, archivio)

    def date(self) -> dict[int, regole.Date]:
        """Le date di vita che valgono, nell'ordine degli archivi (REQ-ARR-35)."""
        from apps.prosopography.gerarchia import date_di_vita
        return {pk: regole.Date(*(regole.intervallo((da, a) for _x, _t, da, a in per_tipo.get(t, []))
                                  for t in ("nascita", "morte")))
                for pk, per_tipo in date_di_vita(self.canonica).items()}


def _nomi(ids) -> dict[int, str]:
    return dict(Entity.objects.filter(pk__in=set(ids)).values_list("pk", "label"))


def _collegate(ids, nomi: dict[int, str]) -> list[dict]:
    """Le schede da aprire dalla revisione."""
    return [{"scheda": i, "etichetta": nomi.get(i, str(i))} for i in ids]


def _prove(relazioni: list[Relazione]) -> dict:
    """Da dove vengono le relazioni: i passi da aprire nel lettore e i dati degli archivi esterni."""
    fattoidi = sorted(r.pk for r in relazioni if r.dal_passo)
    out: dict = {"fattoidi": fattoidi}
    passi = {pk: (v, d, titolo) for pk, v, d, titolo in Factoid.objects.filter(pk__in=fattoidi[:5]).values_list(
        "pk", "segment__document__version_id", "segment__document_id", "segment__document__title")}
    if passi:
        out["passi"] = [{"versione": v, "documento": d, "titolo": shorten(titolo, 80, placeholder="…")}
                        for v, d, titolo in dict.fromkeys(passi[pk] for pk in fattoidi[:5] if pk in passi)]
    esterni = sorted({ARCHIVI.get(r.archivio, r.archivio) for r in relazioni if not r.dal_passo})
    if esterni:
        out["archivi"] = esterni
    return out


def _tipi() -> dict[str, dict]:
    return {t["code"]: t for t in formule.carica()["tipi"]}


# ------------------------------------------------------------------------------------------------- relazioni
def con_se_stesse(lettura: Lettura) -> Iterator[Finding]:
    for r in lettura.relazioni:
        if r.a == r.b and r.dal_passo:
            yield Finding(rule="relazione_con_se_stessa", level=BASE, target=r.oggetto,
                          message=f"Relazione «{r.tipo}» di un'entità con se stessa (entità {r.a})",
                          evidence={"fattoide": r.pk, "entita": r.a, "tipo": r.tipo})


def tipi_sbagliati(lettura: Lettura) -> Iterator[Finding]:
    """Il vocabolario dice che cosa lega ogni tipo; un gruppo o un'istituzione può stare al posto di una persona."""
    tipi = _tipi()
    # si leggono le sole schede che non sono persone: sono poche, e bastano a riconoscere chi è fuori posto
    altre = dict(Entity.objects.exclude(kind=Entity.Kind.PERSON).values_list("pk", "kind"))
    trovate = []
    for r in lettura.relazioni:
        t = tipi.get(r.tipo)
        if t is None or not r.dal_passo:
            continue
        sogg, ogg = altre.get(r.a, Entity.Kind.PERSON), altre.get(r.b, Entity.Kind.PERSON)
        ammessi = (Entity.Kind.PLACE,) if t["oggetto"] == "luogo" else PERSONE
        if sogg not in PERSONE or ogg not in ammessi:
            trovate.append((r, sogg, ogg))
    nomi = _nomi(x for r, *_ in trovate for x in (r.a, r.b))
    for r, sogg, ogg in trovate:
        sbagliata, tipo = (r.a, sogg) if sogg not in PERSONE else (r.b, ogg)
        attesa = "una persona" if sbagliata == r.a or tipi[r.tipo]["oggetto"] == "persona" else "un luogo"
        yield Finding(rule="relazione_tra_tipi_sbagliati", level=BASE, target=r.oggetto,
                      message=f"«{nomi[r.a]}» {tipi[r.tipo]['label']} «{nomi[r.b]}»: ci vuole {attesa}, ma "
                              f"«{nomi[sbagliata]}» è registrata come {Entity.Kind(tipo).label}",
                      evidence={"tipo": r.tipo, "collegate": _collegate((r.a, r.b), nomi), **_prove([r])})


def in_cerchio(lettura: Lettura) -> Iterator[Finding]:
    filiazioni: dict[tuple[int, int], list[Relazione]] = defaultdict(list)
    for r in lettura.relazioni:
        if r.tipo == FILIAZIONE and r.a != r.b:
            filiazioni[r.a, r.b].append(r)
    for a, b in sorted(filiazioni):
        if a < b and (b, a) in filiazioni:
            nomi = _nomi((a, b))
            yield Finding(rule="parentela_circolare", level=BASE, target=f"entita-{a}-{b}",
                          message=f"«{nomi[a]}» e «{nomi[b]}» risultano ciascuna figlia dell'altra",
                          evidence=_prove(filiazioni[a, b] + filiazioni[b, a]))
    for cerchio in regole.cicli(filiazioni):
        nomi = _nomi(cerchio)
        passi = [r for a, b in zip(cerchio, cerchio[1:] + cerchio[:1]) for r in filiazioni[a, b]]
        yield Finding(rule="genealogia_in_cerchio", level=BASE, target=", ".join(f"entita-{x}" for x in cerchio),
                      message=f"Genealogia in cerchio tra {len(cerchio)} persone, ognuna figlia della successiva: "
                              + " → ".join(f"«{nomi[x]}»" for x in [*cerchio, cerchio[0]]),
                      evidence={"collegate": _collegate(cerchio, nomi), **_prove(passi)})


def tipi_incompatibili(lettura: Lettura) -> Iterator[Finding]:
    coppie: dict[tuple[int, int], set[str]] = defaultdict(set)
    in_gioco = frozenset().union(*regole.INCOMPATIBILI)
    for r in lettura.relazioni:
        if r.tipo in in_gioco and r.a != r.b:
            coppie[min(r.a, r.b), max(r.a, r.b)].add(r.tipo)
    trovate = {k: v for k, tipi in coppie.items() if (v := regole.incompatibili(tipi))}
    if not trovate:
        return
    per_coppia: dict[tuple[int, int], list[Relazione]] = defaultdict(list)
    for r in lettura.relazioni:
        k = (min(r.a, r.b), max(r.a, r.b))
        if k in trovate:
            per_coppia[k].append(r)
    vocabolario, nomi = _tipi(), _nomi(x for k in trovate for x in k)
    for (a, b), contrasti in sorted(trovate.items()):
        tipi = sorted({t for c in contrasti for t in c})
        yield Finding(rule="relazioni_incompatibili", level=BASE, target=f"entita-{a}, entita-{b}",
                      message=f"Tra «{nomi[a]}» e «{nomi[b]}» relazioni che si escludono: "
                              + ", ".join(f"«{vocabolario[t]['label']}»" for t in tipi),
                      evidence={"tipi": tipi, **_prove([r for r in per_coppia[a, b] if r.tipo in tipi])})


def genitori(lettura: Lettura) -> Iterator[Finding]:
    """Più genitori di quanti una persona ne abbia, o due che non risultano padre e madre.

    «Filius» introduce quasi sempre il padre: due genitori diversi vogliono dire due omonimi in una scheda, o lo
    stesso padre in due schede. Il genere non si deduce dal nome: due genitori sposati tra loro, o che un archivio dice
    padre e madre, vanno bene; altrimenti si chiede di guardare, con gravità bassa."""
    figli: dict[int, dict[int, list[Relazione]]] = defaultdict(lambda: defaultdict(list))
    sposi: set[frozenset[int]] = set()
    for r in lettura.relazioni:
        if r.tipo == FILIAZIONE and r.a != r.b:
            figli[r.a][r.b].append(r)
        elif r.tipo in MATRIMONIO:
            sposi.add(frozenset((r.a, r.b)))
    figli = {f: g for f, g in figli.items() if len(g) > 1}
    if not figli:
        return
    ruoli: dict[int, dict[int, str]] = defaultdict(dict)
    for e, o, rapporto in DatoEsterno.objects.filter(
            tipo=DatoEsterno.Tipo.PARENTELA, oggetto__isnull=False, rapporto__in=("padre", "madre")).exclude(
            stato=DatoEsterno.Stato.RIFIUTATO).values_list("entita_id", "oggetto_id", "rapporto"):
        if (f := lettura.canonica(e)) in figli:
            ruoli[f][lettura.canonica(o)] = rapporto
    nomi = _nomi({*figli, *(g for gg in figli.values() for g in gg)})
    for f, per_genitore in sorted(figli.items()):
        gg = sorted(per_genitore)
        if len(gg) == 2 and (frozenset(gg) in sposi or {ruoli[f].get(g) for g in gg} == {"padre", "madre"}):
            continue
        uguali = any(regole.forse_lo_stesso(nomi[x], nomi[y]) for i, x in enumerate(gg) for y in gg[i + 1:])
        yield Finding(rule="genitori_in_eccesso", level=BASE, target=f"entita-{f}",
                      severity="media" if len(gg) > 2 else "",
                      message=f"«{nomi[f]}» risulta figlio o figlia di {len(gg)} persone: "
                              + ", ".join(f"«{nomi[g]}»" for g in gg)
                              + (". Forse è lo stesso genitore in più schede" if uguali else
                                 ". Forse la scheda riunisce più omonimi"
                                 + (", se non sono padre e madre" if len(gg) == 2 else "")),
                      evidence={"forse_stesso_genitore": uguali, "collegate": _collegate(gg, nomi),
                                **_prove([r for g in gg for r in per_genitore[g]])})


# ----------------------------------------------------------------------------------------------------- tempo
def vite(lettura: Lettura) -> Iterator[Finding]:
    date = lettura.date()
    impossibili = {pk: motivo for pk, d in date.items() if (motivo := regole.vita_impossibile(d))}
    nomi = _nomi(impossibili)
    for pk, motivo in sorted(impossibili.items()):
        yield Finding(rule="date_di_vita_impossibili", level=BASE, target=f"entita-{pk}",
                      message=f"Le date di «{nomi[pk]}» negli archivi esterni non stanno insieme: {motivo}",
                      evidence={"nascita": date[pk].nascita, "morte": date[pk].morte})
    # chi ha già date impossibili non prova nulla sui suoi parenti
    viste: dict[tuple[str, int, int], tuple[Relazione, str]] = {}
    for r in lettura.relazioni:
        if r.a == r.b or r.a in impossibili or r.b in impossibili or r.a not in date or r.b not in date:
            continue
        if motivo := regole.eta_incompatibili(r.tipo, date[r.a], date[r.b]):
            viste.setdefault((r.tipo, r.a, r.b), (r, motivo))        # la stessa relazione da più passi: una volta
    vocabolario, nomi = _tipi(), _nomi(x for r, _m in viste.values() for x in (r.a, r.b))
    for r, motivo in viste.values():
        yield Finding(rule="eta_incompatibili", level=BASE, target=r.oggetto,
                      message=f"«{nomi[r.a]}» {vocabolario[r.tipo]['label']} «{nomi[r.b]}», ma le date di vita lo escludono: {motivo}",
                      evidence={"tipo": r.tipo, "collegate": _collegate((r.a, r.b), nomi), **_prove([r])})


# ---------------------------------------------------------------------------------------------------- luoghi
def luoghi(lettura: Lettura) -> Iterator[Finding]:
    """Coordinate che il nome stesso, o i luoghi citati nelle stesse frasi, smentiscono."""
    punti, nomi = {}, {}
    for pk, nome, lat, lon in (Entity.objects.filter(kind=Entity.Kind.PLACE, merged_into__isnull=True,
                                                     latitude__isnull=False, longitude__isnull=False)
                               .values_list("pk", "label", "latitude", "longitude")):
        punti[pk], nomi[pk] = (lat, lon), nome
    per_nome: dict[str, list[int]] = defaultdict(list)
    for pk, nome in nomi.items():
        per_nome[regole.senza_note(nome)].append(pk)

    def frasi() -> Iterator[set[int]]:
        righe = (Mention.objects.filter(segment__document__version_id__in=lettura.in_uso, entity__kind=Entity.Kind.PLACE)
                 .nelle_reti().order_by("segment_id").values_list("segment_id", "entity_id").iterator(chunk_size=5000))
        for _s, gruppo in groupby(righe, key=lambda x: x[0]):
            yield {c for _s, e in gruppo if (c := lettura.canonica(e)) in punti}

    zone = regole.zone(frasi(), punti)
    for pk in sorted(punti):
        p, accanto, km, perche = punti[pk], [], 0.0, ""
        indicati = [x for x in per_nome.get(regole.luogo_nel_nome(nomi[pk]), ()) if x != pk]
        if indicati:
            vicino = min(indicati, key=lambda x: regole.distanza_km(p, punti[x]))
            km = regole.distanza_km(p, punti[vicino])
            if km > regole.LONTANO_KM:
                accanto, perche = [vicino], f"a {km:.0f} km da «{nomi[vicino]}», che il suo nome indica"
        zona = zone.get(pk)
        if not perche and zona is not None and zona.raccolta and (km := zona.distanza(p)) > regole.LONTANO_KM:
            accanto = sorted(zona.luoghi)
            perche = (f"a {km:.0f} km dai luoghi citati negli stessi passi, tutti vicini tra loro ("
                      + ", ".join(f"«{nomi[x]}»" for x in accanto) + ")")
        if perche:
            yield Finding(rule="luogo_fuori_posto", level=BASE, target=f"entita-{pk}",
                          message=f"«{nomi[pk]}» ha coordinate {perche}: forse è identificato con un altro luogo",
                          evidence={"coordinate": list(p), "distanza_km": round(km), "collegate": _collegate(accanto, nomi)})


CONTROLLI = (con_se_stesse, tipi_sbagliati, in_cerchio, tipi_incompatibili, genitori, vite, luoghi)


def incoerenze() -> Iterator[Finding]:
    """Tutte le regole, una alla volta."""
    lettura = Lettura()
    for controllo in CONTROLLI:
        yield from controllo(lettura)
