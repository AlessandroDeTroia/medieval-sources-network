"""Precisione e copertura delle regole delle relazioni su un campione marcato a mano (REQ-ARR-17, REQ-ARR-24).

Il campione (``scripts/dati/campione-relazioni.json``) non contiene il testo delle edizioni: di ogni passo dà l'edizione,
il posto, l'impronta del testo e le relazioni trovate leggendolo, ognuna con la posizione delle due menzioni. Le edizioni
si scaricano a parte: per Textor un file ``<codice>.xml`` ciascuna, per Mezzogiorno medievale la cartella ``<sigla>/``
dell'edizione, con luoghi.xml e persone.xml accanto. Un passo che l'edizione ha cambiato si salta e si dice.

    python scripts/copertura_relazioni.py CARTELLA_TEXTOR CARTELLA_MEZZOGIORNO [--dettagli]

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

RADICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RADICE / "backend"))

from rfm import relazioni as regole
from rfm.connectors.mezzogiorno import MezzogiornoConnector
from rfm.connectors.textor import TextorConnector

CAMPIONE = RADICE / "scripts" / "dati" / "campione-relazioni.json"
CONFIG = RADICE / "backend" / "rfm" / "config"


def impronta(testo: str) -> str:
    return hashlib.sha256(testo.encode("utf-8")).hexdigest()[:16]


def leggi(edizione: str, connettore: str, textor: Path, mezzogiorno: Path):
    """Il corpus di un'edizione, o None se il file non c'è."""
    if connettore == "textor":
        percorso, lettore = textor / f"{edizione}.xml", TextorConnector(CONFIG / "textor.json")
    else:
        percorso = mezzogiorno / edizione
        lettore = MezzogiornoConnector(CONFIG / "mezzogiorno-medievale.json", mezzogiorno)
    return lettore.load(percorso, edizione) if percorso.exists() else None


def misura(campione: dict, textor: Path, mezzogiorno: Path, dettagli: bool = False) -> dict[tuple[str, str], Counter]:
    """Per insieme ed edizione: relazioni marcate a mano, trovate dalle regole, trovate e giuste."""
    cfg = regole.carica()
    cercati = set(campione["tipi_cercati"])          # gli altri tipi nessuno li ha marcati: non si sa se sono giusti
    simmetrici = {t["code"] for t in cfg["tipi"] if t["simmetrico"]}

    def chiave(a, tipo, b):
        return (tipo, *sorted((a, b), key=str)) if tipo in simmetrici else (tipo, a, b)

    conti: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for nome, ed in campione["edizioni"].items():
        corpus = leggi(nome, ed["connettore"], textor, mezzogiorno)
        qui = conti[ed["insieme"], nome]
        if corpus is None:
            qui["edizione_mancante"] = 1
            continue
        menzioni = defaultdict(list)
        for m in corpus.mentions:
            if m.entity_id in corpus.entities:
                menzioni[m.segment_id].append(regole.M(m.start, m.end, corpus.entities[m.entity_id].kind, m.entity_id))
        for passo in ed["passi"]:
            seg = corpus.segments[passo["indice"]] if passo["indice"] < len(corpus.segments) else None
            if seg is None or impronta(seg.text) != passo["impronta"]:
                qui["passi_cambiati"] += 1
                continue
            ms = menzioni[seg.id]
            chi = {(m.start, m.end): m.entity for m in ms}
            attese = {chiave(chi[tuple(a)], tipo, chi[tuple(b)]) for a, tipo, b in passo["relazioni"]}
            trovate = {chiave(x.soggetto, x.tipo, x.oggetto) for x in regole.asserzioni_segmento(seg.text, ms, cfg)
                       if x.tipo in cercati}
            qui.update(passi=1, a_mano=len(attese), trovate=len(trovate), giuste=len(attese & trovate))
            if dettagli:
                for segno, quali in (("manca", attese - trovate), ("in più", trovate - attese)):
                    for x in sorted(quali, key=str):
                        print(f"  {segno}: {nome} {passo['indice']} {x}")
    return conti


def riga(nome: str, c: Counter) -> str:
    def quota(a, b):
        return f"{a}/{b} ({round(100 * a / b)}%)" if b else "–"
    note = " ".join(f"[{k.replace('_', ' ')}: {c[k]}]" for k in ("passi_cambiati", "edizione_mancante") if c[k])
    return (f"{nome:48} passi {c['passi']:4}  copertura {quota(c['giuste'], c['a_mano']):14} "
            f"precisione {quota(c['giuste'], c['trovate']):14} {note}").rstrip()


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("textor", type=Path)
    p.add_argument("mezzogiorno", type=Path)
    p.add_argument("--dettagli", action="store_true", help="elenca le relazioni mancate e quelle in più")
    a = p.parse_args()
    conti = misura(json.loads(CAMPIONE.read_text(encoding="utf-8")), a.textor, a.mezzogiorno, a.dettagli)
    for insieme in dict.fromkeys(i for i, _ in conti):
        print(f"\n{insieme}")
        for (i, nome), c in conti.items():
            if i == insieme:
                print("  " + riga(nome, c))
        print("  " + riga("totale", sum((c for (i, _), c in conti.items() if i == insieme), Counter())))


if __name__ == "__main__":
    main()
