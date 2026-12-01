#!/usr/bin/env python3
"""Campione casuale e riproducibile delle edizioni TEI di «Mezzogiorno medievale».

Legge l'elenco delle edizioni dalla pagina di download del portale
(https://mezzogiornomedievale.unina.it/download/), sceglie con un seme dichiarato
un'edizione intera e alcuni documenti di altre edizioni, scarica gli archivi zip
originali e gli authority file (luoghi.xml, persone.xml) e scrive un manifesto con
URL, data, impronte SHA-256 e documenti scelti.

I file restano in ``data/mezzogiorno/`` (fuori da git, vedi .gitignore):

    data/mezzogiorno/download/            copia degli archivi originali e degli authority file
    data/mezzogiorno/campione/<sigla>/    documenti estratti per le edizioni campionate in parte
    data/mezzogiorno/campione.json        manifesto del campione

Campionamento casuale semplice senza ripetizione (Cochran 1977, cap. 2), a due stadi
per le edizioni campionate in parte (edizione, poi documenti: Cochran 1977, capp. 10-11).

Uso:  python scripts/campione_mezzogiorno.py [--seme 20261201] [--edizioni-parziali 3] [--documenti 5]

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
AGPL-3.0-or-later. I dati scaricati restano dei loro curatori (CC BY-NC-SA 4.0 per la codifica).
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import json
import random
import re
import sys
import urllib.request
import zipfile
from pathlib import Path

BASE = "https://mezzogiornomedievale.unina.it/download/"
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "mezzogiorno"
AGENT = "MedievalSourcesNetwork/0.1"
ROW = re.compile(r"<tr>(.*?)</tr>", re.S)


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def editions(page: str) -> list[dict]:
    """Righe della tabella di download: sigla, titolo, arco cronologico, numero di documenti."""
    out = []
    for row in ROW.findall(page):
        cells = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<td>(.*?)</td>", row, re.S)]
        m = re.search(r'href="(tei_([a-z]+\d+)\.zip)"', row)
        if not m or len(cells) < 4:
            continue
        n = re.search(r"(\d+)\s+doc\.", " ".join(cells))
        out.append({"sigla": m.group(2), "zip": m.group(1), "titolo": cells[0], "arco": cells[1],
                    "documenti": int(n.group(1)) if n else None})
    return out


def download(name: str, dest: Path) -> dict:
    dest.mkdir(parents=True, exist_ok=True)
    data = fetch(BASE + name)
    (dest / name).write_bytes(data)
    return {"file": name, "url": BASE + name, "sha256": sha256(data), "byte": len(data)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seme", type=int, default=20261201)
    ap.add_argument("--edizioni-parziali", type=int, default=3)
    ap.add_argument("--documenti", type=int, default=5)
    a = ap.parse_args(argv)

    page = fetch(BASE).decode("utf-8")
    eds = editions(page)
    if not eds:
        print("Nessuna edizione trovata nella pagina di download", file=sys.stderr)
        return 1
    rng = random.Random(a.seme)
    chosen = rng.sample(eds, 1 + a.edizioni_parziali)    # la prima intera, le altre in parte
    dl = OUT / "download"
    manifest = {
        "portale": "Mezzogiorno medievale", "url": BASE, "scaricato_il": dt.datetime.now(dt.timezone.utc).isoformat(),
        "seme": a.seme, "metodo": "campionamento casuale semplice senza ripetizione (random.Random.sample)",
        "edizioni_disponibili": len(eds),
        "authority": [download(n, dl) for n in ("luoghi.xml", "persone.xml")],
        "intera": None, "parziali": [],
    }
    for i, ed in enumerate(chosen):
        info = {**ed, **download(ed["zip"], dl)}
        if i == 0:
            manifest["intera"] = info
            continue
        with zipfile.ZipFile(dl / ed["zip"]) as z:
            members = sorted(n for n in z.namelist() if n.endswith(".xml"))
            picked = sorted(rng.sample(members, min(a.documenti, len(members))))
            target = OUT / "campione" / ed["sigla"]
            for n in picked:
                path = target / Path(n).name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(z.read(n))
            info["scelti"] = [{"membro": n, "sha256": sha256(z.read(n))} for n in picked]
        manifest["parziali"].append(info)
    (OUT / "campione.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"intera": manifest["intera"]["sigla"],
                      "parziali": {p["sigla"]: [s["membro"] for s in p["scelti"]] for p in manifest["parziali"]}},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
