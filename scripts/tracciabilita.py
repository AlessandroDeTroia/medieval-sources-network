#!/usr/bin/env python3
"""Rapporto di tracciabilità requisiti → test.

Incrocia il catalogo ``docs/requisiti.yml`` con i risultati dei test del backend
(``backend/reports/tracciabilita-backend.json``, scritto da pytest) e dell'interfaccia
(``frontend/reports/vitest.json``, scritto da Vitest; i requisiti sono nel nome del test).
Aggiunge la copertura del codice, se i rapporti esistono, e scrive ``reports/tracciabilita.md``.

Esce con errore se:
- un requisito «implementato» o «parziale» non ha nessun test superato che lo verifichi;
- un test collegato a un requisito è fallito;
- un test cita un requisito che non esiste nel catalogo.

Medieval Sources Network – opera di Alessandro De Troia
(alessandrodetroia@gmail.com, ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
REQ_RE = re.compile(r"REQ-[A-Z]+-[0-9A-Z]+")


def catalogo() -> tuple[list[dict], dict[str, dict]]:
    data = yaml.safe_load((ROOT / "docs" / "requisiti.yml").read_text(encoding="utf-8"))
    reqs = {r["id"]: {**r, "sezione": s["titolo"]} for s in data["sezioni"] for r in s["requisiti"]}
    return data["sezioni"], reqs


def test_backend(path: Path) -> list[dict]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))["test"]
    return [{"suite": "backend", "nome": k, "requisiti": v["requisiti"], "esito": v["esito"], "tipo": v["tipo"]}
            for k, v in data.items()]


def test_frontend(path: Path) -> list[dict]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    out = []
    for f in data.get("testResults", []):
        for t in f.get("assertionResults", []):
            nome = t.get("fullName") or t.get("title", "")
            esito = {"passed": "passed", "failed": "failed"}.get(t.get("status"), "skipped")
            out.append({"suite": "interfaccia", "nome": f"{Path(f['name']).name} › {nome}",
                        "requisiti": sorted(set(REQ_RE.findall(nome))), "esito": esito, "tipo": "componente"})
    return out


def copertura() -> dict[str, str]:
    out = {}
    xml = ROOT / "backend" / "reports" / "copertura.xml"
    if xml.exists():
        root = ET.parse(xml).getroot()
        out["backend"] = f"righe {float(root.get('line-rate', 0)) * 100:.1f}%, rami {float(root.get('branch-rate', 0)) * 100:.1f}%"
    js = ROOT / "frontend" / "coverage" / "coverage-summary.json"
    if js.exists():
        t = json.loads(js.read_text(encoding="utf-8"))["total"]
        out["interfaccia"] = ", ".join(f"{n} {t[k]['pct']:.1f}%" for k, n in
                                       (("lines", "righe"), ("branches", "rami"), ("functions", "funzioni")))
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--uscita", default=str(ROOT / "reports" / "tracciabilita.md"))
    parser.add_argument("--solo-backend", action="store_true", help="Non richiede i test dell'interfaccia")
    args = parser.parse_args()

    sezioni, reqs = catalogo()
    tests = test_backend(ROOT / "backend" / "reports" / "tracciabilita-backend.json") + \
        test_frontend(ROOT / "frontend" / "reports" / "vitest.json")
    per_req: dict[str, list[dict]] = defaultdict(list)
    errori, avvisi = [], []
    for t in tests:
        for r in t["requisiti"]:
            if r not in reqs:
                errori.append(f"{t['nome']}: requisito inesistente {r}")
            per_req[r].append(t)
        if t["esito"] == "failed" and t["requisiti"]:
            errori.append(f"{t['nome']}: test fallito ({', '.join(t['requisiti'])})")

    suite_attese = {"backend"} if args.solo_backend else {"backend", "interfaccia"}
    presenti = {t["suite"] for t in tests}
    for s in suite_attese - presenti:
        errori.append(f"mancano i risultati dei test: {s}")

    conteggio = defaultdict(int)
    righe = []
    for s in sezioni:
        righe += [f"\n### {s['titolo']}\n", "| Requisito | Stato | Test superati | Verifica |", "| --- | --- | ---: | --- |"]
        for r in s["requisiti"]:
            ok = [t for t in per_req.get(r["id"], []) if t["esito"] == "passed"]
            conteggio[r["stato"]] += 1
            if r["stato"] in ("implementato", "parziale"):
                verifica = "✅" if ok else "❌ senza test"
                if not ok:
                    errori.append(f"{r['id']} ({r['stato']}) non ha test superati: {r['titolo']}")
                else:
                    conteggio[f"{r['stato']}_verificati"] += 1
            else:
                verifica = "—" if not ok else "test anticipati"
            suites = sorted({t["suite"] for t in ok})
            righe.append(f"| **{r['id']}** {r['titolo']} | {r['stato']} | {len(ok)} {('(' + ', '.join(suites) + ')') if suites else ''} | {verifica} |")

    senza = [t["nome"] for t in tests if not t["requisiti"]]
    if senza:
        avvisi.append(f"{len(senza)} test non dichiarano requisiti (controlli interni o di robustezza)")

    cov = copertura()
    tot = len(reqs)
    attivi = conteggio["implementato"] + conteggio["parziale"]
    verificati = conteggio["implementato_verificati"] + conteggio["parziale_verificati"]
    testa = [
        "# Tracciabilità requisiti → test", "",
        "Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).", "",
        f"- Requisiti nel catalogo: **{tot}** — implementati {conteggio['implementato']}, parziali {conteggio['parziale']}, previsti {conteggio['previsto']}",
        f"- Requisiti implementati o parziali con almeno un test superato: **{verificati} su {attivi}**",
        f"- Test: {len(tests)} ({sum(t['suite'] == 'backend' for t in tests)} backend, {sum(t['suite'] == 'interfaccia' for t in tests)} interfaccia), "
        f"superati {sum(t['esito'] == 'passed' for t in tests)}, falliti {sum(t['esito'] == 'failed' for t in tests)}",
    ]
    for k, v in cov.items():
        testa.append(f"- Copertura del codice, {k}: {v} (soglia 70%, traguardo 95%)")
    if errori:
        testa += ["", "## Problemi", *[f"- {e}" for e in errori]]
    if avvisi:
        testa += ["", "## Avvisi", *[f"- {a}" for a in avvisi]]
    testa += ["", "## Requisiti"]

    out = Path(args.uscita)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(testa + righe) + "\n", encoding="utf-8")
    print("\n".join(testa[4:7] + [f"- Copertura {k}: {v}" for k, v in cov.items()]))
    for e in errori:
        print(f"ERRORE: {e}", file=sys.stderr)
    print(f"Rapporto: {out}")
    return 1 if errori else 0


if __name__ == "__main__":
    sys.exit(main())
