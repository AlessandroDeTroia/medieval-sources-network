"""Stili dell'anno: dal millesimo scritto nella fonte all'anno moderno (REQ-ARR-15).

Nel medioevo l'anno non cominciava ovunque il 1° gennaio: «15 novembre 1195» in stile bizantino è il 15 novembre
1194. Per ogni stile l'anno scritto Y copre un intervallo del calendario giuliano con l'anno moderno; la data
scritta (anno, mese o giorno) diventa la parte di quell'intervallo che le corrisponde.

Quale stile vale, in quest'ordine:
1. quello **dichiarato dal testo** («a nativitate», «secundum cursum Pisanorum») o scelto da chi amministra;
2. quelli **attestati** per la cancelleria o, se l'atto non è di una cancelleria, per il luogo e il periodo, con lo
   studio che li attesta (``rfm/config/stili_anno.json``). «Anno dominice incarnationis» da solo non decide: a Bari
   nel 1160 apre un atto in stile bizantino (Cannataro 2003, pp. 226 e 233).

L'indizione, e poi la data normalizzata dall'editore, scelgono tra gli anni possibili. Se ne restano più d'uno la data
è un intervallo che li contiene tutti. Se nessuno studio copre il caso, l'anno resta com'è scritto e lo si dice.
Le date già normalizzate dagli editori non passano di qui: sono già in stile moderno.

Principio dell'anno di ogni stile: Cappelli 1930, parte I. Luoghi, periodi e limiti: docs/stili-anno.md.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

from rfm.dates import indictions_in

STILI = {
    "moderno": "moderno o della Circoncisione (1° gennaio)",
    "natività": "della Natività (25 dicembre precedente)",
    "bizantino": "bizantino (1° settembre precedente)",
    "fiorentino": "dell'Incarnazione, al modo fiorentino (25 marzo)",
    "pisano": "dell'Incarnazione, al modo pisano (25 marzo precedente)",
    "veneto": "veneto (1° marzo)",
    "pasqua": "della Pasqua, o francese",
}
AUTO, COME_SCRITTO = "auto", "come-scritto"

Intervallo = tuple[date, date]

_DICHIARATI = (
    ("natività", re.compile(r"\banno\s+(?:a\s+nativitate|(?:domini\s+|dominic[ae]\s+)?nativitatis)\b", re.I)),
    ("pisano", re.compile(r"\b(?:cursum|cursu|morem|more|stilum|consuetudinem)\s+pisan", re.I)),
    ("fiorentino", re.compile(r"\b(?:cursum|cursu|morem|more|stilum|consuetudinem)\s+florentin", re.I)),
    ("veneto", re.compile(r"\b(?:morem|more|stilum|consuetudinem)\s+venet", re.I)),
    ("pasqua", re.compile(r"\b(?:morem|more|stilum|consuetudinem)\s+gallican", re.I)),
)
_CANCELLERIE = (                     # solo chi parla in prima persona: «regni domini nostri regis» è di un notaio
    ("papi", re.compile(r"\bpontificatus\s+(?:vero\s+)?(?:nostri|domini|domni)\b", re.I)),
    ("impero", re.compile(r"\bimperii\s+(?:vero\s+|autem\s+)?nostri\b", re.I)),
    ("re", re.compile(r"\bregn(?:i|orum)\s+(?:vero\s+|autem\s+)?nostr(?:i|orum)\b|\br\.\s*n\.\s*a\.", re.I)),
)
_FORMULA = re.compile(r"\b(?P<f>dat(?:um|a|\.)|act(?:um|a|\.)|scriptum)\s+(?:est\s+)?(?:(?:apud|aput|in|civitate)\s+)*"
                      r"(?P<l>[A-Z][\w']+)", re.I)


def pasqua(anno: int) -> date:
    """Pasqua del calendario giuliano (algoritmo di Meeus, Astronomical Algorithms, cap. 8)."""
    d = (19 * (anno % 19) + 15) % 30
    e = (2 * (anno % 4) + 4 * (anno % 7) - d + 34) % 7
    return date(anno, (d + e + 114) // 31, (d + e + 114) % 31 + 1)


def copertura(anno: int, stile: str) -> Intervallo:
    """I giorni, con l'anno moderno, che portano l'anno scritto ``anno`` nello stile indicato."""
    un_giorno = timedelta(days=1)
    if stile == "pasqua":
        return pasqua(anno), pasqua(anno + 1) - un_giorno
    prima, mese, giorno = {"moderno": (0, 1, 1), "natività": (1, 12, 25), "bizantino": (1, 9, 1),
                           "fiorentino": (0, 3, 25), "pisano": (1, 3, 25), "veneto": (0, 3, 1)}[stile]
    inizio = date(anno - prima, mese, giorno)
    return inizio, date(inizio.year + 1, mese, giorno) - un_giorno


def converti(anno: int, mese: int | None, giorno: int | None, stile: str) -> list[Intervallo]:
    """Gli intervalli moderni della data scritta. Di solito uno; due se il mese è diviso dal principio dell'anno
    (dicembre nello stile della Natività) o se il giorno cade due volte nello stesso anno di Pasqua; nessuno se
    il giorno in quell'anno non c'è."""
    inizio, fine = copertura(anno, stile)
    if mese is None:
        return [(inizio, fine)]
    out = []
    for y in range(inizio.year, fine.year + 1):
        try:
            a = date(y, mese, giorno or 1)
        except ValueError:                       # 29 febbraio di un anno che non l'ha
            continue
        b = a if giorno else date(y + mese // 12, mese % 12 + 1, 1) - timedelta(days=1)
        a, b = max(a, inizio), min(b, fine)
        if a <= b:
            out.append((a, b))
    return out


@lru_cache(maxsize=1)
def usi() -> dict:
    return json.loads((Path(__file__).parent / "config" / "stili_anno.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _per_forma() -> dict[str, dict]:
    return {f: luogo for luogo in usi()["luoghi"] for f in luogo["forme"]}


def _uso(voce: dict, anno: int) -> dict | None:
    return next((u for u in voce["usi"] if u["da"] <= anno <= u["a"]), None)


def stile_dichiarato(testo: str) -> str | None:
    return next((s for s, r in _DICHIARATI if r.search(testo)), None)


def attestati(anno: int, testo: str, luogo: str | None = None, punto: int = 0) -> dict:
    """Gli stili attestati per chi scrive l'atto: ``ambito``, ``stili``, ``certo`` e ``fonti``.

    ``testo`` è la clausola con ciò che la circonda e ``punto`` la posizione dell'anno: vale il luogo nominato più
    vicino. ``luogo`` è quello di redazione del documento, usato se il testo non ne nomina uno noto. Senza uno studio che copra il caso ``stili`` è vuoto."""
    formula, voce, cancelleria = "", None, False
    for chiave, r in _CANCELLERIE:
        if r.search(testo):
            voce, cancelleria = usi()["cancellerie"][chiave], True
            break
    if voce is None:
        formule = sorted(_FORMULA.finditer(testo), key=lambda m: abs(m.start() - punto))
        noto = next((m for m in formule if m.group("l").lower() in _per_forma()), None)
        if noto or formule:
            formula = (noto or formule[0]).group("f").lower()
        voce = _per_forma().get(noto.group("l").lower() if noto else (luogo or "").strip().lower())
    uso = _uso(voce, anno) if voce else None
    if uso is None:
        return {"ambito": voce["nome"] if voce else "", "stili": [], "certo": False, "fonti": []}
    # «Datum» può aprire la data di una cancelleria di passaggio: l'uso dei notai del luogo non basta a convertire
    certo = bool(uso.get("certo")) and (cancelleria or not formula.startswith("dat"))
    stili = list(uso["stili"])
    if not certo and not uso.get("senza_moderno") and "moderno" not in stili:
        stili.append("moderno")
    return {"ambito": voce["nome"], "stili": stili, "certo": certo, "fonti": [usi()["fonti"][f] for f in uso["fonti"]]}


def _possibili(anno, mese, giorno, stili) -> dict[Intervallo, list[str]]:
    out: dict[Intervallo, list[str]] = {}
    for s in stili:
        for i in converti(anno, mese, giorno, s):
            out.setdefault(i, []).append(s)
    return out


def risolvi(anno: int, mese: int | None, giorno: int | None, *, testo: str = "", punto: int = 0,
            clausola: str | None = None, luogo: str | None = None, stile: str = AUTO, indizione: int | None = None, stile_indizione: str = "bizantina",
            data_editore: Intervallo | None = None) -> dict:
    """La data moderna di una data scritta, con gli stili considerati e il motivo della scelta.

    ``clausola`` è la parte di ``testo`` in cui si cerca lo stile dichiarato (tutto il testo, se manca).

    Restituisce ``da`` e ``a`` (date), ``indizione_concorda`` (None se non è citata) ed ``evidenza``. L'esito è
    «come nel testo», «convertita», «intervallo» o «non documentato»."""
    scritto = _possibili(anno, mese, giorno, ["moderno"])
    if stile == COME_SCRITTO:
        uso = {"ambito": "scelta di chi amministra", "stili": ["moderno"], "certo": True, "fonti": []}
    elif dichiarato := stile_dichiarato(testo if clausola is None else clausola):
        uso = {"ambito": "stile dichiarato dal testo", "stili": [dichiarato], "certo": True, "fonti": []}
    elif stile != AUTO:
        uso = {"ambito": "scelta di chi amministra", "stili": [stile], "certo": True, "fonti": []}
    else:
        uso = attestati(anno, testo, luogo, punto)
    documentato = bool(uso["stili"])
    possibili = _possibili(anno, mese, giorno, uso["stili"]) or scritto

    def con_indizione(p):
        return {i: s for i, s in p.items()
                if indizione in indictions_in(i[0].isoformat(), i[1].isoformat(), stile_indizione)}

    scelta, concorda = "", None
    if indizione:
        concordi = con_indizione(possibili)
        concorda = bool(concordi)
        if concordi:
            # senza studi, l'indizione di un giorno o di un mese conferma da sola l'anno com'è scritto
            if len(concordi) < len(possibili) or (not documentato and mese):
                scelta = "indizione"
            possibili = concordi
        elif not documentato and (altri := con_indizione(_possibili(anno, mese, giorno, STILI))):
            # nessuno studio dice lo stile, ma con un altro l'indizione tornerebbe: restano possibili le due date
            possibili = {**scritto, **altri}
            scelta = "indizione, con uno stile non attestato"
    if data_editore and concorda is not False and (data_editore[1] - data_editore[0]).days <= 31:
        # la data dell'editore è già moderna: conferma una lettura, non si corregge
        campo = possibili if documentato else {**_possibili(anno, mese, giorno, STILI), **possibili}
        vicine = {i: s for i, s in campo.items() if i[0] <= data_editore[1] and data_editore[0] <= i[1]}
        if indizione:
            vicine = con_indizione(vicine)
        if len(vicine) == 1 and vicine.keys() != possibili.keys():
            possibili, scelta = vicine, "data dell'editore"

    da, a = min(i[0] for i in possibili), max(i[1] for i in possibili)
    if len(possibili) > 1:
        esito = "intervallo"
    elif possibili.keys() != scritto.keys():
        esito = "convertita"
    else:
        esito = "come nel testo" if documentato or scelta else "non documentato"
    evidenza = {"esito": esito, "anno_scritto": anno, "ambito": uso["ambito"], "stili": uso["stili"],
                "scelta": scelta, "fonti": uso["fonti"],
                "possibili": [{"da": i[0].isoformat(), "a": i[1].isoformat(), "stili": s}
                              for i, s in sorted(possibili.items())]}
    return {"da": da, "a": a, "indizione_concorda": concorda, "evidenza": evidenza}
