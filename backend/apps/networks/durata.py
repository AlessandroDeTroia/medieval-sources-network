"""La durata dei legami nelle reti (REQ-RET-10): quali legami esistevano nel periodo scelto.

Le regole sono in ``rfm.durata``; qui si raccoglie ciò che serve ad applicarle: le date di vita degli archivi esterni
(nell'ordine scelto, REQ-ARR-35), l'ultima attestazione di ogni relazione e le rotture di fedeltà. Le scelte di chi esplora
stanno nell'indirizzo:

- ``durate=fedele-di:interazione,ufficio-in:fino-alla-fine`` cambia la regola di un tipo; ``durate=nessuna`` conta ogni
  legame solo negli anni in cui è attestato;
- ``interazioni=2``: un'interazione vale per l'anno e per il seguente, la co-presenza come le azioni e in ogni genere di fonte;
- ``legami=attivi`` o ``legami=potenziali``: senza le parentele, o le parentele da sole.

Nei filtri di una rete la durata entra solo con un periodo e solo se conta: le reti salvate prima, che non l'hanno, si
ricalcolano come allora.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date

from apps.factoids.models import DateOrigine
from rfm import durata as regole
from rfm.durata import Durata, Fatto
from rfm.errori import DatiNonValidi

NESSUNA = "nessuna"


def leggi(query) -> dict:
    """``durate``, ``interazioni`` e ``legami`` da una richiesta. In ``regole`` ci sono tutti i tipi che non sono semplici
    interazioni: la rete salvata dice da sé quanto dura che cosa, anche se poi le regole di partenza cambiano."""
    from apps.factoids.multilivello import vocabolario
    _, tipi = vocabolario()
    scelte = {t: regole.predefinita(t) for t in tipi}
    raw = query.get("durate") or ""
    voci = [str(x).strip() for x in (raw if isinstance(raw, list) else str(raw).split(",")) if str(x).strip()]
    if voci == [NESSUNA]:
        scelte, voci = {}, []
    for voce in voci:
        tipo, _, regola = (x.strip() for x in voce.partition(":"))
        if tipo not in tipi:
            raise DatiNonValidi(f"durata per un tipo di relazione non previsto: {tipo}")
        if regola not in regole.REGOLE:
            raise DatiNonValidi(f"la durata di un legame è {', '.join(regole.REGOLE)}")
        scelte[tipo] = regola
    try:
        interazioni = int(query.get("interazioni") or 1)
    except (TypeError, ValueError) as exc:
        raise DatiNonValidi("«interazioni» vuole un numero di anni") from exc
    if interazioni not in regole.INTERAZIONI:
        raise DatiNonValidi("un'interazione vale per l'anno (1) o per l'anno e il seguente (2)")
    legami = str(query.get("legami") or "").strip()
    if legami and legami not in regole.LEGAMI:
        raise DatiNonValidi(f"«legami» vuole {' o '.join(regole.LEGAMI)}")
    diverse = NESSUNA if not scelte else regole.leggi_regole(scelte)
    return {"durate": {"regole": {t: r for t, r in sorted(scelte.items()) if r != regole.INTERAZIONE}, "interazioni": interazioni,
                       # ciò che è stato cambiato, per riaprire la rete salvata con le stesse scelte
                       **({"scelte": diverse} if diverse else {})}, "legami": legami}


def filtri(p: dict) -> dict:
    """Da mettere nei filtri della specifica di rete; vuoto se la durata non cambia nulla (impronte di prima invariate)."""
    if p["dal"] is None and p["al"] is None:
        return {}
    if p["livelli"]:
        return {"durate": p["durate"]}
    return {"durate": {"interazioni": p["durate"]["interazioni"]}} if p["durate"]["interazioni"] > 1 else {}


def interazioni(filters: dict | None) -> int:
    return int(((filters or {}).get("durate") or {}).get("interazioni") or 1)


def prolunga(giorno: date | None, anni: int) -> date | None:
    """L'ultimo giorno in cui vale un'interazione che dura ``anni``."""
    return date(giorno.year + anni - 1, 12, 31) if giorno is not None and anni > 1 else giorno


def _giorni(da: int, a: int) -> tuple[date | None, date | None]:
    """Il primo e l'ultimo giorno degli anni ``da``–``a``. Gli anni avanti Cristo, che le cronache portano con gli antichi
    e Wikidata scrive negativi, non hanno una data in Python: un legame tutto prima dell'anno 1 resta senza giorni (gli
    anni veri stanno nella ``Durata``), uno a cavallo comincia dall'anno 1."""
    if a < 1:
        return None, None
    return date(max(da, 1), 1, 1), date(a, 12, 31)


@dataclass(frozen=True)
class Quando:
    """Gli anni in cui un legame conta e, se il periodo lo lascia fuori, perché."""
    durata: Durata | None
    motivo: str | None
    da: date | None = None
    a: date | None = None


class Tempo:
    """Dice per ogni relazione quando vale, e se è nel periodo. Senza ``conf`` vale il solo tempo dell'attestazione."""

    def __init__(self, periodo, vista, conf: dict | None, vivi=None):
        self.periodo = periodo
        self.anni = (periodo[0].year, periodo[1].year) if periodo else None
        self.conf = conf
        self.regole = (conf or {}).get("regole")
        self.quante = int((conf or {}).get("interazioni") or 1)
        self.vite = {}
        if conf is not None:
            from apps.networks.vita import vite
            self.vite = vivi.vite if vivi else vite(vista)
        self.ultime: dict[tuple, int] = {}
        self.rotture: dict[tuple[int, int], list[tuple[int, int]]] = defaultdict(list)

    @staticmethod
    def _chiave(tipo: str, a: int, b: int, simmetrico: bool) -> tuple:
        return (tipo, *sorted((a, b))) if simmetrico else (tipo, a, b)

    def impara(self, righe) -> None:
        """Le attestazioni dell'ambito: ``(tipo, a, b, simmetrico, da, a)``."""
        if self.conf is None:
            return
        rompono = set(regole.carica()["rotture"])
        for tipo, a, b, simmetrico, nb, na in righe:
            ultimo = na or nb
            if ultimo is None:
                continue
            k = self._chiave(tipo, a, b, simmetrico)
            self.ultime[k] = max(self.ultime.get(k, ultimo.year), ultimo.year)
            if tipo in rompono:
                self.rotture[a, b].append(((nb or na).year, ultimo.year))

    def _regola(self, tipo: str) -> str:
        return regole.predefinita(tipo) if self.regole is None else self.regole.get(tipo, regole.INTERAZIONE)

    def _estremi(self, persone) -> tuple[dict, dict]:
        """Prima nascita e ultima morte possibili di «a» e «b», solo se note: qui la durata massima della vita non vale."""
        nascite, morti = {}, {}
        for lato, e in zip("ab", persone):
            if e is None:
                continue
            v = self.vite.get(e)
            nascite[lato] = v.nascita[0] if v and v.nascita else None
            morti[lato] = v.morte[1] if v and v.morte else None
        return nascite, morti

    def _quando(self, d: Durata | None) -> Quando:
        if d is None:
            return Quando(None, regole.SENZA_DATA if self.periodo else None)
        motivo = d.fuori(*self.anni) if self.anni else None
        return Quando(d, motivo, *_giorni(d.primo, d.fino))

    def di_un_fatto(self, tipo: str, a: int, b: int, persone, simmetrico: bool, origine: str,
                    nb: date | None, na: date | None) -> Quando:
        if self.conf is None:
            ultimo = na or nb
            d = None if ultimo is None else Durata((nb or na).year, ultimo.year, ultimo.year)
            q = self._quando(d)
            return Quando(None, q.motivo, nb, na)
        da, al = nb.year if nb else None, na.year if na else None
        # uno studioso che scrive più anni dice da quando a quando; un anno solo dice quando se ne parla
        chiuso = origine == DateOrigine.STUDIOSO and da is not None and al is not None and al > da
        f = Fatto(tipo, da, al, chiuso, "studioso" if origine == DateOrigine.STUDIOSO else "attestazione")
        return self._quando(regole.durata(f, self._regola(tipo), *self._estremi(persone), self.rotture.get((a, b), ()),
                                          self.ultime.get(self._chiave(tipo, a, b, simmetrico)), self.quante))

    def di_un_archivio(self, tipo: str, a: int, b: int, da: int | None, al: int | None) -> Quando:
        """Una parentela di un archivio esterno: ha una data solo se l'archivio la dà (l'anno di un matrimonio)."""
        if self.conf is None:                                # come nelle reti di prima: conta sempre
            return Quando(None, None)
        f = Fatto(tipo, da, al, al is not None, "archivio")
        return self._quando(regole.durata(f, self._regola(tipo), *self._estremi((a, b))))


# ------------------------------------------------------------------ ciò che si mostra
def descrivi(tipo: str, d: Durata) -> dict:
    return {"tipo": tipo, "da": d.da, "a": d.a, "fino": d.fino, "inizio": d.inizio, "fine": d.fine}


def impronta(righe) -> str:
    """Gli anni in cui valgono i legami della rete: le date di vita degli archivi cambiano, e la rete lo deve dire."""
    return hashlib.sha256(json.dumps(sorted(righe), sort_keys=True).encode()).hexdigest()


def riassunto(p: dict, fuori: Counter) -> dict:
    """Per Esplora: le regole dei tipi dei livelli accesi, con quella di partenza, e quante relazioni il periodo lascia
    fuori, e perché."""
    from apps.factoids.multilivello import vocabolario
    _, tipi = vocabolario()
    contano, sulla_mappa = {}, []
    for t, x in tipi.items():
        livelli = [k for k in x["livelli"] if k in p["livelli"] and (k not in p["relazioni"] or t in p["relazioni"][k]["compresi"])]
        if livelli and t in regole.scegli([t], p["legami"]):
            contano[t] = x
        elif x.get("oggetto") == "luogo":                    # i legami con i luoghi sono sulla mappa anche a livelli spenti
            sulla_mappa.append(t)
    conteggi = Counter()
    for (motivo, tipo), n in fuori.items():
        if tipo in contano:
            conteggi[motivo] += n
    return {"interazioni": p["durate"]["interazioni"], "legami": p["legami"],
            "regole": [{"tipo": t, "etichetta": x["label"], "regola": p["durate"]["regole"].get(t, regole.INTERAZIONE),
                        "predefinita": regole.predefinita(t)} for t in [*contano, *sulla_mappa] if (x := tipi[t]).get("assegnabile", True)],
            "fuori": {k: conteggi[k] for k in (regole.NON_ANCORA, regole.FINITO, regole.SENZA_DATA)}}
