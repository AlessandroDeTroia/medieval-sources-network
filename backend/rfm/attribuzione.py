"""Certezza e responsabilità dichiarate dalla fonte, nelle categorie del portale (REQ-CON-03).

TEI P5 (cap. 21) scrive il grado di certezza in ``@cert`` («high», «medium», «low», «unknown») e il responsabile in
``@resp``, un puntatore a chi è descritto nell'intestazione. Qui si traducono allo stesso modo per tutti i connettori.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import re

XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
NS = {"tei": "http://www.tei-c.org/ns/1.0"}
LIVELLI = ("high", "medium", "low")
# «unknown»: la fonte dice di non sapere quanto è certa. Il portale ha tre livelli e sceglie il più prudente
NON_NOTA = "unknown"
LUNGHEZZA_RESP = 200                          # quanto ne conserva la base di dati


def certezza(valore: str | None) -> str | None:
    """Il livello del portale per un ``@cert``; ``None`` se manca o se non è un valore di TEI."""
    v = (valore or "").strip().lower()
    return "low" if v == NON_NOTA else v if v in LIVELLI else None


def fuori_vocabolario(valore: str | None) -> bool:
    """Un ``@cert`` scritto nella fonte ma che TEI non prevede («0.8», «sicuro»)."""
    return bool((valore or "").strip()) and certezza(valore) is None


def _nome(el) -> str:
    """Il nome del responsabile: quello dentro l'elemento (respStmt, person), altrimenti il suo testo (editor)."""
    nomi = el.xpath("tei:name | tei:persName | tei:orgName", namespaces=NS)
    return re.sub(r"\s+", " ", "".join((nomi[0] if nomi else el).itertext())).strip()


def responsabili(root) -> dict[str, str]:
    """``xml:id`` → nome, per chi è descritto nelle intestazioni del file (editor, author, respStmt, person, name…)."""
    return {el.get(XML_ID): nome for el in root.xpath(
        "//tei:teiHeader//*[self::tei:editor or self::tei:author or self::tei:principal or self::tei:respStmt "
        "or self::tei:person or self::tei:org or self::tei:name or self::tei:persName or self::tei:orgName][@xml:id]",
        namespaces=NS) if (nome := _nome(el))}


def responsabile(puntatori: str, nomi: dict[str, str]) -> tuple[str, list[str]]:
    """I nomi a cui portano i puntatori di ``@resp`` e i puntatori interni che non portano a nessuno.
    Un puntatore non risolto resta scritto com'è nella fonte."""
    tokens = puntatori.split()
    rotti = [t for t in tokens if t.startswith("#") and t[1:] not in nomi]
    return " / ".join(nomi.get(t.lstrip("#"), t) for t in tokens)[:LUNGHEZZA_RESP], rotti


def anomalie(fonte: str, certezze_estranee: list[str], puntatori_rotti: list[str]) -> list[dict]:
    """Le segnalazioni per i curatori: ciò che la fonte dichiara e il portale non può tradurre."""
    out = []
    if certezze_estranee:
        out.append({"level": "edizione", "rule": "certezza_non_riconosciuta", "target": fonte,
                    "message": f"{len(certezze_estranee)} nomi con un @cert che TEI non prevede: vale la certezza "
                               "predefinita della mappatura",
                    "evidence": {"menzioni": len(certezze_estranee), "valori": sorted(set(certezze_estranee))[:50]}})
    if puntatori_rotti:
        out.append({"level": "edizione", "rule": "responsabile_non_descritto", "target": fonte,
                    "message": f"{len(puntatori_rotti)} @resp puntano a qualcuno che l'intestazione non descrive: "
                               "resta il puntatore della fonte",
                    "evidence": {"menzioni": len(puntatori_rotti), "riferimenti": sorted(set(puntatori_rotti))[:50]}})
    return out
