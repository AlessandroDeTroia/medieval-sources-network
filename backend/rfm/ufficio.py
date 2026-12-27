"""Presenze d'ufficio: chi compare negli atti per la funzione che ha, non per i suoi rapporti (REQ-RET-13).

Nei contratti agrari di Castelnau-Montratier nobili e notai sono tolti dalla rete, perché nominati in quasi tutti gli atti
e capaci di nascondere il resto della società (Boulet et al. 2008, arXiv:0801.0848). Qui si riconoscono con regole
dichiarate, da due segni letti nelle sole fonti non narrative:

- il **ruolo** negli atti (``rfm.ruoli``): giudice, notaio o scrittore, cancelliere o datario;
- la **frequenza**: in quanti documenti di una stessa edizione la persona è nominata.

Chi dà gli atti, sovrano o signore, e chi porta quasi sempre il titolo di un ufficio («rex», «iudex») si riconoscono dai due
segni insieme. Il titolo serve dove il ruolo non si legge: nei diplomi il nome del sovrano nell'intitolazione di solito non è
marcato, e nei registri il re compare nella datazione. La frequenza si misura edizione per edizione: in un
ambito di molte edizioni nessuno compare in quasi tutti i documenti. Le soglie sono scelte del portale, non della
letteratura: docs/presenze-ufficio.md. Nessun accesso al database.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass

#: ruoli che si hanno per ufficio: chi li ricopre è nell'atto perché l'atto si faccia, qualunque ne sia l'oggetto
FUNZIONI = ("giudice", "scrittore", "datario")
AUTORE = "autore"
#: titoli (``rfm.titoli``) di chi regna o presta l'ufficio negli atti; conti, vescovi e abati vi compaiono anche per altro
TITOLI = frozenset({"imperatore", "imperatrice", "re", "regina", "papa", "giudice", "notaio", "cancelliere", "protonotaro"})

#: atti con quel ruolo sotto i quali non si riconosce una funzione
ATTI_MINIMI = 3
#: parte degli atti in cui la persona ha un ruolo noto che devono darle quella funzione
QUOTA_RUOLO = 0.5
#: parte dei documenti che la nominano in cui la persona deve portare quel titolo
QUOTA_TITOLO = 0.5
#: parte dei documenti di un'edizione che devono nominare chi dà gli atti, o chi porta il titolo
QUOTA_INSIEME = 0.25
#: parte dei documenti di un'edizione oltre la quale basta la frequenza, senza un ruolo letto
QUOTA_FREQUENZA = 0.5
#: documenti con persone sotto i quali la frequenza di un'edizione non dice nulla
DOCUMENTI_MINIMI = 20

SOGLIE = {"atti_minimi": ATTI_MINIMI, "quota_ruolo": QUOTA_RUOLO, "quota_titolo": QUOTA_TITOLO,
          "quota_insieme": QUOTA_INSIEME, "quota_frequenza": QUOTA_FREQUENZA, "documenti_minimi": DOCUMENTI_MINIMI}

RUOLO, GOVERNO, TITOLO, FREQUENZA = "ruolo", "autore", "titolo", "frequenza"


@dataclass(frozen=True)
class Presenza:
    """Perché una persona è una presenza d'ufficio, con i numeri che lo dicono."""
    motivo: str                       # RUOLO, GOVERNO, TITOLO o FREQUENZA
    ruolo: str                        # il ruolo, o il titolo, più frequente tra quelli che contano; vuoto con la sola frequenza
    atti: int                         # atti in cui lo ha (con RUOLO e TITOLO, uno qualunque di quelli che contano)
    con_ruolo: int                    # atti in cui ha un ruolo noto; con TITOLO, documenti che la nominano
    edizione: int | None              # l'edizione in cui è nominata più spesso, tra quelle abbastanza grandi
    documenti: int                    # documenti di quell'edizione che la nominano
    su: int                           # documenti di quell'edizione con almeno una persona

    @property
    def quota(self) -> float:
        return self.documenti / self.su if self.su else 0.0


def _frequenza(documenti: Mapping[int, int], totali: Mapping[int, int]) -> tuple[int | None, int, int]:
    grandi = [v for v in documenti if totali.get(v, 0) >= DOCUMENTI_MINIMI]
    if not grandi:
        return None, 0, 0
    v = max(grandi, key=lambda v: (documenti[v] / totali[v], documenti[v], -v))
    return v, documenti[v], totali[v]


def riconosci(ruoli: Mapping[int, set[str]], documenti: Mapping[int, int], totali: Mapping[int, int],
              titoli: Mapping[int, set[str]] | None = None) -> Presenza | None:
    """La presenza d'ufficio di una persona, o None.

    ``ruoli``: atto → ruoli che la persona vi ha; ``documenti``: edizione → documenti che la nominano; ``totali``:
    edizione → documenti con almeno una persona; ``titoli``: documento → titoli che vi porta. Solo fonti non narrative."""
    con_ruolo = len(ruoli)
    per_ruolo = Counter(r for rr in ruoli.values() for r in rr)
    edizione, quanti, su = _frequenza(documenti, totali)
    quota = quanti / su if su else 0.0

    def esito(motivo: str, ruolo: str, atti: int) -> Presenza:
        return Presenza(motivo, ruolo, atti, con_ruolo, edizione, quanti, su)

    funzione = sum(1 for rr in ruoli.values() if rr & set(FUNZIONI))
    if funzione >= ATTI_MINIMI and funzione >= QUOTA_RUOLO * con_ruolo:
        return esito(RUOLO, max(FUNZIONI, key=lambda r: per_ruolo[r]), funzione)
    dati = per_ruolo[AUTORE]
    if dati >= ATTI_MINIMI and dati >= QUOTA_RUOLO * con_ruolo and quota >= QUOTA_INSIEME:
        return esito(GOVERNO, AUTORE, dati)
    per_titolo = Counter(t for tt in (titoli or {}).values() for t in tt & TITOLI)
    col_titolo, nominata = sum(1 for tt in (titoli or {}).values() if tt & TITOLI), sum(documenti.values())
    if col_titolo >= ATTI_MINIMI and col_titolo >= QUOTA_TITOLO * nominata and quota >= QUOTA_INSIEME:
        titolo = min(per_titolo, key=lambda t: (-per_titolo[t], t))
        return Presenza(TITOLO, titolo, col_titolo, nominata, edizione, quanti, su)
    if quota >= QUOTA_FREQUENZA:
        return esito(FREQUENZA, "", 0)
    return None
