"""Nomi di persone, luoghi e gruppi già noti al portale ma non marcati in un passo (REQ-ARR-10).

Un'edizione marca di solito un nome la prima volta, o solo in certe sezioni, e lo lascia nudo altrove. Le schede
del portale portano già le forme con cui ogni persona, luogo o gruppo è stato letto nelle fonti: se la stessa forma
compare in un passo senza marcatura, è probabile che sia la stessa scheda. È il riconoscimento per dizionario
(gazetteer), il più semplice dei metodi di riconoscimento dei nomi (Nadeau e Sekine 2007,
doi:10.1075/li.30.1.03nad), con le cautele del portale:

- solo forme **non ambigue**: una forma che appartiene a più schede non si usa (quale delle due sarebbe?);
- per le persone solo **nomi pieni**: un nome di battesimo da solo («Robertus») non dice chi è (REQ-ARR-28);
- solo forme di almeno quattro lettere, che non sono parole comuni di istituzioni e uffici
  (tavola ``non_persone`` di ``config/nomi.json``), e che nel testo cominciano con la maiuscola;
- la forma deve essere uguale, a meno delle grafie equivalenti (``abbinamento.ortografia``): «Lucerie» non trova
  «Luceria». Le forme declinate entrano man mano che le fonti le marcano;
- nessuna sovrapposizione con le menzioni già marcate; tra due forme che cominciano nello stesso punto vince la
  più lunga.

Ciò che si trova diventa una menzione **inferita** (REQ-ARR-03), con modulo, versione e certezza: non entra
nelle reti finché non la si include di proposito o uno studioso non la convalida.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass

from rfm import abbinamento

MODULO = "rfm.non_marcate"
VERSIONE = "0.1"
MINIMO_LETTERE = 4
MASSIMO_PAROLE = 6
_PAROLA = re.compile(r"\w+(?:['’]\w+)?", re.U)


def _chiave(parole: list[str]) -> tuple[str, ...]:
    return tuple(abbinamento.ortografia(p) for p in parole)


@dataclass
class Trovato:
    start: int
    end: int
    forma: str
    scheda: object
    tipo: str
    cert: str                     # «medium» per un nome di più parole, «low» per una parola sola


class Dizionario:
    """Le forme utilizzabili, ciascuna con la sua sola scheda."""

    def __init__(self, voci, cfg: dict | None = None):
        """``voci``: (scheda, tipo, forme) per ogni scheda principale del portale."""
        cfg = cfg or abbinamento.carica()
        parole_comuni = ({abbinamento.ortografia(x) for x in cfg.get("non_persone", [])}
                         | {abbinamento.ortografia(x) for x in cfg.get("particelle", [])})
        per_chiave: dict[tuple[str, ...], set] = defaultdict(set)
        tipo_di: dict[object, str] = {}
        self.scartate = {"corte": 0, "nomi_nudi": 0, "parole_comuni": 0, "ambigue": 0}
        for scheda, tipo, forme in voci:
            tipo_di[scheda] = tipo
            for forma in {f.strip() for f in forme if f and f.strip()}:
                parole = _PAROLA.findall(forma)
                k = _chiave(parole)
                if not k or len(k) > MASSIMO_PAROLE or len("".join(k)) < MINIMO_LETTERE or not forma[0].isupper():
                    self.scartate["corte"] += 1
                    continue
                # una parola comune da sola non è un nome; in testa a una persona è un errore di marcatura,
                # in testa a un gruppo è normale («milites Lucerie», «homines Bari»)
                if (len(k) == 1 or tipo == "person") and k[0] in parole_comuni:
                    self.scartate["parole_comuni"] += 1
                    continue
                if tipo == "person" and abbinamento.nudo(abbinamento.analizza(forma, cfg)):
                    self.scartate["nomi_nudi"] += 1
                    continue
                per_chiave[k].add(scheda)
        self.forme: dict[tuple[str, ...], tuple[object, str]] = {}
        for k, schede in per_chiave.items():
            if len(schede) == 1:
                s = next(iter(schede))
                self.forme[k] = (s, tipo_di[s])
            else:
                self.scartate["ambigue"] += 1
        self.lunghezza = max((len(k) for k in self.forme), default=0)

    def __len__(self) -> int:
        return len(self.forme)

    def trova(self, testo: str, occupati: list[tuple[int, int]] = (),
              rifiutati: list[tuple[int, int, int]] = ()) -> list[Trovato]:
        """Le forme note nel testo, senza sovrapporsi tra loro né con ``occupati``.

        ``rifiutati`` sono tratti ``(inizio, fine, scheda)`` già rifiutati da uno studioso: lì la stessa scheda non si
        ripropone, un'altra sì (il rifiuto riguarda quella proposta, non il tratto di testo)."""
        parole = [(m.start(), m.end(), m.group(0)) for m in _PAROLA.finditer(testo)]
        chiavi = [abbinamento.ortografia(p) for _, _, p in parole]
        occupati = list(occupati)
        out: list[Trovato] = []
        i = 0
        while i < len(parole):
            preso = None
            if parole[i][2][:1].isupper():
                for n in range(min(self.lunghezza, len(parole) - i), 0, -1):
                    voce = self.forme.get(tuple(chiavi[i:i + n]))
                    if voce:
                        a, b = parole[i][0], parole[i + n - 1][1]
                        if not any(a < y and x < b for x, y in occupati) and \
                                not any(a < y and x < b and voce[0] == s for x, y, s in rifiutati):
                            preso = (n, a, b, voce)
                        break
            if preso:
                n, a, b, (scheda, tipo) = preso
                out.append(Trovato(a, b, testo[a:b], scheda, tipo, "medium" if n > 1 else "low"))
                occupati.append((a, b))
                i += n
            else:
                i += 1
        return out
