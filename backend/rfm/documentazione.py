"""Cambia la rete o cambia la documentazione (REQ-CMP-13) e concentrazione documentaria (REQ-QUA-10): regole senza database.

Un cambiamento della rete tra due periodi può dipendere da ciò che si è conservato: numero e tipo degli atti, persone
nominate in ogni atto, archivi di provenienza, durata dei periodi (Hammond, Jackson 2017; Ruffini-Ronzani 2016, che
chiama «nidi documentari» i periodi in cui gli atti vengono da un solo ente). Qui si decide da quale fondo viene un
documento, quanto due periodi differiscono e come lo si dice. Soglie indicative, dichiarate e restituite con il
risultato: non sono una prova statistica (docs/rete-o-documentazione.md).

Medieval Sources Network – opera di Alessandro De Troia
(alessandrodetroia@gmail.com, ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import re

#: da questa quota in su atti, legami o la posizione di una persona «vengono da un solo fondo»
QUOTA_NIDO = 0.8
#: sotto questa differenza la documentazione di due periodi si dice simile
SOGLIA_SIMILE = 0.3
#: con meno atti di così un periodo non si confronta
MINIMO_ATTI = 5

REGISTRI_PERDUTI = "Registri perduti"
_ROMANO = re.compile(r"^[IVXLCDM]+$")


def nome_archivio(testo: str) -> str | None:
    """Il nome dell'archivio in una segnatura: ciò che precede la prima virgola o il primo punto e virgola.

    «Archivio di Montevergine, XLV, 103» → «Archivio di Montevergine». Una segnatura senza nome («2648», «LVI-90»,
    «C-450») non dice l'archivio: None."""
    nome = re.sub(r"\s+", " ", re.split(r"[,;]", testo or "", maxsplit=1)[0]).strip(" .:")
    parole = [p for p in re.findall(r"[^\W\d_]+", nome) if len(p) >= 3 and not _ROMANO.match(p)]
    return nome if parole and nome[0].isalpha() and not re.search(r"\d", nome) else None


def fondo_di(attrs: dict | None, edizione: str) -> tuple[str, str]:
    """Il fondo da cui viene un documento e chi lo dice: ``(nome, origine)``.

    ``registro``: l'edizione dichiara un registro perduto; ``archivio``: la segnatura nomina un archivio;
    ``edizione``: non si sa, e al suo posto sta l'edizione che lo pubblica. La collocazione dei manoscritti testimoni
    non conta: dice dove si trova una copia, non da dove viene l'atto."""
    t = (attrs or {}).get("tradizione") or {}
    if t.get("registro_perduto"):
        return REGISTRI_PERDUTI, "registro"
    for segnatura in t.get("archivio") or []:
        nome = nome_archivio(segnatura)
        if nome:
            return nome, "archivio"
    return edizione, "edizione"


def dividi(anni: list[int], da: int, a: int, confini: list[int] | None = None, periodi: int = 3) -> list[tuple[int, int]]:
    """I periodi tra ``da`` e ``a``, inclusi. Ogni confine è il primo anno di un periodo.

    Senza confini, periodi con un numero simile di documenti (``anni``: l'anno di ognuno): con periodi di uguale
    durata pochi atti con una data isolata lascerebbero periodi quasi vuoti, e il confronto direbbe solo questo."""
    if not confini:
        ordinati = sorted(anni)
        confini = [ordinati[len(ordinati) * i // periodi] for i in range(1, periodi)] if ordinati else []
    inizi = [da, *sorted({c for c in confini if da < c <= a})]
    return [(x, y - 1) for x, y in zip(inizi, [*inizi[1:], a + 1])]


def scarto(a: float, b: float) -> float:
    """Differenza relativa: 0 se uguali, 1 se una delle due è zero."""
    return abs(a - b) / max(a, b) if max(a, b) > 0 else 0.0


def distanza(a: dict[str, float], b: dict[str, float]) -> float:
    """Distanza di variazione totale tra due composizioni: 0 stesse proporzioni, 1 niente in comune."""
    ta, tb = sum(a.values()), sum(b.values())
    if not ta or not tb:
        return 0.0
    return sum(abs(a.get(k, 0) / ta - b.get(k, 0) / tb) for k in {*a, *b}) / 2


def ricambio(a: list[int], b: list[int]) -> float:
    """Quota dei primi di un periodo che non sono tra i primi dell'altro."""
    return 1 - len({*a} & {*b}) / min(len(a), len(b)) if a and b else 0.0


def confronta(prima: dict, dopo: dict) -> dict:
    """Quanto cambiano la documentazione e la rete tra due periodi, da 0 a 1 per ogni voce, e l'esito.

    ``pochi_atti``; ``documentazione``: la documentazione cambia almeno quanto la grandezza della rete (nodi, legami);
    ``entrambe``: cambia di più la rete, ma anche la documentazione oltre la soglia; ``rete``: documentazione simile;
    ``stabile``. Il ricambio dei primi non entra in quel paragone: tra due generazioni è quasi sempre totale, e
    nasconderebbe un cambio d'archivio che può spiegarlo. La durata si riporta ma non decide l'esito: conta già
    attraverso il numero degli atti."""
    doc = {
        "atti": scarto(prima["atti"], dopo["atti"]),
        "durata": scarto(prima["anni"], dopo["anni"]),
        "persone_per_atto": scarto(prima["persone_per_atto"], dopo["persone_per_atto"]),
        "tipi": distanza(prima["tipi"], dopo["tipi"]),
        "fondi": distanza({f["nome"]: f["atti"] for f in prima["fondi"]}, {f["nome"]: f["atti"] for f in dopo["fondi"]}),
    }
    rete = {
        "nodi": scarto(prima["nodi"], dopo["nodi"]),
        "legami": scarto(prima["legami"], dopo["legami"]),
        "primi": ricambio([x["id"] for x in prima["primi"]], [x["id"] for x in dopo["primi"]]),
    }
    d = max(v for k, v in doc.items() if k != "durata")
    r = max(rete["nodi"], rete["legami"])
    if min(prima["atti"], dopo["atti"]) < MINIMO_ATTI:
        esito = "pochi_atti"
    elif max(d, r, rete["primi"]) < SOGLIA_SIMILE:
        esito = "stabile"
    elif d >= SOGLIA_SIMILE:
        esito = "documentazione" if d >= r else "entrambe"
    else:
        esito = "rete"
    return {"documentazione": {k: round(v, 3) for k, v in doc.items()}, "rete": {k: round(v, 3) for k, v in rete.items()},
            "esito": esito}
