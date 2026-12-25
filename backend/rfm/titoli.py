"""Titoli e uffici letti accanto al nome di una persona, senza dipendere dal database (REQ-MOD-03).

Le fonti dicono spesso che cosa è una persona senza dire dove o di chi: «Petrus de Vinea, miles», «mag. Nicolao
Buccelli», «princeps» marcato al posto del nome. Non è una relazione, perché manca l'altro capo: è un attributo,
cioè un'affermazione della fonte su una persona sola (Bradley, Short 2005). Resta un'inferenza finché uno studioso
non la convalida.

Regole (rfm/config/titoli.json), a precisione prima che a copertura:

- il titolo tocca il nome, prima o dopo, con in mezzo solo altri titoli ed epiteti («nob. viro», «pred.»); dopo il nome
  può esserci anche la provenienza («Petrus de Capua, miles»);
- nome e titolo stanno nello stesso caso: «filius Petri, miles» non fa cavaliere Pietro;
- tra due persone il titolo va a quella a cui è attaccato, l'altra è oltre la virgola o la congiunzione: «Petrus, iudex
  Iohannes»; se non si può dire («Petrus iudex Iohannes») si tace;
- una menzione fatta solo di titoli («Imperatorem») dà il titolo a chi la fonte vi riconosce;
- «dominus» e «fidelis» non danno titolo: il primo è una forma di cortesia, il secondo dice un legame e lo leggono le
  relazioni. Anche un titolo che una relazione ha già letto («iustitiarius Calabrie») non si ripete.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

CONFIG = Path(__file__).parent / "config" / "titoli.json"
TUTTI = frozenset({"nom", "gen", "dat", "acc", "abl"})
#: casi che la desinenza di un nome ammette, dalla più lunga; una desinenza che non c'è li ammette tutti
CASI = (("us", "nom"), ("um", "acc"), ("em", "acc"), ("am", "acc"), ("as", "nom"), ("es", "nom"), ("is", "nom gen"),
        ("i", "gen dat abl"), ("o", "nom dat abl"), ("e", "gen dat abl"), ("a", "nom abl"))
_PEZZO = re.compile(r"\w+\.?|[^\w\s]")
_PROVENIENZA = re.compile(r"\s+(?:de|di)\s+(?:(?:Sancto|Sancta|Monte|Castro|Rocca)\s+)?[A-Z]\w+(?!\.)")


@dataclass(frozen=True)
class Menzione:
    """Ciò che serve di una menzione: posto, tipo di scheda e scheda (come ``rfm.relazioni.M``)."""
    start: int
    end: int
    kind: str
    entity: object


@dataclass(frozen=True)
class Forma:
    valore: str
    casi: frozenset
    abbreviata: bool = False


@dataclass(frozen=True)
class Titolo:
    """Un titolo dato a una persona in un passo: il valore normalizzato, le parole che lo dicono e dove stanno."""
    soggetto: object
    valore: str
    parole: str
    certezza: str
    estremi: tuple[int, int]


def _nuda(parola: str) -> str:
    return parola.casefold().replace("j", "i").replace("v", "u").replace("ae", "e")


class Lessico:
    """Le forme declinate dei titoli e le parole che possono stare tra un titolo e un nome."""

    def __init__(self, cfg: dict):
        self.forme: dict[str, Forma] = {}
        self.per_valore = {t["valore"]: t for t in cfg["titoli"]}
        for t in cfg["titoli"]:
            for forma in t["forme"]:
                *temi, decl = forma
                desinenze = cfg["declinazioni"][decl]
                if len(temi) == 2:
                    self._metti(temi[0], t["valore"], {"nom"})
                for d, casi in desinenze.items():
                    if len(temi) == 1 or "nom" not in casi or len(casi) > 1:
                        self._metti(temi[-1] + d, t["valore"], casi)
            for a in t.get("abbreviazioni", ()):
                self.forme[a] = Forma(t["valore"], TUTTI, True)
        self.epiteti = frozenset(cfg["epiteti"])
        self.congiunzioni = frozenset(cfg["congiunzioni"])
        self.numeri = frozenset(cfg["numeri"])
        self.parentela = frozenset(cfg["parentela"])
        self.altra_persona = frozenset(cfg["altra_persona"])
        self.detto = frozenset(cfg["detto"])
        self.santi = frozenset(cfg["santi"])

    def _metti(self, parola: str, valore: str, casi) -> None:
        prima = self.forme.get(_nuda(parola))
        if prima and prima.valore == valore:
            casi = prima.casi | set(casi)
        self.forme[_nuda(parola)] = Forma(valore, frozenset(casi))


def resp(modulo: str, path: str | Path = CONFIG) -> str:
    """Chi risponde di un titolo: il modulo che lo produce e la versione di queste regole."""
    return f"{modulo}, titoli v{carica(path)['version']}"


@lru_cache(maxsize=4)
def carica(path: str | Path = CONFIG) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


@lru_cache(maxsize=4)
def lessico(path: str | Path = CONFIG) -> Lessico:
    return Lessico(carica(path))


def valori(path: str | Path = CONFIG) -> list[dict]:
    """I titoli del vocabolario, con la categoria, per chi corregge."""
    cfg = carica(path)
    composti = [{"valore": f"{t['valore']} {altro}", "categoria": "ufficio"} for t in cfg["titoli"] for altro in t.get("compone", ())]
    return sorted([{"valore": t["valore"], "categoria": t["categoria"]} for t in cfg["titoli"]] + composti,
                  key=lambda t: t["valore"])


def ruoli(path: str | Path = CONFIG) -> list[dict]:
    """I ruoli di chi partecipa a un atto."""
    return carica(path)["ruoli"]


def _casi(nome: str) -> frozenset:
    n = _nuda(nome)
    return next((frozenset(c.split()) for d, c in CASI if n.endswith(d)), TUTTI)


@dataclass(frozen=True)
class _Parola:
    testo: str                   # come nel passo
    nuda: str
    inizio: int
    fine: int


def _parole(testo: str, da: int, a: int, lx: Lessico) -> list[_Parola]:
    """Parole e segni del tratto; un punto resta attaccato solo alle abbreviazioni note, altrimenti chiude la frase."""
    out = []
    for m in _PEZZO.finditer(testo, da, a):
        p, nuda = m.group(), _nuda(m.group())
        if p[-1] == "." and len(p) > 1 and nuda not in lx.forme and nuda not in lx.epiteti:
            out.append(_Parola(p[:-1], nuda[:-1], m.start(), m.end() - 1))
            out.append(_Parola(".", ".", m.end() - 1, m.end()))
        else:
            out.append(_Parola(p, nuda, m.start(), m.end()))
    return out


def _ammessa(p: _Parola, lx: Lessico) -> bool:
    return p.nuda in lx.forme or p.nuda in lx.epiteti or p.nuda in lx.congiunzioni or p.nuda == ","


def _titoli_di(parole: list[_Parola], lx: Lessico, prima: bool) -> list[tuple[str, frozenset, bool, _Parola, _Parola]]:
    """I titoli di una fila di parole, con i composti («magister iustitiarius»)."""
    out, i = [], 0
    while i < len(parole):
        p, f = parole[i], lx.forme.get(parole[i].nuda)
        i += 1
        if f is None:
            continue
        t = lx.per_valore[f.valore]
        dopo = lx.forme.get(parole[i].nuda) if i < len(parole) else None
        if "compone" in t and dopo and f.casi & dopo.casi and (
                dopo.valore in t["compone"] or lx.per_valore[dopo.valore].get("solo_composto")):
            valore = dopo.valore if lx.per_valore[dopo.valore].get("solo_composto") else f"{f.valore} {dopo.valore}"
            out.append((valore, f.casi & dopo.casi, f.abbreviata or dopo.abbreviata, p, parole[i]))
            i += 1
            continue
        if i > 1 and p.testo[0].isupper() and parole[i - 2].nuda in lx.detto:
            continue                                         # «Mathei de Baczano, dicto Comiti»: un soprannome
        if t.get("solo_composto") or (t.get("solo_prima") and not prima) or (t.get("solo_dopo") and prima) or (t.get("solo_minuscolo") and p.testo[0].isupper()):
            continue
        out.append((f.valore, f.casi, f.abbreviata, p, p))
    return out


def _prima(parole: list[_Parola], dopo_persona: bool, lx: Lessico) -> list[_Parola]:
    """Le parole attaccate al nome da sinistra, fino alla congiunzione: «episcopum et magistrum Thomam» sono due persone."""
    i = len(parole)
    while i and _ammessa(parole[i - 1], lx) and parole[i - 1].nuda != "," and parole[i - 1].nuda not in lx.congiunzioni:
        i -= 1
    return [] if dopo_persona and i == 0 else parole[i:]     # «Petrus iudex Iohannes»: di chi sia non si sa


def _dopo(parole: list[_Parola], persona_dopo: bool, lx: Lessico) -> list[_Parola]:
    """Le parole attaccate al nome da destra; ciò che tocca la persona seguente è suo."""
    i = 0
    while i < len(parole) and _ammessa(parole[i], lx):
        if parole[i].nuda in lx.altra_persona:               # «Berardi, dom. Pape cappellani»: il papa è un altro
            return parole[:i]
        if parole[i].nuda in lx.congiunzioni and not any(p.nuda in lx.forme for p in parole[:i]):
            break
        i += 1
    fila, resto = parole[:i], parole[i:]
    if not resto and persona_dopo:
        tagli = [j for j, p in enumerate(fila) if p.nuda == "," or p.nuda in lx.congiunzioni]
        return fila[:tagli[-1]] if tagli else []
    if resto and (resto[0].nuda in lx.numeri or resto[0].testo.isdigit()):      # «Rogerius mil. unum»: quanti ne deve
        return []
    if resto and resto[0].testo[0].isupper() and fila and fila[-1].nuda not in (",", *lx.congiunzioni):
        # «Petrus, iudex Nicolaus» con Nicolaus non marcato: il giudice può essere lui
        virgole = [j for j, p in enumerate(fila) if p.nuda == ","]
        if virgole:
            return fila[:virgole[-1]]
        if fila[-1].nuda.endswith("."):                      # «Robbertus iud. Marci»: il giudice è Marco
            return fila[:-1]
    return fila


def _suoi(titoli: list[tuple], casi: frozenset, virgola: bool, lx: Lessico) -> list[tuple]:
    """Senza i titoli che dopo un nome sono di altri («Petri, regis camerarii», «Bertholdi familiaris») o fanno parte del
    nome («Nicolao Regi»)."""
    out = []
    for n, t in enumerate(titoli):
        seguente = titoli[n + 1] if n + 1 < len(titoli) else None
        voce = lx.per_valore.get(t[0], {})
        if voce.get("categoria") == "dignita" or t[0] == "papa":
            if not virgola and t[3].testo[0].isupper():
                continue
            if "gen" in t[1] and not t[2] and seguente and seguente[3].inizio - t[4].fine <= 1:
                continue
        if voce.get("di_qualcuno") and not virgola and not t[2] and "gen" in t[1] and "gen" in casi:
            continue
        out.append(t)
    return out


def titoli_segmento(testo: str, menzioni: Iterable, gia_letti: Iterable = (), path: str | Path = CONFIG) -> list[Titolo]:
    """I titoli delle persone marcate in un passo. ``menzioni`` ha start, end, kind, entity; ``gia_letti`` sono le
    relazioni già trovate nel passo (soggetto, valore, estremi), che non si ripetono."""
    lx = lessico(path)
    persone = []
    for m in sorted((m for m in menzioni if m.kind == "person"), key=lambda m: (m.start, -m.end)):
        if not persone or m.start >= persone[-1].end:        # di due menzioni una dentro l'altra vale quella di fuori
            persone.append(m)
    letti = [(x.soggetto, _nuda(x.valore), x.estremi) for x in gia_letti if x.valore]
    out: dict[tuple, Titolo] = {}
    for n, m in enumerate(persone):
        sinistra = persone[n - 1].end if n else 0
        destra = persone[n + 1].start if n + 1 < len(persone) else len(testo)
        vicine = _parole(testo, max(sinistra, m.start - 40), m.start, lx)
        if vicine and vicine[-1].nuda in lx.santi:           # «prepositi Sancti Iohannis»: una chiesa, non Giovanni
            continue
        dentro = _parole(testo, m.start, m.end, lx)
        solo_titoli = all(p.nuda in lx.forme or p.nuda in lx.epiteti for p in dentro) and any(p.nuda in lx.forme for p in dentro)
        k = 0
        while not solo_titoli and k < len(dentro) and (dentro[k].nuda in lx.forme or dentro[k].nuda in lx.epiteti):
            k += 1
        trovati = [(t, True) for t in _titoli_di(dentro if solo_titoli else dentro[:k], lx, True)]
        if not solo_titoli and k < len(dentro):
            casi = _casi(dentro[k].testo)
            prima = _prima(_parole(testo, sinistra, m.start, lx), n > 0, lx) if k == 0 else []
            stretti = [(t, not t[2]) for t in _titoli_di(prima, lx, True)]
            fine = m.end
            if x := _PROVENIENZA.match(testo, m.end, destra):
                fine = x.end()
            dopo = _dopo(_parole(testo, fine, destra, lx), n + 1 < len(persone), lx)
            if dopo and dopo[0].nuda == "," and {p.nuda for p in vicine[-3:]} & lx.parentela:
                dopo = []                                    # «Thomasii, filii Osmundi, iustitiarii»: è Tommaso
            virgola = any(p.nuda == "," for p in dopo)
            stretti += [(t, not t[2] and not virgola) for t in _suoi(_titoli_di(dopo, lx, False), casi, virgola, lx)]
            trovati = [(t, True) for t, _ in trovati] + [(t, s and casi != TUTTI) for t, s in stretti]
            trovati = [(t, s) for t, s in trovati if t[1] & casi]
        for (valore, _, _, da, a), sicuro in trovati:
            estremi, parole = (da.inizio, a.fine), testo[da.inizio:a.fine]
            if any(s == m.entity and i <= estremi[0] and estremi[1] <= j and (
                    v and (_nuda(valore).endswith(v) or v == _nuda(parole) or v in _nuda(parole).split()))
                   for s, v, (i, j) in letti):
                continue
            out.setdefault((m.entity, valore), Titolo(m.entity, valore, parole, "high" if sicuro else "medium", estremi))
    return list(out.values())
