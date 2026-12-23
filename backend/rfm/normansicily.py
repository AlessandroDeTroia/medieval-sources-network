"""Persone del Norman Sicily Project per le schede identificate, senza dipendere dal database (REQ-ARR-34).

Il progetto (Dawn Marie Hayes e Joseph Hayes, https://www.normansicily.org) pubblica la sua genealogia in un solo
file JSON-LD espanso, sotto CC BY 4.0. Da lì si leggono nascita, morte, titoli e parentele delle persone che hanno
un collegamento a Wikidata (``skos:exactMatch``).

Scelte (docs/norman-sicily.md):

- una persona si riconosce solo dall'identificativo Wikidata, mai dal nome: nel progetto ci sono più Tancredi e
  più Guglielmi d'Altavilla;
- una data resta come il progetto la scrive e in più diventa un intervallo di anni; «before» e «after» lasciano
  aperto l'altro estremo; «ca.» allarga di ``CIRCA`` anni per parte, una convenzione del portale;
- una data scritta in un modo non previsto si mostra senza anni: non si indovina;
- la genealogia non cita la fonte di ogni singolo dato: i riferimenti sono sempre zero.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import json
import re
import urllib.request
from collections import Counter, defaultdict
from collections.abc import Callable
from datetime import date

from rfm.geo import qid, user_agent

URL = "https://www.normansicily.org/export/nsp_people.jsonld"
PERSONA = "https://www.normansicily.org/people/"
LICENZA = "https://creativecommons.org/licenses/by/4.0/"
CIRCA = 5
SENZA_NOME = "Unnamed"

NSP = "http://www.normansicily.org/nsp#"
SCHEMA = "https://schema.org/"
ETICHETTA = "http://www.w3.org/2004/02/skos/core#prefLabel"
UGUALE = "http://www.w3.org/2004/02/skos/core#exactMatch"
PERSONE = {NSP + "Man", NSP + "Woman", NSP + "Person"}
FRATELLI = (NSP + "isBrotherOf", NSP + "isSisterOf", NSP + "isSiblingOf")

MESI = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
PREFISSO = re.compile(r"^(ca\.?|circa|before|bef\.?|by|after|aft\.?)\s*(?=[\dA-Za-z])", re.I)
MESE = r"(?P<mese>[A-Za-z]{3,9})\.?"
FORME = [re.compile(p + "$") for p in (
    r"(?P<anno>\d{3,4})",
    MESE + r"\s+(?P<anno>\d{3,4})",
    r"(?P<giorno>\d{1,2})\s+" + MESE + r"\s+(?P<anno>\d{3,4})",
    MESE + r"\s+(?P<giorno>\d{1,2}),\s*(?P<anno>\d{3,4})",
    r"(?P<m>\d{1,2})/(?P<g>\d{1,2})/(?P<anno>\d{3,4})",
)]


def _una(testo: str) -> tuple[int, str, str | None] | None:
    """Anno, precisione e giorno esatto di una data semplice; None se la forma non è tra quelle previste."""
    for forma in FORME:
        m = forma.match(testo)
        if not m:
            continue
        g = m.groupdict()
        anno = int(g["anno"])
        if g.get("m"):                      # 9/8/1087: non si sa se prima viene il giorno o il mese
            return anno, "anno", None
        if not g.get("mese"):
            return anno, "anno", None
        mese = MESI.get(g["mese"][:3].lower())
        if not mese:
            return None
        if not g.get("giorno"):
            return anno, "mese", None
        try:
            return anno, "giorno", date(anno, mese, int(g["giorno"])).isoformat()
        except ValueError:
            return anno, "anno", None
    return None


def data(testo: str) -> dict:
    """Una data del progetto come intervallo di anni. ``da`` o ``a`` è None se quell'estremo non è noto."""
    originale = " ".join(str(testo).split())
    resto, modo = originale, ""
    if m := PREFISSO.match(resto):
        resto, modo = resto[m.end():], m.group(1).lower().rstrip(".")
    parti = [_una(x) for x in re.split(r"\s*-\s*", resto)]
    esito = {"da": None, "a": None, "precisione": "non letta", "data": None, "calendario": "", "testo": originale}
    if len(parti) > 2 or None in parti:
        return esito
    primo, ultimo = parti[0], parti[-1]
    if primo[0] > ultimo[0]:
        return esito
    esito.update(da=primo[0], a=ultimo[0], precisione="intervallo" if len(parti) == 2 else primo[1])
    if modo in ("ca", "circa"):
        esito.update(da=primo[0] - CIRCA, a=ultimo[0] + CIRCA, precisione="circa")
    elif modo in ("before", "bef", "by"):
        esito.update(da=None, precisione="prima di")
    elif modo in ("after", "aft"):
        esito.update(a=None, precisione="dopo")
    elif len(parti) == 1:
        esito["data"] = primo[2]
    return esito


def _valori(nodo: dict, prop: str) -> list[str]:
    return [str(v.get("@value", v.get("@id", ""))) for v in nodo.get(prop) or [] if isinstance(v, dict)]


def _codice(uri: str) -> str:
    return uri.removeprefix(PERSONA)


def leggi(grafo: list[dict]) -> dict[str, dict]:
    """QID → persona del progetto, con i dati che la riguardano (nella stessa forma di ``rfm.wikidata.estrai``)."""
    persone = {n["@id"]: n for n in grafo if PERSONE & set(n.get("@type") or [])}
    if not persone:
        raise ValueError("nel file non c'è nessuna persona: il formato del Norman Sicily Project è cambiato")
    parenti: dict[str, dict[tuple[str, str], None]] = defaultdict(dict)     # dizionario: senza doppi e in ordine

    def lega(chi: str, rapporto: str, altro: str) -> None:
        if chi in persone and altro in persone and chi != altro:
            parenti[chi][(rapporto, altro)] = None

    for uri, n in persone.items():
        for prop, genitore in ((NSP + "isFatherOf", "padre"), (NSP + "isMotherOf", "madre")):
            for figlio in _valori(n, prop):
                lega(uri, "figlio o figlia", figlio)
                lega(figlio, genitore, uri)
        for prop in FRATELLI:
            for altro in _valori(n, prop):
                lega(uri, "fratello o sorella", altro)
                lega(altro, "fratello o sorella", uri)
    for n in grafo:
        if NSP + "Marriage" in (n.get("@type") or []):
            for lui in _valori(n, NSP + "hasMalePartner"):
                for lei in _valori(n, NSP + "hasFemalePartner"):
                    lega(lui, "coniuge", lei)
                    lega(lei, "coniuge", lui)

    nome = {u: next(iter(_valori(n, ETICHETTA)), "") for u, n in persone.items()}
    q_di = {u: next((q for v in _valori(n, UGUALE) if (q := qid(v))), "") for u, n in persone.items()}
    volte = Counter(q_di.values())
    out = {}
    for uri, n in persone.items():
        q = q_di[uri]
        if not q or volte[q] > 1:                        # lo stesso QID su due persone: non si sceglie
            continue
        dati = [{"proprieta": p, "tipo": tipo, "tempo": data(t)}
                for p, tipo in (("birthDate", "nascita"), ("deathDate", "morte")) for t in _valori(n, SCHEMA + p)]
        dati += [{"proprieta": "honorificSuffix", "tipo": "carica", "rapporto": "titolo", "etichetta": t}
                 for t in sorted(_valori(n, SCHEMA + "honorificSuffix"))]
        for rapporto, altro in parenti[uri]:
            if nome[altro] == SENZA_NOME and not q_di[altro]:
                continue
            dati.append({"proprieta": rapporto, "tipo": "parentela", "rapporto": rapporto,
                         "oggetto": q_di[altro] or f"nsp:{_codice(altro)}", "etichetta": nome[altro]})
        out[q] = {"codice": _codice(uri), "nome": nome[uri], "dati": dati}
    return out


Fetch = Callable[[], list[dict]]


def http_fetch() -> list[dict]:   # pragma: no cover - rete
    """Il file intero della genealogia (circa 3 MB), con una sola richiesta."""
    req = urllib.request.Request(URL, headers={"User-Agent": user_agent(), "Accept": "application/ld+json"})
    with urllib.request.urlopen(req, timeout=120) as res:
        return json.loads(res.read().decode("utf-8"))
