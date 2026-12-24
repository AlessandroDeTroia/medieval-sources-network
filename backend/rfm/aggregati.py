"""Indicatori di qualità di un insieme di edizioni: l'intero portale, una raccolta, un gruppo (REQ-QUA-08).

Ogni edizione ha i suoi indicatori (``rfm.quality``). Per un insieme non se ne fa un voto unico: di ogni indicatore si
danno insieme due letture, le forme che Pipino, Lee e Wang (2002, doi:10.1145/505248.506010) distinguono.

- La **media pesata**: ogni edizione pesa per ciò che l'indicatore conta (le menzioni per la tracciabilità, le persone per
  le persone identificate…). È la quota che si avrebbe mettendo insieme tutti i casi, e non dà a un'edizione di dieci
  documenti il peso di un registro di mille.
- L'**edizione peggiore** (operatore min o max): la lettura prudente. Una media buona può nascondere un'edizione cattiva.

Accanto, quante edizioni sono misurate: un indicatore che manca non vale zero e non vale «a posto». L'esito (accettato,
riserva, quarantena) resta delle singole edizioni, perché è il cancello con cui entrano: un insieme non ha un esito.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import Counter

from rfm.quality import evaluate

#: che cosa conta ogni indicatore, cioè il peso di un'edizione nella media; gli altri contano le edizioni
POPOLAZIONE = {
    "tracciabilita": "menzioni", "integrita": "menzioni", "anomalie_alte_per_mille": "menzioni",
    "persone_identificate": "persone", "luoghi_identificati": "luoghi", "duplicati_sospetti": "schede",
    "decisioni_riviste": "anomalie",
}
LIVELLI = ("ok", "attenzione", "critico", "informativo")


def media_pesata(valori: list[tuple[float, float]]) -> float | None:
    """La media di (valore, peso); se nessuno pesa, quella semplice."""
    if not valori:
        return None
    totale = sum(p for _, p in valori)
    if totale <= 0:
        return round(sum(v for v, _ in valori) / len(valori), 4)
    return round(sum(v * p for v, p in valori) / totale, 4)


def aggrega(edizioni: list[dict], soglie: list[dict]) -> list[dict]:
    """Per ogni indicatore delle soglie: media pesata con il suo livello, edizione peggiore, edizioni per livello.

    ``edizioni``: ``{"id", "titolo", "indicatori": {codice: valore}, "popolazioni": {nome: quanti}}``. Le soglie sono le
    stesse per tutte le edizioni dell'insieme, così i livelli si possono confrontare tra loro.
    """
    livelli = {e["id"]: {d["code"]: d["livello"] for d in evaluate(e["indicatori"], soglie)["indicatori"]} for e in edizioni}
    medie, righe = {}, []
    for t in soglie:
        codice, basso_e_buono = t["code"], t.get("direction") == "max"
        popolazione = POPOLAZIONE.get(codice, "edizioni")
        misurate = [(e, e["indicatori"][codice]) for e in edizioni if e["indicatori"].get(codice) is not None]
        medie[codice] = media_pesata([(v, 1 if popolazione == "edizioni" else e["popolazioni"].get(popolazione, 0))
                                      for e, v in misurate])
        peggiore = None
        if misurate:
            # a pari valore l'edizione che pesa di più, poi l'ordine: la risposta è sempre la stessa
            e, v = min(misurate, key=lambda x: (-x[1] if basso_e_buono else x[1],
                                                -x[0]["popolazioni"].get(popolazione, 0), x[0]["id"]))
            peggiore = {"id": e["id"], "titolo": e["titolo"], "valore": v, "livello": livelli[e["id"]][codice]}
        conta = Counter(livelli[e["id"]][codice] for e, _ in misurate)
        righe.append({
            "code": codice, "label": t["label"], "unita": t.get("unit", "ratio"), "verso": t.get("direction"),
            "informativo": bool(t.get("informative")), "solo_pubblicazione": bool(t.get("publication_only")),
            "attenzione": t.get("attention"), "critico": t.get("critical"),
            "popolazione": popolazione, "media": medie[codice], "peggiore": peggiore,
            "misurate": len(misurate), "non_misurate": len(edizioni) - len(misurate),
            "livelli": {k: conta[k] for k in LIVELLI if conta[k]},
        })
    dei_medi = {d["code"]: d["livello"] for d in evaluate(medie, soglie)["indicatori"]}
    return [{**r, "livello": dei_medi[r["code"]]} for r in righe]


def quota(parte: int, tutto: int) -> float | None:
    return round(parte / tutto, 4) if tutto else None
