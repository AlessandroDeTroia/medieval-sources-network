"""Abbinamento dei documenti tra edizioni e portali: proposte di concordanza.

Lo stesso atto può stare in più edizioni (un registro e un regesto, un originale e la sua copia, la lettera
inserita in una cronaca). Una tavola di concordanza pubblicata dagli editori si importa così com'è; dove
manca, il portale propone le coppie e un amministratore decide. Per ogni coppia si confrontano:

- **data**: intervalli che si sovrappongono, o vicini entro un mese (date di cancelleria e date di
  registrazione possono differire di qualche giorno);
- **luogo di emissione**;
- **persone in comune**, riconosciute per nome tra latino e italiano come nell'abbinamento delle persone
  (``rfm.abbinamento``), contate secondo la loro rarità: due atti con lo stesso giustiziere e lo stesso
  destinatario si somigliano più di due atti con un «Iohannes»;
- **testo**: quota delle sequenze di tre parole del testo più breve che compaiono anche nell'altro
  (contenimento, Broder 1997), perché un regesto o un inserto sta dentro il testo più lungo; il testo
  più breve deve averne almeno otto, perché poche parole non bastano a riconoscere una citazione.

La proposta segue una regola dichiarata, non un punteggio nascosto: date compatibili, nessun luogo in
disaccordo, e testo contenuto per almeno metà oppure almeno due persone rare in comune. Ogni valore resta
scritto nell'evidenza. Le date mancanti non escludono la coppia, ma da sole non bastano: senza date serve
il testo.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import math
import zlib
from dataclasses import dataclass, field
from datetime import date

from rfm.abbinamento import ortografia
from rfm.avanzamento import ciclo, fasi

MODULO = "rfm.concordanze"
VERSIONE = "0.1"
RIFERIMENTI = ["Broder 1997, https://doi.org/10.1109/SEQUEN.1997.666900",
               "Fellegi e Sunter 1969, https://doi.org/10.1080/01621459.1969.10501049"]


@dataclass
class Atto:
    id: object
    edizione: str
    inizio: date | None = None
    fine: date | None = None
    luogo: str = ""
    persone: frozenset = frozenset()             # chiavi nome|aggiunta delle persone citate
    testo: str = ""
    _impronte: frozenset | None = field(default=None, repr=False, compare=False)

    @property
    def impronte(self) -> frozenset:
        if self._impronte is None:
            self._impronte = impronte(self.testo)
        return self._impronte


def impronte(testo: str, k: int = 3) -> frozenset:
    """Sequenze di k parole consecutive del testo normalizzato, con le grafie latine ricondotte
    (w-shingling: Broder 1997). Con sequenze di lettere un breve atto latino ritroverebbe metà delle sue
    sequenze in qualunque libro di cronaca: sono combinazioni comuni della lingua, non una citazione."""
    parole = ortografia(testo).split()
    return frozenset(" ".join(parole[i:i + k]) for i in range(len(parole) - k + 1))


def contenimento(a: frozenset, b: frozenset) -> float:
    """Quota delle impronte del testo più breve presenti nell'altro (Broder 1997)."""
    if not a or not b:
        return 0.0
    piccolo, grande = (a, b) if len(a) <= len(b) else (b, a)
    return len(piccolo & grande) / len(piccolo)


def giorni_di_distanza(a: Atto, b: Atto) -> int | None:
    """0 se gli intervalli si sovrappongono, altrimenti i giorni tra la fine dell'uno e l'inizio dell'altro."""
    if not (a.inizio or a.fine) or not (b.inizio or b.fine):
        return None
    ai, af = a.inizio or a.fine, a.fine or a.inizio
    bi, bf = b.inizio or b.fine, b.fine or b.inizio
    if af < bi:
        return (bi - af).days
    if bf < ai:
        return (ai - bf).days
    return 0


@dataclass
class Proposta:
    a: Atto
    b: Atto
    data: str                                    # «sovrapposta», «vicina», «manca»
    giorni: int | None
    luogo: str                                   # «concorda», «discorda», «manca»
    persone: list[str]
    rarita_persone: float
    testo: float
    motivo: str

    def evidenza(self) -> dict:
        return {"data": self.data, "giorni": self.giorni, "luogo": self.luogo, "persone_in_comune": self.persone,
                "rarita_persone": round(self.rarita_persone, 2), "contenimento_del_testo": round(self.testo, 3),
                "motivo": self.motivo, "modulo": f"{MODULO} {VERSIONE}"}


def confronta(a: Atto, b: Atto, frequenze: dict[str, float], giorni_massimi: int = 31,
              testo_minimo: float = .5, persone_minime: int = 2, rarita_minima: float = 6.0,
              impronte_minime: int = 8) -> Proposta | None:
    """La proposta per la coppia, o ``None`` se la regola non è soddisfatta."""
    gg = giorni_di_distanza(a, b)
    if gg is not None and gg > giorni_massimi:
        return None
    data = "manca" if gg is None else "sovrapposta" if gg == 0 else "vicina"
    if a.luogo and b.luogo:
        luogo = "concorda" if ortografia(a.luogo) == ortografia(b.luogo) else "discorda"
    else:
        luogo = "manca"
    if luogo == "discorda":
        return None
    comuni = sorted(a.persone & b.persone)
    # rarità in bit: una persona citata in un atto su mille vale circa dieci bit
    rarita = sum(-math.log2(max(frequenze.get(k, 1.0), 1e-6)) for k in comuni)
    testo = contenimento(a.impronte, b.impronte)
    per_testo = testo >= testo_minimo and min(len(a.impronte), len(b.impronte)) >= impronte_minime
    per_persone = len(comuni) >= persone_minime and rarita >= rarita_minima and data != "manca"
    if not (per_testo or per_persone):
        return None
    motivo = "testo contenuto" if per_testo else "persone rare in comune"
    if per_testo and per_persone:
        motivo = "testo contenuto e persone rare in comune"
    return Proposta(a, b, data, gg, luogo, [k.replace("|", " ").strip() for k in comuni], rarita, testo, motivo)


def frequenze_persone(atti: list[Atto]) -> dict[str, float]:
    """Quota degli atti in cui compare ogni persona (per chiave di nome)."""
    conti: dict[str, int] = {}
    for x in atti:
        for k in x.persone:
            conti[k] = conti.get(k, 0) + 1
    n = len(atti) or 1
    return {k: v / n for k, v in conti.items()}


def proponi(atti: list[Atto], **soglie) -> list[Proposta]:
    """Coppie di edizioni diverse. Blocchi: lo stesso mese (o il seguente), una persona poco comune, una
    sequenza di testo del campione; si confrontano solo le coppie che condividono un blocco."""
    with fasi("impronte degli atti", "blocchi", "confronto delle coppie") as fase:
        frequenze = frequenze_persone(atti)
        candidate: set[tuple[int, int]] = set()
        per_blocco: dict[object, list[int]] = {}
        fase("impronte degli atti")
        for i, x in ciclo(list(enumerate(atti)), fase="impronte degli atti"):
            chiavi: set[object] = {("p", k) for k in x.persone if frequenze.get(k, 1) <= .05}
            if x.inizio or x.fine:
                d = x.inizio or x.fine
                mese = d.year * 12 + d.month - 1
                chiavi |= {("m", mese), ("m", mese + 1)}     # il mese e il seguente: atti a cavallo di due mesi
            # campione coerente delle impronte (le sole con resto zero modulo 8): due testi che si contengono
            # condividono il campione della parte comune (Broder 1997)
            chiavi |= {("t", s) for s in sorted(x.impronte) if zlib.crc32(s.encode()) % 8 == 0}
            for c in chiavi:
                per_blocco.setdefault(c, []).append(i)
        fase("blocchi")
        for membri in ciclo(list(per_blocco.values()), fase="blocchi"):
            if len(membri) > 200:                    # blocco troppo comune: non distingue
                continue
            for p, i in enumerate(membri):
                for j in membri[p + 1:]:
                    if atti[i].edizione != atti[j].edizione:
                        candidate.add((min(i, j), max(i, j)))
        out = []
        fase("confronto delle coppie")
        for i, j in ciclo(sorted(candidate), fase="confronto delle coppie"):
            prop = confronta(atti[i], atti[j], frequenze, **soglie)
            if prop:
                out.append(prop)
        return out
