"""Relazioni già marcate dalla fonte (REQ-ARR-17), lette allo stesso modo per tutti i connettori.

TEI P5 (cap. 14) le scrive in ``relation``, con ``@active`` e ``@passive`` («active è genitore di passive») o
``@mutual``, e l'appartenenza di una persona a un gruppo in ``affiliation``. Qui ogni nome si riconduce al vocabolario
del portale (``config/relazioni.json``, sezione «fonte») e ogni relazione si aggancia a un passo, perché nel portale
un'asserzione ha sempre un passo: quello che la fonte indica (``@source`` o ``@corresp``), altrimenti il primo che cita le
due schede, altrimenti il primo che cita la prima o la seconda. Ciò che non si può importare non sparisce in silenzio:
diventa una segnalazione per i curatori.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field

from rfm import attribuzione, relazioni
from rfm.model import Corpus, Relation

NS = attribuzione.NS
XML_ID = attribuzione.XML_ID
EDITORIALE = "prov-editorial"
PROVENIENZE = ("prov-edition", EDITORIALE, "prov-tradition", "prov-normalization", "prov-inference", "prov-interpretation")


@dataclass
class Marcata:
    """Una relazione com'è scritta nella fonte, prima di ricondurla al portale."""
    nomi: list[str]                       # @name, @ref, @ana, @type: il primo che si riconosce vale
    attivi: list[str]
    passivi: list[str]
    reciproci: list[str]
    cert: str | None = None
    resp: str = ""
    provenienza: str = EDITORIALE
    passi: list[str] = field(default_factory=list)   # il testo di ciò a cui la fonte rimanda


def _nudo(nome: str) -> str:
    """«snap:FatherOf», «father», «figlio-di» → forma di confronto."""
    ultimo = re.split(r"[#/:]", nome.strip().rstrip("/#:"))[-1]
    lettere = unicodedata.normalize("NFD", ultimo.casefold())
    return re.sub(r"[^a-z]", "", lettere).removesuffix("of")


class Vocabolario:
    """Dai nomi che le fonti danno alle relazioni ai tipi del portale."""

    def __init__(self, cfg: dict | None = None):
        cfg = cfg or relazioni.carica()
        self.tipi = {t["code"]: t for t in cfg["tipi"]}
        self._nomi: dict[str, tuple[str, bool]] = {}
        parentela, fonte = cfg["parentela"], cfg["fonte"]
        for nomi, inverso in ((parentela["parole"], False), (parentela["inversi"], True),
                              (fonte["diretti"], False), (fonte["inversi"], True), ({c: c for c in self.tipi}, False)):
            self._nomi.update({_nudo(n): (codice, inverso) for n, codice in nomi.items()})

    def tipo(self, nomi: list[str]) -> tuple[str, bool] | None:
        """Codice del tipo e se soggetto e oggetto vanno scambiati."""
        return next((self._nomi[_nudo(n)] for n in nomi if _nudo(n) in self._nomi), None)

    def ammette(self, codice: str, soggetto: str, oggetto: str) -> bool:
        vuole_luogo = self.tipi[codice]["oggetto"] == "luogo"
        return soggetto != "place" and (oggetto == "place") == vuole_luogo


def _testo(el) -> str:
    return re.sub(r"\s+", " ", "".join(el.itertext())).strip()


def leggi(root, responsabili: dict[str, str] | None = None) -> list[Marcata]:
    """Le relazioni marcate in un file TEI."""
    responsabili = responsabili or {}
    trovate = [(el, [], [], []) for el in root.iterfind(".//tei:relation", NS)]
    for el, attivi, passivi, reciproci in trovate:
        attivi += (el.get("active") or "").split()
        passivi += (el.get("passive") or "").split()
        reciproci += (el.get("mutual") or "").split()
    for el in root.xpath("//tei:person[@xml:id]//tei:affiliation", namespaces=NS):
        persona = next(a for a in el.iterancestors("{%s}person" % NS["tei"]))
        gruppi = [r for x in [el, *el.iterfind(".//tei:orgName", NS)] for r in (x.get("ref") or "").split()]
        if gruppi:                                       # senza rimando a un gruppo è solo una descrizione
            trovate.append((el, [f"#{persona.get(XML_ID)}"], gruppi[:1], []))
    if not trovate:
        return []
    per_id = None
    out = []
    for el, attivi, passivi, reciproci in trovate:
        rimandi = [r[1:] for r in f"{el.get('source') or ''} {el.get('corresp') or ''}".split() if r.startswith("#")]
        if rimandi and per_id is None:
            per_id = {x.get(XML_ID): x for x in root.xpath("//tei:text//*[@xml:id] | //tei:TEI[@xml:id]", namespaces=NS)}
        affiliazione = el.tag.endswith("}affiliation")
        ana = [t.lstrip("#") for t in (el.get("ana") or "").split()]
        nomi = ["affiliation"] if affiliazione else [
            n for a in ("name", "ref", "ana", "type") for n in (el.get(a) or "").split()]
        if not affiliazione and el.get("name"):          # @name può avere spazi: «figlio di»
            nomi.insert(0, el.get("name"))
        out.append(Marcata(
            nomi, attivi, passivi, reciproci, cert=el.get("cert"),
            resp=attribuzione.responsabile(el.get("resp") or "", responsabili)[0],
            provenienza=next((p for p in PROVENIENZE if p in ana), EDITORIALE),
            passi=[_testo(per_id[r]) for r in rimandi if per_id and r in per_id]))
    return out


def _coppie(m: Marcata, simmetrica: bool) -> list[tuple[str, str]]:
    coppie = [(a, b) for a in m.attivi for b in m.passivi]
    if simmetrica:
        tutti = m.reciproci
        coppie += [(a, b) for i, a in enumerate(tutti) for b in tutti[i + 1:]]
    return coppie


def riporta(corpus: Corpus, marcate: list[Marcata], scheda: Callable[[str], str | None], resp: str,
            cert: str = "high", indice: str = "", vocabolario: Vocabolario | None = None) -> None:
    """Aggiunge al corpus le relazioni marcate; ``scheda`` dà l'entità a cui porta un puntatore della fonte.

    ``indice``: il nome dell'indice comune a più edizioni da cui vengono; che una scheda manchi in questa è normale."""
    if not marcate:
        return
    voc = vocabolario or Vocabolario()
    citano: dict[str, list[int]] = defaultdict(list)     # entità → passi che la citano, in ordine
    posto = {s.id: i for i, s in enumerate(corpus.segments)}
    for m in corpus.mentions:
        if m.entity_id in corpus.entities:
            citano[m.entity_id].append(posto[m.segment_id])
    ignoti, rotti, fuori_posto, senza_passo = [], [], [], []
    viste = {(r.type, r.subject_id, r.object_id) for r in corpus.relations}
    prima = len(corpus.relations)
    for m in marcate:
        nome = m.nomi[0] if m.nomi else ""
        trovato = voc.tipo(m.nomi)
        if trovato is None:
            ignoti.append(nome or "senza nome")
            continue
        codice, inverso = trovato
        simmetrica = voc.tipi[codice]["simmetrico"]
        coppie = _coppie(m, simmetrica)
        if not coppie:                                   # manca chi, o la direzione
            fuori_posto.append(nome)
        for a, b in coppie:
            a, b = (b, a) if inverso else (a, b)
            sogg, ogg = scheda(a), scheda(b)
            mancanti = [r for r, e in ((a, sogg), (b, ogg)) if e not in corpus.entities]
            if mancanti:
                rotti += [] if indice else mancanti
                continue
            if sogg == ogg or not voc.ammette(codice, corpus.entities[sogg].kind, corpus.entities[ogg].kind):
                fuori_posto.append(f"{nome}: {a} {b}")
                continue
            if (codice, sogg, ogg) in viste or (simmetrica and (codice, ogg, sogg) in viste):
                continue
            passo = _passo(corpus, m.passi, citano[sogg], citano[ogg])
            if passo is None:
                senza_passo.append(f"{nome}: {a} {b}")
                continue
            viste.add((codice, sogg, ogg))
            corpus.relations.append(Relation(
                type=codice, subject_id=sogg, object_id=ogg, segment_id=corpus.segments[passo].id, provenance=m.provenienza,
                resp=m.resp or resp, name=nome,
                cert=attribuzione.certezza(m.cert) or ("medium" if m.provenienza == "prov-inference" else cert)))
    if "statistiche" in corpus.meta:
        st = corpus.meta["statistiche"]
        st["relazioni_marcate"] = st.get("relazioni_marcate", 0) + len(marcate)
        st["relazioni_importate"] = st.get("relazioni_importate", 0) + len(corpus.relations) - prima
    for regola, casi, frase in (
            ("relazione_tipo_ignoto", ignoti, "relazioni marcate con un nome che il vocabolario del portale non ha"),
            ("relazione_scheda_ignota", rotti, "rimandi di relazioni a persone, gruppi o luoghi che l'edizione non descrive"),
            ("relazione_incompleta", fuori_posto, "relazioni marcate senza le due parti, o tra schede che quel tipo non ammette"),
            ("relazione_senza_passo", senza_passo, "relazioni marcate tra schede che nessun passo cita")):
        if casi:
            corpus.issues.append({
                "level": "edizione", "rule": regola, "target": indice or corpus.source_id,
                "message": f"{len(casi)} {frase}: non importate",
                "evidence": {"quante": len(casi), "relazioni": sorted(set(casi))[:50]}})


def _passo(corpus: Corpus, indicati: list[str], a: list[int], b: list[int]) -> int | None:
    """Dove agganciare la relazione: posizione in ``corpus.segments``."""
    insieme = sorted(set(a) & set(b))
    for testo in indicati:
        for candidati in (insieme, a, b):
            trovato = next((i for i in candidati if re.sub(r"\s+", " ", corpus.segments[i].text) in testo), None)
            if trovato is not None:
                return trovato
    return next((c[0] for c in (insieme, a, b) if c), None)
