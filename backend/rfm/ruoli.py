"""Chi partecipa a un atto e con quale ruolo, letto dalle formule, senza dipendere dal database (REQ-ARR-12).

In un documento il ruolo dice più della compresenza: chi dà l'atto e chi lo sottoscrive come testimone non stanno sullo
stesso piano (de Valeriola, Ruffini-Ronzani, Cuvelier 2022; Lemercier 2015). Le parti fisse dell'atto lo dichiarano:

- autore: l'intitolazione («Fridericus, Dei gratia…») o il primo «Ego N.» dell'atto privato;
- testimone: le sottoscrizioni («Ego N. testis sum», «Signum manus N.» quando l'atto annuncia i testimoni) e gli
  elenchi («Testes sunt N., N. et N.», «presentibus N., N. et aliis»);
- giudice: «in presentia N. iudicis», «Ego N. iudex»;
- notaio o scrittore: «Quam te N. notarium scribere rogavi», «scripsit N. notarius»;
- cancelliere o datario: «Datum Neapoli per manus N.»: risponde della spedizione, non della volontà dell'atto;
- esecutore: «(N., castellano, mandatum quod mittat…)», i nominati «executores»;
- beneficiario: «vendo tibi N.», «N. militi exequtoria concessionis».

Le regole leggono solo nomi già marcati e lavorano a precisione prima che a copertura: tra la formula e il nome
possono esserci solo titoli ed epiteti, e il caso del nome deve accordarsi. Chi compare nell'atto senza una formula che ne
dica il ruolo resta soltanto nominato.

Di un testimone si dice anche se è della cerchia dell'autore o del beneficiario, ma solo quando il testo lo dichiara
(«consanguineo nostro», «filius meus») o un'altra relazione dell'atto lo lega a uno dei due; altrimenti non si sa
(Ruffini-Ronzani 2016: spesso non è noto chi dei due abbia scelto i testimoni).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import json
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path

from rfm import relazioni, titoli

CONFIG = Path(__file__).parent / "config" / "ruoli.json"
AUTORE, BENEFICIARIO, TESTIMONE, GIUDICE = "autore", "beneficiario", "testimone", "giudice"
SCRITTORE, DATARIO, ESECUTORE = "scrittore", "datario", "esecutore"
#: le cerchie possibili di un testimone; vuota quando non si sa
CERCHIE = {AUTORE: "della cerchia dell'autore", BENEFICIARIO: "della cerchia del beneficiario"}


@dataclass(frozen=True)
class Partecipazione:
    segmento: int                # posto del passo nell'atto
    soggetto: object
    ruolo: str
    certezza: str
    prova: str
    estremi: tuple[int, int]
    cerchia: str = ""            # di un testimone: autore, beneficiario o niente


@lru_cache(maxsize=4)
def carica(path: str | Path = CONFIG) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def resp(modulo: str) -> str:
    """Chi risponde di una partecipazione: il modulo che la produce e la versione di queste regole."""
    return f"{modulo}, ruoli v{carica()['version']}"


@lru_cache(maxsize=1)
def _ammesse() -> frozenset:
    lx = titoli.lessico()
    return frozenset(lx.forme) | lx.epiteti | frozenset(carica()["titoli_in_piu"])


@lru_cache(maxsize=64)
def _re(formula: str, maiuscole: bool = False) -> re.Pattern:
    return re.compile(formula, 0 if maiuscole else re.I)


@lru_cache(maxsize=1)
def _intitolazione() -> re.Pattern:
    return _re(relazioni.carica()["fedelta"]["emittente"]["formula"])


def _parole(testo: str) -> list[str]:
    return [titoli._nuda(w) for w in re.findall(r"\w+\.?", testo)]


def _solo_titoli(tra: str, altre: Iterable[str] = ()) -> bool:
    """Tra una formula e un nome (o tra un nome e il suo ufficio) ci sono solo titoli ed epiteti?"""
    if re.search(r"[;:()†]", tra):
        return False
    ammesse, altre = _ammesse(), set(altre)
    return all(w in ammesse or w.rstrip(".") in ammesse or w.rstrip(".") in altre for w in _parole(tra))


def _casi(testo: str, m) -> frozenset:
    prima = re.match(r"\w+", testo[m.start:m.end])
    return titoli._casi(prima.group()) if prima else titoli.TUTTI


def _persone(menzioni: Iterable) -> list:
    out = []
    for m in sorted((m for m in menzioni if m.kind == "person"), key=lambda m: (m.start, -m.end)):
        if not out or m.start >= out[-1].end:
            out.append(m)
    return out


def _subito_dopo(testo: str, da: int, persone: list, casi: set[str] | None = None):
    """La prima persona dopo una formula, se in mezzo ci sono solo titoli e il caso si accorda."""
    m = next((p for p in persone if p.start >= da), None)
    if m is None or m.start - da > 80 or not _solo_titoli(testo[da:m.start]) or re.search(r"[.,]\s*$", testo[da:m.start]) and "," in testo[da:m.start]:
        return None
    return m if casi is None or _casi(testo, m) & casi else None


def _tratto_del_nome(testo: str, m, persone: list, quanto: int = 70) -> str:
    """Ciò che segue un nome fino alla virgola forte, al punto o alla persona seguente."""
    dopo = next((p.start for p in persone if p.start >= m.end), len(testo))
    return re.split(r"(?<=\w{4})\.\s|[;:†]", testo[m.end:min(dopo, m.end + quanto)])[0]


def _ufficio(testo: str, m, persone: list, parole: Sequence[str]) -> bool:
    """Il nome ha accanto uno di questi uffici, prima o dopo, con in mezzo solo titoli?"""
    prec = max((p.end for p in persone if p.end <= m.start), default=0)
    prima = re.split(r"[,;:.†]", testo[max(prec, m.start - 40):m.start])[-1]
    casi, forme = _casi(testo, m), titoli.lessico().forme

    def suo(w: str) -> bool:                                 # «Mathias notarius iudicis Lionii filius»: il giudice è Lionio
        w = w if w in parole else w.rstrip(".")
        return w in parole and bool(forme[w].casi & casi if w in forme else True)

    if any(suo(w) for w in _parole(prima)[-3:]):
        return True
    dopo = _tratto_del_nome(testo, m, persone)
    dopo = re.sub(r"^\s+(?:de|di)\s+(?:(?:sancto|sancta|monte|castro|rocca)\s+)?\w+", "", dopo, flags=re.I)
    for w in _parole(re.split(r",\s*(?:et|qui|que)\b", dopo)[0]):
        if suo(w):
            return True
        if w not in _ammesse() and w.rstrip(".") not in _ammesse():
            return False
    return False


def _nuova(n: int, testo: str, m, ruolo: str, certezza: str, da: int | None = None, a: int | None = None, cerchia: str = "") -> Partecipazione:
    da, a = min(m.start, m.start if da is None else da), max(m.end, m.end if a is None else a)
    return Partecipazione(n, m.entity, ruolo, certezza, testo[da:a], (da, a), cerchia)


# ------------------------------------------------------------------ sottoscrizioni
def _clausole(testo: str) -> list[tuple[int, int]]:
    """Le sottoscrizioni di un passo, una per croce o per «Ego» e «Signum» dopo un punto."""
    c = carica()["sottoscrizione"]
    tagli = sorted({m.end() if m.group().strip() else m.start() for m in _re(c["apre"], True).finditer(testo)} | {0})
    return [(a, b) for a, b in zip(tagli, [*tagli[1:], len(testo)]) if testo[a:b].strip(" †+✠☩")]


def sottoscrizioni(n: int, testo: str, persone: list, annunciati: bool, esclusi: set) -> list[Partecipazione]:
    cfg = carica()
    c, out = cfg["sottoscrizione"], []
    for a, b in _clausole(testo):
        if b - a > c["lunghezza_massima"]:
            continue
        forma = _re(c["forma"]).match(testo, a, b)
        croce = testo[a - 1:a] in tuple("†+✠☩")
        if not forma and not croce:
            continue
        m = _subito_dopo(testo, forma.end() if forma else a, [p for p in persone if p.end <= b])
        if m is None:
            continue
        clausola = testo[a:b]
        dopo = testo[m.end:b]
        if re.search(r"\bqui\s+(?:et\s+)?(?:supra|scribere|hoc)\b", clausola) and not _re(c["testimone"]).search(dopo) \
                and not _ufficio(testo, m, persone, cfg["giudice"]["parole"]):
            continue                                         # «Ego qui supra Robertus»: è già nell'atto, con la sua parte
        if _re(c["testimone"]).search(clausola):
            if re.search(r"\btestor\b", clausola) and _ufficio(testo, m, persone, cfg["giudice"]["parole"]):
                out.append(_nuova(n, testo, m, GIUDICE, "high", a, b))
            elif m.entity not in esclusi:
                out.append(_nuova(n, testo, m, TESTIMONE, "high", a, b))
        elif _ufficio(testo, m, persone, cfg["giudice"]["parole"]):
            out.append(_nuova(n, testo, m, GIUDICE, "high", a, b))
        elif _re(c["scrive"]).search(dopo):
            out.append(_nuova(n, testo, m, SCRITTORE, "high", a, b))
        elif forma and annunciati and m.entity not in esclusi and not _re(c["acconsente"]).search(clausola) \
                and not _ufficio(testo, m, persone, cfg["scrittore"]["notaio"]):
            out.append(_nuova(n, testo, m, TESTIMONE, "medium", a, b))
    return out


# ------------------------------------------------------------------ elenchi di testimoni
def _voci(testo: str, da: int, a: int, persone: list, casi: set[str]) -> list[tuple]:
    """Le persone di un elenco: ognuna apre una voce, dopo la formula, una virgola o una congiunzione."""
    c = carica()["elenco"]
    out, inizio = [], da
    dentro = [p for p in persone if da <= p.start and p.end <= a]
    for i, m in enumerate(dentro):
        tra = testo[inizio:m.start]
        pezzi = re.split(r",|(?<=\w{4})\.\s|\b(?:et|ac|necnon|item|atque)\b", tra)
        prima = pezzi[-1]
        parole = [w.rstrip(".") for w in _parole(prima)]
        inizio = m.end
        if i and len(pezzi) == 1:                            # «Chunradus Metensis»: ancora la voce di prima
            continue
        if set(parole) & set(c["parentela"]) or not _solo_titoli(prima):
            continue
        proprio = testo[m.start:m.end]
        if parole and parole[-1] in c["di_luogo"] and proprio.lower().endswith(("ie", "ensis", "is", "e")) and " " not in proprio \
                and not re.match(r"\s*(?:epi|archi|dux|com)", testo[m.end:]):
            continue                                         # «dux Austrie», «dominus Sydonis» marcati come persone
        if not _casi(testo, m) & casi:
            continue
        fine = dentro[i + 1].start if i + 1 < len(dentro) else a
        out.append((m, re.split(r",|\bet\b", testo[m.end:fine])[0], prima))
    return out


def elenchi(segmenti: Sequence[tuple[str, list]], esclusi: set) -> list[Partecipazione]:
    c, giudice = carica()["elenco"], carica()["giudice"]
    out: list[Partecipazione] = []
    for tipo, casi, certezza in (("nominativo", {"nom"}, "high"), ("ablativo", {"abl"}, "high"), ("presenti", {"abl"}, "medium")):
        formula = _re(c[tipo], tipo == "nominativo")
        for n, (testo, menzioni) in enumerate(segmenti):
            for x in formula.finditer(testo):
                qui, da, aperto = n, x.end(), True
                trovate = []
                while aperto and qui < len(segmenti) and qui - n <= c["segmenti_di_seguito"]:
                    t, ms = segmenti[qui]
                    fine = _re(c["chiude"], True).search(t, da)
                    a = min(fine.start() if fine else len(t), da + c["massimo"])
                    if tipo == "presenti" and not trovate and _subito_dopo(t, da, _persone(ms), casi) is None:
                        break
                    for m, dopo, prima in _voci(t, da, a, _persone(ms), casi):
                        nostro = set(_parole(f"{prima} {dopo}")) & set(c["nostri"])
                        if tipo == "presenti" and _ufficio(t, m, _persone(ms), giudice["parole"]):
                            trovate.append(_nuova(qui, t, m, GIUDICE, giudice["certezza"]))
                            continue
                        trovate.append(_nuova(qui, t, m, TESTIMONE, certezza, cerchia=AUTORE if nostro else ""))
                    aperto = fine is None and tipo != "presenti"
                    qui, da = qui + 1, 0
                out += [p for p in trovate if p.soggetto not in esclusi]
    return out


# ------------------------------------------------------------------ gli altri ruoli
def _primo_ego(segmenti: Sequence[tuple[str, list]]) -> list[Partecipazione]:
    """«Ego Robbertus Franciscus…»: chi parla nell'atto privato. Con «Nos», anche chi segue tra virgole e congiunzioni."""
    c = carica()["autore"]
    prima = ""
    for n, (testo, menzioni) in enumerate(segmenti):
        certo = _re(c["certo_e"]).search(testo)
        x = re.search(r"\b(ego|nos)\s+", testo, re.I)
        if certo and (x is None or certo.start() <= x.start()):
            m = _subito_dopo(testo, certo.end(), _persone(menzioni))
            return [_nuova(n, testo, m, AUTORE, c["certezza"], certo.start())] if m else []
        if x is None:
            prima += testo
            continue
        # chi parla l'ha già detto un'intitolazione che la fonte non ha marcato («Fridericus … rex»); oppure è il cancelliere
        if _re(c["sovrano"]).search(prima + testo[:x.start()]) or _re(c["non_apre"]).search(testo, x.end(), x.end() + 260):
            return []
        persone = _persone(menzioni)
        m = _subito_dopo(testo, x.end(), persone, {"nom"})
        if m is None or len(testo) - m.end < c["testo_minimo"]:
            return []
        vicino = set(_parole(testo[x.end():m.start] + " " + _tratto_del_nome(testo, m, persone, c["finestra"])))
        if vicino & set(c["mai_dopo"]):                      # il giudice o il notaio che racconta l'atto di altri
            return []
        out = [_nuova(n, testo, m, AUTORE, c["certezza"], x.start())]
        if x.group(1).lower() == "nos":
            for b in persone[persone.index(m) + 1:]:
                if not re.fullmatch(r"\s*(?:,|et|,\s*et|ac)\s+", testo[m.end:b.start]) or "nom" not in _casi(testo, b):
                    break
                out.append(_nuova(n, testo, b, AUTORE, c["certezza"], x.start()))
                m = b
        return out
    return []


def _corpo(n: int, testo: str, persone: list, autori: set, con_ego: bool) -> list[Partecipazione]:
    """I ruoli detti dentro il testo dell'atto: giudice, scrittore, datario, esecutore, beneficiario."""
    cfg, out = carica(), []
    g, s, e, b = cfg["giudice"], cfg["scrittore"], cfg["esecutore"], cfg["beneficiario"]
    for x in _re(g["davanti"]).finditer(testo):
        m = _subito_dopo(testo, x.end(), persone, {"gen", "abl", "acc"})
        if m and _ufficio(testo, m, persone, g["parole"]):
            out.append(_nuova(n, testo, m, GIUDICE, g["certezza"], x.start()))
    for x in _re(s["te"]).finditer(testo):
        m = _subito_dopo(testo, x.end(), persone)
        if m and (y := _re(s["dopo_te"]).search(testo, m.end, m.end + 120)) and "." not in testo[m.end:y.start()].rstrip("."):
            out.append(_nuova(n, testo, m, SCRITTORE, s["certezza"], x.start(), y.end()))
    for x in _re(s["scripsit"]).finditer(testo):
        m = _subito_dopo(testo, x.end(), persone, {"nom"})
        if m:
            out.append(_nuova(n, testo, m, SCRITTORE, s["certezza"], x.start()))
    for m in persone:
        if (y := re.match(r"[^.;:†]{0,60}?\bscripsit\b", testo[m.end:])) and _ufficio(testo, m, persone, s["notaio"]) \
                and "nom" in _casi(testo, m) and not any(m.end <= p.start < m.end + y.end() for p in persone):
            out.append(_nuova(n, testo, m, SCRITTORE, s["certezza"], None, m.end + y.end()))
    datate = [x for x in _re(cfg["datario"]["prima"], True).finditer(testo)]
    for x in datate:
        if m := _subito_dopo(testo, x.end(), persone, {"gen", "abl"}):
            out.append(_nuova(n, testo, m, DATARIO, cfg["datario"]["certezza"], x.start()))
    for x in _re(s["mani"]).finditer(testo):
        if any(x.end() == d.end() for d in datate):
            continue
        m = _subito_dopo(testo, x.end(), persone, {"gen", "abl"})
        if m and _ufficio(testo, m, persone, s["notaio"]) and (y := _re(s["dopo_mani"]).search(testo, m.end, m.end + 110)) \
                and not any(m.end <= p.start < y.start() for p in persone):
            out.append(_nuova(n, testo, m, SCRITTORE, s["certezza"], x.start(), y.end()))
    for formula, ruolo, certezza in ((e["mandato"], ESECUTORE, e["certezza"]), (b["concesso"], BENEFICIARIO, b["certezza"])):
        for x in _re(formula).finditer(testo):
            prima = [p for p in persone if p.end <= x.start()][-1:]
            tra = testo[prima[0].end:x.start()] if prima else ""
            if prima and len(tra) <= 90 and not re.search(r"[;:()]|\w{4}\.\s|\bquod\b|\binquisitio\b", tra) and "dat" in _casi(testo, prima[0]) \
                    and re.fullmatch(r"[\s(\[«\"]*", _senza_titoli(testo[:prima[0].start])):
                out.append(_nuova(n, testo, prima[0], ruolo, certezza, None, x.end()))
    for x in _re(e["nominati"]).finditer(testo):
        if m := _subito_dopo(testo, x.end(), persone):
            out.append(_nuova(n, testo, m, ESECUTORE, e["certezza"], x.start()))
    if con_ego:
        for x in _re(b["a_te"]).finditer(testo):
            m = _subito_dopo(testo, x.end(), persone, {"dat"})
            if m and m.entity not in autori and not _ufficio(testo, m, persone, (*g["parole"], *s["notaio"])) \
                    and not _re(b["mai_dopo"]).search(testo, m.end, m.end + 90):    # «tibi Paulo notario scribere rogavimus»
                out.append(_nuova(n, testo, m, BENEFICIARIO, b["certezza"], x.start()))
    return out


def _senza_titoli(testo: str) -> str:
    """Il testo prima di un nome che apre il regesto: vuoto se erano solo titoli («(Nobili domino»)."""
    return "" if _solo_titoli(testo.replace("(", " ").replace("[", " ")) else testo


def partecipazioni(segmenti: Sequence[tuple[str, list]], emittente: object | None = None,
                   legami: Iterable[tuple[object, object]] = ()) -> list[Partecipazione]:
    """Chi partecipa a un atto. ``segmenti`` sono i passi in ordine, con le menzioni; ``emittente`` è chi l'intitolazione
    nomina (``rfm.relazioni.emittente``); ``legami`` le coppie di schede che altre relazioni dell'atto già uniscono.

    Una persona ha ogni ruolo una volta sola, nel primo passo che lo dice con la certezza più alta."""
    testi = [(t, _persone(ms)) for t, ms in segmenti]
    trovate: list[Partecipazione] = []
    if emittente is not None:
        detto = [(n, testo, m) for n, (testo, persone) in enumerate(testi) for m in persone if m.entity == emittente]
        # dove l'intitolazione lo nomina, non nel regesto che la precede
        trovate += [_nuova(n, testo, m, AUTORE, "high") for n, testo, m in
                    [x for x in detto if _intitolazione().match(x[1], x[2].end)][:1] or detto[:1]]
        con_ego = False
    else:
        trovate += _primo_ego(segmenti)
        con_ego = bool(trovate)
    autori = {p.soggetto for p in trovate}
    for n, (testo, persone) in enumerate(testi):
        trovate += _corpo(n, testo, persone, autori, con_ego)
    noti = autori | {p.soggetto for p in trovate if p.ruolo in (SCRITTORE, BENEFICIARIO)}
    annunciati = any(_re(carica()["sottoscrizione"]["annunciati"]).search(t) for t, _ in testi)
    for n, (testo, persone) in enumerate(testi):
        trovate += sottoscrizioni(n, testo, persone, annunciati, noti)
    trovate += elenchi(segmenti, autori)

    beneficiari = {p.soggetto for p in trovate if p.ruolo == BENEFICIARIO}
    uniti = {frozenset(x) for x in legami}
    out: dict[tuple, Partecipazione] = {}
    for p in trovate:
        if p.ruolo == TESTIMONE and not p.cerchia:
            di = [r for r, chi in ((AUTORE, autori), (BENEFICIARIO, beneficiari))
                  if any(frozenset((p.soggetto, y)) in uniti for y in chi)]
            p = replace(p, cerchia=di[0] if len(di) == 1 else "")
        gia = out.get((p.soggetto, p.ruolo))
        if gia is None or (gia.certezza != "high" and p.certezza == "high"):
            out[p.soggetto, p.ruolo] = p
        elif p.cerchia and not gia.cerchia:
            out[p.soggetto, p.ruolo] = replace(gia, cerchia=p.cerchia)
    return sorted(out.values(), key=lambda p: (p.segmento, p.estremi))
