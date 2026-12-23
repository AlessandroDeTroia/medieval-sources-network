"""Coerenza dei dati estratti: relazioni, tempo e spazio, senza dipendere dal database (REQ-VAL-21).

Una regola segnala solo ciò che non può essere vero insieme, o quasi. Le date larghe o aperte si leggono sempre a
favore del dato: se un solo anno possibile lo salva, non è un'anomalia. Un controllo che grida spesso al lupo riempie
la revisione e nessuno lo guarda più. Le regole provate sui dati veri e scartate sono in docs/coerenza-dati.md.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import math
import re
from collections import deque
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field

import networkx as nx

from rfm import abbinamento
from rfm.similarity import jaro_winkler, normalize
from rfm.vita import DURATA_MASSIMA, Intervallo

#: anni che separano almeno un genitore da un figlio: una convenzione del portale, bassa apposta
ETA_GENITORE = 12
#: anni dopo la morte di un genitore entro cui un figlio può ancora nascere (le date sono in anni interi)
POSTUMO = 1

#: tipi che non possono valere insieme tra le stesse due persone, qualunque sia il verso
INCOMPATIBILI = tuple(frozenset(x) for x in (
    ("figlio-di", "coniuge-di"), ("figlio-di", "vedova-di"), ("figlio-di", "fratello-di"), ("figlio-di", "nipote-di"),
    ("fratello-di", "coniuge-di"), ("fratello-di", "vedova-di"), ("fratello-di", "nipote-di")))


# ------------------------------------------------------------------------------------------------ genealogie
def cicli(filiazioni: Iterable[tuple[int, int]]) -> list[list[int]]:
    """Cerchi di almeno tre persone, ognuna figlia della successiva. Uno, il più corto, per ogni gruppo intrecciato.

    Ogni cerchio comincia dal numero più basso, così resta lo stesso da un controllo all'altro. Le coppie in cui
    ciascuno è figlio dell'altro hanno la loro regola e qui non contano."""
    archi = {(a, b) for a, b in filiazioni if a != b}
    g = nx.DiGraph((a, b) for a, b in archi if (b, a) not in archi)
    out = []
    for gruppo in nx.strongly_connected_components(g):
        if len(gruppo) < 3:
            continue
        cerchio = min((_ritorno(g, n, gruppo) for n in sorted(gruppo)), key=len)
        i = cerchio.index(min(cerchio))
        out.append(cerchio[i:] + cerchio[:i])
    return sorted(out)


def _ritorno(g: nx.DiGraph, da: int, gruppo: set[int]) -> list[int]:
    """Il cammino più corto che parte da ``da`` e vi torna, dentro il gruppo."""
    prima: dict[int, int] = {}
    coda = deque([da])
    while coda:
        n = coda.popleft()
        for m in sorted(g.successors(n)):
            if m == da:
                passi = [n]
                while passi[-1] != da:
                    passi.append(prima[passi[-1]])
                return passi[::-1]
            if m in gruppo and m not in prima:
                prima[m] = n
                coda.append(m)
    raise ValueError("nessun cerchio")                    # pragma: no cover - il gruppo è fortemente connesso


def incompatibili(tipi: Iterable[str]) -> list[tuple[str, str]]:
    """Le coppie di tipi che non possono valere insieme tra le stesse due persone."""
    presenti = set(tipi)
    return sorted(tuple(sorted(c)) for c in INCOMPATIBILI if c <= presenti)


def forse_lo_stesso(a: str, b: str) -> bool:
    """Due nomi che possono essere la stessa persona scritta in due modi: «Rogerii» e «Rogerii de Morra»."""
    if jaro_winkler(normalize(a), normalize(b)) >= .92:
        return True
    x, y = abbinamento.analizza(a), abbinamento.analizza(b)
    return bool(x.nome) and x.nome == y.nome and (not x.aggiunte or not y.aggiunte or bool(set(x.aggiunte) & set(y.aggiunte)))


# ------------------------------------------------------------------------------------------------------ vite
@dataclass(frozen=True)
class Date:
    """Nascita e morte come intervalli di anni; un estremo None è aperto o ignoto."""
    nascita: Intervallo = (None, None)
    morte: Intervallo = (None, None)


def intervallo(righe: Iterable[Intervallo]) -> Intervallo:
    """L'intervallo che le contiene tutte: aperto se anche una sola è aperta."""
    righe = list(righe)
    da, a = [x for x, _ in righe], [y for _, y in righe]
    return (None if not da or None in da else min(da), None if not a or None in a else max(a))


def anni(x: Intervallo) -> str:
    da, a = x
    if da is None:
        return f"entro il {a}" if a is not None else "?"
    if a is None:
        return f"dal {da}"
    return str(da) if da == a else f"{da}–{a}"


def vita_impossibile(d: Date) -> str:
    """Perché le date di una persona non stanno insieme; vuoto se stanno."""
    if d.nascita[0] is not None and d.morte[1] is not None and d.nascita[0] > d.morte[1]:
        return f"nascita ({anni(d.nascita)}) dopo la morte ({anni(d.morte)})"
    if d.nascita[1] is not None and d.morte[0] is not None and d.morte[0] - d.nascita[1] > DURATA_MASSIMA:
        return f"più di {DURATA_MASSIMA} anni tra nascita ({anni(d.nascita)}) e morte ({anni(d.morte)})"
    return ""


def eta_incompatibili(tipo: str, a: Date, b: Date) -> str:
    """Perché le date di due parenti escludono la relazione («a» figlio di «b», «a» coniuge di «b»); vuoto se no."""
    if tipo == "figlio-di":
        if b.nascita[0] is not None:
            if a.nascita[1] is not None and a.nascita[1] < b.nascita[0] + ETA_GENITORE:
                return f"nascita del figlio {anni(a.nascita)}, del genitore {anni(b.nascita)}"
            if a.morte[1] is not None and a.morte[1] < b.nascita[0] + ETA_GENITORE:
                return f"morte del figlio {anni(a.morte)}, nascita del genitore {anni(b.nascita)}"
        if a.nascita[0] is not None and b.morte[1] is not None and a.nascita[0] > b.morte[1] + POSTUMO:
            return f"nascita del figlio {anni(a.nascita)}, morte del genitore {anni(b.morte)}"
    elif tipo in ("coniuge-di", "vedova-di"):
        for x, y in ((a, b), (b, a)):
            if x.morte[1] is not None and y.nascita[0] is not None and x.morte[1] < y.nascita[0]:
                return f"morte di uno {anni(x.morte)}, nascita dell'altro {anni(y.nascita)}"
    return ""


# ---------------------------------------------------------------------------------------------------- luoghi
#: quanti luoghi diversi, tutti entro ZONA_KM tra loro, servono per dire qual è la zona di cui parlano i passi
VICINI_MINIMI, ZONA_KM = 3, 100.0
#: oltre questa distanza dalla sua zona, o dal luogo che il nome stesso indica, un luogo è fuori posto
LONTANO_KM = 200.0
#: «quartiere di Palermo», «(castello presso Itri)»: il luogo che il nome indica come vicino
_PRESSO = re.compile(r"\b(?:di|in|a|presso)\s+([^()\[\]?,]+)")
#: regni, contee e valli non stanno in un punto
_ESTESI = re.compile(r"\b(?:regno|impero|principato|ducato|contea|marca|provincia|val|valle|monti|isole?|terra|diocesi)\b", re.I)

Punto = tuple[float, float]


def distanza_km(a: Punto, b: Punto) -> float:
    """Distanza sul grande cerchio (formula dell'emisenoverso)."""
    p, q = math.radians(a[0]), math.radians(b[0])
    h = math.sin((q - p) / 2) ** 2 + math.cos(p) * math.cos(q) * math.sin(math.radians(b[1] - a[1]) / 2) ** 2
    return 2 * 6371 * math.asin(min(1.0, math.sqrt(h)))


def senza_note(etichetta: str) -> str:
    return normalize(re.sub(r"[(\[?].*", "", etichetta))


def luogo_nel_nome(etichetta: str) -> str:
    """Il luogo che l'etichetta indica come vicino, normalizzato: «Galca (Halqa) di Palermo» → «palermo»."""
    if _ESTESI.search(etichetta):
        return ""
    trovati = _PRESSO.findall(etichetta)
    return normalize(trovati[-1]) if trovati else ""


@dataclass
class Zona:
    """Il riquadro che contiene i luoghi citati accanto a uno: quattro numeri, non l'elenco dei vicini."""
    sud: float = 90.0
    nord: float = -90.0
    ovest: float = 180.0
    est: float = -180.0
    luoghi: set[int] = field(default_factory=set)         # i primi, quanti bastano a contarli e a mostrarli

    def aggiungi(self, luogo: int, p: Punto) -> None:
        self.sud, self.nord = min(self.sud, p[0]), max(self.nord, p[0])
        self.ovest, self.est = min(self.ovest, p[1]), max(self.est, p[1])
        if len(self.luoghi) < VICINI_MINIMI:
            self.luoghi.add(luogo)

    @property
    def raccolta(self) -> bool:
        return (len(self.luoghi) >= VICINI_MINIMI
                and distanza_km((self.sud, self.ovest), (self.nord, self.est)) <= ZONA_KM)

    def distanza(self, p: Punto) -> float:
        """Chilometri dal punto più vicino del riquadro."""
        return distanza_km(p, (min(max(p[0], self.sud), self.nord), min(max(p[1], self.ovest), self.est)))


def zone(frasi: Iterable[set[int]], punti: Mapping[int, Punto]) -> dict[int, Zona]:
    """Per ogni luogo, la zona dei luoghi citati nelle stesse frasi. Memoria proporzionale ai luoghi, non alle coppie."""
    out: dict[int, Zona] = {}
    for frase in frasi:
        if len(frase) < 2:
            continue
        for a in frase:
            zona = out.setdefault(a, Zona())
            for b in frase:
                if a != b:
                    zona.aggiungi(b, punti[b])
    return out
