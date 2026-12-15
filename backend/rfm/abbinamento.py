"""Abbinamento delle persone tra fonti: confronto su più campi con pesi stimati dai dati.

Il controllo dei duplicati confrontava solo i nomi (Jaro-Winkler) e segnalava come candidati anche
«Iohanne» e «Iohannes», due nomi di battesimo uguali che da soli non dicono nulla, e «Giovanni di
Mareri» e «Giovanni di Trani», due persone diverse. Qui ogni coppia si confronta su più campi, ciascuno
con un peso, nel modello di Fellegi e Sunter (1969):

- **nome di battesimo**, ricondotto alla stessa forma tra latino declinato e italiano (tavola in
  ``config/nomi.json``); l'accordo pesa di più se il nome è raro (pesi secondo la frequenza del valore:
  Fellegi e Sunter 1969; Winkler 1990);
- **aggiunta al nome**: cognome, soprannome o descrittore territoriale («de Nasellis», «di Trani»,
  «comes Sabaudie»), che nella prosopografia medievale è ciò che distingue gli omonimi
  (Keats-Rohan 1999); anche qui l'accordo pesa secondo la rarità, un disaccordo pesa contro;
- **titolo o ufficio** («conte», «marchio», «decano»);
- **vicini**: le persone citate nella stessa frase, confrontate per nome; due menzioni con gli stessi
  compagni sono più probabilmente la stessa persona (abbinamento relazionale: Willigan e Lynch 1982;
  Bhattacharya e Getoor 2007).

Le probabilità *u* (accordo per caso tra persone diverse) si stimano su coppie a caso di fonti diverse;
le probabilità *m* (accordo tra menzioni della stessa persona) sono valori dichiarati e modificabili,
perché con le fonti di oggi la stima con l'algoritmo EM (Jaro 1989; Enamorado et al. 2019) degenera (vedi
``M_PREDEFINITE``). La quota a priori segue il vincolo di una sola corrispondenza per persona. Ne viene la
probabilità che la coppia sia la stessa persona. Ogni campo resta scritto nell'evidenza con il suo peso,
perché l'abbinamento non sia una scatola nera (Mandemakers 2026): decide sempre un amministratore.

Un campo che manca in una delle due menzioni non pesa né a favore né contro.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import json
import math
import random
import re
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from rfm.similarity import jaro_winkler, normalize
from rfm.avanzamento import ciclo, contatore, fasi

MODULO = "rfm.abbinamento"
VERSIONE = "0.1"
CAMPI = ("nome", "aggiunta", "titolo", "vicini")
LIVELLI = {
    "nome": ("uguale", "simile", "diverso"),
    "aggiunta": ("concorda", "discorda"),
    "titolo": ("concorda", "discorda"),
    "vicini": ("molti", "uno", "nessuno"),
}
ACCORDI = {"uguale", "simile", "concorda", "molti", "uno"}
NOMI_CAMPI = {"nome": "nome di battesimo", "aggiunta": "cognome, soprannome o origine", "titolo": "titolo o ufficio",
              "vicini": "persone citate accanto"}
ROMANI = re.compile(r"^(?=[ivxl]+$)m{0,3}(cm|cd|d?c{0,3})(xc|xl|l?x{0,3})(ix|iv|v?i{0,3})$")


@lru_cache(maxsize=1)
def carica(percorso: str | None = None) -> dict:
    p = Path(percorso) if percorso else Path(__file__).parent / "config" / "nomi.json"
    cfg = json.loads(p.read_text(encoding="utf-8"))
    cfg["_desinenze"] = sorted(cfg["desinenze_latine"] + ["es"], key=len, reverse=True)
    cfg["_nomi_esatti"] = {ortografia(v): k for k, vs in cfg["nomi"].items() for v in vs + [k]}
    # per radice solo dove la radice è di un nome solo: «Giovanni» e «Giovanna» hanno la stessa radice
    per_radice: dict[str, set[str]] = {}
    for k, vs in cfg["nomi"].items():
        for v in vs + [k]:
            per_radice.setdefault(radice(v, cfg), set()).add(k)
    cfg["_nomi"] = {r: next(iter(ks)) for r, ks in per_radice.items() if len(ks) == 1}
    cfg["_titoli"] = {ortografia(v): k for k, vs in cfg["titoli"].items() for v in vs}
    cfg["_particelle"] = {ortografia(p) for p in cfg["particelle"]}
    cfg["_generici"] = {radice(g, cfg) for g in cfg["nomi_generici"]}
    return cfg


def ortografia(s: str) -> str:
    """Grafie equivalenti ricondotte: th → t, ph → f, y → i, ch → c, h muta tolta, doppie scempie."""
    s = normalize(s).replace("th", "t").replace("ph", "f").replace("y", "i").replace("ch", "c").replace("h", "")
    return re.sub(r"(.)\1+", r"\1", s)


def radice(parola: str, cfg: dict | None = None) -> str:
    """Senza la desinenza latina o italiana, se resta una radice di almeno tre lettere."""
    cfg = cfg or carica()
    s = ortografia(parola)
    for d in cfg.get("_desinenze") or sorted(cfg["desinenze_latine"] + ["es"], key=len, reverse=True):
        if s.endswith(d) and len(s) - len(d) >= 3:
            return s[: -len(d)]
    return s


def nome_canonico(parola: str, cfg: dict | None = None) -> str:
    cfg = cfg or carica()
    esatto = cfg["_nomi_esatti"].get(ortografia(parola))
    if esatto:
        return esatto
    r = radice(parola, cfg)
    return cfg["_nomi"].get(r, r)


@dataclass
class Nome:
    nome: str = ""
    aggiunte: list[str] = field(default_factory=list)
    titoli: set[str] = field(default_factory=set)
    generico: bool = False

    @property
    def chiave(self) -> str:
        """Chiave breve per riconoscere i vicini tra fonti: nome e prima aggiunta."""
        return f"{self.nome}|{self.aggiunte[0] if self.aggiunte else ''}"


def nudo(n: Nome) -> bool:
    """Solo il nome di battesimo, senza cognome, origine, ordinale o titolo: da solo non dice chi è."""
    return not n.aggiunte and not n.titoli


def analizza(etichetta: str, cfg: dict | None = None) -> Nome:
    """Nome di battesimo, aggiunte (cognome, soprannome, origine, ordinale) e titoli di un'etichetta."""
    cfg = cfg or carica()
    testo = etichetta or ""
    descrizioni = re.findall(r"\(([^)]*)\)", testo)
    testo = re.sub(r"\([^)]*\)", " ", testo)
    parti = testo.split(",")
    descrizioni += parti[1:]
    out = Nome()
    dopo_titolo = False
    for grezza in re.findall(r"[\w'’]+", parti[0]):
        p = ortografia(grezza.replace("’", "'"))
        if not p:
            continue
        if p in cfg["_titoli"]:
            out.titoli.add(cfg["_titoli"][p])
            dopo_titolo = True
            continue
        if p in cfg["_particelle"] or p in cfg["congiunzioni"]:
            continue
        romano = normalize(grezza)
        if out.nome and ROMANI.match(romano):
            out.aggiunte.append(f"#{romano}")           # ordinale: Federico II non è Federico I
            continue
        if not out.nome and not dopo_titolo:
            if len(p) < 3:                              # un'iniziale («I.») non è un nome da confrontare
                return out
            out.nome = nome_canonico(grezza, cfg)
            out.generico = radice(grezza, cfg) in cfg["_generici"]
            continue
        out.aggiunte.append(radice(grezza, cfg))
    parentela = {ortografia(x) for x in cfg.get("parentela", [])}
    for d in descrizioni:                               # dalle descrizioni si prendono solo i titoli,
        parole = [ortografia(x) for x in re.findall(r"[\w'’]+", d)]
        if parentela & set(parole):                     # e non quelli di un parente («nipote di Bertoldo marchese»)
            continue
        for grezza in re.findall(r"[\w'’]+", d):
            p = ortografia(grezza)
            if p in cfg["_titoli"]:
                out.titoli.add(cfg["_titoli"][p])
    return out


# ------------------------------------------------------------------ confronto di due menzioni
@dataclass
class Scheda:
    id: object
    fonti: frozenset
    etichetta: str
    nome: Nome
    vicini: frozenset = frozenset()


def scheda(id_: object, fonti, etichetta: str, chiavi_vicini=(), cfg: dict | None = None) -> Scheda:
    n = analizza(etichetta, cfg)
    return Scheda(id_, frozenset(fonti), etichetta, n, frozenset(k for k in chiavi_vicini if k != n.chiave))


def levenshtein(a: str, b: str) -> int:
    """Numero minimo di lettere da inserire, togliere o cambiare (Levenshtein 1966)."""
    if len(a) < len(b):
        a, b = b, a
    prima = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        ora = [i]
        for j, y in enumerate(b, 1):
            ora.append(min(prima[j] + 1, ora[j - 1] + 1, prima[j - 1] + (x != y)))
        prima = ora
    return prima[-1]


def stessa_aggiunta(x: str, y: str, quota: float = .25) -> bool:
    """Cognomi e luoghi d'origine: meno di una lettera su quattro diversa. Jaro-Winkler qui non basta,
    perché premia il prefisso e fa concordare «Monteforte» con «Montefeltro»; e a una lettera su quattro
    concorderebbero ancora «Martino» e «Martirano»."""
    return levenshtein(x, y) < quota * max(len(x), len(y))


def _aggiunte_concordano(a: list[str], b: list[str]) -> bool:
    ord_a, ord_b = {x for x in a if x.startswith("#")}, {x for x in b if x.startswith("#")}
    if ord_a and ord_b and not (ord_a & ord_b):
        return False
    pa, pb = [x for x in a if not x.startswith("#")], [x for x in b if not x.startswith("#")]
    if not pa or not pb:
        return bool(ord_a & ord_b)
    return any(stessa_aggiunta(x, y) for x in pa for y in pb)


def confronta(a: Scheda, b: Scheda) -> dict[str, str | None]:
    """Livello di accordo per campo; ``None`` quando il campo manca in una delle due."""
    na, nb = a.nome, b.nome
    if not na.nome or not nb.nome:
        nome = None
    elif na.nome == nb.nome:
        nome = "uguale"
    elif na.nome in carica()["nomi"] and nb.nome in carica()["nomi"]:
        nome = "diverso"                                # due nomi distinti della tavola: Corrado non è Corradino
    else:
        nome = "simile" if jaro_winkler(na.nome, nb.nome) >= 0.9 else "diverso"
    aggiunta = None if not na.aggiunte or not nb.aggiunte else (
        "concorda" if _aggiunte_concordano(na.aggiunte, nb.aggiunte) else "discorda")
    titolo = None if not na.titoli or not nb.titoli else ("concorda" if na.titoli & nb.titoli else "discorda")
    if not a.vicini or not b.vicini:
        vicini = None
    else:
        comuni = len(a.vicini & b.vicini)
        vicini = "molti" if comuni >= 2 else "uno" if comuni == 1 else "nessuno"
    return {"nome": nome, "aggiunta": aggiunta, "titolo": titolo, "vicini": vicini}


# ------------------------------------------------------------------ pesi
# Probabilità m: quanto spesso un campo concorda tra due menzioni della stessa persona. Valori editoriali
# dichiarati (modificabili nella politica dei controlli): con le fonti di oggi non si possono stimare con
# EM, che sulle coppie candidate (già scelte per nome uguale, con gli altri campi quasi sempre mancanti)
# converge su «tutte vere» (prova del 12 dicembre 2026: quota stimata 0,999 su 4103 coppie). È il caso in
# cui le corrispondenze vere sono rare tra le coppie e il modello non ha campi che le separino.
M_PREDEFINITE = {
    "nome": {"uguale": .95, "simile": .04, "diverso": .01},
    "aggiunta": {"concorda": .9, "discorda": .1},
    "titolo": {"concorda": .7, "discorda": .3},
    "vicini": {"molti": .2, "uno": .2, "nessuno": .6},
}


@dataclass
class Modello:
    """Probabilità m (dichiarate) e u (stimate), frequenze dei nomi e delle aggiunte, persone per fonte."""
    m: dict[str, dict[str, float]]
    u: dict[str, dict[str, float]]
    frequenze: dict[str, float]
    persone_per_fonte: dict[str, int]
    frequenze_aggiunte: dict[str, float] = field(default_factory=dict)

    def u_nome(self, nome: str) -> float:
        # un nome che porta il 10% delle persone concorda per caso in una coppia su dieci
        return max(self.frequenze.get(nome, 0.0), 1e-4)

    def u_aggiunta(self, a: Scheda, b: Scheda) -> float:
        """Rarità dell'aggiunta che concorda: «de Monte» pesa meno di «Filangerius»."""
        fa = [self.frequenze_aggiunte.get(x, 0.0) for x in a.nome.aggiunte
              for y in b.nome.aggiunte if x == y or (not x.startswith("#") and not y.startswith("#") and stessa_aggiunta(x, y))]
        return max(min(fa) if fa else self.u["aggiunta"]["concorda"], 1e-4)

    def pesi(self, livelli: dict[str, str | None], a: Scheda | None = None, b: Scheda | None = None) -> dict[str, float]:
        out = {}
        for c, lv in livelli.items():
            if lv is None:
                continue
            if c == "nome" and lv == "uguale" and a is not None:
                u = self.u_nome(a.nome.nome)
            elif c == "aggiunta" and lv == "concorda" and a is not None and b is not None:
                u = self.u_aggiunta(a, b)
            else:
                u = self.u[c][lv]
            peso = math.log2(self.m[c][lv] / u)
            # un accordo non è mai un indizio contro (monotonia: Winkler); succede solo con pochissimi dati
            out[c] = max(peso, 0.0) if lv in ACCORDI else peso
        return out

    def a_priori(self, a: Scheda, b: Scheda) -> float:
        """Al più una corrispondenza per persona: la quota di coppie vere non supera 1/(persone della
        fonte più grande) (Fellegi e Sunter 1969)."""
        n = max([self.persone_per_fonte.get(f, 1) for f in a.fonti | b.fonti] or [1])
        return 1 / max(n, 2)

    def probabilita(self, a: Scheda, b: Scheda, livelli: dict[str, str | None]) -> float:
        q = self.a_priori(a, b)
        logit = math.log2(q / (1 - q)) + sum(self.pesi(livelli, a, b).values())
        return 1 / (1 + 2 ** (-logit))


def _frequenze(schede: list[Scheda]) -> dict[str, float]:
    c = Counter(s.nome.nome for s in schede if s.nome.nome)
    tot = sum(c.values()) or 1
    return {k: v / tot for k, v in c.items()}


def _frequenze_aggiunte(schede: list[Scheda]) -> dict[str, float]:
    """Quota delle persone che portano ogni aggiunta (una volta per persona)."""
    c = Counter(x for s in schede for x in set(s.nome.aggiunte))
    tot = len(schede) or 1
    return {k: v / tot for k, v in c.items()}


def stima_u(schede: list[Scheda], coppie_a_caso: int = 20000, seme: int = 1) -> dict[str, dict[str, float]]:
    """Frequenza di ogni livello tra coppie a caso di fonti diverse: quasi tutte persone diverse."""
    rnd = random.Random(seme)
    conti = {c: Counter() for c in CAMPI}
    n = len(schede)
    if n >= 2:
        for _ in range(coppie_a_caso):
            a, b = schede[rnd.randrange(n)], schede[rnd.randrange(n)]
            if a is b or a.fonti & b.fonti:
                continue
            for c, lv in confronta(a, b).items():
                if lv is not None:
                    conti[c][lv] += 1
    # mezzo conteggio in più per livello: nessuna probabilità a zero (correzione additiva)
    return {c: {lv: (conti[c][lv] + .5) / (sum(conti[c].values()) + .5 * len(LIVELLI[c])) for lv in LIVELLI[c]} for c in CAMPI}


def stima(schede: list[Scheda], m: dict | None = None) -> Modello:
    per_fonte = Counter(f for s in schede for f in s.fonti)
    m_usate = {c: dict(M_PREDEFINITE[c], **((m or {}).get(c, {}))) for c in CAMPI}
    return Modello(m=m_usate, u=stima_u(schede), frequenze=_frequenze(schede), persone_per_fonte=dict(per_fonte),
                   frequenze_aggiunte=_frequenze_aggiunte(schede))


# ------------------------------------------------------------------ coppie candidate e giudizio
def candidate(schede: list[Scheda], con: set | None = None) -> list[tuple[Scheda, Scheda, dict]]:
    """Coppie di fonti diverse con nome di battesimo uguale o simile (blocchi sulle prime due lettere).

    Con ``con`` (identificativi di schede) solo le coppie in cui almeno una delle due è tra quelle: è il caso del
    confronto di una fonte con tutte le altre, dove le coppie tra due altre fonti non servono. Le coppie restano le
    stesse che si avrebbero senza, ma il lavoro scende da n² a k·n per blocco."""
    blocchi: dict[str, list[Scheda]] = {}
    for s in schede:
        if s.nome.nome and not s.nome.generico:
            blocchi.setdefault(s.nome.nome[:2], []).append(s)
    ordinati = [sorted(blocchi[k], key=lambda s: str(s.id)) for k in sorted(blocchi)]
    out: list = []
    if con is None:
        with contatore(sum(len(m) * (len(m) - 1) // 2 for m in ordinati), "coppie candidate") as conta:
            for membri in ordinati:
                _confronta_blocco(membri, out, conta)
        return out
    with contatore(sum(len(m) for m in ordinati if any(s.id in con for s in m)), "coppie candidate") as conta:
        for membri in ordinati:
            if any(s.id in con for s in membri):
                _confronta_con(membri, con, out, conta)
    return out


def _confronta_con(membri: list[Scheda], con: set, out: list, conta) -> None:
    for i, a in enumerate(membri):
        conta.avanza()
        if a.id not in con:
            continue
        for j, b in enumerate(membri):
            if j == i or (b.id in con and j < i):            # la coppia tra due schede di ``con`` una volta sola
                continue
            x, y = (a, b) if i < j else (b, a)                 # nell'ordine del blocco, come senza ``con``
            _valuta(x, y, out)


def _confronta_blocco(membri: list[Scheda], out: list, conta) -> None:
    for i, a in enumerate(membri):
        conta.avanza(len(membri) - i - 1)              # le coppie di ``a`` con chi lo segue nel blocco
        for b in membri[i + 1:]:
            _valuta(a, b, out)


def _valuta(a: Scheda, b: Scheda, out: list) -> None:
    if a.fonti & b.fonti:
        return                                  # stessa fonte: le voci distinte dell'indice sono volute
    lv = confronta(a, b)
    if lv["nome"] in ("uguale", "simile") and lv["aggiunta"] != "discorda":
        out.append((a, b, lv))
    elif lv["nome"] in ("uguale", "simile") and lv["vicini"] == "molti":
        out.append((a, b, lv))                  # aggiunte diverse ma stessi compagni: si guarda lo stesso


@dataclass
class Giudizio:
    a: Scheda
    b: Scheda
    probabilita: float
    peso: float
    campi: list[dict]
    esito: str                                  # «probabile» o «possibile»


def giudica(schede: list[Scheda], soglia_probabile: float = .9, soglia_possibile: float = .5,
            modello: Modello | None = None, nomi_nudi: str = "esclusi", con: set | None = None
            ) -> tuple[list[Giudizio], Modello]:
    """Le coppie sopra la soglia del «possibile». Un nome nudo da una delle due parti non diventa mai una coppia
    (``nomi_nudi="esclusi"``), oppure resta al più «possibile» (``"possibili"``)."""
    with fasi("coppie candidate", "stima del modello", "giudizio delle coppie", pesi=(3, 1, 1)) as fase:
        coppie = candidate(schede, con)
        fase("stima del modello")
        mod = modello or stima(schede)
        fase("giudizio delle coppie")
        return _giudica(coppie, mod, soglia_probabile, soglia_possibile, nomi_nudi)


def _giudica(coppie, mod, soglia_probabile, soglia_possibile, nomi_nudi):
    out = []
    for a, b, lv in ciclo(coppie, fase="giudizio delle coppie"):
        nudi = nudo(a.nome) or nudo(b.nome)
        if nudi and nomi_nudi == "esclusi":
            continue
        p = mod.probabilita(a, b, lv)
        if p < soglia_possibile:
            continue
        pesi = mod.pesi(lv, a, b)
        campi = [{"campo": c, "nome": NOMI_CAMPI[c], "livello": lv[c], "peso": round(pesi[c], 2),
                  "a": _valore(a, c), "b": _valore(b, c)} for c in CAMPI if lv[c] is not None]
        # il solo nome non basta mai per «probabile»: serve un altro campo che concordi
        altro = (lv["aggiunta"] == "concorda" or lv["titolo"] == "concorda" or lv["vicini"] in ("molti", "uno")) and not nudi
        out.append(Giudizio(a, b, round(p, 3), round(sum(pesi.values()), 2), campi,
                            "probabile" if p >= soglia_probabile and altro else "possibile"))
    out.sort(key=lambda g: (-g.probabilita, str(g.a.id), str(g.b.id)))
    return out, mod


def _valore(s: Scheda, campo: str) -> str:
    n = s.nome
    if campo == "nome":
        return n.nome
    if campo == "aggiunta":
        return " ".join(x.lstrip("#").upper() if x.startswith("#") else x for x in n.aggiunte)
    if campo == "titolo":
        return ", ".join(sorted(n.titoli))
    return f"{len(s.vicini)} persone"


def descrivi(g: Giudizio) -> str:
    """Una riga leggibile: il peso di ogni campo, positivo a favore e negativo contro."""
    parti = [f"{c['nome']} {c['livello']} {c['peso']:+.1f}" for c in g.campi]
    return f"{g.esito}, probabilità {g.probabilita:.2f}: " + "; ".join(parti)
