"""Gerarchia dei tipi di relazione (REQ-MOD-05): un tipo generale comprende i più specifici.

I tipi specifici sono quelli che le fonti attestano («figlio di», «giustiziere in»), in ``config/relazioni.json``. Qui
si aggiungono i tipi generali e il padre di ognuno, da ``config/gerarchia_relazioni.json``. La gerarchia serve a
scegliere e a contare: non cambia nessuna asserzione, che resta con il tipo letto nel passo.

I conteggi di un tipo generale sono coppie di schede **distinte**: chi è insieme fratello ed erede, o figlio secondo un
passo e nipote secondo un altro, conta una volta sola, quindi il totale può essere minore della somma dei figli.

Nessuna dipendenza da Django. Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
AGPL-3.0-or-later.
"""
from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from dataclasses import replace
from pathlib import Path

CONFIG = Path(__file__).parent / "config" / "gerarchia_relazioni.json"


def applica(tipi: list[dict], path: str | Path = CONFIG) -> list[dict]:
    """I ``tipi`` del vocabolario con il loro ``padre``, preceduti dai tipi generali che hanno sotto almeno uno di essi."""
    cfg = json.loads(Path(path).read_text(encoding="utf-8"))
    generali = {t["code"]: {**t, "generale": True} for t in cfg["generali"]}
    specifici = [{**t, "padre": cfg["padri"].get(t["code"]), "generale": False, "assegnabile": True} for t in tipi]
    usati: set[str] = set()
    for t in specifici:
        p = t["padre"]
        while p and p not in usati:
            usati.add(p)
            p = generali[p]["padre"]
    return [g for c, g in generali.items() if c in usati] + specifici


def compresi(codice: str, padri: Mapping[str, str | None]) -> set[str]:
    """Il tipo e tutti quelli che gli stanno sotto, a ogni profondità. ``padri``: codice → padre."""
    out, nuovi = {codice}, {codice}
    while nuovi:
        nuovi = {c for c, p in padri.items() if p in nuovi} - out
        out |= nuovi
    return out


def padri(tipi: Mapping[str, dict]) -> dict[str, str | None]:
    return {c: t.get("padre") for c, t in tipi.items()}


def albero(coppie: Mapping[str, set], tipi: Mapping[str, dict]) -> list[dict]:
    """I tipi con almeno una coppia e i loro generali, ognuno dopo il suo padre, con le coppie distinte che comprende.

    ``coppie``: tipo → insieme di coppie di schede. ``profondita`` è 0 per chi non ha un padre."""
    di = {c: set().union(*(coppie.get(x, ()) for x in compresi(c, padri(tipi)))) for c in tipi}
    out: list[dict] = []

    def scendi(padre: str | None, profondita: int) -> None:
        for c, t in tipi.items():
            if t.get("padre") == padre and di[c]:
                out.append({"codice": c, "etichetta": t["label"], "padre": padre, "profondita": profondita,
                            "generale": bool(t.get("generale")), "coppie": len(di[c])})
                scendi(c, profondita + 1)
    scendi(None, 0)
    return out


def restringi(legami: Iterable, scelte: Mapping[str, dict] | None) -> list:
    """I legami ristretti ai tipi scelti, livello per livello.

    ``scelte``: livello → ``{"tipo", "compresi"}``. Un tipo che sta in due livelli può restare nell'uno e uscire dall'altro;
    un legame che non sta più in nessun livello esce del tutto."""
    if not scelte:
        return list(legami)
    out = []
    for x in legami:
        livelli = tuple(liv for liv in x.livelli if liv not in scelte or x.tipo in scelte[liv]["compresi"])
        if livelli:
            out.append(x if livelli == x.livelli else replace(x, livelli=livelli))
    return out
