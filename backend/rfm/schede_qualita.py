"""Schede di qualità di corpus e reti: controlli FAIR, struttura della rete, dati leggibili dalle macchine (REQ-QUA-09).

La scheda di un corpus segue le *datasheets* (Gebru et al. 2021, doi:10.1145/3458723), nella forma proposta per il
patrimonio culturale da Alkemade et al. (2023, doi:10.5334/johd.124); quella di una rete le *network cards* (Bagrow, Ahn
2022, doi:10.1007/s41109-022-00514-7). Qui stanno le parti che si calcolano; le parti che si argomentano (a che serve,
limiti, etica) le scrive l'interfaccia, nelle sue lingue.

I controlli **FAIR** si danno uno per uno, con le edizioni che non li soddisfano, e non come punteggio unico: gli
indicatori del modello di maturità della RDA (doi:10.15497/rda00050; Bahim et al. 2020, doi:10.5334/dsj-2020-041) hanno
importanza diversa, e una media direbbe quanto manca ma non che cosa. Un controllo che non si è potuto fare è «non
verificabile», non superato né fallito. Si controlla solo ciò che il portale può sapere delle edizioni: i principi che
riguardano l'archivio che le conserva (F4, A1.1, A1.2, A2) o i vocabolari (I2) non si giudicano, e la scheda lo dice.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import hashlib
import json
import math

import networkx as nx

#: (codice, principio) nell'ordine di Wilkinson et al. 2016, doi:10.1038/sdata.2016.18
CONTROLLI = (
    ("doi", "F1"), ("descrizione", "F2"), ("indirizzo", "A1"), ("autorita", "I3"),
    ("licenza", "R1.1"), ("licenza_aperta", "R1.1"), ("versione", "R1.2"), ("schema", "R1.3"),
)
#: oltre questi conti le misure che costano di più non si calcolano, e la scheda lo dice
MAX_DIAMETRO = 40_000_000                 # nodi × archi della componente maggiore
MAX_COESIONE = 40_000_000                 # somma dei quadrati dei gradi


def controlla(e: dict) -> dict[str, bool | None]:
    """I controlli di un'edizione: vero, falso, o None se non si può dire."""
    identificabili = e["persone"] + e["luoghi"]
    return {
        "doi": bool(e["doi"]),
        "descrizione": bool(e["titolo"] and e["curatori"] and e["data_edizione"]),
        "indirizzo": bool(e["doi"] or str(e["indirizzo"] or "").startswith(("https://", "http://"))),
        "autorita": e["identificate"] > 0 if identificabili else None,
        "licenza": bool(e["licenza"]),
        "licenza_aperta": e["licenza_aperta"] if e["licenza"] else False,
        "versione": bool(e["versione"]),
        "schema": None if e["conforme"] is None else e["conforme"] >= 1,
    }


def fair(edizioni: list[dict]) -> list[dict]:
    """Per ogni controllo: quante edizioni lo soddisfano, quali no, quante non si possono verificare."""
    esiti = [(e, controlla(e)) for e in edizioni]
    return [{
        "codice": codice, "principio": principio, "totale": len(edizioni),
        "soddisfatto": sum(1 for _, c in esiti if c[codice] is True),
        "non_verificabile": sum(1 for _, c in esiti if c[codice] is None),
        "mancano": [{"id": e["id"], "titolo": e["titolo"]} for e, c in esiti if c[codice] is False],
    } for codice, principio in CONTROLLI]


# ---------------------------------------------------------------- struttura di una rete
def assortativita(g: nx.Graph) -> float | None:
    """Correlazione tra i gradi ai due capi degli archi (Newman 2002, doi:10.1103/PhysRevLett.89.208701); None se i gradi
    sono tutti uguali."""
    n = x = quadrati = prodotti = 0
    for a, b in g.edges():
        ga, gb = g.degree(a), g.degree(b)
        n += 2
        x += ga + gb
        quadrati += ga * ga + gb * gb
        prodotti += 2 * ga * gb
    if not n:
        return None
    # interi fino alla fine: con gradi tutti uguali la varianza è zero esatto
    varianza = n * quadrati - x * x
    return round((n * prodotti - x * x) / varianza, 4) if varianza else None


def struttura(g: nx.Graph) -> dict:
    """Il riquadro «struttura» delle network cards: dimensioni, gradi, coesione, componenti, distanze."""
    nodi, archi = g.number_of_nodes(), g.number_of_edges()
    gradi = [d for _, d in g.degree()]
    componenti = sorted((len(c) for c in nx.connected_components(g)), reverse=True)
    out = {
        "nodi": nodi, "archi": archi,
        "grado": {"media": round(2 * archi / nodi, 2), "min": min(gradi), "max": max(gradi)} if nodi else None,
        "senza_legami": sum(1 for d in gradi if d == 0),
        "densita": round(nx.density(g), 5) if nodi > 1 else None,
        "componenti": len(componenti),
        "componente_maggiore": componenti[0] if componenti else 0,
        "coesione": None, "diametro": None, "assortativita": assortativita(g), "non_calcolate": [],
    }
    if archi and sum(d * d for d in gradi) > MAX_COESIONE:
        out["non_calcolate"].append("coesione")
    elif archi:
        out["coesione"] = round(nx.average_clustering(g), 4)
    if archi:
        maggiore = g.subgraph(max(nx.connected_components(g), key=lambda c: (len(c), -min(c))))
        if maggiore.number_of_nodes() * maggiore.number_of_edges() > MAX_DIAMETRO:
            out["non_calcolate"].append("diametro")
        else:
            out["diametro"] = nx.diameter(maggiore, usebounds=True)
    return out


# ---------------------------------------------------------------- impronta e JSON-LD
def impronta(dati: dict) -> str:
    """Impronta dei contenuti di una scheda: due schede uguali hanno la stessa, in qualunque giorno si leggano."""
    return hashlib.sha256(json.dumps(dati, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


CONTESTO = ["https://schema.org/", {"dqv": "http://www.w3.org/ns/dqv#", "skos": "http://www.w3.org/2004/02/skos/core#",
                                    "prov": "http://www.w3.org/ns/prov#"}]


def _senza_vuoti(d: dict) -> dict:
    return {k: v for k, v in d.items() if v not in (None, "", [], {})}


def _edizione_ld(e: dict) -> dict:
    return _senza_vuoti({
        "@type": "Dataset", "name": e["titolo"], "identifier": f"https://doi.org/{e['doi']}" if e["doi"] else None,
        "url": e["indirizzo"], "editor": e["curatori"], "license": e["licenza"], "version": e["versione"],
        "temporalCoverage": periodo(e["dal"], e["al"]),
        "provider": e["portale"], "distribution": {"@type": "DataDownload", "sha256": e["sha256"]},
    })


def periodo(dal: int | None, al: int | None) -> str | None:
    """Un intervallo di anni ISO 8601, con quattro cifre; ``..`` per il capo che manca."""
    if dal is None and al is None:
        return None
    return f"{f'{dal:04d}' if dal is not None else '..'}/{f'{al:04d}' if al is not None else '..'}"


def misura_ld(base: str, codice: str, nome: str, valore: float) -> dict:
    """Una misura di qualità nel vocabolario DQV del W3C (Albertoni, Isaac 2021, doi:10.3233/SW-200382)."""
    return {"@type": "dqv:QualityMeasurement",
            "dqv:isMeasurementOf": {"@type": "dqv:Metric", "@id": f"{base}/qualita#{codice}", "skos:prefLabel": nome},
            "dqv:value": valore}


def json_ld(base: str, scheda: dict, autore: dict, licenza: str) -> dict:
    """La scheda come ``Dataset`` di schema.org con le misure di qualità DQV: la leggono motori e cataloghi di dati."""
    rete = scheda["genere"] == "rete"
    dal, al = scheda["insieme"]["dal"], scheda["insieme"]["al"]
    s = scheda.get("struttura") or {}
    misure = ([(k, s[k]) for k in ("nodi", "archi", "densita", "coesione", "diametro", "assortativita", "componenti")]
              if rete else [(k, scheda["insieme"][k]) for k in ("documenti", "segmenti", "menzioni")]
              + [(k, scheda["insieme"][k]["schede"]) for k in ("persone", "luoghi", "gruppi")])
    return _senza_vuoti({
        "@context": CONTESTO, "@type": "Dataset", "name": scheda["ambito"]["nome"] or "Medieval Sources Network",
        "description": scheda["ambito"].get("descrizione"), "url": f"{base}{scheda['indirizzo']}",
        "identifier": f"sha256:{scheda['impronta']}", "dateCreated": scheda["creata"],
        "creator": autore, "license": licenza, "isAccessibleForFree": True, "temporalCoverage": periodo(dal, al),
        "measurementTechnique": f"rete: {scheda['costruzione']['metodo']}" if rete else None,
        "variableMeasured": [{"@type": "PropertyValue", "name": k, "value": v} for k, v in misure
                             if v is not None and not (isinstance(v, float) and math.isnan(v))],
        "isBasedOn": [_edizione_ld(e) for e in scheda["edizioni"]],
        "dqv:hasQualityMeasurement": [misura_ld(base, r["code"], r["label"], r["media"])
                                      for r in scheda["indicatori"] if r["media"] is not None],
    })
