"""Chi fa che cosa a chi nelle cronache, senza dipendere dal database (REQ-ARR-22).

Ogni azione raccontata è un'asserzione soggetto–azione–oggetto, come nelle triplette semantiche di Franzosi (1998) e nella
codifica del *Liber de Regno Sicilie* di Fernández-Aceves (2017): ha una **direzione** (chi agisce e verso chi), un
**segno** (1 aiuto o accordo, -1 ostilità, 0 né l'uno né l'altro) e il **passo**. I verbi ammessi sono in
rfm/config/azioni.json, ognuno con il tipo di relazione, il valore («cattura», «consiglio», «ambasceria») e il caso o la
preposizione che regge.

Come le altre regole del modulo delle relazioni, anche queste leggono solo le menzioni già marcate e parlano solo se tra le due
ci sono le sole parole della formula, più titoli e pochi avverbi. Le due menzioni sono di persona o di gruppo; i luoghi in mezzo
(«apud Beneventum») non contano. Una parola in più fa tacere la regola.

- attivo: «Manfredus Fredericum cepit», «cepit rex Guillelmum», con soggetto al nominativo, oggetto nel caso retto dal verbo e
  verbo dello stesso numero del soggetto: «Fridericus et Karolus ceperunt Petrum» non dà un'azione del solo Carlo;
- passivo: «Corradinus captus est a Karolo»: agisce Carlo;
- **tentativi**: «voluit capere», «conatus est» danno la stessa relazione, dichiarata come tentativo; un giuramento chiesto e
  rifiutato («fidelitatem facere noluit») è un tipo a sé, mai una fedeltà;
- **rotture**: «rebellavit contra», «recessit a fidelitate» dicono solo la rottura. Non se ne ricava una fedeltà precedente, che
  la fonte non data;
- **gruppi**: «Panormitani» resta una scheda collettiva, e non diventa un legame con singole persone. Un gruppo che la fonte
  non marca («quidam barones») non dà nulla.

Negazioni e ipotesi («non», «si», «ne») prima dell'azione fanno tacere la regola.
Vedi docs/relazioni-dalle-cronache.md.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

CONFIG = Path(__file__).parent / "config" / "azioni.json"
ATTORI = ("person", "group", "institution")
#: segni che chiudono la frase o ne aprono un'altra: l'azione non li attraversa
CONFINE = re.compile(r"[;:()\[\]!?/—–«»“”\"<>]|\.(?=\s+[A-ZÀ-Þ]|\s*$)")
#: «non solum excommunicavit, sed etiam privavit» non è una negazione
NON_SOLO = re.compile(r"\bnon\s+(?:solum|modo|tantum)\b", re.I)
#: un luogo che la fonte non marca: «apud Sanctum Germanum»
LUOGO = re.compile(r"\b(?:apud|aput|in)\s+[A-ZÀ-Þ]\w+(?:\s+[A-ZÀ-Þ]\w+)?")
INFINITO = re.compile(r"(?:[aei]re|[aei]ri)$")
PAROLA = re.compile(r"[^\W\d_][\w\u0300-\u036f]*")
DECLINATI = ("us", "a", "um", "i", "e", "ae", "os", "as", "is", "o", "am")


@dataclass(frozen=True)
class Verbo:
    voce: int                    # posto in «verbi»
    numero: str                  # s, p, o "" se la forma non lo dice
    modo: str                    # attivo, passivo, participio, deponente, infinito


@dataclass(frozen=True)
class Azione:
    tipo: str
    valore: str
    segno: int
    soggetto: object
    oggetto: object
    certezza: str
    inizio: int
    fine: int
    tentativo: bool = False


def grafia(w: str) -> str:
    """Una grafia sola per le varianti medievali: «uicit» e «vicit», «praecepit» e «precepit», «nuncios» e «nuntios»."""
    w = "".join(c for c in unicodedata.normalize("NFD", w.lower()) if not unicodedata.combining(c))    # «Luͦdewicus»
    w = w.replace("v", "u").replace("j", "i").replace("y", "i").replace("æ", "e").replace("ę", "e").replace("œ", "e")
    return re.sub(r"c(?=i[aeou])", "t", w.replace("ae", "e").replace("oe", "e"))


def _in_grafia(x, chiave: str = ""):
    """La configurazione nella stessa grafia, tranne ciò che si mostra."""
    if chiave in ("tipo", "valore", "rifiutato", "valore_rifiuto", "regge", "tipi_segno", "certezza", "certezza_lontano", "tentato",
                  "description", "maiuscole_ammesse"):
        return x
    if isinstance(x, dict):
        return {k: _in_grafia(v, k) for k, v in x.items()}
    if isinstance(x, list):
        return [_in_grafia(v) for v in x]
    return grafia(x) if isinstance(x, str) else x


@lru_cache(maxsize=4)
def carica(path: str | Path = CONFIG) -> dict:
    """La configurazione con l'indice delle forme: ogni parola verbale → le voci di cui può essere forma."""
    cfg = _in_grafia(json.loads(Path(path).read_text(encoding="utf-8")))
    forme: dict[str, set[Verbo]] = {}

    def metti(parola: str, *v) -> None:
        forme.setdefault(parola, set()).add(Verbo(*v))

    for n, v in enumerate(cfg["verbi"]):
        for tema in v.get("perfetto", ()):
            for numero, desinenze in (("s", cfg["desinenze"]["perfetto_singolare"]), ("p", cfg["desinenze"]["perfetto_plurale"])):
                for d in desinenze:
                    metti(tema + d, n, numero, "attivo")
            if tema.endswith("au"):                          # «excommunicarunt»
                metti(tema[:-1] + "runt", n, "p", "attivo")
        for w in v.get("presente", ()):
            metti(w, n, "p" if w.endswith(("nt", "ntur")) else "s", "attivo")
            if "acc" in v["regge"] and w.endswith("t"):      # «capit», «capitur»
                metti(w + "ur", n, "p" if w.endswith("nt") else "s", "passivo")
        for modo in ("participio", "deponente"):
            for tema in v.get(modo, ()):
                for d in DECLINATI:
                    metti(tema + d, n, "", modo)
        for w in v.get("infinito", ()):
            metti(w, n, "", "infinito")
    cfg["forme"] = forme
    cfg["nomi"] = {w for v in cfg["verbi"] for w in v.get("nomi", ())}
    cfg["tentati"] = {t + d for t in cfg["tentare"]["deponente"] for d in ("us", "a", "i", "e")}
    return cfg


def segno(tipo: str) -> int | None:
    """Il segno di un tipo di azione: 1 aiuto o accordo, -1 ostilità, 0 né l'uno né l'altro; ``None`` se il tipo non è un'azione."""
    return carica()["tipi_segno"].get(tipo)


def valori() -> set[str]:
    """Tutto ciò che un'azione può dire di sé: «cattura», «consiglio», «ambasceria»… e «tentativo»."""
    cfg = carica()
    return {v[k] for v in cfg["verbi"] for k in ("valore", "valore_rifiuto") if k in v} | {cfg["tentato"]}


def descrivi(tipo: str, valore: str) -> dict | None:
    """Per l'interfaccia: che azione è, con il segno, e se la fonte la dà come tentata. Dopo una correzione del tipo vale il segno
    del tipo nuovo, e il valore letto dal modulo non si ripete se quel tipo non lo ammette."""
    s = segno(tipo)
    if s is None:
        return None
    cfg = carica()
    coda = f" ({cfg['tentato']})"
    tentativo = valore.endswith(coda)
    valore = valore.removesuffix(coda)
    ammessi = {(v["tipo"], v["valore"]) for v in cfg["verbi"]} | {(v["rifiutato"], v["valore_rifiuto"]) for v in cfg["verbi"] if "rifiutato" in v}
    return {"valore": valore if (tipo, valore) in ammessi else "", "segno": s, "tentativo": tentativo}


# ------------------------------------------------------------------ casi
def _prima(nome: str) -> str:
    return (_parole(nome) or [""])[0]


def _caso(cfg: dict, nome: str, caso: str, kind: str, titoli: list[str]) -> bool:
    """Il nome può stare in quel caso? I nomi di gruppo sono al plurale. Un nome senza desinenza latina («Saladin») vale solo
    con un titolo che dica il caso."""
    w, t = _prima(nome), cfg["titoli"]
    for x in reversed(titoli):                               # il titolo più vicino che dica un caso solo o pochi
        casi = {c for c in t if c != "indifferenti" and x in t[c]}
        if casi and x not in t["indifferenti"]:
            chiara = any(_desinenza(cfg, w, c, kind) for c in ("nom", "acc", "gen", "dat", "abl"))
            return caso in casi and (kind == "person" and len(casi) == 1 and not chiara or _desinenza(cfg, w, caso, kind))
    return w in t[caso] or _desinenza(cfg, w, caso, kind)


def _desinenza(cfg: dict, w: str, caso: str, kind: str) -> bool:
    if kind != "person":
        return w.endswith({"nom": ("i", "es", "e", "ae"), "acc": ("os", "es", "as"), "dat": ("is", "ibus"), "abl": ("is", "ibus"),
                           "gen": ("orum", "arum", "ium", "um")}[caso])
    if caso == "nom":
        return w in cfg["nominativi_in_o"] or w.endswith(("us", "es", "x", "r", "a", "as"))
    if caso == "gen":
        return w.endswith(("i", "is", "e", "ae"))
    if caso == "acc":
        return w.endswith(("um", "em", "am", "im", "en"))
    if caso == "dat":
        return w not in cfg["nominativi_in_o"] and w.endswith(("o", "i", "e", "ae"))
    return w not in cfg["nominativi_in_o"] and w.endswith(("o", "e", "a", "i"))


# ------------------------------------------------------------------ azione
def _riconosci(cfg: dict, parole: list[str]) -> list[tuple[dict, str, str, bool, bool]]:
    """Che cosa dicono le parole del verbo: ``(voce, numero, voce verbale, tentativo, rifiuto)``. Le parole devono servire tutte."""
    parole = [w for w in parole if w not in cfg["avverbi"] or w in cfg["nomi"]]
    ess = {**dict.fromkeys(cfg["essere"]["singolare"], "s"), **dict.fromkeys(cfg["essere"]["plurale"], "p")}
    numero_essere, tentativo, rifiuto, reggente = "", False, False, ""
    resto, verbi = [], []
    for w in parole:
        if w in ess:
            if numero_essere:
                return []
            numero_essere = ess[w]
        elif w in cfg["tentati"] or w in cfg["tentare"]["singolare"] or w in cfg["tentare"]["plurale"]:
            tentativo, reggente = True, "" if w in cfg["tentati"] else "s" if w in cfg["tentare"]["singolare"] else "p"
        elif w in cfg["rifiutare"]["singolare"] or w in cfg["rifiutare"]["plurale"]:
            rifiuto, reggente = True, "s" if w in cfg["rifiutare"]["singolare"] else "p"
        elif w in cfg["forme"]:
            verbi.append(w)
        else:
            resto.append(w)
    if len(verbi) != 1 or (tentativo and rifiuto):
        return []
    out = []
    for f in sorted(cfg["forme"][verbi[0]], key=lambda f: f.voce):
        v = cfg["verbi"][f.voce]
        nomi = set(v.get("nomi", ()))
        extra = [w for w in resto if w not in v.get("ammette", ())]
        if bool(nomi) != bool(extra) or any(w not in nomi for w in extra):
            continue
        if (tentativo or rifiuto) != (f.modo == "infinito"):
            continue
        if f.modo in ("attivo", "passivo") and numero_essere:
            continue
        if f.modo == "deponente" and not numero_essere:
            continue                                         # «Petrus, Karolum secutus, …»: il verbo reggente è un altro
        if rifiuto and "rifiutato" not in v:
            continue
        out.append((v, reggente or f.numero or numero_essere, "passivo" if f.modo in ("participio", "passivo") else "attivo", tentativo, rifiuto))
    return out


def _senza_luoghi(cfg: dict, testo: str, da: int, a: int, luoghi: list) -> list[str] | None:
    """Le parole tra due menzioni, senza i luoghi e i popoli di un titolo («apud Beneventum», «rex Anglorum»)."""
    pezzi, k = [], da
    for m in luoghi:
        if m.start < k or m.end > a:
            continue
        pezzi += _parole(LUOGO.sub(" ", testo[k:m.start]))
        dopo = _parole(testo[m.end:a])[:1]
        vicine = pezzi[-cfg["massimo_luogo"]:]
        prep = next((i for i in range(1, len(vicine) + 1) if vicine[-i] in cfg["preposizioni_di_luogo"]), 0)
        if prep and not any(w in cfg["forme"] for w in vicine[-prep:]):    # «in dicta urbe felici Panormi»
            del pezzi[-prep:]
        elif not (pezzi and _titolo(cfg, pezzi[-1]) or dopo and _titolo(cfg, dopo[0])):
            return None                                      # un luogo che non è né complemento né parte di un titolo
        k = m.end
    return pezzi + _parole(LUOGO.sub(" ", testo[k:a]))


def _parole(testo: str) -> list[str]:
    testo = NON_SOLO.sub(" ", testo)
    return [grafia(w) for w in PAROLA.findall(testo)]


def _titolo(cfg: dict, w: str) -> bool:
    return any(w in t for c, t in cfg["titoli"].items() if c != "indifferenti")


def _di_un_titolo(cfg: dict, testo: str, m) -> bool:
    """Il popolo in un titolo, «rex Anglorum», «Francorum regis»: non agisce lui."""
    if m.kind == "person" or not _prima(testo[m.start:m.end]).endswith(("orum", "arum", "ium", "onum", "ie", "iae")):
        return False
    prima, dopo = _parole(testo[max(0, m.start - 30):m.start])[-1:], _parole(testo[m.end:m.end + 30])[:1]
    return any(w and _titolo(cfg, w[0]) and w[0] not in ("dicti", "predicti", "ipsi", "omnes", "omnium") for w in (prima, dopo))


def _togli(parole: list[str], ammesse, dal_fondo: bool = False) -> tuple[list[str], list[str]]:
    """``(tolte, resto)``: le parole ammesse in testa, o in coda."""
    if dal_fondo:
        i = len(parole)
        while i and parole[i - 1] in ammesse:
            i -= 1
        return parole[i:], parole[:i]
    i = 0
    while i < len(parole) and parole[i] in ammesse:
        i += 1
    return parole[:i], parole[i:]


REGGE = {"acc": "acc", "dat": "dat", "ad": "acc", "contra": "acc", "cum": "abl", "acc_a": "abl", "gen_fedelta": "gen"}


def _preposizioni(cfg: dict, regge: str) -> tuple[str, ...]:
    return {"ad": ("ad",), "contra": tuple(cfg["contra"]), "cum": ("cum",), "acc_a": tuple(cfg["agente"])}.get(regge, ())


def _regge(cfg: dict, regge: str, davanti: list[str]) -> tuple[bool, list[str]]:
    """Le parole davanti al complemento finiscono con ciò che il verbo chiede? Restituisce anche ciò che resta."""
    if regge == "gen_fedelta":                               # «a fidelitate regis Petri»
        if len(davanti) >= 2 and davanti[-1] in cfg["fedelta_gen"] and davanti[-2] in cfg["agente"]:
            return True, davanti[:-2]
        return False, davanti
    prep = _preposizioni(cfg, regge)
    if prep:
        return (True, davanti[:-1]) if davanti and davanti[-1] in prep else (False, davanti)
    vietate = {"ad", "cum", "a", "ab", "pro", "de", "per", "sub", "in", "ex", "sine", *cfg["contra"]}
    fuori = _togli(davanti, {w for c, t in cfg["titoli"].items() if c != "indifferenti" for w in t}, True)[1]
    return not (fuori and fuori[-1] in vietate), davanti     # «de ipso Petro mandaverat»: non a Pietro


def _numero(kind: str, numero: str) -> bool:
    return not numero or numero == ("s" if kind == "person" else "p")


def azioni(testo: str, menzioni: list, cfg: dict | None = None) -> list[Azione]:
    """Le azioni tra due menzioni di persona o di gruppo consecutive, luoghi a parte."""
    cfg = cfg or carica()
    ms = sorted(menzioni, key=lambda m: (m.start, -m.end))
    attori = [m for m in ms if m.kind in ATTORI and not _di_un_titolo(cfg, testo, m)
              and _parole(testo[max(0, m.start - 30):m.start])[-1:] != ["sanctus"]]          # «sanctus Petrus elegit»: non è lui
    luoghi = [m for m in ms if m not in attori and not any(x.start < m.end and m.start < x.end for x in attori)]
    out: list[Azione] = []
    visti: set[tuple] = set()
    for n, (a, b) in enumerate(zip(attori, attori[1:])):
        if b.start < a.end or a.entity == b.entity or CONFINE.search(testo[a.end:b.start]):
            continue
        tra = _senza_luoghi(cfg, testo, a.end, b.start, luoghi)
        if tra is None:
            continue
        # prima di a: fino alla menzione precedente o al confine di frase
        inizio = attori[n - 1].end if n else 0
        davanti = _parole(CONFINE.split(testo[min(inizio, a.start):a.start])[-1])
        limite = attori[n + 2].start if n + 2 < len(attori) else len(testo)
        coda = CONFINE.split(testo[b.end:max(limite, b.end)])[0]
        x = _coppia(cfg, testo, a, b, tra, davanti, coda)
        if x is None:
            continue
        v, soggetto, oggetto, tentativo, rifiuto, dopo = x
        tipo = v["rifiutato"] if rifiuto else v["tipo"]
        valore = v["valore_rifiuto"] if rifiuto else v["valore"]
        chiave = (tipo, soggetto.entity, oggetto.entity, valore, tentativo)
        if chiave in visti:                                  # la stessa cosa detta due volte nella frase conta una volta
            continue
        visti.add(chiave)
        out.append(Azione(tipo, f"{valore} ({cfg['tentato']})" if tentativo else valore, cfg["tipi_segno"][tipo], soggetto.entity,
                          oggetto.entity, cfg["certezza"], a.start, b.end + dopo, tentativo))
    return out


def _coppia(cfg: dict, testo: str, a, b, tra: list[str], davanti: list[str], coda: str):
    """La sola lettura possibile delle parole intorno a due menzioni, o niente se sono più d'una o nessuna."""
    clausola = re.split(r",", testo[max(0, a.start - 160):a.start])[-1]
    if any(w in cfg["ipotesi"] for w in _parole(CONFINE.split(clausola)[-1])):
        return None
    na, nb = testo[a.start:a.end], testo[b.start:b.end]
    ta, _ = _togli(davanti, {w for c, t in cfg["titoli"].items() if c != "indifferenti" for w in t}, True)
    if _altro(cfg, davanti, ta) or _ablativo_assoluto(davanti, ta, na):
        return None
    verbali = {*cfg["forme"], *cfg["tentati"], *(w for k in ("essere", "tentare", "rifiutare") for n in ("singolare", "plurale")
                                                for w in cfg[k][n])}
    parole = [(grafia(m.group()), m.end()) for m in PAROLA.finditer(coda)]
    code = [(0, 0, [])]                                      # fin dove le parole dopo b possono far parte del verbo
    for n in range(1, min(cfg["massimo_dopo"], len(parole)) + 1):
        fine = parole[n - 1][1]
        if "," in coda[:fine]:
            break
        if parole[n - 1][0] in verbali:
            code.append((n, fine, _dopo(cfg, [w for w, _ in parole[:n]])))
    for lettore in (lambda tail: _leggi(cfg, a, b, na, nb, ta, davanti, tra, tail),
                    lambda tail: _lontano(cfg, a, b, na, nb, ta, tra, testo[a.end:b.start], tail)):
        letture = {}
        for n, fine, tail in code:
            seguente = parole[n][0] if n < len(parole) else ""
            for v, chi, verso, tent, rif in lettore(tail):
                if "vuole_dopo" in v and seguente not in v["vuole_dopo"]:             # «misit ad regem, ut…»: un messaggio
                    continue
                if v.get("non_con_infinito") and INFINITO.search(seguente):         # «cepit Petrum impugnare»: cominciò
                    continue
                letture[(v["tipo"], v["valore"], chi.entity, verso.entity)] = (v, chi, verso, tent, rif, fine)
        if letture:
            return list(letture.values())[-1] if len({(k[0], *k[2:]) for k in letture}) == 1 else None
    return None


def _dopo(cfg: dict, parole: list[str]) -> list[str]:
    """Le parole dopo il secondo nome, senza i suoi titoli e un complemento di luogo: «a Clemente summo pontifice Rome coronatur»."""
    _, parole = _togli(parole, {w for c, t in cfg["titoli"].items() if c != "indifferenti" for w in t} - cfg["nomi"])
    if len(parole) > 2 and parole[0] in ("in", "apud", "aput"):
        for k in (2, 3):
            if len(parole) > k and parole[k] in cfg["forme"] and parole[1] not in cfg["forme"]:
                return parole[k:]
    return parole


def _ablativo_assoluto(davanti: list[str], ta: list[str], nome: str) -> bool:
    """«Occiso Foca a Sergio coronatus»: Foca è all'ablativo, e chi è incoronato è un altro."""
    prima = davanti[:len(davanti) - len(ta)][-1:]
    return bool(prima) and prima[0].endswith(("to", "so", "ta", "sa")) and _prima(nome).endswith(("a", "o"))


def _altro(cfg: dict, davanti: list[str], ta: list[str]) -> bool:
    """Il primo nome dipende da un'altra parola: «filius regis Petri cepit…», «milites Karoli»."""
    resto = davanti[:len(davanti) - len(ta)]
    return bool(resto) and resto[-1] in cfg["parente_di"]


def _lontano(cfg: dict, a, b, na: str, nb: str, ta: list[str], tra: list[str], crudo: str, tail: list[str]):
    """Il soggetto resta quello della frase anche se tra lui e il verbo c'è altro: «Karolus Romam venit et a Clemente
    coronatur». Il complemento e il verbo stanno comunque insieme, e in mezzo non c'è nulla che possa essere un altro soggetto
    né una subordinata."""
    c, t = cfg["lontano"], cfg["titoli"]
    if not _caso(cfg, na, "nom", a.kind, ta) or len(tra) > c["massimo_parole"]:
        return
    if any(w not in c["maiuscole_ammesse"] for w in re.findall(r"\b[A-ZÀ-Þ]\w+", LUOGO.sub(" ", crudo))):     # un nome che la fonte non marca
        return
    for caso_b in ("acc", "dat", "abl", "gen"):
        tb, pre = _togli(tra, set(t[caso_b]), True)
        if not _caso(cfg, nb, caso_b, b.kind, tb):
            continue
        if caso_b == "dat" and b.kind == "person" and not tb and not _prima(nb).endswith("o"):
            continue                                         # «filio Karoli dixit»: Karoli è un genitivo
        for i in range(1, len(pre) + 1):
            prima, resto = pre[:i], pre[i:]
            fuori = _togli(prima, {w for x, y in t.items() if x != "indifferenti" for w in y}, True)[1]
            if (fuori or prima)[-1] in c["non_ultima"] or any(_altro_soggetto(cfg, w) for w in prima):
                continue
            for v, numero, voce, tent, rif in _con_verbo(cfg, resto, tail, caso_b, "attivo"):
                if numero and _numero(a.kind, numero):
                    yield v, a, b, tent, rif
            if resto and caso_b == "abl" and resto[-1] in cfg["agente"]:
                for v, numero, voce, tent, rif in _riconosci(cfg, [*resto[:-1], *tail]):
                    if voce == "passivo" and not tent and "acc" in v["regge"] and _numero(a.kind, numero):
                        yield v, b, a, tent, rif


def _altro_soggetto(cfg: dict, w: str) -> bool:
    c = cfg["lontano"]
    return w in c["mai"] or w in cfg["ipotesi"] or w in cfg["titoli"]["nom"] and w not in cfg["titoli"]["indifferenti"] \
        or w.endswith(("tas", "tio", "tudo", "cio")) or w.endswith("us") and not w.endswith(("tus", "sus", "ibus", "xus"))


def _leggi(cfg: dict, a, b, na: str, nb: str, ta: list[str], davanti: list[str], tra: list[str], tail: list[str]):
    """Le letture possibili: ``(voce, chi agisce, verso chi, tentativo, rifiuto)``."""
    t, liberi = cfg["titoli"], set(cfg["avverbi"])
    for caso_b in ("nom", "acc", "dat", "abl", "gen"):
        tb, pre = _togli(tra, set(t[caso_b]), True)
        if not _caso(cfg, nb, caso_b, b.kind, tb):
            continue
        # il primo agisce, il secondo è il complemento
        _, resto = _togli(pre, set(t["nom"]) | liberi)
        rel = bool(resto) and resto[0] in cfg["relativi"]["plurale" if a.kind != "person" else "singolare"]
        if rel:
            _, resto = _togli(resto[1:], liberi)
        soggetto = not _antecedente_incerto(cfg, na, a.kind, ta, davanti) if rel else _caso(cfg, na, "nom", a.kind, ta)
        if caso_b != "nom" and soggetto:
            for v, numero, voce, tent, rif in _con_verbo(cfg, resto, tail, caso_b, "attivo"):
                if _numero(a.kind, numero):
                    yield v, a, b, tent, rif
            # «Corradinus captus est a Karolo», «captus fuit per dominum Karolum»: agisce il secondo
            if resto and (caso_b == "abl" and resto[-1] in cfg["agente"] or caso_b == "acc" and resto[-1] == "per"):
                for v, numero, voce, tent, rif in _riconosci(cfg, [*resto[:-1], *tail]):
                    if voce == "passivo" and not tent and "acc" in v["regge"] and _numero(a.kind, numero) \
                            and (numero or resto[-1] != "per"):
                        yield v, b, a, tent, rif
        if caso_b == "nom" and not rel:                      # il secondo agisce, il primo è il complemento
            yield from _inverso(cfg, a, b, na, nb, ta, davanti, pre, tail)


def _solo_genitivo(cfg: dict, nome: str, kind: str, titoli: list[str]) -> bool:
    """«Tancredi, qui…»: il relativo può riferirsi a un nome prima del genitivo («filius Tancredi, qui»)."""
    if any(w in cfg["titoli"]["gen"] and w not in ("dicti", "predicti", "praedicti") for w in titoli):
        return True
    w = _prima(nome)
    return w in cfg["titoli"]["gen"] or w.endswith(("orum", "arum") if kind != "person" else ("i", "is", "ae", "e"))


def _antecedente_incerto(cfg: dict, nome: str, kind: str, titoli: list[str], davanti: list[str]) -> bool:
    """«Possessiones Alberti, quem…» può riferirsi solo ad Alberto, «amicum Alberti, quem…» anche all'amico."""
    if not _solo_genitivo(cfg, nome, kind, titoli):
        return False
    prima = davanti[:len(davanti) - len(titoli)][-1:]
    return not prima or prima[0] in cfg["parente_di"] or prima[0].endswith(("us", "um", "em", "o", "er", "or", "is", "a", "am"))


def _con_verbo(cfg: dict, resto: list[str], tail: list[str], caso: str, voce_attesa: str):
    """I verbi che reggono il complemento con le parole che gli stanno davanti."""
    for regge, c in REGGE.items():
        if c != caso:
            continue
        ok, prima = _regge(cfg, regge, resto)
        if not ok:
            continue
        for v, numero, voce, tent, rif in _riconosci(cfg, [*prima, *tail]):
            if voce == voce_attesa and regge in v["regge"] and (regge != "acc_a" or _ammette_a(cfg, v, [*prima, *tail])):
                yield v, numero, voce, tent, rif


def _ammette_a(cfg: dict, v: dict, parole: list[str]) -> bool:
    """«Recessit a Petro» è una partenza, «defecit a Petro» una rottura."""
    solo = v.get("acc_a_solo")
    return not solo or any(w.startswith(tuple(solo)) for w in parole)


def _inverso(cfg: dict, a, b, na: str, testo_b: str, ta: list[str], davanti: list[str], pre: list[str], tail: list[str]):
    """Il complemento prima del soggetto: «Guillelmum cepit Henricus», «contra Petrum Karolus processit»."""
    titoli = {w for c, t in cfg["titoli"].items() if c != "indifferenti" for w in t}
    _, resto = _togli(pre, titoli)                           # «Karolum, quem predictus Sergius coronavit»
    plurale = "plurale" if a.kind != "person" else "singolare"
    caso = next((c for c, forme in cfg["relativi_oggetto"][plurale].items() if resto and resto[0] in forme), None)
    if caso:
        if not _antecedente_incerto(cfg, na, a.kind, ta, davanti):
            for v, numero, voce, tent, rif in _riconosci(cfg, [*_togli(resto[1:], titoli)[1], *tail]):
                if voce == "attivo" and caso in v["regge"] and _numero(b.kind, numero):
                    yield v, b, a, tent, rif
        return
    fuori = davanti[:len(davanti) - len(ta)] if ta else davanti
    for regge, caso in REGGE.items():
        if not _caso(cfg, na, caso, a.kind, ta):
            continue
        ok, _ = _regge(cfg, regge, fuori)
        if not ok:
            continue
        _, resto = _togli(pre, cfg["titoli"][caso])
        for v, numero, voce, tent, rif in _riconosci(cfg, [*resto, *tail]):
            if v.get("doppio_accusativo") and _prima(testo_b).endswith("es"):         # «Severum constituit Cesares»
                continue
            if voce == "attivo" and regge in v["regge"] and _numero(b.kind, numero) and (
                    regge != "acc_a" or _ammette_a(cfg, v, [*resto, *tail])):
                yield v, b, a, tent, rif
    if fuori and fuori[-1] in cfg["agente"] and _caso(cfg, na, "abl", a.kind, ta):       # «a Karolo captus est Corradinus»
        _, resto = _togli(pre, cfg["titoli"]["abl"])
        for v, numero, voce, tent, rif in _riconosci(cfg, [*resto, *tail]):
            if voce == "passivo" and not tent and not rif and "acc" in v["regge"] and _numero(b.kind, numero):
                yield v, a, b, tent, rif
