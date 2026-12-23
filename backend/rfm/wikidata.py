"""Dati biografici da Wikidata per le schede identificate, senza dipendere dal database.

Legge da un elemento Wikidata (risposta di ``wbgetentities``) date di nascita e morte (P569, P570),
floruit (P1317), cariche con inizio e fine (P39 con P580, P582), partecipazione a eventi (P1344,
P793, P607), parentele (P22, P25, P26, P40, P3373) e identificativi VIAF e GND (P214, P227). Per ogni dichiarazione conserva rango, numero di
riferimenti, precisione e calendario.

Scelte, dalla letteratura sulla qualità di Wikidata (docs/wikidata.md):

- le dichiarazioni con rango «deprecato» non si usano: il rango segnala dati superati o sbagliati
  (Shenoy et al. 2022); se c'è un rango «preferito» si usa quello;
- una data si legge come intervallo secondo la precisione (secolo, decennio, anno, mese, giorno) e
  si confrontano intervalli, non scritture: molte date tolte da Wikidata sono state sostituite dalla
  stessa data scritta diversamente (Shenoy et al. 2022);
- il numero di riferimenti si mostra ma non garantisce nulla: circa il 40% dei riferimenti esterni
  esaminati non era pertinente o autorevole (Piscopo et al. 2017);
- l'assenza di un dato in Wikidata non dice nulla: le persone attestate una volta e i parenti delle
  figure note mancano spesso (Fantoli et al. 2026).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable
from datetime import date

from rfm.geo import API, BATCH, user_agent

Fetch = Callable[[list[str], str], dict]

GREGORIANO = "http://www.wikidata.org/entity/Q1985727"
GIULIANO = "http://www.wikidata.org/entity/Q1985786"
PRECISIONE = {6: "millennio", 7: "secolo", 8: "decennio", 9: "anno", 10: "mese", 11: "giorno"}

DATE = {"P569": "nascita", "P570": "morte", "P1317": "floruit"}
CARICHE = {"P39": "carica"}
EVENTI = {"P1344": "partecipa a", "P793": "evento significativo", "P607": "conflitto"}
PARENTI = {"P22": "padre", "P25": "madre", "P26": "coniuge", "P40": "figlio o figlia", "P3373": "fratello o sorella"}
#: proprietà → (archivio come in ``ExternalId.scheme``, forma del codice, indirizzo)
IDENTIFICATIVI = {"P214": ("viaf", re.compile(r"[1-9]\d{1,21}"), "https://viaf.org/viaf/"),
                  "P227": ("gnd", re.compile(r"\d[\d-]{1,14}[\dX]"), "https://d-nb.info/gnd/")}
INIZIO, FINE, PUNTO = "P580", "P582", "P585"


def intervallo(value: dict) -> dict | None:
    """Un valore «time» di Wikidata come intervallo di anni, con precisione e calendario dichiarati."""
    m = re.match(r"^([+-])(\d+)-(\d\d)-(\d\d)T", (value or {}).get("time", ""))
    if not m:
        return None
    anno = int(m.group(2)) * (-1 if m.group(1) == "-" else 1)
    p = value.get("precision", 9)
    if p >= 9:
        da, a = anno, anno
    elif p == 8:
        da = anno // 10 * 10
        a = da + 9
    elif p == 7:                     # «+1201» o «+1300» con precisione secolo: il XIII secolo
        da = ((anno - 1) // 100) * 100 + 1
        a = da + 99
    elif p == 6:
        da = ((anno - 1) // 1000) * 1000 + 1
        a = da + 999
    else:
        return None
    mese, giorno = int(m.group(3)), int(m.group(4))
    esatta = None
    if p >= 11 and mese and giorno and anno > 0:
        try:
            esatta = date(anno, mese, giorno).isoformat()
        except ValueError:
            esatta = None
    cal = value.get("calendarmodel", "")
    return {"da": da, "a": a, "precisione": PRECISIONE.get(p, str(p)), "data": esatta,
            "calendario": "giuliano" if cal == GIULIANO else "gregoriano" if cal == GREGORIANO else cal,
            "testo": value.get("time", "")}


def dichiarazioni(entity: dict, prop: str) -> list[dict]:
    """Dichiarazioni utilizzabili: senza le deprecate; solo le preferite se ce ne sono."""
    claims = [c for c in (entity.get("claims") or {}).get(prop, []) if c.get("rank") != "deprecated"]
    preferite = [c for c in claims if c.get("rank") == "preferred"]
    return preferite or claims


def _valore(snak: dict):
    if snak.get("snaktype") != "value":
        return None
    return (snak.get("datavalue") or {}).get("value")


def _qualificatore(claim: dict, prop: str):
    for q in (claim.get("qualifiers") or {}).get(prop, []):
        v = _valore(q)
        if v is not None:
            return v
    return None


def _base(claim: dict, prop: str) -> dict:
    return {"proprieta": prop, "rango": claim.get("rank", "normal"), "riferimenti": len(claim.get("references") or [])}


def estrai(entity: dict) -> list[dict]:
    """Dati biografici di un elemento: date, cariche, eventi, parentele, identificativi."""
    out: list[dict] = []
    for prop, tipo in DATE.items():
        for c in dichiarazioni(entity, prop):
            t = intervallo(_valore(c.get("mainsnak") or {}))
            if t:
                out.append({**_base(c, prop), "tipo": tipo, "tempo": t})
    for gruppo, tipo in ((CARICHE, "carica"), (EVENTI, "evento"), (PARENTI, "parentela")):
        for prop, nome in gruppo.items():
            for c in dichiarazioni(entity, prop):
                v = _valore(c.get("mainsnak") or {})
                if not isinstance(v, dict) or "id" not in v:
                    continue
                d = {**_base(c, prop), "tipo": tipo, "rapporto": nome, "oggetto": v["id"]}
                inizio = intervallo(_qualificatore(c, INIZIO) or {})
                fine = intervallo(_qualificatore(c, FINE) or {})
                punto = intervallo(_qualificatore(c, PUNTO) or {})
                if punto and not inizio:
                    if tipo == "parentela" or fine:
                        inizio = punto
                    else:                                # «nel 1266»: un momento, non l'inizio di un periodo aperto
                        d["tempo"] = punto
                if inizio:
                    d["inizio"] = inizio
                if fine:
                    d["fine"] = fine
                out.append(d)
    for prop, (archivio, forma, _) in IDENTIFICATIVI.items():
        for c in dichiarazioni(entity, prop):
            v = _valore(c.get("mainsnak") or {})
            if isinstance(v, str) and forma.fullmatch(v):
                out.append({**_base(c, prop), "tipo": "identificativo", "rapporto": archivio, "codice": v})
    return out


def fuori_dalla_vita(dato: dict, dati: Iterable[dict]) -> bool:
    """La carica o l'evento comincia più di un anno dopo la morte, o finisce prima della nascita, secondo lo stesso
    elemento: Wikidata si contraddice, oppure è un fatto postumo (una canonizzazione, una traslazione)."""
    inizio = dato.get("inizio") or dato.get("tempo")
    fine = dato.get("fine") or dato.get("tempo") or inizio
    dati = list(dati)
    nascite = [d["tempo"]["da"] for d in dati if d["tipo"] == "nascita"]
    morti = [d["tempo"]["a"] for d in dati if d["tipo"] == "morte"]
    return bool((morti and inizio and inizio["da"] > max(morti) + 1) or (nascite and fine and fine["a"] < min(nascite)))


def etichetta(entity: dict, lingue: Iterable[str] = ("it", "la", "en")) -> str:
    labels = entity.get("labels") or {}
    for l in lingue:
        if l in labels:
            return labels[l]["value"]
    return next((v["value"] for v in labels.values()), "")


def http_fetch(ids: list[str], props: str, attempts: int = 5) -> dict:   # pragma: no cover - rete
    """Una richiesta wbgetentities; su 429 o 503 aspetta quanto chiede il server (Retry-After) e riprova."""
    query = urllib.parse.urlencode({"action": "wbgetentities", "ids": "|".join(ids), "props": props,
                                    "languages": "it|la|en", "format": "json", "maxlag": 5})
    req = urllib.request.Request(f"{API}?{query}", headers={"User-Agent": user_agent()})
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(req, timeout=60) as res:
                return json.loads(res.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code not in (429, 503) or attempt == attempts - 1:
                raise
            wait = exc.headers.get("Retry-After")
            time.sleep(min(float(wait) if wait and wait.isdigit() else 15 * (attempt + 1), 180))
    raise RuntimeError("non raggiungibile")


def leggi(qids: Iterable[str], fetch: Fetch = http_fetch, pause: float = 1.0) -> dict[str, dict | None]:
    """Per ogni QID: revisione, dati estratti e etichette degli oggetti citati; None se l'elemento manca."""
    todo = sorted({q for q in qids if q})
    out: dict[str, dict | None] = {}
    oggetti: set[str] = set()
    for i in range(0, len(todo), BATCH):
        if i and pause:
            time.sleep(pause)
        entities = fetch(todo[i:i + BATCH], "claims|info").get("entities", {})
        for q in todo[i:i + BATCH]:
            ent = entities.get(q) or {}
            if not ent or "missing" in ent:
                out[q] = None
                continue
            dati = estrai(ent)
            oggetti |= {d["oggetto"] for d in dati if "oggetto" in d}
            out[q] = {"revisione": ent.get("lastrevid"), "dati": dati}
    nomi: dict[str, str] = {}
    lista = sorted(oggetti)
    for i in range(0, len(lista), BATCH):
        if pause:
            time.sleep(pause)
        for q, ent in fetch(lista[i:i + BATCH], "labels").get("entities", {}).items():
            nomi[q] = etichetta(ent)
    for v in out.values():
        for d in (v or {}).get("dati", []):
            if "oggetto" in d:
                d["etichetta"] = nomi.get(d["oggetto"], "")
    return out
