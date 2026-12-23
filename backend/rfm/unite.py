"""Più persone in una scheda sola: attestazioni che una vita non può contenere, o divise in gruppi separati (REQ-VAL-22).

È l'errore opposto a quello di ``rfm.doppioni``. Due omonimi finiti nella stessa scheda ne fanno una persona che non è
esistita, con i legami di entrambi: spesso un falso ponte tra due ambienti. Nel fondo di Castelnau-Montratier un «Arnaud
Escairac» attestato dal 1333 al 1481 è per forza più di una persona (Rossi, Villa-Vialaneix, Hautefeuille 2014).

Si guardano le attestazioni di una scheda, una per documento datato, e si cercano due segni:

- **arco**: tra la prima e l'ultima attestazione passa più di una vita (:data:`ANNI_MASSIMI`). Gli intervalli di
  datazione si leggono a favore della scheda: conta la distanza più piccola possibile. I gruppi si ottengono tagliando
  dove il vuoto di anni è più lungo; se nessun vuoto supera :data:`ANNI_VICINI`, la scheda si segnala ma non si dice dove
  dividerla;
- **gruppi**: le attestazioni si dividono in gruppi senza nulla in comune. Due documenti stanno insieme se distano al più
  :data:`ANNI_VICINI` anni o se citano accanto alla scheda una stessa persona o uno stesso luogo. Restano separati solo
  gruppi lontani per anni **e** per luoghi **e** per persone, e ciascuno deve tenersi da sé: almeno due documenti con
  una persona o un luogo in comune. Un documento isolato non prova nulla, perché quasi tutti sono citati di rado.

Chi e che cosa conta come contesto lo decide chi chiama: chi sta accanto a tutti, come il re in un registro, non lega.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from rfm.doppioni import ANNI_MASSIMI, ANNI_VICINI

MODULO = "rfm.unite"
VERSIONE = "0.1"
REFERENCES = ["Rossi, Villa-Vialaneix e Hautefeuille 2014"]


@dataclass(frozen=True)
class Attestazione:
    """Una scheda citata in un documento datato."""
    documento: int
    da: int                                              # primo e ultimo anno possibile del documento
    a: int
    accanto: frozenset = field(default_factory=frozenset)  # persone e luoghi dello stesso documento che distinguono


@dataclass
class Esito:
    segno: str                                           # «arco» o «gruppi»
    gruppi: list[list[Attestazione]]                     # dal più antico; uno solo se non si sa dove dividere
    isolate: list[Attestazione] = field(default_factory=list)      # fuori dai gruppi: non si sa di chi siano


def distanza(x: Attestazione, y: Attestazione) -> int:
    """Anni che passano di sicuro tra due documenti: 0 se le datazioni si toccano."""
    return max(0, x.da - y.a, y.da - x.a)


def arco(attestazioni: list[Attestazione]) -> int:
    """Anni che passano di sicuro tra la prima e l'ultima attestazione."""
    return max(0, max(x.da for x in attestazioni) - min(x.a for x in attestazioni))


def _vuoti(ordinate: list[Attestazione]) -> list[tuple[int, int]]:
    """(anni di vuoto, posizione) prima di ogni attestazione, dalla seconda."""
    out, fine = [], ordinate[0].a
    for i, x in enumerate(ordinate[1:], start=1):
        out.append((max(0, x.da - fine), i))
        fine = max(fine, x.a)
    return out


def per_anni(attestazioni: list[Attestazione], massimo: int = ANNI_MASSIMI, vuoto: int = ANNI_VICINI
             ) -> list[list[Attestazione]]:
    """Taglia dove il vuoto è più lungo finché ogni gruppo sta in una vita; un gruppo solo se manca un vuoto chiaro."""
    da_fare, fatti = [sorted(attestazioni, key=lambda x: (x.da, x.a, x.documento))], []
    while da_fare:
        g = da_fare.pop()
        if arco(g) <= massimo:
            fatti.append(g)
            continue
        anni, dove = max(_vuoti(g), key=lambda v: (v[0], -v[1]))
        if anni <= vuoto:
            return [sorted(attestazioni, key=lambda x: (x.da, x.a, x.documento))]
        da_fare += [g[:dove], g[dove:]]
    return sorted(fatti, key=lambda g: (g[0].da, g[0].a))


def separati(attestazioni: list[Attestazione], vicini: int = ANNI_VICINI
             ) -> tuple[list[list[Attestazione]], list[Attestazione]]:
    """(gruppi che si tengono da sé e non hanno nulla in comune tra loro, attestazioni isolate)."""
    ordinate = sorted(attestazioni, key=lambda x: (x.da, x.a, x.documento))
    padre = list(range(len(ordinate)))

    def radice(i: int) -> int:
        while padre[i] != i:
            padre[i] = padre[padre[i]]
            i = padre[i]
        return i

    for anni, i in _vuoti(ordinate):                     # ordinate per anno: basta guardare i vuoti
        if anni <= vicini:
            padre[radice(i)] = radice(i - 1)
    visto: dict = {}
    coesi: set[int] = set()
    for i, x in enumerate(ordinate):
        for y in x.accanto:
            if y in visto:
                padre[radice(i)] = radice(visto[y])
                coesi.add(i)
            visto[y] = i
    gruppi: dict[int, list[int]] = {}
    for i in range(len(ordinate)):
        gruppi.setdefault(radice(i), []).append(i)
    buoni = [g for g in gruppi.values() if coesi & set(g)]
    isolate = [ordinate[i] for g in gruppi.values() if not coesi & set(g) for i in g]
    return [[ordinate[i] for i in g] for g in buoni], isolate


def giudica(attestazioni: list[Attestazione], massimo: int = ANNI_MASSIMI, vicini: int = ANNI_VICINI,
            anche_gruppi: bool = True) -> Esito | None:
    """Il segno che la scheda riunisce più persone, o None. L'arco prevale: è una prova, i gruppi un indizio."""
    if len(attestazioni) < 2:
        return None
    if arco(attestazioni) > massimo:
        return Esito("arco", per_anni(attestazioni, massimo, vicini))
    if anche_gruppi:
        gruppi, isolate = separati(attestazioni, vicini)
        if len(gruppi) > 1:
            return Esito("gruppi", gruppi, isolate)
    return None
