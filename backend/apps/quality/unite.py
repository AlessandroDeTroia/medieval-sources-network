"""Schede che sembrano riunire più persone: la seconda metà di REQ-VAL-22 (la prima è in ``apps.quality.doppioni``).

- ``arco_oltre_una_vita``: tra la prima e l'ultima attestazione di una persona passano più anni di una vita;
- ``attestazioni_separate``: le attestazioni si dividono in gruppi lontani negli anni e senza un luogo o una persona in
  comune.

Il giudizio è in ``rfm.unite``; qui si leggono le attestazioni. Contano le versioni in uso delle fonti attive, le menzioni
che stanno nelle reti e i documenti con una data propria. Restano fuori le menzioni di un defunto («quondam», «olim») e
quelle fuori dalla vita nota da un archivio esterno, che hanno già i loro controlli (REQ-VAL-G7). Accanto alla scheda
contano le persone e i luoghi dello stesso documento, tranne chi compare in una parte larga della fonte
(:data:`QUOTA_UBIQUI`) e i luoghi scritti dentro il nome stesso: «Riccardus de Barulo» cita Barletta in ogni documento,
qualunque Riccardo sia.

Se uno stesso documento, da solo, separa più schede, è più facile che sia sbagliata la sua data: l'anomalia lo dice, e scende di gravità.

Memoria: di tutte le schede si tengono solo tre numeri; documenti e contesto si leggono per le sole schede sospette, a
blocchi (REQ-NF-19).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from itertools import islice
from textwrap import shorten

from django.db.models import Count, Q

from apps.factoids.models import Mention
from apps.prosopography.models import Entity
from apps.prosopography.vista import Vista
from apps.quality.controls import Finding
from apps.quality.deposito import Deposito
from apps.sources.models import Document, SourceVersion
from rfm import unite
from rfm.unite import ANNI_MASSIMI, ANNI_VICINI, Attestazione

#: chi compare in più di questa quota dei documenti di una fonte (e in almeno MINIMO_UBIQUI) non distingue nessuno
QUOTA_UBIQUI, MINIMO_UBIQUI = .05, 4
#: se un documento da solo separa almeno tante schede, il sospetto cade sulla sua data
SCHEDE_STESSO_DOCUMENTO = 3
BLOCCO = 200
REGOLE = {"arco": "arco_oltre_una_vita", "gruppi": "attestazioni_separate"}


@dataclass
class Caso:
    """Una scheda sospetta con ciò che serve a mostrarla e a dividerla."""
    scheda: int
    esito: unite.Esito
    menzioni: dict[int, list[int]] = field(default_factory=dict)          # documento → menzioni della scheda
    postume: int = 0                                                      # menzioni di un defunto, lasciate da parte


class Lettura:
    """Le attestazioni delle persone nelle versioni in uso."""

    def __init__(self, padri: dict[int, int] | None = None, anche_gruppi: bool = True):
        from apps.prosopography.gerarchia import date_di_vita
        from apps.quality.doppioni import _padri
        from apps.quality.portal import _canonica
        from apps.sources.versioni import id_in_uso
        self.padri = _padri() if padri is None else padri
        self._canonica = lambda pk: _canonica(pk, self.padri)
        self.versioni = id_in_uso()
        self.anche_gruppi = anche_gruppi
        self.vita: dict[int, tuple[int | None, int | None]] = {}
        for pk, per_tipo in date_di_vita(self._canonica).items():
            nascite = [da for _x, _t, da, _a in per_tipo.get("nascita", []) if da is not None]
            morti = [a for _x, _t, _da, a in per_tipo.get("morte", []) if a is not None]
            self.vita[pk] = (min(nascite, default=None), max(morti, default=None))
        self._ubiqui: set[int] | None = None

    def _datate(self):
        return Mention.objects.filter(segment__document__version__in=self.versioni, entity__kind=Entity.Kind.PERSON).filter(
            Q(segment__document__date_not_before__isnull=False) | Q(segment__document__date_not_after__isnull=False)).nelle_reti()

    @property
    def ubiqui(self) -> set[int]:
        """Persone e luoghi che compaiono in una parte larga dei documenti di una fonte."""
        if self._ubiqui is None:
            totali = dict(Document.objects.filter(version__in=self.versioni).order_by().values("version")
                          .annotate(n=Count("pk")).values_list("version", "n"))
            righe = (Mention.objects.filter(segment__document__version__in=self.versioni).order_by()
                     .values("entity_id", "segment__document__version")
                     .annotate(n=Count("segment__document", distinct=True)).filter(n__gte=MINIMO_UBIQUI)
                     .values_list("entity_id", "segment__document__version", "n"))
            self._ubiqui = {self._canonica(e) for e, v, n in righe.iterator(chunk_size=5000) if n > QUOTA_UBIQUI * totali[v]}
        return self._ubiqui

    def sospette(self) -> list[int]:
        """Schede attestate in anni abbastanza lontani da meritare di leggerne i documenti."""
        archi: dict[int, tuple[int, int]] = {}             # l'inizio più tardo e la fine più presta tra i documenti
        for e, da, a in (self._datate().order_by().values_list("entity_id", "segment__document__date_not_before",
                                                              "segment__document__date_not_after")
                         .distinct().iterator(chunk_size=5000)):
            pk, x, y = self._canonica(e), (da or a).year, (a or da).year
            prima = archi.get(pk, (x, y))
            archi[pk] = (max(x, prima[0]), min(y, prima[1]))
        limite = ANNI_VICINI if self.anche_gruppi else ANNI_MASSIMI
        return sorted({pk for pk, (x, y) in archi.items() if x - y > limite} - Vista.esclusi_comuni())

    def casi(self, schede: Iterable[int]) -> Iterator[Caso]:
        schede = list(schede)
        varianti: dict[int, list[int]] = defaultdict(list)
        for v in self.padri:
            varianti[self._canonica(v)].append(v)
        for i in range(0, len(schede), BLOCCO):
            yield from self._blocco(schede[i:i + BLOCCO], varianti)

    def _blocco(self, schede: list[int], varianti: dict[int, list[int]]) -> Iterator[Caso]:
        from apps.quality.portal import POSTUMO, VICINI
        tutte = [*schede, *(v for pk in schede for v in varianti.get(pk, ()))]
        anni: dict[int, dict[int, tuple[int, int]]] = defaultdict(dict)       # scheda → documento → anni
        menzioni: dict[int, dict[int, list[int]]] = defaultdict(lambda: defaultdict(list))
        tratti: dict[int, dict[int, list[tuple[int, int, int]]]] = defaultdict(lambda: defaultdict(list))
        postume: Counter = Counter()
        for m, e, frase, start, end, testo, doc, da, a in (
                self._datate().filter(entity_id__in=tutte).order_by("pk")
                .values_list("pk", "entity_id", "segment_id", "start", "end", "segment__text", "segment__document_id",
                             "segment__document__date_not_before", "segment__document__date_not_after")
                .iterator(chunk_size=2000)):
            pk, x, y = self._canonica(e), (da or a).year, (a or da).year
            nascita, morte = self.vita.get(pk, (None, None))
            if (POSTUMO.search(testo[max(0, start - VICINI):start]) or (morte is not None and x > morte + 1)
                    or (nascita is not None and y < nascita)):
                postume[pk] += 1
                continue
            anni[pk][doc] = (x, y)
            menzioni[pk][doc].append(m)
            tratti[pk][doc].append((frase, start, end))
        attestazioni = {pk: [Attestazione(d, *v) for d, v in docs.items()] for pk, docs in anni.items()}
        # il contesto serve solo a chi non supera già una vita e ha un vuoto di anni
        da_leggere = {pk: at for pk, at in attestazioni.items() if self.anche_gruppi and len(at) >= 4
                      and unite.arco(at) <= ANNI_MASSIMI and len(unite.per_anni(at, ANNI_VICINI, ANNI_VICINI)) > 1}
        citati: dict[int, list[tuple[int, int, int, int]]] = defaultdict(list)
        documenti = sorted({x.documento for at in da_leggere.values() for x in at})
        for i in range(0, len(documenti), 1000):
            for doc, e, frase, start, end in (
                    Mention.objects.filter(segment__document__in=documenti[i:i + 1000],
                                           entity__kind__in=[Entity.Kind.PERSON, Entity.Kind.PLACE]).nelle_reti()
                    .values_list("segment__document_id", "entity_id", "segment_id", "start", "end").iterator(chunk_size=5000)):
                citati[doc].append((self._canonica(e), frase, start, end))
        for pk, at in da_leggere.items():
            attestazioni[pk] = [Attestazione(x.documento, x.da, x.a, self._accanto(pk, tratti[pk][x.documento],
                                                                                  citati[x.documento])) for x in at]
        for pk in schede:
            esito = unite.giudica(attestazioni.get(pk, []), anche_gruppi=pk in da_leggere)
            if esito is not None:
                yield Caso(pk, esito, dict(menzioni[pk]), postume[pk])

    def _accanto(self, pk: int, propri: list[tuple[int, int, int]], citati: list[tuple[int, int, int, int]]) -> frozenset:
        """Chi e che cosa cita il documento, fuori dal nome della scheda stessa e senza ciò che non distingue."""
        return frozenset(e for e, frase, start, end in citati if e != pk and e not in self.ubiqui
                         and not any(frase == f and start < b and end > a for f, a, b in propri))


def _periodo(gruppo: list[Attestazione]) -> tuple[int, int]:
    return min(x.da for x in gruppo), max(x.a for x in gruppo)


def _anni(da: int, a: int) -> str:
    return str(da) if da == a else f"{da}–{a}"


def riassunto(caso: Caso) -> list[dict]:
    """I gruppi come si mostrano: anni, documenti, menzioni. Serve anche a sapere se da allora i dati sono cambiati."""
    out = []
    for g in caso.esito.gruppi:
        da, a = _periodo(g)
        out.append({"da": da, "a": a, "documenti": len(g), "menzioni": sum(len(caso.menzioni[x.documento]) for x in g)})
    return out


def _soli(caso: Caso) -> list[int]:
    """I documenti che da soli fanno un gruppo."""
    return [g[0].documento for g in caso.esito.gruppi if len(g) == 1] if len(caso.esito.gruppi) > 1 else []


def _anomalia(caso: Caso, etichetta: str, titoli: dict[int, tuple], nomi: dict[int, str], quante: Counter) -> Finding:
    gruppi = riassunto(caso)
    for voce, g in zip(gruppi, caso.esito.gruppi):
        accanto = Counter(y for x in g for y in x.accanto)
        voce["accanto"] = [nomi[y] for y, _n in sorted(accanto.items(), key=lambda t: (-t[1], t[0]))[:5] if y in nomi]
        voce["fonti"] = sorted({titoli[x.documento][2] for x in g})
        voce["esempi"] = [{"documento": x.documento, "titolo": titoli[x.documento][0], "versione": titoli[x.documento][1],
                           "anno": _anni(x.da, x.a)} for x in g[:3]]
    tutte = [x for g in caso.esito.gruppi for x in g] + caso.esito.isolate
    da, a = _periodo(tutte)
    descritti = " e ".join(f"{_anni(g['da'], g['a'])} ({g['documenti']} {'documento' if g['documenti'] == 1 else 'documenti'})"
                           for g in gruppi)
    if caso.esito.segno == "arco":
        anni = unite.arco(tutte)
        testo = (f"«{etichetta}» è attestata dal {da} al {a}: almeno {anni} anni, più di una vita. "
                 + (f"Forse riunisce {len(gruppi)} persone: {descritti}" if len(gruppi) > 1 else
                    "Forse riunisce più persone, ma le attestazioni non lasciano un vuoto dove dividerla"))
    else:
        testo = (f"«{etichetta}» forse riunisce {len(gruppi)} persone: attestazioni separate per anni, luoghi e persone "
                 f"citate accanto, {descritti}")
    data_dubbia = max(_soli(caso), key=lambda d: (quante[d], d), default=None)
    if data_dubbia is not None and quante[data_dubbia] < SCHEDE_STESSO_DOCUMENTO:
        data_dubbia = None
    if data_dubbia is not None:
        testo += (f". Attenzione: «{shorten(titoli[data_dubbia][0], 80, placeholder='…')}» separa da solo {quante[data_dubbia]} schede; "
                  "forse è sbagliata la sua data")
    return Finding(rule=REGOLE[caso.esito.segno], level="base dati", target=f"entita-{caso.scheda}", message=testo,
                   severity="bassa" if data_dubbia is not None else "",
                   evidence={"entita": caso.scheda, "etichetta": etichetta, "segno": caso.esito.segno, "gruppi": gruppi,
                             "isolate": len(caso.esito.isolate), "postume": caso.postume,
                             **({"data_dubbia": {"documento": data_dubbia, "titolo": titoli[data_dubbia][0],
                                                 "versione": titoli[data_dubbia][1], "schede": quante[data_dubbia]}}
                                if data_dubbia is not None else {}),
                             "modulo": f"{unite.MODULO} {unite.VERSIONE}"})


def piu_persone(params: dict) -> Iterator[Finding]:
    """Le schede che sembrano riunire più persone. L'opzione ``piu_persone`` dice quali segni cercare."""
    quali = params.get("piu_persone", "tutti")
    if quali == "no":
        return
    lettura = Lettura(anche_gruppi=quali == "tutti")
    casi = Deposito(lettura.casi(lettura.sospette()))    # si leggono due volte: prima si contano i documenti isolati
    quante = Counter(d for caso in casi for d in _soli(caso))
    resto = iter(casi)
    while blocco := list(islice(resto, BLOCCO)):
        yield from _descrivi(blocco, quante)


def _descrivi(casi: list[Caso], quante: Counter) -> Iterator[Finding]:
    documenti = {x.documento for c in casi for g in c.esito.gruppi for x in g}
    fonti = dict(SourceVersion.objects.values_list("pk", "source__title"))
    titoli = {pk: (titolo or xml_id, v, fonti[v]) for pk, titolo, xml_id, v in
              Document.objects.filter(pk__in=documenti).values_list("pk", "title", "xml_id", "version_id")}
    servono = {c.scheda for c in casi} | {y for c in casi for g in c.esito.gruppi for x in g for y in x.accanto}
    nomi = dict(Entity.objects.filter(pk__in=servono).values_list("pk", "label"))
    for c in casi:
        yield _anomalia(c, nomi[c.scheda], titoli, nomi, quante)


def caso_di(scheda: int) -> Caso | None:
    """Il giudizio sulla scheda con i dati di adesso."""
    lettura = Lettura()
    return next(lettura.casi([scheda]), None)
