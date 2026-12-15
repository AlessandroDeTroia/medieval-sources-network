"""Avanzamento dei lavori lunghi e richiesta di interromperli (REQ-ARR-29).

Il codice che lavora segnala dove è arrivato con :func:`ciclo` (attorno a un ciclo) o :func:`passo`; chi lo esegue
decide, con :func:`segui`, dove scrivere l'avanzamento e se è stata chiesta un'interruzione: in quel caso la
segnalazione successiva solleva :class:`Interrotto`. I cicli si possono annidare: la quota complessiva tiene conto
di tutti i livelli (il ciclo interno riempie lo spazio di un passo di quello esterno).

Senza :func:`segui` le segnalazioni non fanno nulla: lo stesso codice gira dal terminale e nei test.

Mostrare l'avanzamento e il tempo che resta riduce l'incertezza di chi aspetta (Myers 1985,
doi:10.1145/317456.317459); poter fermare un'azione lunga è un controllo che l'utente deve avere (Nielsen e
Molich 1990, doi:10.1145/97243.97281).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field

OGNI_SECONDI = 0.5                       # al più due segnalazioni al secondo verso chi segue
FINESTRA_SECONDI = 60                    # la velocità recente si misura sull'ultimo minuto


class Interrotto(Exception):
    """L'amministratore ha chiesto di fermare il lavoro."""


@dataclass
class _Livello:
    totale: int
    fase: str
    fatti: int = 0
    pesi: tuple[float, ...] = ()              # per le fasi di peso diverso; vuoto = passi uguali

    def parte(self) -> tuple[float, float]:
        """Quota già fatta in questo livello e peso del passo in corso, entrambi sul totale del livello."""
        fatti = min(self.fatti, self.totale)
        if not self.pesi:
            return fatti / self.totale, 1 / self.totale
        tot = sum(self.pesi) or 1
        return sum(self.pesi[:fatti]) / tot, (self.pesi[fatti] / tot if fatti < len(self.pesi) else 0)


@dataclass
class _Stato:
    segnala: Callable[[dict], None]
    livelli: list[_Livello] = field(default_factory=list)
    inizio: float = field(default_factory=lambda: time.monotonic())
    ultima: float = 0.0

    massima: float = 0.0
    recenti: deque = field(default_factory=deque)

    def quota(self) -> float:
        q, peso = 0.0, 1.0
        for lv in self.livelli:
            if lv.totale <= 0:
                break
            fatta, passo = lv.parte()
            q += peso * fatta
            peso *= passo
        # la quota non torna indietro: due cicli in fila nello stesso passo ripartirebbero da capo
        self.massima = max(self.massima, min(q, 1.0))
        return self.massima

    def invia(self, forza: bool = False) -> None:
        adesso = time.monotonic()
        if not forza and adesso - self.ultima < OGNI_SECONDI:
            return
        self.ultima = adesso
        q, trascorsi = self.quota(), adesso - self.inizio
        nomi = [lv.fase for lv in self.livelli]             # una fase che ripete quella sopra si scrive una volta
        self.recenti.append((adesso, q))
        while len(self.recenti) > 2 and adesso - self.recenti[1][0] >= FINESTRA_SECONDI:
            self.recenti.popleft()
        self.segnala({
            "quota": round(q, 4),
            "fase": " · ".join(f for i, f in enumerate(nomi) if f and f not in nomi[:i]),
            "passi": [[lv.fatti, lv.totale] for lv in self.livelli],
            "trascorsi_s": round(trascorsi, 1),
            "restano_s": self.restano(q, adesso),
        })

    def restano(self, q: float, adesso: float) -> float | None:
        """Secondi che restano alla velocità dell'ultimo minuto, o a quella media se manca la recente; nessuna stima
        finché non c'è abbastanza strada fatta. La velocità recente segue la fase in corso, che è quella che pesa."""
        if q < 0.02:
            return None
        t0, q0 = self.recenti[0]
        if adesso - t0 >= 5 and q > q0:
            return round((1 - q) * (adesso - t0) / (q - q0), 1)
        return round((adesso - self.inizio) * (1 - q) / q, 1)


_corrente: ContextVar[_Stato | None] = ContextVar("avanzamento", default=None)


@contextmanager
def segui(segnala: Callable[[dict], None]):
    """Segue il lavoro eseguito nel blocco: ``segnala`` riceve l'avanzamento e può sollevare :class:`Interrotto`."""
    stato = _Stato(segnala)
    token = _corrente.set(stato)
    try:
        stato.invia(forza=True)
        yield stato
    finally:
        _corrente.reset(token)


def ciclo(elementi: Iterable, totale: int | None = None, fase: str = "") -> Iterator:
    """Restituisce gli elementi uno per uno, segnalando prima di ciascuno quanti ne sono stati fatti."""
    stato = _corrente.get()
    if stato is None:
        yield from elementi
        return
    if totale is None:
        try:
            totale = len(elementi)                     # type: ignore[arg-type]
        except TypeError:
            totale = 0
    lv = _Livello(totale, fase)
    stato.livelli.append(lv)
    try:
        for x in elementi:
            stato.invia()
            yield x
            lv.fatti += 1
        stato.invia(forza=True)
    finally:
        stato.livelli.remove(lv)


def passo(fase: str = "") -> None:
    """Segnala senza un ciclo: utile dentro operazioni lunghe che non si contano. Controlla l'interruzione."""
    stato = _corrente.get()
    if stato is None:
        return
    if fase and stato.livelli:
        stato.livelli[-1].fase = fase
    stato.invia()


def controlla() -> None:
    """Ultimo controllo prima di confermare il lavoro: segnala subito, quindi solleva se è stata chiesta l'interruzione."""
    stato = _corrente.get()
    if stato is not None:
        stato.invia(forza=True)


class fasi:
    """Fasi in sequenza di un lavoro; dentro una fase i cicli si annidano. ``pesi`` dice quanto conta ciascuna
    (per esempio il tempo che di solito richiede), perché la stima del tempo che resta non sia ingannata da una
    fase breve seguita da una lunga; senza pesi contano tutte uguali.

    ``with fasi("lettura", "confronto", pesi=(1, 8)) as fase: fase("lettura"); …; fase("confronto"); …``
    """

    def __init__(self, *nomi: str, pesi: tuple[float, ...] = ()):
        self.nomi = list(nomi)
        self.stato = _corrente.get()
        self.lv = _Livello(len(nomi), nomi[0] if nomi else "", pesi=tuple(pesi) if len(pesi) == len(nomi) else ())

    def __enter__(self):
        if self.stato is not None:
            self.stato.livelli.append(self.lv)
        return self

    def __call__(self, nome: str) -> None:
        if self.stato is None:
            return
        self.lv.fatti, self.lv.fase = (self.nomi.index(nome) if nome in self.nomi else self.lv.fatti), nome
        self.stato.invia(forza=True)

    def __exit__(self, *exc):
        if self.stato is not None and self.lv in self.stato.livelli:
            self.lv.fatti = self.lv.totale
            self.stato.livelli.remove(self.lv)
        return False


class contatore:
    """Un passo misurato a mano, quando gli elementi non arrivano da un ciclo: ``c.avanza(n)`` dopo ``n`` unità."""

    def __init__(self, totale: int, fase: str = ""):
        self.stato = _corrente.get()
        self.lv = _Livello(totale, fase)

    def __enter__(self):
        if self.stato is not None:
            self.stato.livelli.append(self.lv)
            self.stato.invia()
        return self

    def avanza(self, n: int = 1) -> None:
        if self.stato is not None:
            self.lv.fatti += n
            self.stato.invia()

    def __exit__(self, *exc):
        if self.stato is not None and self.lv in self.stato.livelli:
            self.stato.livelli.remove(self.lv)
        return False
