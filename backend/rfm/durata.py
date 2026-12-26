"""Da quando a quando vale un legame (REQ-RET-10), senza dipendere dal database.

Una relazione letta in un atto del 1240 non esiste solo nel 1240, e non esiste prima né per sempre. Rosé (2011) data ogni
legame: un anno per un'interazione puntuale, dall'omaggio alla morte o alla rottura per la fedeltà, tutta la vita per la
parentela, che è una riserva di relazioni e non un'interazione provata. L'autrice avverte che sono durate discutibili: qui
sono regole dichiarate, per tipo di relazione, in ``config/durata.json``, e chi esplora le può cambiare.

Ciò che non si sa non si inventa:

- un inizio ignoto resta ignoto, e il legame conta solo nell'ultimo anno in cui si sa che c'era;
- una fine ignota resta ignota, e il legame conta fino all'ultima attestazione, non oltre;
- le date larghe valgono per tutta la loro ampiezza, come in ``rfm.vita``.

Si ragiona in anni, estremi compresi. Medieval Sources Network – opera di Alessandro De Troia
(ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import json
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

CONFIG = Path(__file__).parent / "config" / "durata.json"
INTERAZIONE, FINO_ALLA_FINE, TUTTA_LA_VITA = "interazione", "fino-alla-fine", "tutta-la-vita"
REGOLE = (INTERAZIONE, FINO_ALLA_FINE, TUTTA_LA_VITA)
#: quanti anni può durare un'interazione: l'anno solo, o l'anno e il seguente (Rosé 2016)
INTERAZIONI = (1, 2)
#: quali legami si guardano: tutti, le interazioni e i rapporti attivi, o le sole parentele
ATTIVI, POTENZIALI = "attivi", "potenziali"
LEGAMI = (ATTIVI, POTENZIALI)

#: perché un legame è fuori dal periodo
NON_ANCORA, FINITO, SENZA_DATA = "non_ancora", "finito", "senza_data"


@lru_cache(maxsize=1)
def carica() -> dict:
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def predefinita(tipo: str) -> str:
    return carica()["tipi"].get(tipo, {}).get("regola", INTERAZIONE)


def potenziale(tipo: str) -> bool:
    """Una parentela: un legame che c'è, ma non dice che i due abbiano avuto a che fare (Rosé 2017)."""
    return bool(carica()["tipi"].get(tipo, {}).get("potenziale"))


def scegli(tipi: Collection[str], legami: str) -> list[str]:
    """I tipi che restano guardando solo i legami attivi o solo i potenziali."""
    return [t for t in tipi if legami not in LEGAMI or potenziale(t) == (legami == POTENZIALI)]


@dataclass(frozen=True)
class Durata:
    """Anni estremi, compresi. ``da`` None: l'inizio non è noto; ``a`` None: la fine non è nota. ``fino`` è l'ultimo anno in
    cui il legame conta. ``inizio`` e ``fine`` dicono da dove vengono gli estremi."""
    da: int | None
    a: int | None
    fino: int
    inizio: str = ""                  # attestazione, nascita, archivio
    fine: str = ""                    # attestazione, morte, rottura, archivio, studioso

    @property
    def primo(self) -> int:
        """Il primo anno in cui conta: senza un inizio, solo l'ultimo in cui si sa che c'era."""
        return self.fino if self.da is None else self.da

    def fuori(self, da: int, a: int) -> str | None:
        """Perché il legame non conta tra ``da`` e ``a``; None se conta."""
        return NON_ANCORA if self.primo > a else FINITO if self.fino < da else None


@dataclass(frozen=True)
class Fatto:
    """Ciò che si sa di una relazione: gli anni del fatto, e se il suo ultimo anno è già una fine dichiarata da chi l'ha
    datata (``chiuso``) e da chi (``origine``)."""
    tipo: str
    da: int | None = None
    a: int | None = None
    chiuso: bool = False
    origine: str = "attestazione"


def _fine(candidate: Iterable[tuple[int | None, str]]) -> tuple[int | None, str]:
    return min(((x, p) for x, p in candidate if x is not None), default=(None, ""))


def durata(f: Fatto, regola: str, nascite: Mapping[str, int | None], morti: Mapping[str, int | None],
           rotture: Sequence[tuple[int, int]] = (), ultima: int | None = None, interazioni: int = 1) -> Durata | None:
    """La durata di una relazione tra ``a`` e ``b``; None se non c'è nessuna data.

    ``nascite`` e ``morti``: per «a» e «b», il primo anno di nascita e l'ultimo di morte possibili, None se ignoti; chi non
    è una persona non c'è. ``rotture``: gli anni in cui ``a`` rompe con ``b``. ``ultima``: l'ultimo anno in cui la stessa
    relazione è attestata, da qualunque passo."""
    primo, ultimo = (f.da, f.a if f.a is not None else f.da)
    if regola == INTERAZIONE:
        if ultimo is None:
            return None
        fine = ultimo + (0 if f.chiuso else interazioni - 1)
        return Durata(primo, fine, fine, "" if primo is None else f.origine, f.origine)
    conf = carica()["tipi"].get(f.tipo, {})
    inizio, perche = primo, "" if primo is None else f.origine
    if regola == TUTTA_LA_VITA and (primo is None or conf.get("inizio") != "fatto"):
        note = [nascite[x] for x in conf.get("nascite", ("a", "b")) if x in nascite]
        if note and None not in note:
            inizio, perche = max(note), "nascita"
    candidate = [(morti[x], "morte") for x in conf.get("morti", ("a", "b")) if x in morti]
    if f.chiuso:
        candidate.append((ultimo, f.origine))
    if regola == FINO_ALLA_FINE and primo is not None:
        candidate += [(a, "rottura") for da, a in rotture if da >= primo]
    fine, motivo = _fine(candidate)
    if inizio is None:                                   # si sa solo entro quando: conta in quell'anno
        if fine is None and ultimo is None:
            return None
        fine, motivo = _fine([(fine, motivo), (ultimo, f.origine)])
        return Durata(None, fine, fine, "", motivo)
    if fine is None:                                     # non si va oltre l'ultima volta che se ne parla
        return Durata(inizio, None, max(x for x in (inizio, ultimo, ultima) if x is not None), perche, "")
    if fine < inizio:                                    # un testo ne parla quando era già finito
        return Durata(None, fine, fine, "", motivo)
    return Durata(inizio, fine, fine, perche, motivo)


def leggi_regole(voci: Mapping[str, str]) -> dict[str, str]:
    """Le sole scelte diverse da quelle di partenza: stessa rete, stessa chiave."""
    return {t: r for t, r in sorted(voci.items()) if r != predefinita(t)}


def allarga(periodo, interazioni: int = 1):
    """Il periodo con cui confrontare la data di un'interazione che dura ``interazioni`` anni: un atto del 1250 che vale
    anche nel 1251 è nel 1251 se la sua data cade tra il 1250 e il 1251."""
    if not periodo or interazioni <= 1:
        return periodo
    da, a = periodo
    return da.replace(year=max(1, da.year - (interazioni - 1))), a

