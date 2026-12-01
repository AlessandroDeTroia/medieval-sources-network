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
