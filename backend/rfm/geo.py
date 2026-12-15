"""Coordinate dei luoghi da Wikidata (proprietà P625, «coordinate location»).

Solo funzioni pure e un lettore HTTP sostituibile: niente Django, così il modulo si prova senza rete.
Le richieste usano ``wbgetentities`` a gruppi di 50 identificativi, il massimo consentito dall'API,
con un User-Agent che dichiara il progetto, come chiede la politica di Wikimedia; un contatto si
aggiunge con la variabile d'ambiente ``MSN_CONTATTO``.

Riferimenti: Vrandečić e Krötzsch 2014 (Wikidata); Grossner, Janowicz e Keßler 2016 (gazetteer
come dati collegati).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable
from rfm.avanzamento import ciclo

API = "https://www.wikidata.org/w/api.php"
PROJECT = "https://github.com/AlessandroDeTroia/medieval-sources-network"
BATCH = 50
EARTH = "http://www.wikidata.org/entity/Q2"
QID = re.compile(r"(?:^|/)(Q\d+)/?$")

Fetch = Callable[[list[str]], dict]


def user_agent() -> str:
    contact = os.environ.get("MSN_CONTATTO", "").strip()
    return f"MedievalSourcesNetwork/0.1 ({PROJECT}{'; ' + contact if contact else ''})"


def qid(value: str) -> str | None:
    """QID da un identificativo Wikidata scritto come URI o come codice nudo."""
    m = QID.search((value or "").strip())
    return m.group(1) if m else None


def coordinates(entity: dict) -> dict | None:
    """La prima coordinata P625 terrestre con rango preferito, altrimenti normale; None se manca."""
    claims = (entity.get("claims") or {}).get("P625") or []
    ranked = [c for c in claims if c.get("rank") == "preferred"] or [c for c in claims if c.get("rank") != "deprecated"]
    for claim in ranked:
        value = ((claim.get("mainsnak") or {}).get("datavalue") or {}).get("value") or {}
        if "latitude" in value and "longitude" in value and value.get("globe", EARTH) == EARTH:
            return {"lat": round(float(value["latitude"]), 6), "lon": round(float(value["longitude"]), 6),
                    "precisione": value.get("precision")}
    return None


def geonames(entity: dict) -> list[str]:
    """Identificativi GeoNames (P1566) non deprecati, in ordine di rango (preferito prima)."""
    claims = (entity.get("claims") or {}).get("P1566") or []
    ordinati = sorted((c for c in claims if c.get("rank") != "deprecated"), key=lambda c: c.get("rank") != "preferred")
    out = []
    for claim in ordinati:
        v = ((claim.get("mainsnak") or {}).get("datavalue") or {}).get("value")
        if isinstance(v, str) and v.strip().isdigit() and v.strip() not in out:
            out.append(v.strip())
    return out


def http_fetch(ids: list[str], attempts: int = 4) -> dict:   # pragma: no cover - rete
    """Una richiesta wbgetentities; su 429 o 503 aspetta quanto chiede il server (Retry-After) e riprova."""
    query = urllib.parse.urlencode({"action": "wbgetentities", "ids": "|".join(ids), "props": "claims",
                                    "format": "json", "maxlag": 5})
    req = urllib.request.Request(f"{API}?{query}", headers={"User-Agent": user_agent()})
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(req, timeout=60) as res:
                return json.loads(res.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code not in (429, 503) or attempt == attempts - 1:
                raise
            wait = exc.headers.get("Retry-After")
            time.sleep(min(float(wait) if wait and wait.isdigit() else 10 * (attempt + 1), 120))
    raise RuntimeError("non raggiungibile")


def lookup(qids: Iterable[str], fetch: Fetch = http_fetch, pause: float = 1.0, estrai=coordinates) -> dict:
    """Coordinate per QID (o ciò che ``estrai`` legge dall'elemento); None per gli elementi mancanti."""
    todo = sorted({q for q in qids if q})
    out: dict[str, dict | None] = {}
    for i in ciclo(range(0, len(todo), BATCH), fase="richieste a Wikidata"):
        batch = todo[i:i + BATCH]
        if i and pause:
            time.sleep(pause)                       # una richiesta alla volta, con una pausa (politica Wikimedia)
        entities = fetch(batch).get("entities", {})
        for q in batch:
            ent = entities.get(q) or {}
            out[q] = None if "missing" in ent else estrai(ent)
    return out
