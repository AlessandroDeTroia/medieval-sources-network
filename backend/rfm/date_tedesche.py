"""Datazioni degli editori in tedesco, come nelle intestazioni dei Diplomata dei MGH.

«Palermo, 1195 Juni 25», «Palermo, 1196 März (10-31)», «Messina, 119(7) Oktober 8», «(1195 Mai – 1198 November 28)»,
«1198 (vor November 28)». Il testo prima del primo anno è il luogo; il resto è una serie di anno, mese e giorno in
quest'ordine, dove ciò che manca si riprende da ciò che precede («1198 Februar – November 28»). L'intervallo va dal
primo all'ultimo giorno possibile, anche quando l'editore dà alternative («1195 Mai-1196 März 10; 1196 Januar?»).

La certezza segue le convenzioni dell'edizione: le parentesi segnano ciò che l'editore ha ricostruito (media), il punto
interrogativo e «um» o «ca.» ciò di cui dubita (bassa). Una parola non riconosciuta fa rinunciare: la data resta come
l'editore l'ha scritta e non si inventa un intervallo.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import calendar
import re
from datetime import date

_MESI = {"jan": 1, "jän": 1, "feb": 2, "mär": 3, "mar": 3, "apr": 4, "mai": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9,
         "okt": 10, "nov": 11, "dez": 12}
_MESE = re.compile(r"(?:jan(?:uar)?|jän(?:ner)?|feb(?:r(?:uar)?)?|märz?|mar|apr(?:il)?|mai|juni?|juli?|aug(?:ust)?|"
                   r"sept?(?:ember)?|okt(?:ober)?|nov(?:ember)?|dez(?:ember)?)$", re.I)
_PARTE = {"anfang": (1, 10), "mitte": (11, 20), "ende": (21, 31)}
_CIRCA = {"um", "ca", "circa", "etwa", "wohl"}
_PRIMA, _DOPO = {"vor"}, {"nach"}
_IGNORA = {"und", "bis", "oder", "zwischen"}
_ANNO = re.compile(r"(?<!\d)\d{4}(?!\d)")
_PEZZO = re.compile(r"\d+|[^\W\d_]+|[^\w\s]")


def _anni_spezzati(s: str) -> str:
    """«119(5)» e «119 (8 Januar)»: le cifre ricostruite dall'editore completano l'anno."""
    return re.sub(r"(?<!\d)(\d{2,3})\s*\((\d{1,2})(?!\d)",
                  lambda m: f"({m[1]}{m[2]}" if len(m[1] + m[2]) == 4 else m[0], s)


def _giorni(p: dict) -> tuple[date, date] | None:
    """Il primo e l'ultimo giorno di un punto {anno, mese, giorno, parte}."""
    try:
        if not p.get("mese"):
            return None if p.get("giorno") else (date(p["anno"], 1, 1), date(p["anno"], 12, 31))
        ultimo = calendar.monthrange(p["anno"], p["mese"])[1]
        if p.get("giorno"):
            # nel calendario giuliano anche gli anni secolari sono bisestili: 29 febbraio 1100 non è rappresentabile
            d = date(p["anno"], p["mese"], p["giorno"])
            return d, d
        da, a = p.get("parte") or (1, ultimo)
        return date(p["anno"], p["mese"], da), date(p["anno"], p["mese"], min(a, ultimo))
    except ValueError:
        return None


def data_tedesca(testo: str | None) -> dict | None:
    """``{not_before, not_after, precisione, certezza, luogo}``, o None se la data non si legge per intero."""
    s = _anni_spezzati(re.sub(r"\s+", " ", testo or "").strip())
    primo = _ANNO.search(s)
    if not primo:
        return None
    prima, resto = s[:primo.start()], s[primo.start():]
    parole_prima = [w.lower() for w in re.findall(r"[^\W\d_]+", prima)]
    # «vor 1160», «um 1170»: la parola che regge l'anno non è il luogo
    regge = parole_prima[-1] if parole_prima and parole_prima[-1] in _PRIMA | _DOPO | _CIRCA else ""
    luogo = prima[:prima.lower().rfind(regge)] if regge else prima
    luogo = re.sub(r"\(\s*[-–—]*\s*\)|[-–—]+\s*$", "", luogo).strip(" ,.;(")
    if luogo.count(")") > luogo.count("("):
        luogo = luogo.replace(")", "", 1).strip(" ,.;")

    punti: list[dict] = []
    verso, parte, circa = regge if regge in _PRIMA | _DOPO else "", None, regge in _CIRCA
    for t in _PEZZO.findall(resto):
        w = t.lower()
        ultimo = punti[-1] if punti else None
        if t.isdigit():
            n = int(t)
            if len(t) == 4:
                punti.append({"anno": n, "verso": verso})
            elif ultimo is None or not 1 <= n <= 31 or not ultimo.get("mese"):
                return None
            elif ultimo.get("giorno"):
                punti.append({"anno": ultimo["anno"], "mese": ultimo["mese"], "giorno": n, "verso": verso})
            else:
                ultimo["giorno"] = n
                ultimo["verso"] = ultimo["verso"] or verso
            verso = ""
        elif _MESE.match(w):
            mese = _MESI[w[:3]]
            if ultimo.get("mese"):
                punti.append({"anno": ultimo["anno"], "mese": mese, "verso": verso, "parte": parte})
            else:
                ultimo.update(mese=mese, parte=parte, verso=ultimo["verso"] or verso)
            verso, parte = "", None
        elif w in _PARTE:
            parte = _PARTE[w]
        elif w in _PRIMA | _DOPO:
            verso = w
        elif w in _CIRCA:
            circa = True
        elif w[0].isalpha() and w not in _IGNORA:
            return None
    if verso or parte:                                       # «vor» o «Anfang» senza la data a cui si riferiscono
        return None

    intervalli = []
    for p in punti:
        g = _giorni(p)
        if g is None:
            return None
        intervalli.append((p, *g))
    limiti_da, limiti_a = [], []
    for p, da, a in intervalli:
        # «1198 (vor November 28)»: dall'inizio dell'anno dichiarato; «vor 1160»: senza inizio noto
        if p["verso"] == "vor":
            limiti_da.append(date(p["anno"], 1, 1) if p.get("mese") else None)
            limiti_a.append(da)
        elif p["verso"] == "nach":
            limiti_da.append(a)
            limiti_a.append(date(p["anno"], 12, 31) if p.get("mese") else None)
        else:
            limiti_da.append(da)
            limiti_a.append(a)
    da = None if None in limiti_da else min(limiti_da)
    a = None if None in limiti_a else max(limiti_a)
    solo = punti[0] if len(punti) == 1 and not punti[0]["verso"] and not punti[0].get("parte") else None
    precisione = ("intervallo" if solo is None else "giorno" if solo.get("giorno") else "mese" if solo.get("mese") else "anno")
    certezza = "low" if circa or "?" in resto else "medium" if re.search(r"[()\[\]]", s[len(prima.rstrip("([ ")):]) else "high"
    return {"not_before": da.isoformat() if da else None, "not_after": a.isoformat() if a else None,
            "precisione": precisione, "certezza": certezza, "luogo": luogo}
