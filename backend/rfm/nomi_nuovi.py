"""Nomi mai visti: riconoscere in un passo persone, luoghi e gruppi che nessuna fonte del portale ha ancora marcato
(REQ-ARR-10).

``rfm.non_marcate`` ritrova solo le forme già lette. Qui si impara invece **come** si presenta un nome, dalle edizioni
già marcate del portale: la maiuscola, le desinenze, le parole accanto («Signum manus …», «apud …», «filius …»), i
titoli, se la parola nei testi compare anche con la minuscola. Il metodo è un'etichettatura parola per parola con un
percettrone a pesi medi (Collins 2002, doi:10.3115/1118693.1118694): ogni parola con la maiuscola apre un nome di un
certo tipo o no, e le seguenti lo continuano o lo chiudono. È lontano dai modelli neurali, ma impara in meno di un
minuto con la sola libreria standard e sta nella memoria di un server piccolo.

**La misura fa parte del metodo** (:func:`prova`). Prima di proporre qualcosa il modulo si mette alla prova: divide le
edizioni marcate in due metà, impara da una e cerca nell'altra, contando solo i nomi che nella prima non ci sono. Ne
ricava, per ogni tipo, da quale punteggio in su le proposte giuste sono almeno la quota richiesta; un tipo che non ci
arriva mai non si propone. Un nome giusto che l'edizione non ha marcato conta come sbagliato: la precisione vera è di
solito più alta di quella misurata.

Un'edizione insegna solo se è marcata davvero (:func:`insegna`): da una che marca i soli luoghi si imparerebbe che le
persone non sono nomi.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import random
import re
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from sys import intern

from rfm import abbinamento
from rfm.avanzamento import ciclo

MODULO = "rfm.nomi_nuovi"
VERSIONE = "0.1"
TIPI = ("person", "place", "group")
GIRI = 4                                 # quante volte si ripassano gli esempi: oltre, le misure non migliorano
SEME = 1                                 # stesso seme, stesso risultato: un rilancio non cambia le proposte
MINIMO_MARCATURE = 20                    # sotto, un'edizione non insegna un tipo
MINIMO_COPERTURA = 0.25                  # quota di maiuscole marcate, sotto la quale l'edizione è marcata a metà
MINIMO_PROVE = 20                        # sotto, la precisione misurata non dice nulla e il tipo non si propone
VICINE = 50                              # quante proposte di punteggio simile bastano per dire quanto fidarsi di una
MASSIMO_PAROLE = 6
_PEZZO = re.compile(r"\w+(?:['’]\w+)?|[^\w\s]", re.U)
_ROMANO = re.compile(r"^[IVXLCDM]+$")
_DOPO_UN_PUNTO = set(".:«\"“”†+")

Marcatura = tuple[int, int, str]         # inizio, fine, tipo


def _aspetto(parola: str) -> str:
    """Maiuscola, minuscola, tutta maiuscola, numero romano o arabo; un segno resta com'è."""
    if not parola[0].isalnum():
        return parola
    if parola[0].isdigit():
        return "9"
    if _ROMANO.match(parola):
        return "R"
    if parola[0].isupper():
        return "X" if len(parola) == 1 else "XX" if parola.isupper() else "Xx"
    return "x"


class Passo:
    """Un passo diviso in parole e segni."""
    __slots__ = ("tratti", "grafie", "aspetti")

    def __init__(self, testo: str):
        self.tratti, self.grafie, self.aspetti = [], [], []
        for m in _PEZZO.finditer(testo):
            parola = m.group(0)
            self.tratti.append((m.start(), m.end()))
            self.grafie.append(intern(abbinamento.ortografia(parola)) if parola[0].isalnum() else intern(parola))
            self.aspetti.append(intern(_aspetto(parola)))

    def maiuscola(self, i: int) -> bool:
        return self.aspetti[i] in ("X", "Xx", "XX")

    def etichette(self, marcature: Iterable[Marcatura]) -> list[str]:
        """«B-tipo» per la parola che apre un nome marcato, «I-tipo» per quelle che lo continuano, «O» per le altre.
        Le marcature che cominciano con la minuscola («principis») non sono nomi propri e non insegnano."""
        out = ["O"] * len(self.tratti)
        fine = 0
        for a, b, tipo in sorted(marcature):
            if tipo not in TIPI or a < fine:
                continue
            quali = [i for i, (x, y) in enumerate(self.tratti) if x < b and y > a]
            while quali and not self.grafie[quali[-1]][:1].isalnum():
                quali.pop()
            if not quali or not self.maiuscola(quali[0]):
                continue
            fine = b
            for n, i in enumerate(quali):
                out[i] = ("I-" if n else "B-") + tipo
        return out


@dataclass
class Edizione:
    """Un'edizione marcata da cui imparare: passi con le loro marcature e i tipi che marca davvero."""
    nome: str
    passi: list[tuple[str, list[Marcatura]]]
    tipi: frozenset = frozenset()


def insegna(passi: Iterable[tuple[str, list[Marcatura]]]) -> frozenset:
    """I tipi che un'edizione può insegnare; vuoto se non marca sia persone sia luoghi, o ne marca solo una parte."""
    conto: Counter = Counter()
    maiuscole = marcate = 0
    for testo, marcature in passi:
        p = Passo(testo)
        e = p.etichette(marcature)
        conto.update(x[2:] for x in e if x[0] == "B")
        for i in range(1, len(e)):
            if p.aspetti[i] == "Xx" and p.grafie[i - 1] not in _DOPO_UN_PUNTO:
                maiuscole += 1
                marcate += e[i] != "O"
    tipi = frozenset(t for t in TIPI if conto[t] >= MINIMO_MARCATURE)
    return tipi if {"person", "place"} <= tipi and marcate >= MINIMO_COPERTURA * maiuscole else frozenset()


class Maiuscole:
    """Quante volte ogni parola compare con la maiuscola, fuori dall'inizio di frase, e quante con la minuscola."""

    def __init__(self, testi: Iterable[str] = ()):
        self.alte: Counter = Counter()
        self.basse: Counter = Counter()
        for t in testi:
            self.aggiungi(t)

    def aggiungi(self, testo: str) -> None:
        p = Passo(testo)
        for i, a in enumerate(p.aspetti):
            if a == "x":
                self.basse[p.grafie[i]] += 1
            elif a == "Xx" and i and p.grafie[i - 1] not in _DOPO_UN_PUNTO:
                self.alte[p.grafie[i]] += 1

    def classe(self, grafia: str) -> str:
        a, b = self.alte[grafia], self.basse[grafia]
        return "n" if a + b == 0 else str(min(4, 5 * a // (a + b))) + ("+" if a + b > 3 else "")


@dataclass
class Nome:
    start: int
    end: int
    forma: str
    tipo: str
    punteggio: float                      # distacco tra «è un nome di questo tipo» e «non è un nome»
    chiave: tuple[str, ...]


def _possibili(prima: str) -> list[str]:
    return ["O", *(f"B-{t}" for t in TIPI), *([f"I-{prima[2:]}"] if prima != "O" else [])]


_POSSIBILI = {p: _possibili(p) for p in ("O", *(f"{x}-{t}" for x in "BI" for t in TIPI))}


class Riconoscitore:
    def __init__(self, maiuscole: Maiuscole, cfg: dict | None = None):
        cfg = cfg or abbinamento.carica()
        self.maiuscole = maiuscole
        self.nomi, self.titoli = set(cfg["_nomi_esatti"]), set(cfg["_titoli"])
        self.pesi: dict[str, dict[str, float]] = {}

    def _indizi(self, p: Passo, i: int, prima: str) -> list[str]:
        g, h = p.grafie, p.aspetti
        n = len(g)
        a, ha = g[i], h[i]
        s1, h1 = (g[i - 1], h[i - 1]) if i else ("<", "<")
        s2 = g[i - 2] if i > 1 else "<"
        d1, k1 = (g[i + 1], h[i + 1]) if i + 1 < n else (">", ">")
        d2, k2 = (g[i + 2], h[i + 2]) if i + 2 < n else (">", ">")
        c = self.maiuscole.classe(a) + ha
        return ["", "w" + a, "3" + a[-3:], "2" + a[-2:], "p" + a[:3], "h" + ha, "c" + c, "l" + str(min(len(a), 6)),
                "-w" + s1, "+w" + d1, "-2" + s2 + "|" + s1, "+2" + d1 + "|" + d2, "-3" + s1[-3:], "+3" + d1[-3:],
                "-h" + h1, "+h" + k1 + k2, "t" + prima, "tw" + prima + a, "t-" + prima + s1, "t+" + prima + d1,
                "th" + prima + ha, "tk" + prima + ha + k1, "tc" + prima + c,
                "N" + ("1" if a in self.nomi else "0") + prima, "T" + ("1" if a in self.titoli else "0"),
                "-T" + ("1" if s1 in self.titoli else "0"), "+T" + ("1" if d1 in self.titoli else "0")]

    def _voti(self, indizi: list[str], possibili: list[str]) -> dict[str, float]:
        voti = dict.fromkeys(possibili, 0.0)
        for x in indizi:
            pesi = self.pesi.get(x)
            if pesi:
                for t in possibili:
                    if t in pesi:
                        voti[t] += pesi[t]
        return voti

    def impara(self, edizioni: list[Edizione], fase: str = "") -> Riconoscitore:
        """Percettrone con i pesi medi: si corregge a ogni errore, e vale la media di tutti i pesi avuti."""
        esempi = [(e, i) for e in edizioni for i in range(len(e.passi))]
        somme: dict[str, dict[str, float]] = {}
        caso, passo = random.Random(SEME), 0
        for _ in ciclo(range(GIRI), fase=fase):
            caso.shuffle(esempi)
            for e, quale in ciclo(esempi, fase=fase):
                testo, marcature = e.passi[quale]
                p = Passo(testo)                           # ridiviso ogni volta: tenerli tutti costa memoria
                prima = "O"
                for i, giusta in enumerate(p.etichette(marcature)):
                    if giusta != "O" and giusta[2:] not in e.tipi:       # un tipo marcato per caso: non insegna
                        prima = "O"
                        continue
                    if prima == "O" and not p.maiuscola(i):
                        continue
                    passo += 1
                    indizi = self._indizi(p, i, prima)
                    possibili = [t for t in _POSSIBILI[prima] if t == "O" or t[2:] in e.tipi]
                    voti = self._voti(indizi, possibili)
                    scelta = max(possibili, key=lambda t: voti[t] + (t != giusta))   # vince solo con un distacco
                    if scelta != giusta:
                        for x in indizi:
                            v, s = self.pesi.setdefault(x, {}), somme.setdefault(x, {})
                            for t, d in ((giusta, 1), (scelta, -1)):
                                v[t] = v.get(t, 0) + d
                                s[t] = s.get(t, 0) + d * passo
                    prima = giusta
        for x, v in self.pesi.items():
            s = somme[x]
            self.pesi[x] = {t: v[t] - s[t] / passo for t in v if v[t] * passo != s[t]}
        return self

    def trova(self, testo: str) -> list[Nome]:
        """I nomi del passo, noti o no, con il loro punteggio; chi chiama toglie quelli che conosce già."""
        p = Passo(testo)
        trovati: list[list] = []
        prima = "O"
        for i in range(len(p.tratti)):
            if prima == "O" and not p.maiuscola(i):
                continue
            possibili = _POSSIBILI[prima]
            voti = self._voti(self._indizi(p, i, prima), possibili)
            t = max(possibili, key=voti.__getitem__)
            if t[0] == "B":
                trovati.append([i, i + 1, t[2:], voti[t] - voti["O"]])
            elif t[0] == "I":
                trovati[-1][1] = i + 1
            prima = t
        out = []
        for a, b, tipo, punteggio in trovati:
            while b - 1 > a and not p.grafie[b - 1][:1].isalnum():
                b -= 1
            x, y = p.tratti[a][0], p.tratti[b - 1][1]
            out.append(Nome(x, y, testo[x:y], tipo, punteggio, tuple(g for g in p.grafie[a:b] if g[:1].isalnum())))
        return out


# ------------------------------------------------------------------ la prova
@dataclass
class Misura:
    """Che cosa succede, per un tipo, con i nomi che non si erano mai visti."""
    soglia: float | None = None           # None: la precisione richiesta non si raggiunge, il tipo non si propone
    precisione: float = 0.0
    richiamo: float = 0.0
    trovati: int = 0
    giusti: int = 0
    da_trovare: int = 0
    punteggi: list[tuple[float, bool]] = field(default_factory=list, repr=False)

    def scegli(self, richiesta: float) -> None:
        """La soglia più bassa da cui in su le proposte giuste sono almeno la quota richiesta, senza la coda dei punteggi
        in cui quelle sbagliate sono più di metà: la nasconderebbero le tante giuste che stanno sopra."""
        giusti, self.soglia, voti = 0, None, sorted(self.punteggi, reverse=True)
        for n, (punteggio, giusto) in enumerate(voti, 1):
            giusti += giusto
            if n < len(voti) and voti[n][0] == punteggio:      # stesso punteggio: dentro o fuori tutti insieme
                continue
            ultime = voti[max(0, n - VICINE):n]
            if n >= MINIMO_PROVE and giusti >= richiesta * n and 2 * sum(g for _, g in ultime) >= len(ultime):
                # se vanno bene tutti, anche i più deboli, non c'è un punteggio sotto il quale smettere
                self.soglia, self.trovati, self.giusti = (punteggio if n < len(voti) else 0.0), n, giusti
        if self.soglia is not None:
            self.precisione = self.giusti / self.trovati
            self.richiamo = self.giusti / self.da_trovare if self.da_trovare else 0.0

    def quota(self, punteggio: float) -> float:
        """Quante proposte erano giuste tra quelle con un punteggio simile (le più vicine)."""
        vicine = sorted(self.punteggi, key=lambda x: abs(x[0] - punteggio))[:VICINE]
        return sum(g for _, g in vicine) / len(vicine) if vicine else 0.0

    def come_dict(self) -> dict:
        return {"precisione": round(self.precisione, 2), "richiamo": round(self.richiamo, 2), "trovati": self.trovati,
                "giusti": self.giusti, "da_trovare": self.da_trovare, "proposto": self.soglia is not None}


def due_meta(edizioni: list[Edizione]) -> list[list[Edizione]]:
    """Due gruppi di edizioni di peso simile; con una sola edizione, i suoi passi divisi a metà."""
    if len(edizioni) == 1:
        e = edizioni[0]
        meta = len(e.passi) // 2
        return [[Edizione(e.nome, e.passi[:meta], e.tipi)], [Edizione(e.nome, e.passi[meta:], e.tipi)]]
    gruppi, pesi = [[], []], [0, 0]
    for e in sorted(edizioni, key=lambda e: (-sum(len(t) for t, _ in e.passi), e.nome)):
        i = pesi.index(min(pesi))
        gruppi[i].append(e)
        pesi[i] += sum(len(t) for t, _ in e.passi)
    return gruppi


def chiavi_marcate(edizioni: Iterable[Edizione]) -> set[tuple[str, ...]]:
    return {forma_nota(t[a:b]) for e in edizioni for t, ms in e.passi for a, b, _ in ms}


def forma_nota(forma: str) -> tuple[str, ...]:
    """Le parole di una forma, a meno delle grafie equivalenti: due forme uguali sono lo stesso nome già visto."""
    return tuple(g for g in Passo(forma).grafie if g[:1].isalnum())


def prova(edizioni: list[Edizione], maiuscole: Maiuscole, richiesta: float,
          accetta: Callable[[str, Nome], bool] = lambda testo, nome: True, fase: str = "") -> dict[str, Misura]:
    """Impara da metà delle edizioni e cerca nell'altra metà, e viceversa; contano solo i nomi mai visti.

    ``accetta`` è la stessa regola con cui poi si scelgono le proposte (nomi pieni, parole comuni): vale anche per
    i nomi da trovare, così il richiamo riguarda ciò che il modulo cerca davvero."""
    misure = {t: Misura() for t in TIPI}
    meta = due_meta(edizioni)
    for qui, altra in ((0, 1), (1, 0)):
        r = Riconoscitore(maiuscole).impara(meta[altra], fase)
        note = chiavi_marcate(meta[altra])
        for e in meta[qui]:
            for testo, marcature in e.passi:
                veri = defaultdict(set)
                for a, b, tipo in marcature:
                    veri[a, b].add(tipo)
                    k = forma_nota(testo[a:b])
                    if k and k not in note and testo[a].isupper() and tipo in e.tipi and len(k) <= MASSIMO_PAROLE \
                            and accetta(testo, Nome(a, b, testo[a:b], tipo, 0.0, k)):
                        misure[tipo].da_trovare += 1
                for x in r.trova(testo):
                    if x.tipo in e.tipi and x.chiave not in note and len(x.chiave) <= MASSIMO_PAROLE and accetta(testo, x):
                        misure[x.tipo].punteggi.append((x.punteggio, x.tipo in veri.get((x.start, x.end), ())))
    for m in misure.values():
        m.scegli(richiesta)
    return misure
