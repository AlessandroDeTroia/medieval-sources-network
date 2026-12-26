"""Proposte verso Textor (REQ-CON-11) e lettura del loro stato (REQ-CON-13).

Che cosa si può proporre, sempre dopo la decisione di un amministratore del portale e mai il testo della fonte
(REQ-CON-04):

- ``citazione``: una proposta di marcatura su un passo, accettata (REQ-MOD-13);
- ``menzione``: un nome non marcato trovato da un modulo (inferenza) e convalidato;
- ``data``: una data scritta nel testo e accettata (REQ-ARR-32);
- ``unione``: due voci dello ``standOff`` della stessa edizione ricondotte a una sola scheda (REQ-MOD-10);
- ``wikidata``: una scheda identificata con un elemento di Wikidata che lo ``standOff`` dell'edizione non riporta;
- ``marcatura``: un nome che l'edizione marca, ricondotto a un'altra scheda o da non marcare;
- ``voce``: una voce dell'indice unita a un'altra in Revisione, o un nome senza voce che ne ha trovata una;
- ``tipo``: una voce del tipo sbagliato;
- ``relazione``: una relazione marcata dall'edizione, corretta o rifiutata (REQ-ARR-17);
- ``anomalia``: una segnalazione dei controlli, rivista, su una data, una marcatura o un difetto del file.

Le ultime cinque vengono dalle correzioni per i curatori (``apps.sources.correzioni``, REQ-ARR-06) e sono sempre
suggerimenti: ci entra ciò che le prime cinque non propongono già.

Le prime due diventano una voce ``markup`` (lo stesso testo dentro ``persName``, ``placeName`` od ``orgName`` con
``@ref`` allo ``standOff``) se la scheda viene dallo ``standOff`` di quell'edizione e il nome sta in un solo nodo di
testo del TEI; altrimenti, come le altre, una voce ``suggestion`` con la nota e le prove. Ogni cosa si propone una
volta per edizione: ciò che è già in un invio non torna tra le candidate.

L'amministratore sceglie che cosa inviare (tutto, i filtri, una parte, una voce), vede l'anteprima della richiesta
esatta per ogni edizione e conferma: l'invio parte solo se la richiesta è ancora quella dell'anteprima. L'identificativo
di ogni proposta dipende dall'edizione e dalle voci, così un nuovo invio della stessa proposta non la duplica.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import timedelta
from functools import lru_cache
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.utils import timezone
from lxml import etree

from apps.factoids.models import Conflitto, Mention, PropostaMenzione, Provenance, ReviewStatus
from apps.prosopography.models import Entity, ExternalId, Proposta
from apps.prosopography.vista import Vista
from rfm import textor_passi as tp
from rfm.correzioni import Correzione

from . import chiavi, correzioni, textor_proposte
from .models import DataNelTesto, Edizione, InvioTextor, Segment, SourceVersion, VoceTextor
from .non_marcate import _canoniche
from .versioni import versioni_in_uso
from rfm.errori import DatiNonValidi, ErrorePubblico

log = logging.getLogger(__name__)

ORIGINI = {
    "citazione": "marcature proposte e accettate",
    "menzione": "nomi non marcati, convalidati",
    "data": "date nel testo accettate",
    "unione": "unioni di schede dell'edizione",
    "wikidata": "identificazioni Wikidata",
    "marcatura": "nomi marcati da correggere o da togliere",
    "voce": "voci dell'indice unite o ritrovate in Revisione",
    "tipo": "voci del tipo sbagliato",
    "relazione": "relazioni marcate, da correggere",
    "anomalia": "segnalazioni dei controlli",
}
#: le origini che vengono dalle correzioni per i curatori (REQ-ARR-06)
DALLE_CORREZIONI = frozenset({"marcatura", "voce", "tipo", "relazione", "anomalia"})
#: come comincia la nota di un suggerimento, per tipo di correzione
TITOLI = {
    "marcatura": "Marcatura da correggere", "togliere": "Marcatura da togliere", "unione": "Voci dell'indice da unire",
    "identificazione": "Nome da ricondurre a una voce dell'indice", "tipo": "Voce del tipo sbagliato",
    "relazione": "Relazione da rivedere", "segnalazione": "Da controllare",
}
#: voci al più in una richiesta: oltre, la proposta per un'edizione si divide in più richieste
VOCI_PER_RICHIESTA = 100
#: voci al più in un invio confermato
MASSIMO_INVIO = 1000
#: unità controllate al più sul TEI che Textor espone con DTS, per anteprima
MASSIMO_DTS = 30
#: esiti dopo i quali una voce non cambia più
ESITI_FINALI = frozenset({"applied", "rejected", "duplicate", "already_applied", "already_present"})
_WD = re.compile(r"(Q\d+)$")


class Escluso(DatiNonValidi):
    """Una candidata che non si può inviare, con il perché."""


class ErroreTextor(ErrorePubblico, RuntimeError):
    """Textor ha risposto con un errore: il messaggio dice quale."""


class Cambiata(ErrorePubblico, RuntimeError):
    """La richiesta non è più quella dell'anteprima confermata."""


def _nota_generale() -> str:
    nome = settings.MSN_PROJECT.get("name", "Medieval Sources Network")
    return (f"Proposte da {nome}: ogni voce è stata decisa da un amministratore del portale. Il testo della fonte "
            "non si corregge: si propongono marcature, date, identificazioni e correzioni della marcatura e "
            "dell'indice, con le prove.")


# ------------------------------------------------------------------ candidate
@dataclass
class Candidato:
    origine: str
    origine_id: int
    edizione: str                      # codice Textor; vuoto se la fonte non è legata al catalogo
    versione: SourceVersion
    descrizione: str
    m: Mention | None = None           # il passo a cui si aggancia la voce, se già noto
    dati: dict = field(default_factory=dict)
    cerca: tuple | None = None         # (schede, versione): il passo si cerca solo quando serve (_ancora)
    _cercato: bool = field(default=False, repr=False)

    @property
    def menzione(self) -> Mention | None:
        if self.m is None and self.cerca and not self._cercato:
            self._cercato = True
            self.m = _ancora(*self.cerca)
        return self.m

    @property
    def dove(self) -> tuple[Segment, int, int] | None:
        """Il passo e il tratto a cui la voce si riferisce; il tratto è vuoto se riguarda tutto il passo."""
        if self.menzione:
            return self.menzione.segment, self.menzione.start, self.menzione.end
        if d := self.dati.get("data"):
            return d.segmento, d.start, d.end
        if (d := self.dati.get("decisione")) and (seg := d.segmento or self._del_documento(d.documento)):
            return seg, *(d.tratto or (0, 0))
        return None

    def _del_documento(self, pk: int | None) -> Segment | None:
        """Il primo passo di un documento, per ciò che lo riguarda tutto."""
        if pk is not None and "primo_passo" not in self.dati:
            self.dati["primo_passo"] = (Segment.objects.filter(document=pk).exclude(riferimento={}).order_by("index").first()
                                        or Segment.objects.filter(document=pk).order_by("index").first())
        return self.dati.get("primo_passo")

    @property
    def chiave(self) -> str:
        return f"{self.origine}:{self.origine_id}@{self.edizione}"

    @property
    def fonte(self):
        return self.versione.source


@lru_cache(maxsize=4)
def _radice(percorso: str, impronta: str):
    """L'originale letto una volta (l'impronta cambia con il file)."""
    return etree.parse(percorso).getroot()


class Contesto:
    """Le versioni Textor in uso, le loro edizioni nel catalogo e ciò che è già stato inviato.

    Le corrispondenze che servono per ogni voce dello standOff (schede unite, identificativi dello standOff e di
    Wikidata) si leggono una volta sola, alla prima richiesta, e poi si consultano in memoria: con centinaia di
    edizioni una lettura per voce voleva dire centinaia di migliaia di letture a ogni apertura della pagina."""

    def __init__(self):
        from . import opzioni
        self.versioni = [v for v in versioni_in_uso() if v.source.connector == "textor"]
        fonti = [v.source_id for v in self.versioni]
        self.edizioni = dict(Edizione.objects.filter(portale="textor", fonte_id__in=fonti).values_list("fonte_id", "codice"))
        self.gia = set(VoceTextor.objects.values_list("origine", "origine_id", "edizione"))
        self.vista = Vista.comune()
        self.connettore = opzioni.connettore("textor") if self.versioni else None
        self._membri: dict[int, set[int]] | None = None
        self._fonte: dict[int, list[tuple[int, str]]] | None = None
        self._per_slug: dict[str, list[tuple[int, str]]] | None = None
        self._wd: dict[int, list[tuple[int, str]]] | None = None
        self._alias: dict[int, frozenset[int]] = {}

    def edizione(self, v: SourceVersion) -> str:
        return self.edizioni.get(v.source_id, "")

    def radice(self, v: SourceVersion):
        percorso = Path(settings.SOURCE_STORE) / v.file_path
        return _radice(str(percorso), v.sha256)

    # ------------------------------------------------------------ corrispondenze, lette una volta
    def _carica_fonti(self) -> None:
        slugs = {v.source.slug for v in self.versioni}
        self._fonte, self._per_slug = defaultdict(list), defaultdict(list)
        for pk, eid, valore in (ExternalId.objects.filter(scheme="source").order_by("pk")
                                .values_list("pk", "entity_id", "value").iterator(chunk_size=5000)):
            slug = valore.split("#", 1)[0]
            if slug in slugs and "#" in valore:
                self._fonte[eid].append((pk, valore))
                self._per_slug[slug].append((eid, valore))
        for righe in self._per_slug.values():
            righe.sort(key=lambda r: r[1])

    def fonte_ids(self, entity_id: int) -> list[tuple[int, str]]:
        """Gli identificativi dello standOff (``slug#xml:id``) di questa scheda, senza le sue unite, per numero."""
        if self._fonte is None:
            self._carica_fonti()
        return self._fonte.get(entity_id, [])

    def standoff_di(self, slug: str) -> list[tuple[int, str]]:
        """Le voci dello standOff di una fonte: (scheda, ``slug#xml:id``), in ordine di identificativo."""
        if self._per_slug is None:
            self._carica_fonti()
        return self._per_slug.get(slug, [])

    def wikidata_ids(self, entity_id: int) -> list[tuple[int, str]]:
        if self._wd is None:
            self._wd = defaultdict(list)
            for pk, eid, valore in (ExternalId.objects.filter(scheme="wikidata", ignored=False).order_by("pk")
                                    .values_list("pk", "entity_id", "value")):
                self._wd[eid].append((pk, valore))
        return self._wd.get(entity_id, [])

    def alias(self, entity_id: int) -> frozenset[int]:
        """La scheda, quella a cui è ricondotta e tutte quelle ricondotte alla stessa (unioni del portale)."""
        if entity_id in self._alias:
            return self._alias[entity_id]
        if self._membri is None:
            self.vista.alias(set())                        # carica le unioni del portale una volta
            self._membri = defaultdict(set)
            for e in set(self.vista._padri or {}) | set(self.vista.unisci):
                self._membri[self.vista.canonico(e)].add(e)
        c = self.vista.canonico(entity_id)
        ids = frozenset(self._membri.get(c, set()) | {c, entity_id})
        for e in ids:
            if self.vista.canonico(e) == c:
                self._alias[e] = ids
        self._alias[entity_id] = ids
        return ids

    def standoff(self, entity_id: int, slug: str) -> list[str]:
        """Gli identificativi dello standOff dell'edizione che portano a questa scheda («Rug2»)."""
        prefisso = f"{slug}#"
        return sorted({v.split("#", 1)[1] for e in self.alias(entity_id) for _, v in self.fonte_ids(e)
                       if v.startswith(prefisso)})

    def wikidata(self, entity_id: int) -> list[str]:
        return sorted({m.group(1) for e in self.alias(entity_id) for _, v in self.wikidata_ids(e)
                       if (m := _WD.search(v.strip()))})

    def nuovo(self, origine: str, origine_id: int, edizione: str) -> bool:
        return (origine, origine_id, edizione) not in self.gia


def _ancora(ids, v: SourceVersion) -> Mention | None:
    """Il primo passo della versione in cui compare la scheda, per dire ai curatori dove guardare."""
    return (Mention.objects.filter(entity_id__in=ids, segment__document__version=v).exclude(segment__riferimento={})
            .select_related("segment", "entity").order_by("segment__index", "start").first())


def _wikidata_dello_standoff(ctx: Contesto, v: SourceVersion) -> dict[str, set[str]]:
    """Per ogni voce dello standOff, gli elementi di Wikidata che l'edizione riporta (letto dall'originale)."""
    chiave = f"textor-standoff-wikidata:{v.sha256}"
    dati = cache.get(chiave)
    if dati is None:
        try:
            entita = ctx.connettore._entities(ctx.radice(v), v.source.slug)
        except (OSError, etree.XMLSyntaxError):
            return {}
        dati = {eid.split("#", 1)[1]: sorted({m.group(1) for u in e.external_ids if (m := _WD.search(u))})
                for eid, e in entita.items()}
        cache.set(chiave, dati, 7 * 24 * 3600)
    return {k: set(x) for k, x in dati.items()}


def elenca(ctx: Contesto, origini=None, fonte: int | None = None) -> list[Candidato]:
    """Tutte le candidate non ancora inviate, nell'ordine delle origini e dei passi."""
    chieste = set(origini or ORIGINI)
    # un'unione può venire da una proposta: «voce» prende solo quelle che «unione» non propone già
    origini = chieste | ({"unione"} if "voce" in chieste else set())
    versioni = [v for v in ctx.versioni if fonte is None or v.source_id == fonte]
    per_id = {v.pk: v for v in versioni}
    out: list[Candidato] = []
    if not versioni:
        return out
    # ciò che è in conflitto con la fonte aggiornata resta sospeso finché non si decide che cosa vale (REQ-AGG-05)
    aperti = Conflitto.objects.filter(versione__in=versioni, stato=Conflitto.Stato.APERTO)
    date_sospese = {c.data_id for c in aperti if c.tipo == Conflitto.Tipo.DATA}
    tratti_sospesi = {(c.segmento_id, c.start, c.end) for c in aperti if c.tipo == Conflitto.Tipo.MENZIONE}
    if "citazione" in origini:
        qs = (PropostaMenzione.objects.filter(stato=PropostaMenzione.Stato.ACCETTATA,
                                              menzione_creata__segment__document__version__in=versioni)
              .exclude(menzione_creata__status=ReviewStatus.REJECTED)
              .select_related("menzione_creata__segment__document", "menzione_creata__entity").order_by("pk"))
        for pm in qs:
            m = pm.menzione_creata
            if (m.segment_id, m.start, m.end) in tratti_sospesi:
                continue
            v = per_id[m.segment.document.version_id]
            ed = ctx.edizione(v)
            if ctx.nuovo("citazione", pm.pk, ed):
                out.append(Candidato("citazione", pm.pk, ed, v, f"«{m.surface}» → {m.entity.label}", m,
                                     {"motivazione": pm.motivazione}))
    if "menzione" in origini:
        # «corretta»: la scheda a cui il modulo la riconduceva è stata divisa, e una persona ha detto a chi va (REQ-VAL-22)
        qs = (Mention.objects.filter(provenance=Provenance.INFERENCE, status__in=[ReviewStatus.VALIDATED, ReviewStatus.CORRECTED],
                                     segment__document__version__in=versioni)
              .select_related("segment__document", "entity").order_by("segment__document__version_id", "segment__index", "start"))
        for m in qs:
            if (m.segment_id, m.start, m.end) in tratti_sospesi:
                continue
            v = per_id[m.segment.document.version_id]
            ed = ctx.edizione(v)
            if ctx.nuovo("menzione", m.pk, ed):
                out.append(Candidato("menzione", m.pk, ed, v, f"«{m.surface}» → {m.entity.label}", m))
    if "data" in origini:
        qs = (DataNelTesto.objects.filter(stato=DataNelTesto.Stato.ACCETTATA, segmento__document__version__in=versioni)
              .select_related("segmento__document").order_by("pk"))
        for d in qs:
            if d.pk in date_sospese:
                continue
            v = per_id[d.segmento.document.version_id]
            ed = ctx.edizione(v)
            if ctx.nuovo("data", d.pk, ed):
                periodo = d.not_before.isoformat() if d.not_before == d.not_after else f"{d.not_before}–{d.not_after}"
                out.append(Candidato("data", d.pk, ed, v, f"«{d.testo}» = {periodo}", None, {"data": d}))
    if "unione" in origini:
        unioni = Proposta.objects.filter(stato=Proposta.Stato.ACCETTATA, tipo="unisci", bersaglio__isnull=False
                                         ).select_related("entita", "bersaglio").order_by("pk")
        for pr in unioni:
            if pr.bersaglio_id not in ctx.alias(pr.entita_id):         # accettata e poi annullata: non vale più
                continue
            for v in versioni:
                ed = ctx.edizione(v)
                if not ctx.nuovo("unione", pr.pk, ed):
                    continue
                prefisso = f"{v.source.slug}#"
                a = next((x for _, x in ctx.fonte_ids(pr.entita_id) if x.startswith(prefisso)), None)
                b = next((x for _, x in ctx.fonte_ids(pr.bersaglio_id) if x.startswith(prefisso)), None)
                if a and b and a != b:
                    out.append(Candidato("unione", pr.pk, ed, v, f"{pr.entita.label} = {pr.bersaglio.label}",
                                         dati={"proposta": pr, "a": a.split("#", 1)[1], "b": b.split("#", 1)[1]},
                                         cerca=(ctx.alias(pr.entita_id), v)))
    if "wikidata" in origini:
        trovate = []
        for v in versioni:
            ed = ctx.edizione(v)
            dello_standoff = None
            visti: set[int] = set()
            for eid, valore in ctx.standoff_di(v.source.slug):
                canonica = ctx.vista.canonico(eid)
                if canonica in visti:
                    continue
                visti.add(canonica)
                for e in sorted(ctx.alias(eid)):
                    for pk, w in ctx.wikidata_ids(e):
                        q = _WD.search(w.strip())
                        if not q or not ctx.nuovo("wikidata", pk, ed):
                            continue
                        if dello_standoff is None:
                            dello_standoff = _wikidata_dello_standoff(ctx, v)
                        xid = valore.split("#", 1)[1]
                        if q.group(1) in dello_standoff.get(xid, set()):
                            continue                       # l'edizione lo riporta già
                        trovate.append((pk, ed, v, canonica, xid, q.group(1), eid))
        schede = Entity.objects.in_bulk({t[3] for t in trovate})
        for pk, ed, v, canonica, xid, qid, eid in trovate:
            entita = schede[canonica]
            out.append(Candidato("wikidata", pk, ed, v, f"{entita.label} = {qid}",
                                 dati={"xid": xid, "qid": qid, "entita": entita}, cerca=(ctx.alias(eid), v)))
    if nuove := origini & DALLE_CORREZIONI:
        gia = {(c.origine, c.origine_id, c.edizione) for c in out}
        canon = _canoniche()
        for v in versioni:
            ed = ctx.edizione(v)
            for d in correzioni.decisioni(v, canon)[0]:
                origine, numero = d.chiavi[-1]
                if origine in nuove and not any((*k, ed) in gia or not ctx.nuovo(*k, ed) for k in d.chiavi):
                    out.append(Candidato(origine, numero, ed, v, _descrizione(d.correzione), dati={"decisione": d}))
    ordine = list(ORIGINI)
    return sorted((c for c in out if c.origine in chieste), key=lambda c: ordine.index(c.origine))


def _descrizione(x: Correzione) -> str:
    if x.tipo in ("marcatura", "togliere"):
        return f"«{x.parole}»: {x.proposta}"
    return f"{x.nell_edizione.rstrip('.')} → {x.proposta}"


def filtra(candidati: list[Candidato], testo: str = "") -> list[Candidato]:
    t = testo.strip().lower()
    return [c for c in candidati if not t or t in c.descrizione.lower() or t in c.fonte.title.lower() or t in c.edizione]


# ------------------------------------------------------------------ voci
def _passo(c: Candidato) -> tuple[dict, str]:
    """Il riferimento del passo della candidata e il «document» delle proposte («edizione/chiave del testo»)."""
    seg = c.dove[0] if c.dove else None
    if seg is None or not seg.riferimento.get("ref"):
        raise Escluso("il passo non ha ancora il riferimento DTS: aggiorna i riferimenti dei passi (avviso in alto)")
    return seg.riferimento, f"{c.edizione}/{seg.riferimento.get('testo', '')}"


def _frammento(ctx: Contesto, c: Candidato, rif: dict, start: int, end: int, superficie: str):
    try:
        return tp.frammento(ctx.connettore, ctx.radice(c.versione), rif, start, end, superficie)
    except tp.PassoNonTrovato as exc:
        raise Escluso(exc.messaggio) from exc
    except OSError as exc:
        log.warning("originale di %s non leggibile: %s", c.versione, exc)
        raise Escluso("l'originale della versione non si legge") from exc


def _motivo(testo: str | None) -> str:
    """La motivazione dopo i due punti, chiusa da un punto se non ne ha uno; senza, solo il punto."""
    t = (testo or "").strip()[:300]
    return f": {t}" + ("" if t[-1:] in ".!?»)" else ".") if t else "."


def costruisci(ctx: Contesto, c: Candidato) -> tuple[dict, dict]:
    """La voce da inviare e, a parte, ciò che serve a controllarla (frammento, primo testo). Escluso se non si può."""
    if not c.edizione:
        raise Escluso("la fonte non è legata a un'edizione del catalogo di Textor: non si sa a quale edizione proporre")
    extra: dict = {}
    if c.origine in ("citazione", "menzione"):
        m = c.menzione
        rif, documento = _passo(c)
        entita = m.entity
        ids = ctx.standoff(m.entity_id, c.fonte.slug)
        origine = (f"Nome non marcato trovato da {m.resp} e convalidato nel portale." if c.origine == "menzione" else
                   "Marcatura proposta nel portale e accettata da un amministratore"
                   + _motivo(c.dati.get("motivazione")))
        base = {"document": documento, "ref": rif["ref"]}
        try:
            fr = _frammento(ctx, c, rif, m.start, m.end, m.surface)
        except tp.NonMarcabile as exc:
            if exc.gia_marcato and c.origine == "menzione":
                raise Escluso("il nome è già marcato nell'edizione") from exc
            wd = ctx.wikidata(m.entity_id)
            nota = (f"«{m.surface}» nomina {entita.label}" + (f" (Wikidata {', '.join(wd)})" if wd else "")
                    + (f", #{ids[0]} dello standOff" if len(ids) == 1 else "") + f". {origine} Non si propone come "
                    f"marcatura perché {exc.messaggio}.")
            return {"type": "suggestion", **base, "note": nota}, extra
        extra = {"frammento": fr}
        if len(ids) == 1 and entita.kind in tp.ELEMENTO:
            return {"type": "markup", **base, "find": fr.find, "replace": tp.marcatura(fr.find, entita.kind, ids[0]),
                    "occurrence": fr.occurrence, "note": origine}, extra
        wd = ctx.wikidata(m.entity_id)
        perche = ("la scheda corrisponde a più voci dello standOff: " + ", ".join(f"#{x}" for x in ids) if ids else
                  "la scheda non è nello standOff dell'edizione")
        nota = (f"«{m.surface}» nomina {entita.label} ({tp.ELEMENTO.get(entita.kind, entita.kind)})"
                + (f", Wikidata {', '.join(wd)}" if wd else "") + f". {origine} Si suggerisce e non si marca perché {perche}.")
        return {"type": "suggestion", **base, "find": fr.find, "occurrence": fr.occurrence, "note": nota}, extra
    if c.origine == "data":
        d: DataNelTesto = c.dati["data"]
        rif, documento = _passo(c)
        voce = {"type": "suggestion", "document": documento, "ref": rif["ref"]}
        try:
            fr = _frammento(ctx, c, rif, d.start, d.end, d.testo)
            voce.update(find=fr.find, occurrence=fr.occurrence)
            extra = {"frammento": fr}
        except tp.NonMarcabile:
            pass
        periodo = d.not_before.isoformat() if d.not_before == d.not_after else f"{d.not_before} – {d.not_after}"
        certezza = {"high": "alta", "medium": "media", "low": "bassa"}.get(d.certezza, d.certezza)
        prove = []
        ind = (d.evidenza or {}).get("indizione")
        if ind:
            prove.append(f"indizione citata {ind.get('citata')}, attesa {ind.get('attesa')} ({ind.get('stile')}): "
                         f"{'concorda' if ind.get('concorda') else 'non concorda'}")
        anno = (d.evidenza or {}).get("stile_anno") or {}
        if anno.get("esito") in ("convertita", "intervallo"):
            prove.append(f"anno scritto {anno['anno_scritto']}, ricondotto allo stile moderno (stili possibili: "
                         + ", ".join(sorted({s for p in anno["possibili"] for s in p["stili"]})) + ")")
        voce["note"] = (f"Data scritta nel testo: «{d.testo}» = {periodo} (precisione: {d.precisione}, certezza {certezza}"
                        + (f", {d.metodo}" if d.metodo else "") + ")" + (f"; {'; '.join(prove)}" if prove else "")
                        + f". Trovata da {d.resp}{', corretta' if (d.evidenza or {}).get('proposta') else ''} e accettata nel portale"
                        + _motivo(d.motivazione)
                        + " Si suggerisce di marcarla con date/@when o @notBefore/@notAfter.")
        return voce, extra
    if c.origine in DALLE_CORREZIONI:
        return _suggerimento(ctx, c), extra
    m = c.menzione
    if m is None:
        raise Escluso("la scheda non compare in nessun passo con riferimento di questa versione")
    rif, documento = _passo(c)
    voce = {"type": "suggestion", "document": documento, "ref": rif["ref"]}
    if c.origine == "unione":
        pr: Proposta = c.dati["proposta"]
        voce["note"] = (f"Nello standOff, #{c.dati['a']} ({pr.entita.label}) e #{c.dati['b']} ({pr.bersaglio.label}) "
                        f"indicano la stessa scheda secondo una decisione del portale"
                        + _motivo(pr.motivazione)
                        + f" Il passo è un esempio in cui compare «{m.surface}».")
    else:
        q = c.dati["qid"]
        voce["note"] = (f"#{c.dati['xid']} ({c.dati['entita'].label}) corrisponde all'elemento di Wikidata {q} "
                        f"(https://www.wikidata.org/wiki/{q}), che lo standOff dell'edizione non riporta. "
                        f"Il passo è un esempio in cui compare «{m.surface}».")
    return voce, extra


def _suggerimento(ctx: Contesto, c: Candidato) -> dict:
    """Una correzione per i curatori come suggerimento: che cosa dice l'edizione, che cosa si propone e perché. Sempre
    una nota, mai una sostituzione: le parole sono già dentro un elemento dell'edizione, o la correzione riguarda
    l'indice e non il passo."""
    d = c.dati["decisione"]
    x: Correzione = d.correzione
    if c.dove is None:
        raise Escluso("riguarda l'edizione intera, non un passo; si manda ai curatori con il file delle correzioni, "
                      "da Fonti e corpus")
    rif, documento = _passo(c)
    sul_passo = x.tipo in ("marcatura", "togliere")
    if sul_passo:                                # le parole devono essere ancora quelle dell'originale
        try:
            _frammento(ctx, c, rif, *d.tratto, x.parole)
        except tp.NonMarcabile:
            pass
    volta = f" ({x.occorrenza}ª volta nel passo)" if sul_passo and (x.occorrenza or 1) > 1 else ""
    nota = (f"{TITOLI[x.tipo]}" + (f": «{x.parole}»{volta}" if sul_passo else "")
            + f". Nell'edizione: {_corto(x.nell_edizione)}. Proposta: {_corto(x.proposta)}. "
            + f"{x.origine[:1].upper()}{x.origine[1:]}" + _motivo(x.motivo))
    if d.documento is not None:
        nota += " Riguarda tutto il documento: il passo è il primo."
    elif x.parole and x.tipo not in ("marcatura", "togliere", "relazione"):
        nota += f" Il passo è un esempio in cui compare «{x.parole}»."
    return {"type": "suggestion", "document": documento, "ref": rif["ref"], "note": nota}


def _corto(testo: str, massimo: int = 600) -> str:
    t = testo.strip().rstrip(".")
    return t if len(t) <= massimo else t[:massimo].rsplit(" ", 1)[0] + "…"


# ------------------------------------------------------------------ anteprima e invio
def _id_stabile(edizione: str, chiavi_: list[str]) -> str:
    h = hashlib.sha256((edizione + "\n" + "\n".join(sorted(chiavi_))).encode()).hexdigest()[:20]
    return f"msn-{h}"


@dataclass
class Richiesta:
    edizione: str
    corpo: dict
    candidati: list[Candidato]
    controlli: list[dict]


def prepara(ctx: Contesto, scelti: list[Candidato]) -> tuple[list[Richiesta], list[tuple[Candidato, str]]]:
    """Le richieste esatte, per edizione (al più VOCI_PER_RICHIESTA voci ciascuna), e le candidate escluse."""
    per_ed: dict[str, list[tuple[Candidato, dict, dict]]] = {}
    escluse: list[tuple[Candidato, str]] = []
    for c in scelti:
        try:
            voce, extra = costruisci(ctx, c)
        except Escluso as exc:
            escluse.append((c, exc.messaggio))
            continue
        per_ed.setdefault(c.edizione, []).append((c, voce, extra))
    richieste = []
    for ed in sorted(per_ed):
        righe = per_ed[ed]
        for i in range(0, len(righe), VOCI_PER_RICHIESTA):
            pezzo = righe[i:i + VOCI_PER_RICHIESTA]
            chiavi_ = [c.chiave for c, _, _ in pezzo]
            corpo = {"edition": ed, "id": _id_stabile(ed, chiavi_), "note": _nota_generale(),
                     "items": [v for _, v, _ in pezzo]}
            controlli = [{"chiave": c.chiave, **({"primo_testo": x["frammento"].primo_testo} if "frammento" in x else {}),
                          **({"unita": x["frammento"].unita} if "frammento" in x else {})} for c, _, x in pezzo]
            richieste.append(Richiesta(ed, corpo, [c for c, _, _ in pezzo], controlli))
    return richieste, escluse


def impronta(richieste: list[Richiesta]) -> str:
    """Ciò che l'amministratore conferma: le richieste esatte. Se cambiano, l'invio si ferma."""
    return hashlib.sha256(json.dumps([r.corpo for r in richieste], sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:32]


def _dts(edizione: str, ref: str) -> str | None:
    """Il TEI dell'unità come lo espone Textor con DTS (lettura pubblica, senza chiave); None se non risponde."""
    url = f"{settings.MSN_TEXTOR_DTS}?" + urllib.parse.urlencode({"route": "document", "resource": edizione, "ref": ref})
    req = urllib.request.Request(url, headers={"User-Agent": textor_proposte.AGENTE, "Accept": "application/tei+xml"})
    try:
        with urllib.request.urlopen(req, timeout=12) as r:
            return r.read().decode("utf-8", "replace") if r.status == 200 else None
    except (OSError, ValueError):
        return None


def controlla_su_dts(richieste: list[Richiesta]) -> dict[str, dict]:
    """Per le marcature del primo testo dell'edizione (l'unico che DTS espone), il testo da sostituire si cerca nel TEI
    dell'unità che Textor pubblica: se vi compare un numero diverso di volte, l'edizione su Textor è cambiata dopo
    l'importazione e la voce non si invia. Al più MASSIMO_DTS unità per anteprima."""
    da_vedere: dict[tuple[str, str], list[tuple[str, dict, dict]]] = {}
    esiti: dict[str, dict] = {}
    for r in richieste:
        for voce, ctl in zip(r.corpo["items"], r.controlli):
            if voce["type"] != "markup":
                continue
            if not ctl.get("primo_testo"):
                esiti[ctl["chiave"]] = {"esito": "non verificabile", "perche": "DTS espone solo il primo testo dell'edizione"}
                continue
            da_vedere.setdefault((r.edizione, voce["ref"]), []).append((ctl["chiave"], voce, ctl))
    unita = list(da_vedere)[:MASSIMO_DTS]
    with ThreadPoolExecutor(max_workers=6) as pool:
        testi = dict(zip(unita, pool.map(lambda k: _dts(*k), unita)))
    for k, voci in da_vedere.items():
        tei = testi.get(k)
        for chiave_, voce, ctl in voci:
            if k not in testi:
                esiti[chiave_] = {"esito": "non verificato", "perche": f"oltre le prime {MASSIMO_DTS} unità"}
            elif tei is None:
                esiti[chiave_] = {"esito": "non verificabile", "perche": "Textor non ha risposto a DTS"}
            else:
                su_textor, qui = tp.conta_in(tei, voce["find"]), tp.conta_in(ctl.get("unita", ""), voce["find"])
                if su_textor == qui and su_textor >= voce["occurrence"]:
                    esiti[chiave_] = {"esito": "confermato", "perche": f"«{voce['find']}» compare {su_textor} volte nell'unità, come nella versione importata"}
                else:
                    esiti[chiave_] = {"esito": "diverso", "perche": f"«{voce['find']}» compare {su_textor} volte nell'unità su "
                                      f"Textor e {qui} nella versione importata: l'edizione è cambiata, va reimportata"}
    return esiti


def _chiave_anteprima(impronta_: str) -> str:
    return f"msn:textor:anteprima:{impronta_}"


def anteprima(ctx: Contesto, scelti: list[Candidato], dts: bool = True, controlli: dict | None = None) -> dict:
    """Che cosa partirebbe: le richieste esatte, le escluse con il perché e l'impronta da confermare. I controlli su
    DTS si conservano per mezz'ora con l'impronta: l'invio li riusa, così una risposta lenta o diversa di DTS tra
    l'anteprima e la conferma non cambia ciò che parte."""
    if len(scelti) > MASSIMO_INVIO:
        raise DatiNonValidi(f"al più {MASSIMO_INVIO} voci per invio: restringi la scelta")
    richieste, escluse = prepara(ctx, scelti)
    nuovi = controlli is None
    if nuovi:
        controlli = controlla_su_dts(richieste) if dts else {}
    diverse = {k for k, e in controlli.items() if e["esito"] == "diverso"}
    if diverse:                         # le voci che non tornano su Textor escono, e la richiesta si rifà senza
        richieste, altre = prepara(ctx, [c for c in scelti if c.chiave not in diverse])
        escluse = [(c, controlli[c.chiave]["perche"]) for c in scelti if c.chiave in diverse] + altre
    esito = {"richieste": richieste, "escluse": escluse, "controlli": controlli, "impronta": impronta(richieste)}
    if nuovi:
        cache.set(_chiave_anteprima(esito["impronta"]), controlli, 1800)
    return esito


def _esito_invio(codice: int | None, dati) -> tuple[str, str]:
    if codice is not None and 200 <= codice < 300:
        return InvioTextor.Stato.INVIATO, ""
    testo = textor_proposte._messaggio_di_textor(dati)
    if codice in (401, 403):
        chiave = "rifiutata" if codice == 401 else "non abilitata"
        return InvioTextor.Stato.RIFIUTATO, textor_proposte.SPIEGAZIONI[chiave] + (f" Textor: «{testo}»" if testo else "")
    if codice is not None and 400 <= codice < 500:
        return InvioTextor.Stato.RIFIUTATO, f"Textor non accetta la richiesta ({codice})" + (f": «{testo}»" if testo else ".")
    if codice is None:
        return InvioTextor.Stato.NON_INVIATO, textor_proposte.SPIEGAZIONI["irraggiungibile"]
    return InvioTextor.Stato.NON_INVIATO, f"Textor ha risposto con un errore ({codice}): si può riprovare." + (f" «{testo}»" if testo else "")


def _manda(invio: InvioTextor) -> InvioTextor:
    """Invia (o reinvia, con lo stesso identificativo) e registra la risposta."""
    try:
        codice, dati = textor_proposte.richiesta("POST", "proposals", corpo=invio.richiesta)
    except OSError:
        codice, dati = None, None
    invio.stato, invio.messaggio = _esito_invio(codice, dati)
    invio.codice_http, invio.risposta, invio.tentativi = codice, dati, invio.tentativi + 1
    if invio.stato == InvioTextor.Stato.INVIATO:
        invio.inviato_il = timezone.now()
        if isinstance(dati, dict):
            invio.id_textor = str(dati.get("id") or "")[:80]
    invio.save()
    if invio.stato == InvioTextor.Stato.INVIATO and dati is not None:
        aggiorna_voci(invio, dati)
    return invio


def invia(ctx: Contesto, scelti: list[Candidato], conferma: str, utente) -> list[InvioTextor]:
    """Invia ciò che l'amministratore ha visto nell'anteprima e confermato. Senza chiave non parte nulla."""
    if not chiavi.stato(textor_proposte.SERVIZIO)["configurata"]:
        raise textor_proposte.SenzaChiave("Nessuna chiave di Textor salvata: si inserisce in Moduli → textor.")
    esito = anteprima(ctx, scelti, controlli=cache.get(_chiave_anteprima(conferma)) if conferma else None)
    if not conferma or esito["impronta"] != conferma:
        raise Cambiata("la richiesta non è più quella dell'anteprima (è cambiato qualcosa nel frattempo): rivedila e conferma di nuovo")
    invii = []
    for r in esito["richieste"]:
        try:
            with transaction.atomic():
                invio = InvioTextor.objects.create(edizione=r.edizione, id_esterno=r.corpo["id"], richiesta=r.corpo,
                                                   inviato_da=utente)
                VoceTextor.objects.bulk_create([
                    VoceTextor(invio=invio, edizione=r.edizione, posizione=i, origine=c.origine, origine_id=c.origine_id,
                               tipo=v["type"], voce=v, descrizione=c.descrizione[:500])
                    for i, (c, v) in enumerate(zip(r.candidati, r.corpo["items"]))])
        except IntegrityError as exc:
            raise Cambiata("una delle voci è stata inviata nel frattempo: rivedi l'anteprima") from exc
        invii.append(_manda(invio))
    return invii


def riprova(invio: InvioTextor) -> InvioTextor:
    if invio.stato == InvioTextor.Stato.INVIATO:
        raise DatiNonValidi("questa proposta è già arrivata a Textor")
    return _manda(invio)


def annulla(invio: InvioTextor) -> int:
    """Toglie un invio che Textor non ha ricevuto: le sue voci tornano tra le candidate."""
    if invio.stato == InvioTextor.Stato.INVIATO:
        raise DatiNonValidi("questa proposta è già arrivata a Textor: non si annulla dal portale")
    n = invio.voci.count()
    invio.delete()
    return n


# ------------------------------------------------------------------ stato (REQ-CON-13)
def _proposte_nella_risposta(dati) -> list[dict]:
    """Le proposte di una risposta di Textor: l'elenco ``proposals`` di GET /proposals, o la proposta stessa nella
    risposta all'invio. Il formato non è documentato da Textor: è quello letto il 23 dicembre 2026 su dodici proposte
    vere (docs/connettore-textor.md)."""
    if not isinstance(dati, dict):
        return []
    elenco = dati["proposals"] if isinstance(dati.get("proposals"), list) else [dati]
    return [p for p in elenco if isinstance(p, dict) and p.get("external_id") and isinstance(p.get("items"), list)]


def _proposta(invio: InvioTextor, dati) -> dict | None:
    """Si riconosce solo dal nostro identificativo: i numeri di Textor sono di due serie, proposte e voci."""
    return next((p for p in _proposte_nella_risposta(dati) if p["external_id"] == invio.id_esterno), None)


def aggiorna_voci(invio: InvioTextor, dati) -> list[VoceTextor]:
    """Gli esiti della risposta di Textor sulle voci dell'invio; restituisce le voci che hanno cambiato esito."""
    proposta = _proposta(invio, dati)
    if proposta is None:
        return []
    righe = {x["index"]: x for x in proposta["items"] if isinstance(x, dict) and isinstance(x.get("index"), int)}
    adesso = timezone.now()
    cambiate = []
    for v in invio.voci.order_by("posizione"):
        riga = righe.get(v.posizione)                         # «index» conta da 0, come le voci della richiesta
        if riga is None:
            continue
        esito, nota = str(riga.get("status") or "").strip().lower()[:30], str(riga.get("note") or "")[:2000]
        if not esito or (esito == v.esito and (not nota or nota == v.nota_textor)):
            continue                                          # nulla di nuovo; una nota assente non cancella quella letta
        v.esito, v.nota_textor, v.esito_il = esito, nota, adesso
        v.save(update_fields=["esito", "nota_textor", "esito_il"])
        cambiate.append(v)
    return cambiate


def chiusa(invio: InvioTextor) -> bool:
    """I curatori hanno finito con la proposta (``status: closed``): anche una voce «accepted» non cambia più."""
    return isinstance(invio.risposta_stato, dict) and invio.risposta_stato.get("status") == "closed"


def leggi_stato(invii=None) -> dict:
    """Legge da Textor lo stato degli invii con voci ancora aperte: una richiesta ``?since=`` dal più vecchio, poi
    ``?ext=`` per quelli che la risposta non contiene. Dopo una voce applicata, l'edizione si reimporta (REQ-CON-08)."""
    aperti = list(invii if invii is not None else InvioTextor.objects.filter(stato=InvioTextor.Stato.INVIATO))
    aperti = [i for i in aperti if i.stato == InvioTextor.Stato.INVIATO and not chiusa(i)
              and i.voci.exclude(esito__in=ESITI_FINALI).exists()]
    esito = Counter()
    if not aperti:
        return {"letti": 0, "cambiate": 0, "applicate": 0, "reimportate": [], "non_trovati": 0}
    adesso = timezone.now()
    dal = min(i.inviato_il or i.creato_il for i in aperti).date() - timedelta(days=1)
    codice, dati = textor_proposte.richiesta("GET", "proposals", {"since": dal.isoformat()})
    if codice != 200:
        raise ErroreTextor(_esito_invio(codice, dati)[1] or f"Textor ha risposto {codice}")
    if not isinstance(dati, dict) or not isinstance(dati.get("proposals"), list):
        raise ErroreTextor("Textor ha risposto in un formato inatteso (manca l'elenco «proposals»): nessun esito è stato registrato")
    cambiate: list[VoceTextor] = []
    for invio in aperti:
        risposta = dati
        if _proposta(invio, dati) is None:
            c2, d2 = textor_proposte.richiesta("GET", "proposals", {"ext": invio.id_esterno})
            if c2 != 200 or _proposta(invio, d2) is None:
                esito["non_trovati"] += 1
                continue
            risposta = d2
        nuove = aggiorna_voci(invio, risposta)
        cambiate += nuove
        invio.stato_letto_il = adesso
        invio.risposta_stato = _proposta(invio, risposta)
        invio.save(update_fields=["stato_letto_il", "risposta_stato"])
        esito["letti"] += 1
    applicate = [v for v in cambiate if v.esito == VoceTextor.Esito.APPLIED]
    reimportate = sorted({v.edizione for v in applicate})
    for codice_ed in reimportate:
        _reimporta(codice_ed)
    decise = [v for v in cambiate if v.esito != VoceTextor.Esito.PENDING]
    if decise:
        _avvisa(decise)
    return {"letti": esito["letti"], "cambiate": len(cambiate), "applicate": len(applicate),
            "reimportate": reimportate, "non_trovati": esito["non_trovati"]}


def _reimporta(codice: str) -> None:
    """Una voce applicata cambia l'edizione: si scarica la nuova versione, dove la marcatura del curatore prende il
    posto della menzione inferita (REQ-CON-08). In coda, perché può essere lunga."""
    ed = Edizione.objects.filter(portale="textor", codice=codice).first()
    if ed is None:
        return
    from .tasks import importa_edizione_dal_portale
    try:
        importa_edizione_dal_portale.delay(ed.pk)
    except Exception as exc:  # noqa: BLE001 — coda non raggiungibile: lo farà l'aggiornamento notturno se seguita
        log.warning("reimportazione di %s non messa in coda: %s", codice, exc)


def _avvisa(decise: list[VoceTextor]) -> None:
    from apps.notifications.models import Notifica
    from apps.notifications.servizi import ad_amministratori
    conto = Counter(v.esito for v in decise)
    nomi = dict(VoceTextor.Esito.choices)
    testo = ", ".join(f"{n} {nomi.get(e, e)}" for e, n in conto.most_common())
    ad_amministratori(Notifica.Tipo.PROPOSTA, f"Textor: decise {len(decise)} voci delle proposte inviate",
                      testo=testo[:300], collegamento="/amministrazione?scheda=textor", esito=Notifica.Esito.INFO,
                      chiave=f"textor-stato:{timezone.localdate():%Y-%m-%d}:{len(decise)}")
