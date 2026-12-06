"""Normalizzazione delle date TEI (att.datable.w3c) in intervalli notBefore/notAfter.

Una data della fonte diventa sempre un intervallo chiuso [inizio, fine] con la sua
precisione e la certezza dichiarata dalla fonte: «1041» vale 1041-01-01/1041-12-31,
«1292-01» il mese intero, «1276-09-04» il giorno. Così le date di precisione diversa
restano confrontabili e utilizzabili per l'assegnazione aoristica nelle analisi
temporali (Ratcliffe 2000; Crescioli, D'Andrea e Niccolucci 2000), senza inventare
una precisione che la fonte non ha.

Riferimenti: TEI Consortium, P5 Guidelines, §13.4 (att.datable, att.datable.w3c) e
cap. 21 (certezza e responsabilità); ISO 8601-1:2019; Library of Congress, Extended
Date/Time Format (EDTF) 2019, per precisione e incertezza.

Calendario: i valori sono registrati come compaiono nella fonte (per il Mezzogiorno
medievale anno e giorno del calendario giuliano, con l'anno già ricondotto dall'editore
allo stile moderno), senza conversione al gregoriano; ``datetime.date`` serve solo a
ordinare e confrontare.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from __future__ import annotations

import calendar
import re
from datetime import date

_W3C = re.compile(r"^(-?\d{4})(?:-(\d{2})(?:-(\d{2}))?)?$")

PRECISIONE = {1: "anno", 2: "mese", 3: "giorno"}


def parse_w3c(value: str | None) -> tuple[date, date, str] | None:
    """Converte un valore W3C (AAAA, AAAA-MM, AAAA-MM-GG) nell'intervallo che copre.

    Restituisce (inizio, fine, precisione) oppure None se il valore manca o non è valido.
    """
    if not value:
        return None
    m = _W3C.match(value.strip())
    if not m:
        return None
    year = int(m.group(1))
    if year < 1:
        return None
    try:
        if m.group(3):
            d = date(year, int(m.group(2)), int(m.group(3)))
            return d, d, PRECISIONE[3]
        if m.group(2):
            month = int(m.group(2))
            last = calendar.monthrange(year, month)[1]
            return date(year, month, 1), date(year, month, last), PRECISIONE[2]
    except ValueError:
        return None
    return date(year, 1, 1), date(year, 12, 31), PRECISIONE[1]


def interval(when: str | None = None, not_before: str | None = None, not_after: str | None = None,
             from_: str | None = None, to: str | None = None) -> dict:
    """Intervallo di una data TEI con tutti i suoi attributi.

    @when prevale; altrimenti si combinano @notBefore/@from (inizio) e @notAfter/@to (fine).
    Il risultato ha ``not_before`` e ``not_after`` in ISO 8601 (o None), la ``precisione``
    e ``valido``: False se un valore presente non è interpretabile.
    """
    out = {"not_before": None, "not_after": None, "precisione": None, "valido": True}
    if when:
        p = parse_w3c(when)
        if p is None:
            out["valido"] = False
            return out
        out.update(not_before=p[0].isoformat(), not_after=p[1].isoformat(), precisione=p[2])
        return out
    start, end = not_before or from_, not_after or to
    if not (start or end):
        return out
    ps, pe = parse_w3c(start), parse_w3c(end)
    if (start and ps is None) or (end and pe is None):
        out["valido"] = False
        return out
    out["not_before"] = ps[0].isoformat() if ps else None
    out["not_after"] = pe[1].isoformat() if pe else None
    out["precisione"] = "intervallo"
    return out


# ---------------------------------------------------------------- indizione
# Inizio dell'anno indizionale secondo gli stili in uso nel Mezzogiorno (Cappelli 1930, pp. 6-8;
# Pratesi 1979): bizantina o greca dal 1° settembre, bedana o cesarea dal 24 settembre,
# romana o pontificia dal 1° gennaio (talvolta dal 25 dicembre, qui non distinta).
STILI_INDIZIONE = {"bizantina": (9, 1), "bedana": (9, 24), "romana": (1, 1)}

_ORDINALI = {
    "prim": 1, "secund": 2, "terti": 3, "terci": 3, "quart": 4, "quint": 5, "sext": 6, "septim": 7,
    "octav": 8, "non": 9, "decim": 10, "undecim": 11, "duodecim": 12,
}
_ROMANI = {"i": 1, "v": 5, "x": 10}
_ORD_RE = r"(?:(?:terti|terci|quart|quint)\w*\s*decim\w*|[a-z]+)"
_IND_RE = re.compile(
    rf"\b(?:(?P<a>{_ORD_RE}|[ivx]+)\.?\s+ind(?:ictionis|ictione|ictio|\.|\b)"
    rf"|ind(?:ictionis|ictione|ictio|\.)\s+(?P<b>{_ORD_RE}|[ivx]+)\b)", re.I)


def _roman(s: str) -> int | None:
    s = s.lower()
    if not s or any(c not in _ROMANI for c in s):
        return None
    total = 0
    for i, c in enumerate(s):
        v = _ROMANI[c]
        total += -v if i + 1 < len(s) and _ROMANI[s[i + 1]] > v else v
    return total


def _ordinal(s: str) -> int | None:
    s = s.lower().replace(" ", "")
    if "decim" in s and not s.startswith(("decim", "undecim", "duodecim")):
        unit = _ordinal(s.split("decim")[0])
        return 10 + unit if unit else None
    for stem in sorted(_ORDINALI, key=len, reverse=True):
        if s.startswith(stem):
            return _ORDINALI[stem]
    return _roman(s)


def indiction_in_text(text: str | None) -> int | None:
    """Numero d'indizione citato in una clausola di datazione («quinte indictionis», «V ind.», «indictione nona»)."""
    for m in _IND_RE.finditer(text or ""):
        n = _ordinal(m.group("a") or m.group("b"))
        if n and 1 <= n <= 15:
            return n
    return None


def indiction(d: date, stile: str = "bizantina") -> int:
    """Indizione di una data (giuliana, anno in stile moderno) secondo lo stile indicato."""
    month, day = STILI_INDIZIONE[stile]
    year = d.year + (1 if (stile != "romana" and (d.month, d.day) >= (month, day)) else 0)
    return (year + 2) % 15 + 1


def indictions_in(not_before: str, not_after: str, stile: str = "bizantina") -> set[int]:
    """Indizioni coperte da un intervallo (al più due per un mese o un anno)."""
    a, b = date.fromisoformat(not_before), date.fromisoformat(not_after)
    out = {indiction(a, stile), indiction(b, stile)}
    month, day = STILI_INDIZIONE[stile]
    for y in range(a.year, b.year + 1):
        try:
            change = date(y, month, day)
        except ValueError:  # pragma: no cover - date fisse valide
            continue
        if a <= change <= b:
            out.add(indiction(change, stile))
    return out


# ------------------------------------------------------------- data dalla clausola
# Mesi nelle forme dei registri angioini (aprelis, madii, iunii…) e computo del giorno: progressivo
# («XV aprilis», «ultimo aprelis») o romano (calende, none, idi, «pridie»), secondo Cappelli 1930,
# pp. 11-14 (calendario romano) e pp. 6-8 (indizione); Pratesi 1979 per la datazione dei documenti.
_MESI = [
    ("ian|ien|gen", 1), ("febr", 2), ("mart|marc", 3), ("apr|aprel", 4), ("mai|mad", 5), ("iun|iuni|jun", 6),
    ("iul|jul", 7), ("aug|agust", 8), ("sept|setem|settem", 9), ("oct|octo|ottob", 10), ("nov", 11), ("dec|dic", 12),
]
_MESE_RE = "|".join(f"(?:{p})" for p, _ in _MESI)
_GIORNO_RE = re.compile(
    rf"\b(?:die\s+)?(?P<g>[ivxl]+|primo|ultimo|penultimo)\s+(?:die\s+)?(?:mensis\s+)?(?P<m>(?:{_MESE_RE})[a-z]*)\b", re.I)
_ROMANO_RE = re.compile(
    rf"\b(?P<g>[ivxl]+|pridie)\.?\s+(?P<t>kal\w*|non\w*|id\w*)\.?\s+(?P<m>(?:{_MESE_RE})[a-z]*)\b", re.I)
_GIORNI_MESE = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]   # febbraio: si controlla sull'anno


def _mese(parola: str) -> int | None:
    p = parola.lower().replace("j", "i")
    for prefissi, n in _MESI:
        if any(p.startswith(x) for x in prefissi.split("|")):
            return n
    return None


def giorno_e_mese(text: str | None) -> tuple[int, int, str] | None:
    """Giorno e mese di una clausola come (mese, giorno, computo); None se non ci sono o sono incerti.

    «XV aprelis» → (4, 15, "progressivo"); «ultimo aprelis» → (4, 30, …); «X kal. maii» → (4, 22, "romano");
    «idus martii» o «pridie non. iunii» nel computo romano. Le calende contano anche il giorno di arrivo.
    """
    t = text or ""
    m = _ROMANO_RE.search(t) or re.search(rf"\b(?P<g>)(?P<t>kal\w*|non\w*|id\w*)\.?\s+(?P<m>(?:{_MESE_RE})[a-z]*)\b", t, re.I)
    if m:
        mese = _mese(m.group("m"))
        if mese is None:
            return None
        termine = m.group("t").lower()[:1]
        idi = 15 if mese in (3, 5, 7, 10) else 13
        g = m.group("g").lower()
        n = 2 if g == "pridie" else (_roman(g) if g else 1)
        if not n:
            return None
        if termine == "k":                       # calende del mese indicato: si conta nel mese precedente
            prec = 12 if mese == 1 else mese - 1
            if n == 1:
                return mese, 1, "romano"
            giorno = _GIORNI_MESE[prec - 1] - (0 if prec != 2 else 1) + 2 - n
            return (prec, giorno, "romano") if giorno >= 1 else None
        base = idi if termine == "i" else idi - 8
        giorno = base - n + 1
        return (mese, giorno, "romano") if giorno >= 1 else None
    m = _GIORNO_RE.search(t)
    if not m:
        return None
    mese = _mese(m.group("m"))
    g = m.group("g").lower()
    if mese is None:
        return None
    giorno = {"primo": 1}.get(g) or (_GIORNI_MESE[mese - 1] - (1 if mese == 2 else 0) if g == "ultimo"
                                     else _GIORNI_MESE[mese - 1] - (2 if mese == 2 else 1) if g == "penultimo"
                                     else _roman(g))
    if not giorno or giorno > _GIORNI_MESE[mese - 1]:
        return None
    return mese, giorno, "progressivo"


def deduci_data(text: str | None, anno_da: int, anno_a: int, stile: str = "bizantina") -> dict | None:
    """Data della clausola quando il testo dà giorno, mese e indizione ma non l'anno.

    Tra gli anni dell'arco dichiarato dall'edizione si tengono quelli in cui il giorno cade
    nell'indizione citata; la data si deduce solo se l'anno è uno. Senza indizione o con più anni
    possibili restituisce None (la data resta assente).
    """
    gm = giorno_e_mese(text)
    n = indiction_in_text(text)
    if not gm or not n or anno_da > anno_a:
        return None
    mese, giorno, computo = gm
    anni = []
    for y in range(anno_da, anno_a + 1):
        try:
            d = date(y, mese, giorno)
        except ValueError:
            continue
        if indiction(d, stile) == n:
            anni.append(y)
    if len(anni) != 1:
        return None
    d = date(anni[0], mese, giorno)
    return {"data": d.isoformat(), "indizione": n, "stile": stile, "computo": computo,
            "arco": [anno_da, anno_a]}


# ------------------------------------------------- datazione dell'editore in italiano
# «Dat.: 20 aprile 1239, Treviso», «ante 26 aprile 1247», «post 1° dicembre 1241», «luglio 1245», «1253 ca.»,
# «1239?», «estate/autunno 1251», «incerta». Si legge solo l'espressione iniziale; il commento che segue
# resta nel testo del regesto. L'intervallo segue EDTF (Library of Congress 2019): ? e ca. abbassano la
# certezza, ante e post aprono un estremo.
_MESI_IT = {"gennaio": 1, "febbraio": 2, "marzo": 3, "aprile": 4, "maggio": 5, "giugno": 6, "luglio": 7,
            "agosto": 8, "settembre": 9, "ottobre": 10, "novembre": 11, "dicembre": 12}
_DATA_IT = re.compile(
    r"^\s*(?P<q>post|ante|dopo il|prima del|ca\.|circa)?\s*"
    r"(?:(?P<g>\d{1,2})°?\s+)?(?:(?P<m>" + "|".join(_MESI_IT) + r")\s+)?"
    r"(?:(?P<stagione>(?:primavera|estate|autunno|inverno)(?:/(?:primavera|estate|autunno|inverno))?)\s+)?"
    r"(?P<a>\d{3,4})(?:\s*[-–]\s*(?P<a2>\d{3,4}))?(?P<dubbio>\s*(?:\?|ca\.|circa))?", re.I)


def data_italiana(text: str | None) -> dict | None:
    """Intervallo da una datazione dell'editore in italiano; None per «incerta» o se non si riconosce."""
    m = _DATA_IT.match(text or "")
    if not m:
        return None
    a = int(m.group("a"))
    q = (m.group("q") or "").lower()
    if m.group("a2"):
        da, fino, precisione = date(a, 1, 1), date(int(m.group("a2")), 12, 31), "anno"
    elif m.group("m"):
        mese = _MESI_IT[m.group("m").lower()]
        if m.group("g"):
            try:
                da = fino = date(a, mese, int(m.group("g")))
            except ValueError:
                return None
            precisione = "giorno"
        else:
            da, fino = date(a, mese, 1), date(a, mese, _GIORNI_MESE[mese - 1] - (1 if mese == 2 and a % 4 else 0))
            precisione = "mese"
    else:
        da, fino, precisione = date(a, 1, 1), date(a, 12, 31), "anno"
    out = {"not_before": da.isoformat(), "not_after": fino.isoformat(), "precisione": precisione,
           "certezza": "low" if (m.group("dubbio") or q in ("ca.", "circa")) else
                       "medium" if (m.group("stagione") or q) else "high",
           "testo": m.group(0).strip()}
    if q in ("post", "dopo il"):
        out["not_after"] = None
    elif q in ("ante", "prima del"):
        out["not_before"] = None
    if m.group("stagione"):
        out["stagione"] = m.group("stagione").lower()
    return out


# ------------------------------------------------------------------ anno di regno
# «R. n. a. II», «regni nostri anno secundo», «regnante domino Karolo rege Sicilie a. IV». Il numero si
# confronta con gli anni di regno coperti dalla data del documento, contati dall'epoca dichiarata
# nella mappatura per ciascun sovrano (per Carlo I l'investitura del 28 giugno 1265: Filangieri 1950).
_REGNO_RE = re.compile(
    rf"\b(?:r\.\s*n\.\s*a\.|regni\s+(?:nostri|eius|sui)\s+anno|rege\s+sicilie\s+(?:anno|a\.))\s*(?P<n>{_ORD_RE}|[ivxl]+)\b",
    re.I)


_REGNO_CITATO = re.compile(r"\b(?:r\.\s*n\.\s*a\.|regni\s+(?:nostri|eius|sui)\s+anno|rege\s+sicilie\s+(?:anno|a\.))", re.I)


def anno_di_regno_citato(text: str | None) -> bool:
    """La clausola cita l'anno di regno, anche se il numero manca (perso nella trascrizione)."""
    return bool(_REGNO_CITATO.search(text or ""))


def anno_di_regno_in_testo(text: str | None) -> int | None:
    for m in _REGNO_RE.finditer(text or ""):
        n = _ordinal(m.group("n"))
        if n and 1 <= n <= 60:
            return n
    return None


def anni_di_regno(not_before: str, not_after: str, epoca: str) -> set[int]:
    """Anni di regno coperti da un intervallo; l'anno cambia ogni anno nel giorno e mese dell'epoca."""
    e = date.fromisoformat(epoca)

    def anno(d: date) -> int:
        return d.year - e.year + (1 if (d.month, d.day) >= (e.month, e.day) else 0)

    a, b = date.fromisoformat(not_before), date.fromisoformat(not_after)
    return set(range(anno(a), anno(b) + 1)) if b >= e else set()
