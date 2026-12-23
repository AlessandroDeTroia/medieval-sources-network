"""Date scritte nel testo e non marcate: anno dell'era cristiana, con giorno, mese e indizione quando ci sono.

Le edizioni marcano di solito la data del documento (nell'intestazione o in un elemento ``date``), non le date
che il testo nomina dentro un passo: «anno Domini millesimo ducentesimo quadragesimo quinto, die XV aprilis,
tertie indictionis», «M°CC°XLV°», «il 20 aprile 1239». Questo modulo le trova e le riconduce a un intervallo
[inizio, fine] con la precisione (anno, mese, giorno) e una certezza, come le date marcate (``rfm.dates``).
Restano proposte: le decide un amministratore.

Come si legge:
- l'**anno** solo dopo una formula che lo introduce (anno, anno Domini, anno ab incarnatione, anno dominice
  incarnationis, anno a nativitate, anno salutis, nel/dell'anno…), in cifre arabe, in numeri romani (anche con
  ° e punti) o in parole latine, ordinali o cardinali («millesimo ducentesimo quadragesimo quinto»): un
  numero isolato può essere una pagina o una quantità;
- **giorno e mese** nella stessa clausola, con il computo progressivo o romano (calende, none, idi:
  Cappelli 1930, pp. 11-14), con ``rfm.dates.giorno_e_mese``; in italiano «20 aprile 1239», «aprile 1239»;
- l'**indizione** citata si confronta con quella della data trovata (stile bizantino per impostazione:
  Cappelli 1930, pp. 6-8). Se concorda la certezza sale, se discorda scende e lo si dice;
- lo **stile dell'anno** (Natività, Incarnazione, bizantino…) si riconduce a quello moderno con
  ``rfm.stili_anno`` dove uno studio lo attesta per la cancelleria o il luogo; se resta incerto la data è un
  intervallo. Non si convertono le date in italiano e gli anni in cifre arabe: possono essere già dell'editore.

Calendario giuliano; l'evidenza dice se l'anno è come nel testo o ricondotto allo stile moderno.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import calendar
import re
from dataclasses import asdict, dataclass, field
from datetime import date

from rfm import stili_anno
from rfm.dates import _MESE_RE, _mese, giorno_e_mese, indiction_in_text, indictions_in

MODULO = "rfm.date_nel_testo"
VERSIONE = "0.2"
ANNO_MINIMO, ANNO_MASSIMO = 500, 1600
FINESTRA = 90                    # caratteri dopo l'anno in cui cercare giorno, mese e indizione
CONTESTO = 200                   # caratteri attorno all'anno in cui cercare luogo e cancelleria dell'atto

# parole latine dei numeri, ordinali e cardinali, per radice; le più lunghe prima («nonagesim» prima di «non»)
_PAROLE = {
    "millesim": 1000, "mill": 1000,
    "ducentesim": 200, "ducent": 200, "trecentesim": 300, "trecent": 300, "quadringentesim": 400,
    "quadringent": 400, "quingentesim": 500, "quingent": 500, "sexcentesim": 600, "sescentesim": 600,
    "centesim": 100, "centum": 100,
    "vicesim": 20, "vigesim": 20, "viginti": 20, "tricesim": 30, "trigesim": 30, "triginta": 30,
    "quadragesim": 40, "quadraginta": 40, "quinquagesim": 50, "quinquaginta": 50, "sexagesim": 60,
    "sexaginta": 60, "septuagesim": 70, "septuaginta": 70, "octogesim": 80, "octuagesim": 80, "octoginta": 80,
    "nonagesim": 90, "nonaginta": 90,
    "undecim": 11, "duodecim": 12, "tertiodecim": 13, "terciodecim": 13, "quartodecim": 14, "quintodecim": 15,
    "sextodecim": 16, "septimodecim": 17, "decimoctav": 18, "decimonon": 19, "decim": 10, "decem": 10,
    "prim": 1, "unus": 1, "uno": 1, "secund": 2, "duo": 2, "terti": 3, "terci": 3, "tres": 3, "tribus": 3,
    "quart": 4, "quattuor": 4, "quatuor": 4, "quint": 5, "quinque": 5, "sext": 6, "sex": 6, "septim": 7,
    "septem": 7, "octav": 8, "octo": 8, "non": 9, "novem": 9,
}
_RADICI = sorted(_PAROLE, key=len, reverse=True)
_ROMANI = {"m": 1000, "d": 500, "c": 100, "l": 50, "x": 10, "v": 5, "i": 1}
_INTRO = re.compile(
    r"\b(?:anno|anni|a\.|nel(?:l')?|dell'anno|dell’anno)\s+"
    r"(?:(?:ab|a|de)\s+|incarnatione|incarnationis|nativitate|nativitatis|dominic[ae]|domini|dni\.?|d\.|christi|"
    r"salutis|gratie|gratiae|eiusdem|nostri|\s)*", re.I)
_PAROLA_NUM = re.compile(r"[a-z]+", re.I)
_MESI_IT = {"gennaio": 1, "febbraio": 2, "marzo": 3, "aprile": 4, "maggio": 5, "giugno": 6, "luglio": 7,
            "agosto": 8, "settembre": 9, "ottobre": 10, "novembre": 11, "dicembre": 12}
_DATA_IT = re.compile(r"\b(?:(?P<g>\d{1,2})°?\s+)?(?P<m>" + "|".join(_MESI_IT) + r")\s+(?P<a>\d{3,4})\b", re.I)


_FINE_CLAUSOLA = re.compile(r";|\.\s+(?=[A-Z])|\.$")
_MESE_SOLO = re.compile(rf"\bmens(?:e|is)\s+(?P<m>(?:{_MESE_RE})[a-z]*)\b", re.I)


_GIORNO_PAROLE = re.compile(
    rf"\b(?P<g>(?:[a-z]+\s+){{0,2}}?[a-z]+)\s+die\s+(?:mensis\s+)?(?P<m>(?:{_MESE_RE})[a-z]*)\b", re.I)


def giorno_in_parole(testo: str) -> tuple[int, int] | None:
    """(mese, giorno) da «quinto die mensis madii», «vicesimo secundo die iunii»; None se non c'è."""
    for m in _GIORNO_PAROLE.finditer(testo):
        parole = m.group("g").split()
        for i in range(len(parole)):                     # le ultime parole che sono numeri
            valori = [_valore_parola(p) for p in parole[i:]]
            if all(v is not None and v < 100 for v in valori):
                g, mese = sum(valori), _mese(m.group("m"))
                if mese and 1 <= g <= 31:
                    return mese, g
                break
    return None


def _mese_solo(testo: str) -> int | None:
    """Il mese senza giorno: «mense iulii», «mensis madii»."""
    m = _MESE_SOLO.search(testo)
    return _mese(m.group("m")) if m else None


@dataclass
class DataTrovata:
    start: int
    end: int
    testo: str
    not_before: str
    not_after: str
    precisione: str              # anno, mese, giorno o intervallo
    certezza: str                # high, medium o low (come le menzioni)
    metodo: str
    evidenza: dict = field(default_factory=dict)

    def come_dict(self) -> dict:
        return asdict(self)


def romano(s: str) -> int | None:
    """Numero romano, anche con ° e punti («M°CC°XLV°»); None se non lo è."""
    t = re.sub(r"[°º.\s]", "", s.lower()).replace("j", "i").replace("u", "v")
    if not t or any(c not in _ROMANI for c in t):
        return None
    tot = 0
    for i, c in enumerate(t):
        v = _ROMANI[c]
        tot += -v if i + 1 < len(t) and _ROMANI[t[i + 1]] > v else v
    return tot


def _uv(x: str) -> str:
    return x.lower().replace("j", "i").replace("v", "u")


_RADICI_UV = [(_uv(r), _PAROLE[r]) for r in _RADICI]


def _valore_parola(p: str) -> int | None:
    """Il valore di una parola numerale latina («vicesimo», «uicesimo», «quinto»), o None."""
    p = _uv(p)
    for r, v in _RADICI_UV:
        if p.startswith(r):
            return v
    return None


def anno_in_parole(testo: str) -> tuple[int, int] | None:
    """(anno, lunghezza letta) dalle parole latine all'inizio del testo: «millesimo ducentesimo quinto» → 1205."""
    tot, fine, letto = 0, 0, False
    pos = 0
    for m in _PAROLA_NUM.finditer(testo):
        if testo[pos:m.start()].strip(" ") not in ("", "et"):       # una virgola chiude l'anno
            break
        p = m.group(0)
        if p.lower() == "et":
            pos = m.end()
            continue
        v = _valore_parola(p)
        if v is None:
            break
        tot += v
        fine, letto, pos = m.end(), True, m.end()
    return (tot, fine) if letto else None


def _anno_dopo(testo: str, i: int) -> tuple[int, int, str] | None:
    """(anno, fine, metodo) del numero che comincia in ``i``."""
    resto = testo[i:]
    m = re.match(r"\d{3,4}\b", resto)
    if m:
        return int(m.group(0)), i + m.end(), "cifre arabe"
    m = re.match(r"[MDCLXVIJ][MDCLXVIJ°º.]*[MDCLXVIJ°º](?![a-z])", resto, re.I)
    if m and m.group(0).lower().startswith("m"):
        n = romano(m.group(0))
        if n:
            return n, i + m.end(), "numeri romani"
    p = anno_in_parole(resto)
    if p and p[0] >= 1000:
        return p[0], i + p[1], "parole latine"
    return None


def _intervallo(anno: int, mese: int | None = None, giorno: int | None = None) -> tuple[str, str, str]:
    if mese and giorno:
        d = date(anno, mese, giorno)
        return d.isoformat(), d.isoformat(), "giorno"
    if mese:
        return date(anno, mese, 1).isoformat(), date(anno, mese, calendar.monthrange(anno, mese)[1]).isoformat(), "mese"
    return date(anno, 1, 1).isoformat(), date(anno, 12, 31).isoformat(), "anno"


def trova(testo: str, anno_minimo: int = ANNO_MINIMO, anno_massimo: int = ANNO_MASSIMO,
          stile: str = "bizantina", occupati: list[tuple[int, int]] | None = None,
          stile_anno: str = stili_anno.AUTO, luogo: str | None = None,
          data_editore: tuple[date, date] | None = None) -> list[DataTrovata]:
    """Le date scritte nel testo, nell'ordine; ``occupati`` sono intervalli già marcati da saltare.

    ``stile`` è quello dell'indizione, ``stile_anno`` quello dell'anno («auto»: dal luogo e dalla cancelleria).
    ``luogo`` e ``data_editore`` sono il luogo e la data che l'edizione dà al documento."""
    out: list[DataTrovata] = []
    occupati = list(occupati or [])

    def libero(a: int, b: int) -> bool:
        return not any(a < y and x < b for x, y in occupati)

    for m in _DATA_IT.finditer(testo):                      # «20 aprile 1239», «aprile 1239»
        anno, mese = int(m.group("a")), _MESI_IT[m.group("m").lower()]
        giorno = int(m.group("g")) if m.group("g") else None
        if not (anno_minimo <= anno <= anno_massimo) or not libero(m.start(), m.end()):
            continue
        try:
            nb, na, prec = _intervallo(anno, mese, giorno)
        except ValueError:
            continue
        out.append(DataTrovata(m.start(), m.end(), m.group(0), nb, na, prec, "high", "data in italiano"))
        occupati.append((m.start(), m.end()))

    for m in _INTRO.finditer(testo):
        a = _anno_dopo(testo, m.end())
        if a is None:
            continue
        anno, fine, metodo = a
        if not (anno_minimo <= anno <= anno_massimo) or not libero(m.start(), fine):
            continue
        # la clausola finisce al punto e virgola o a un punto seguito da maiuscola («kal.», «ind.» non la chiudono)
        clausola = _FINE_CLAUSOLA.split(testo[fine:fine + FINESTRA])[0]
        prima = _FINE_CLAUSOLA.split(testo[max(0, m.start() - FINESTRA // 2):m.start()])[-1]
        gm = giorno_e_mese(clausola)
        n_ind = indiction_in_text(clausola)
        if gm is None and (gp := giorno_in_parole(clausola) or giorno_in_parole(prima)):
            gm = (*gp, "progressivo, in parole")
        if gm is None:
            gm = giorno_e_mese(prima)                       # «die XV aprilis, anno 1239»
        mese_solo = None if gm else _mese_solo(clausola) or _mese_solo(prima)
        certezza, evidenza = "medium", {"anno": anno, "metodo_anno": metodo, "calendario": "giuliano, anno come nel testo"}
        mese = giorno = None
        if gm:
            mese, giorno, computo = gm
            evidenza["computo"] = computo
            try:
                date(anno, mese, giorno)
            except ValueError:
                mese = giorno = None
        if mese is None and mese_solo:
            mese = mese_solo
            evidenza["computo"] = "solo il mese"
        nb, na, prec = _intervallo(anno, mese, giorno)
        concorda = None
        if metodo == "cifre arabe":
            evidenza["stile_anno"] = {"esito": "non convertita", "anno_scritto": anno,
                                      "motivo": "anno in cifre arabe: può essere già normalizzato dall'editore"}
        else:
            da_qui = max(0, m.start() - CONTESTO)
            letta = stili_anno.risolvi(anno, mese, giorno, testo=testo[da_qui:fine + CONTESTO],
                                       punto=m.start() - da_qui, clausola=testo[m.start():fine] + clausola, luogo=luogo, stile=stile_anno,
                                       indizione=n_ind, stile_indizione=stile, data_editore=data_editore)
            evidenza["stile_anno"], concorda = letta["evidenza"], letta["indizione_concorda"]
            if (letta["da"].isoformat(), letta["a"].isoformat()) != (nb, na):
                nb, na = letta["da"].isoformat(), letta["a"].isoformat()
                evidenza["calendario"] = "giuliano, anno ricondotto allo stile moderno"
                if nb != na:
                    prec = "intervallo"
        if n_ind:
            attese = indictions_in(nb, na, stile)
            if concorda is None:
                concorda = n_ind in attese
            evidenza["indizione"] = {"citata": n_ind, "stile": stile, "attesa": sorted(attese),
                                     "concorda": concorda}
            certezza = "high" if concorda else "low"
        fine_testo = fine
        if gm or n_ind:                                     # il testo della data arriva fino alla fine della clausola
            fine_testo = fine + len(clausola.rstrip(" ,"))
        out.append(DataTrovata(m.start(), fine_testo, testo[m.start():fine_testo].strip(), nb, na, prec, certezza,
                               metodo, evidenza))
        occupati.append((m.start(), fine_testo))
    out.sort(key=lambda d: d.start)
    return out
