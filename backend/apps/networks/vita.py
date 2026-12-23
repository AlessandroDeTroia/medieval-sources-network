"""«Solo persone in vita» nelle reti (REQ-ANA-35).

Una menzione dice che una persona è nominata, non che è viva: molti restano nei testi a lungo dopo la morte. Di norma la
rete li tiene. Su richiesta (``filters["vita"]``) una persona conta in un documento solo se poteva essere in vita negli
anni del documento che cadono nel periodo scelto, secondo nascita, morte e floruit letti dagli archivi esterni (REQ-ARR-20,
REQ-ARR-34); se ne danno più d'uno vale il primo nell'ordine scelto (REQ-ARR-35).

- ``possibili``: escono solo le persone che le date dicono non in vita; chi non ha date resta, e si conta;
- ``note``: escono anche le persone senza date.

Un documento senza data, quando non c'è un periodo, non permette il confronto: chi vi è citato resta. Le date rifiutate
da un amministratore non contano. Le date di una scheda ricondotta a un'altra valgono per la scheda canonica.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from dataclasses import replace
from datetime import date

from apps.prosopography.gerarchia import date_di_vita
from apps.prosopography.models import Entity
from rfm.vita import DURATA_MASSIMA, Vita, vita

MODI = ("possibili", "note")
#: persone tolte elencate per nome nella risposta; oltre, solo il numero
ELENCO = 200


def vite(vista) -> dict[int, Vita]:
    """Gli estremi della vita per scheda canonica della vista, dalle date non rifiutate."""
    out = {}
    for e, per_tipo in date_di_vita(vista.canonico).items():
        v = vita((tipo, da, a) for righe in per_tipo.values() for _, tipo, da, a in righe)
        if v is not None:
            usati = {t: righe[0][0] for t, righe in per_tipo.items() if getattr(v, t)}
            if v.nascita or v.morte:                       # il floruit conta solo da solo
                usati.pop("floruit", None)
            out[e] = replace(v, archivi=tuple(sorted(set(usati.values()))))
    return out


class FiltroVita:
    """Decide se una persona conta in un documento, e tiene il conto di chi è uscito."""

    def __init__(self, modo: str, vista, periodo: tuple[date, date] | None):
        if modo not in MODI:
            raise ValueError(f"modo non previsto: {modo}")
        self.modo = modo
        self.vite = vite(vista)
        self.periodo = (periodo[0].year, periodo[1].year) if periodo else None
        self.non_in_vita: Counter = Counter()          # scheda → menzioni tolte
        self.senza_date: Counter = Counter()
        self._esiti: dict[tuple, bool] = {}

    def _anni(self, da: date | None, a: date | None) -> tuple[int, int] | None:
        """Gli anni su cui confrontare: quelli del documento dentro il periodo; senza data, il periodo."""
        if da is None and a is None:
            return self.periodo
        x, y = sorted(((da or a).year, (a or da).year))
        if self.periodo:
            x, y = max(x, self.periodo[0]), min(y, self.periodo[1])
        return x, y

    def ammette(self, scheda: int, da: date | None, a: date | None) -> bool:
        k = (scheda, da, a)
        esito = self._esiti.get(k)
        if esito is None:
            v = self.vite.get(scheda)
            if v is None:
                esito = self.modo == "possibili"
            else:
                anni = self._anni(da, a)
                esito = anni is None or v.tocca(*anni)
            self._esiti[k] = esito
        return esito

    def conta(self, scheda: int, da: date | None, a: date | None) -> bool:
        """Come :meth:`ammette`, per una menzione: se la persona esce la registra."""
        if self.ammette(scheda, da, a):
            return True
        (self.non_in_vita if scheda in self.vite else self.senza_date)[scheda] += 1
        return False

    def impronta(self, schede) -> str:
        """Le date usate per le persone date: gli archivi cambiano, e una rete salvata deve dire su quali date poggia."""
        usate = {str(e): [self.vite[e].da, self.vite[e].a] for e in sorted(schede) if e in self.vite}
        return hashlib.sha256(json.dumps(usate, sort_keys=True).encode()).hexdigest()


def filtro(filters: dict | None, vista, periodo) -> FiltroVita | None:
    modo = (filters or {}).get("vita")
    return FiltroVita(modo, vista, periodo) if modo else None


def descrivi(v: Vita) -> dict:
    return {"da": v.da, "a": v.a, "nascita": v.nascita, "morte": v.morte, "floruit": v.floruit,
            "archivi": list(v.archivi)}


def riassunto(f: FiltroVita | None, vista, nodi: list, nella_rete: set[int]) -> dict:
    """Per Esplora: date delle persone mostrate, chi è uscito del tutto, chi solo in parte, quanti sono senza date.

    ``nodi`` sono quelli mostrati (la rete può essere ridotta); ``nella_rete`` tutte le schede della rete calcolata."""
    tutte = f.vite if f else vite(vista)
    persone = [n[0] for n in nodi if n[3] == Entity.Kind.PERSON]
    out = {"modo": f.modo if f else None, "durata_massima": DURATA_MASSIMA,
           "date": {str(i): descrivi(tutte[i]) for i in persone if i in tutte},
           "senza_date": sum(1 for i in persone if i not in tutte)}
    if f:
        usciti = {e: n for e, n in f.non_in_vita.items() if e not in nella_rete}
        ordine = sorted(usciti, key=lambda e: (-usciti[e], e))
        nomi = dict(Entity.objects.filter(pk__in=ordine[:ELENCO]).values_list("pk", "label"))
        out.update({
            "tolte": [{"id": e, "label": nomi.get(e, str(e)), "menzioni": usciti[e], **descrivi(tutte[e])}
                      for e in ordine[:ELENCO]],
            "tolte_totale": len(usciti), "tolte_in_parte": len(f.non_in_vita) - len(usciti),
            "tolte_senza_date": len(f.senza_date),
        })
    return out
