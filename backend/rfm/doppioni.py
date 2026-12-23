"""Doppioni dentro la stessa fonte: una persona divisa in più schede della stessa edizione (REQ-VAL-51, REQ-VAL-22).

Il controllo dei duplicati (``rfm.abbinamento``) confronta schede di fonti diverse e salta quelle della stessa fonte.
Ma dove le schede nascono dal testo, e non da un indice curato, la stessa persona si divide facilmente: nei registri
«Riccardus de Rebursa» e «Riccardo de Rebursia» diventano due schede. Una persona divisa divide i suoi legami, e
nessuna delle due metà sembra centrale quanto lei (Rossi, Villa-Vialaneix, Hautefeuille 2014).

Il confronto è quello di ``rfm.abbinamento`` (Fellegi e Sunter 1969), con ciò che cambia dentro una sola fonte:

- le probabilità *u*, le frequenze dei nomi e la probabilità di partenza si stimano **sulle coppie di quella fonte**:
  in un registro il re è citato accanto a quasi tutti, e averlo in comune non dice nulla;
- si aggiunge il campo **anni**: quanto distano gli anni in cui le due schede sono attestate. Pesa solo se nella fonte
  gli anni distinguono: in un registro di un anno solo tutte le schede sono vicine;
- si scartano le coppie che **non possono** essere la stessa persona: citate insieme nella stessa frase, attestate a
  più di una vita di distanza, con cognome o origine che discordano, con identificativi esterni diversi;
- le aggiunte si guardano una per una: «Nicolao Rufulo de Ravello» e «Nicolao Campanino de Ravello» hanno in comune la
  città e non il cognome, e sono due persone; «Andreas de Barulo» può essere «Andreas Bonellus de Barulo», ma la parte
  comune è solo l'origine e la coppia resta «possibile»; il solo «Sancto» di «de Sancto Severino» non conta;
- si scartano le coppie di **due voci dell'indice** curato dell'edizione: il curatore le ha volute distinte;
- un nome di battesimo da solo non basta mai (REQ-ARR-28).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import math
import random
from collections import Counter
from dataclasses import dataclass, field, replace

from rfm import abbinamento
from rfm.abbinamento import Giudizio, Scheda
from rfm.abbinamento_luoghi import SANTI

MODULO = "rfm.doppioni"
VERSIONE = "0.1"

#: anni tra le due attestazioni più vicine: «vicini» fino al primo, «lontani» fino al secondo, oltre è un'altra vita
ANNI_VICINI, ANNI_MASSIMI = 15, 70
#: quanto spesso due schede della stessa persona distano così: valori dichiarati, come le altre m
M_ANNI = {"vicini": .8, "lontani": .2}
_SANTI = {abbinamento.radice(x) for x in SANTI}


@dataclass
class Interna:
    """Una scheda e ciò che la fonte ne dice."""
    scheda: Scheda
    frasi: set = field(default_factory=set)
    anni: tuple[int, int] | None = None                 # prima e ultima attestazione, da date proprie dei documenti
    indice: bool = False                                # voce dell'indice curato, non ricavata dal testo
    esterni: dict[str, set[str]] = field(default_factory=dict)      # archivio → identificativi


def distanza_anni(a: Interna, b: Interna) -> int | None:
    """Anni tra le attestazioni delle due schede; 0 se si sovrappongono, None se una non è datata."""
    if a.anni is None or b.anni is None:
        return None
    return max(0, a.anni[0] - b.anni[1], b.anni[0] - a.anni[1])


def _u_anni(voci: list[Interna], coppie: int = 5000, seme: int = 1) -> dict[str, float]:
    """Quanto spesso due schede a caso della fonte sono attestate in anni vicini."""
    datate = [v for v in voci if v.anni]
    conti: Counter = Counter()
    rnd = random.Random(seme)
    if len(datate) >= 2:
        for _ in range(coppie):
            a, b = rnd.sample(datate, 2)
            d = distanza_anni(a, b)
            conti["vicini" if d <= ANNI_VICINI else "lontani"] += 1
    tot = sum(conti.values()) + 1
    return {k: (conti[k] + .5) / tot for k in M_ANNI}


def impossibile(a: Interna, b: Interna) -> bool:
    d = distanza_anni(a, b)
    return bool((a.indice and b.indice) or a.frasi & b.frasi or (d is not None and d > ANNI_MASSIMI)
                or any(not a.esterni[k] & b.esterni[k] for k in a.esterni.keys() & b.esterni.keys()))


def aggiunte(a: Scheda, b: Scheda) -> str:
    """Come si corrispondono cognomi, soprannomi e origini: «piene», «solo origine» o «no».

    «no»: ciascuna ha un'aggiunta che l'altra non ha, o in comune c'è solo «san». «solo origine»: una delle due ha, prima
    della parte comune, un cognome che l'altra non ha."""
    na, nb = a.nome.aggiunte, b.nome.aggiunte
    if not na or not nb:
        return "piene"                                  # manca in una delle due: non pesa
    comuni_a = [any(_uguali(x, y) for y in nb) for x in na]
    comuni_b = [any(_uguali(x, y) for y in na) for x in nb]
    if not any(c and x not in _SANTI for x, c in zip(na, comuni_a)) or (not all(comuni_a) and not all(comuni_b)):
        return "no"
    return "piene" if comuni_a[0] and comuni_b[0] else "solo origine"


def _uguali(x: str, y: str) -> bool:
    return x == y if x.startswith("#") or y.startswith("#") else abbinamento.stessa_aggiunta(x, y)


def cerca(voci: list[Interna], soglia_probabile: float = .9, soglia_possibile: float = .5, m: dict | None = None
          ) -> list[Giudizio]:
    """Le coppie di schede della stessa fonte che sono forse la stessa persona, dalla più probabile."""
    # per il confronto ogni scheda fa fonte a sé, così le coppie interne non si saltano
    voci = [replace(v, scheda=replace(v.scheda, fonti=frozenset({v.scheda.id}))) for v in voci
            if v.scheda.nome.nome and not v.scheda.nome.generico]
    if len(voci) < 2:
        return []
    per_id = {v.scheda.id: v for v in voci}
    schede = [v.scheda for v in voci]
    modello = abbinamento.stima(schede, m)
    modello.persone_per_fonte = dict.fromkeys(per_id, len(voci))        # la fonte è una, con tutte le sue persone
    u_anni = _u_anni(voci)
    out = []
    for a, b, livelli in abbinamento.candidate([s for s in schede if not abbinamento.nudo(s.nome)]):
        corrispondenza = aggiunte(a, b)
        if livelli["aggiunta"] == "discorda" or corrispondenza == "no" or impossibile(per_id[a.id], per_id[b.id]):
            continue
        pesi = modello.pesi(livelli, a, b)
        campi = [{"campo": c, "nome": abbinamento.NOMI_CAMPI[c], "livello": livelli[c], "peso": round(pesi[c], 2),
                  "a": abbinamento._valore(a, c), "b": abbinamento._valore(b, c)}
                 for c in abbinamento.CAMPI if livelli[c] is not None]
        totale = sum(pesi.values())
        d = distanza_anni(per_id[a.id], per_id[b.id])
        if d is not None:
            livello = "vicini" if d <= ANNI_VICINI else "lontani"
            peso = math.log2(M_ANNI[livello] / u_anni[livello])
            peso = max(peso, 0.0) if livello == "vicini" else min(peso, 0.0)
            totale += peso
            campi.append({"campo": "anni", "nome": "anni di attestazione", "livello": livello, "peso": round(peso, 2),
                          "a": _anni(per_id[a.id]), "b": _anni(per_id[b.id])})
        q = modello.a_priori(a, b)
        p = 1 / (1 + 2 ** -(math.log2(q / (1 - q)) + totale))
        if p < soglia_possibile:
            continue
        altro = livelli["aggiunta"] == "concorda" or livelli["titolo"] == "concorda" or livelli["vicini"] in ("molti", "uno")
        out.append(Giudizio(a, b, round(p, 3), round(totale, 2), campi,
                            "probabile" if p >= soglia_probabile and altro and corrispondenza == "piene" else "possibile"))
    out.sort(key=lambda g: (-g.probabilita, str(g.a.id), str(g.b.id)))
    return out


def _anni(v: Interna) -> str:
    da, a = v.anni
    return str(da) if da == a else f"{da}-{a}"
