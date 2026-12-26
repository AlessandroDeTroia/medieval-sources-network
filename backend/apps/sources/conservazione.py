"""Il lavoro umano sui passi passa da una lettura all'altra di una fonte (REQ-ARR-05, REQ-ARR-17, REQ-MOD-03).

Rileggere una versione (``rielabora_versione``) rifà documenti, passi e menzioni; importarne una nuova ne fa altri
accanto. Ciò che le persone hanno deciso sta attaccato ai passi: relazioni riviste o aggiunte dal Lettore, partecipazioni
e titoli rivisti, menzioni riviste, date del testo, concordanze, proposte di marcatura. Qui ogni passo vecchio si ritrova tra i nuovi e il lavoro
lo segue:

- **rilettura** (:func:`sposta`): le righe restano le stesse, con il loro numero, e cambia solo il passo a cui puntano.
  Così valgono ancora le anomalie che le nominano e le voci già inviate a Textor. Si spostano anche i risultati dei
  moduli non ancora rivisti (relazioni, nomi e date non marcati), se il passo è rimasto uguale;
- **versione nuova** (:func:`riporta`): la versione di prima resta com'è e nella nuova va una copia di ciò che è stato
  deciso. Si rifà quando cambia la versione in uso (:func:`segue_la_versione_in_uso`), perché tra l'importazione e
  l'ammissione qualcuno può aver lavorato ancora su quella di prima.

Un passo si ritrova, nello stesso documento, se ha lo stesso posto e lo stesso testo, poi se ha lo stesso testo in un
altro posto; solo per il lavoro umano, anche se il testo è cambiato di poco e nessun altro passo gli somiglia
altrettanto. Ciò che non si ritrova non sparisce: resta in ``LavoroNonRitrovato``, con il passo com'era, e gli
amministratori ricevono una notifica. Se invece il passo c'è, ma la fonte ha cambiato proprio ciò su cui si era deciso, è
un conflitto da sciogliere (``apps.sources.conflitti``, REQ-AGG-05).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import Counter, OrderedDict, defaultdict
from collections.abc import Iterable
from contextlib import contextmanager
from dataclasses import dataclass
from difflib import SequenceMatcher

from django.db import transaction
from django.db.models import Q

from apps.factoids.models import Conflitto, DateOrigine, Event, Factoid, Indizio, Mention, PropostaMenzione, Provenance, ReviewStatus
from apps.prosopography.divisioni import DIVISA_DA
from apps.sources import conflitti
from apps.sources.conflitti import MODULI_SUI_NOMI
from apps.sources.models import Concordanza, DataNelTesto, Document, LavoroNonRitrovato, Segment, SourceVersion, VoceTextor

SOMIGLIANZA = 0.8            # sotto, un passo cambiato non si considera più lo stesso
DISTACCO = 0.05              # il secondo passo più simile deve restare più lontano di così: le formule si ripetono
VICINI = 30                  # quanti posti prima e dopo si guarda per un passo cambiato
DOCUMENTI_IN_MEMORIA = 50
A_BLOCCHI = 2000
#: la data del fatto con chi l'ha scritta (REQ-MOD-06)
DATE_A_MANO = ("not_before", "not_after", "date_cert", "date_origine", "date_nota", "date_da_id", "date_il")
CONFLITTO, SUPERATA, SCIOLTO = "conflitto", "superata", "sciolto"      # che cosa è di una decisione che non passa com'era


# ------------------------------------------------------------------ ritrovare i passi
@dataclass(frozen=True)
class Passo:
    pk: int
    documento: int
    indice: int
    prima: str
    testo: str
    simile: bool = False     # ritrovato per somiglianza: il testo è cambiato

    def tratto(self, start: int, end: int) -> tuple[int, int] | None:
        """Lo stesso tratto nel testo nuovo; None se le parole non ci sono più o non si sa quali siano."""
        if self.prima == self.testo:
            return start, end
        parole = self.prima[start:end]
        if not parole:
            return None
        prima, ora = _posti(self.prima, parole), _posti(self.testo, parole)
        if start not in prima or len(prima) != len(ora):
            return None
        a = ora[prima.index(start)]
        return a, a + len(parole)


def _posti(testo: str, parole: str) -> list[int]:
    out, i = [], testo.find(parole)
    while i >= 0:
        out.append(i)
        i = testo.find(parole, i + 1)
    return out


def _nudo(testo: str) -> str:
    return " ".join(testo.split()).casefold()


class Passi:
    """Dai passi dei documenti vecchi a quelli dei documenti nuovi, un documento alla volta."""

    def __init__(self, vecchi, nuovi):
        per_chiave: dict[str, list[int]] = defaultdict(list)
        for pk, x in nuovi.order_by("pk").values_list("pk", "xml_id"):
            per_chiave[x].append(pk)
        visti: Counter = Counter()
        self.documenti: dict[int, int] = {}
        for pk, x in vecchi.order_by("pk").values_list("pk", "xml_id"):
            n, visti[x] = visti[x], visti[x] + 1
            if n < len(per_chiave[x]):                     # più documenti con la stessa chiave: valgono in ordine
                self.documenti[pk] = per_chiave[x][n]
        self._letti: OrderedDict[int, tuple] = OrderedDict()

    def _leggi(self, documento: int) -> tuple:
        if documento in self._letti:
            self._letti.move_to_end(documento)
            return self._letti[documento]
        campi = ("pk", "index", "text")
        prima = list(Segment.objects.filter(document_id=documento).order_by("index", "pk").values_list(*campi))
        ora = list(Segment.objects.filter(document_id=self.documenti[documento]).order_by("index", "pk").values_list(*campi))
        trovati: dict[int, int] = {}                       # posizione in «prima» → posizione in «ora»
        al_posto = {i: k for k, (_, i, _) in enumerate(ora)}
        for k, (_, i, t) in enumerate(prima):
            j = al_posto.get(i)
            if j is not None and ora[j][2] == t:
                trovati[k] = j
        presi = set(trovati.values())
        rimasti: dict[str, list[int]] = defaultdict(list)
        for j, (_, _, t) in enumerate(ora):
            if j not in presi:
                rimasti[_nudo(t)].append(j)
        cercati: dict[str, list[int]] = defaultdict(list)
        for k, (_, _, t) in enumerate(prima):
            if k not in trovati:
                cercati[_nudo(t)].append(k)
        for t, kk in cercati.items():
            jj = rimasti.get(t, [])
            if len(kk) == len(jj):                         # le formule uguali si ritrovano in ordine
                trovati.update(zip(kk, jj))
            else:
                liberi = list(jj)
                for k in kk:
                    if liberi:
                        j = min(liberi, key=lambda x: abs(ora[x][1] - prima[k][1]))
                        liberi.remove(j)
                        trovati[k] = j
        liberi = sorted(set(range(len(ora))) - set(trovati.values()))
        self._letti[documento] = ({pk: k for k, (pk, _, _) in enumerate(prima)}, prima, ora, trovati, liberi)
        if len(self._letti) > DOCUMENTI_IN_MEMORIA:
            self._letti.popitem(last=False)
        return self._letti[documento]

    def trova(self, segmento: int, documento: int, anche_simile: bool = False) -> Passo | None:
        if documento not in self.documenti:
            return None
        posizioni, prima, ora, trovati, liberi = self._leggi(documento)
        k = posizioni[segmento]
        j, simile = trovati.get(k), False
        if j is None and anche_simile:
            j, simile = self._simile(prima[k], ora, liberi), True
        if j is None:
            return None
        return Passo(ora[j][0], self.documenti[documento], ora[j][1], prima[k][2], ora[j][2], simile)

    @staticmethod
    def _simile(passo: tuple, ora: list[tuple], liberi: list[int]) -> int | None:
        _, indice, testo = passo
        voti = []
        for j in liberi:
            if abs(ora[j][1] - indice) > VICINI:
                continue
            m = SequenceMatcher(None, testo, ora[j][2], autojunk=len(testo) > 2000)
            if m.real_quick_ratio() >= SOMIGLIANZA and m.quick_ratio() >= SOMIGLIANZA:
                voti.append((m.ratio(), j))
        voti.sort(reverse=True)
        if not voti or voti[0][0] < SOMIGLIANZA or (len(voti) > 1 and voti[0][0] - voti[1][0] < DISTACCO):
            return None
        return voti[0][1]


def _a_blocchi(valori, quanti: int = A_BLOCCHI):
    valori = list(valori)
    for i in range(0, len(valori), quanti):
        yield valori[i:i + quanti]


def _periodo(periodo: tuple) -> str:
    da, a = (str(x) if x else "" for x in periodo)
    return (da if da == a else f"{da} – {a}") if da or a else "senza data"


# ------------------------------------------------------------------ il trasferimento
class _Trasferimento:
    """Un passaggio da documenti vecchi a documenti nuovi. Con ``copia`` le righe vecchie restano dove sono."""

    def __init__(self, da: SourceVersion, a: SourceVersion, vecchi, nuovi, copia: bool, in_uso: bool):
        from apps.sources.non_marcate import _canoniche
        self.da, self.a, self.vecchi, self.nuovi = da, a, vecchi, nuovi
        self.copia, self.in_uso = copia, in_uso
        self.passi = Passi(vecchi, nuovi)
        self.canon = _canoniche()
        self.conti: Counter = Counter()
        self.persi: list[LavoroNonRitrovato] = []
        self.menzioni_nuove: dict[int, list[Mention]] = {}
        self.menzioni_di: dict[int, int] = {}              # menzione vecchia → menzione che ne porta la decisione
        self.in_conflitto: Counter = Counter()
        self.superate = 0                                  # rifiuti di ciò che la fonte non dice più: le ha dato ragione
        # ancora da sciogliere sulla versione di prima: passano alla nuova, con ciò che la fonte diceva all'inizio
        self.ancora_aperti = list(Conflitto.objects.filter(
            versione=da, segmento__document__in=vecchi, stato=Conflitto.Stato.APERTO).select_related(
                "segmento__document").order_by("pk")) if copia else []
        self.di_relazione = {c.fattoide_id: c for c in self.ancora_aperti if c.fattoide_id}
        self.di_data = {c.data_id: c for c in self.ancora_aperti if c.data_id}
        self.basi = conflitti.Basi(da, self._scheda, "fonte_prima" if copia else "fonte_ora")
        self._conflitti_di_prima()

    # ---- strumenti
    def _scheda(self, pk):
        return self.canon.get(pk, pk)

    def _perso(self, tipo: str, segmento: Segment | None, descrizione: str, motivo: str, dati: dict) -> None:
        self.persi.append(LavoroNonRitrovato(
            versione=self.a, dalla_versione=self.da, tipo=tipo, descrizione=descrizione[:500], motivo=motivo,
            documento_xml_id=segmento.document.xml_id if segmento else "", indice_segmento=segmento.index if segmento else None,
            passo=segmento.text if segmento else "", dati=dati))

    def _carica_menzioni(self, segmenti) -> None:
        servono = {s for s in segmenti if s not in self.menzioni_nuove}
        for pezzo in _a_blocchi(servono):
            for s in pezzo:
                self.menzioni_nuove[s] = []
            for m in Mention.objects.filter(segment_id__in=pezzo).order_by("segment_id", "start", "pk"):
                self.menzioni_nuove[m.segment_id].append(m)

    # ---- conflitti con la fonte (REQ-AGG-05)
    def _conflitti_di_prima(self) -> None:
        """I conflitti già registrati sulla versione che riceve: quelli sciolti non si riaprono. Riportando di nuovo, quelli
        in cui conta la fonte si rifanno, perché intanto si può aver deciso altro; in una rilettura seguono il passo."""
        qui = Conflitto.objects.filter(versione=self.a, tipo=Conflitto.Tipo.MENZIONE)
        if self.copia:
            qui.filter(dalla_versione=self.da, stato=Conflitto.Stato.APERTO, vale=Conflitto.Vale.FONTE).delete()
        else:
            for c in Conflitto.objects.filter(versione=self.a, segmento__document__in=self.vecchi).select_related("segmento"):
                p = self.passi.trova(c.segmento_id, c.segmento.document_id, anche_simile=True)
                tratto = p and (c.start is None or p.tratto(c.start, c.end))
                c.segmento_id = p.pk if tratto else None
                if tratto and c.tipo == Conflitto.Tipo.MENZIONE:
                    c.start, c.end = tratto
                    posti = [(f, p.tratto(f["start"], f["end"])) for f in c.fonte_ora]
                    c.fonte_ora = [{**f, "start": t[0], "end": t[1]} for f, t in posti if t]
                c.save(update_fields=["segmento", "start", "end", "fonte_ora"])
        self.sciolti = {(s, i, j, self._scheda(d["schede"][0])) for s, i, j, d in qui.exclude(
            stato=Conflitto.Stato.APERTO).values_list("segmento", "start", "end", "decisione")}
        self.relazioni_sciolte = dict(Conflitto.objects.filter(versione=self.a, tipo=Conflitto.Tipo.RELAZIONE).exclude(
            stato=Conflitto.Stato.APERTO).order_by("decisa_il").values_list("fattoide", "decisa_il"))

    def _conflitto(self, m: Mention, p: Passo, tratto, caso: str, vale: str, prima: list | None, ora: list[Mention]) -> str:
        """La fonte ha cambiato ciò che qualcuno aveva deciso su una menzione; dice che ne è della decisione."""
        if (p.pk, *tratto, self._scheda(m.entity_id)) in self.sciolti:
            return SCIOLTO
        conflitti.di_una_menzione(
            m, self.a, p.pk, tratto, passo_prima=p.prima, dalla=self.da, caso=caso, vale=vale, fonte_prima=prima,
            fonte_ora=conflitti.fotografa(ora), proposta=self.proposte_di.get(m.pk))
        self.in_conflitto["menzioni"] += 1
        return CONFLITTO

    def _dove_conta_la_fonte(self, da_salvare: list[Mention]) -> None:
        """I conflitti ancora aperti in cui conta la fonte: la decisione non sta su nessuna menzione, la porta il
        conflitto. Se la versione nuova torna a dire ciò che si era deciso, la decisione vale di nuovo."""
        for c in self.ancora_aperti:
            if c.tipo != Conflitto.Tipo.MENZIONE or c.vale != Conflitto.Vale.FONTE:
                continue
            p = self.passi.trova(c.segmento_id, c.segmento.document_id, anche_simile=True)
            tratto = p.tratto(c.start, c.end) if p else None
            scelta = c.decisione["schede"][0]
            if tratto is None:
                self._perso("menzione", c.segmento, f"{c.descrizione}: {c.decisione['stato']}",
                            "il passo non c'è più" if p is None else "le parole marcate non sono più nel passo", c.decisione)
                continue
            self._carica_menzioni([p.pk])
            sopra = [x for x in self.menzioni_nuove[p.pk] if x.start < tratto[1] and x.end > tratto[0]]
            stessa = next((x for x in sopra if self._scheda(x.entity_id) == self._scheda(scelta)), None)
            if stessa is not None:
                if stessa.status == ReviewStatus.UNREVIEWED:
                    stessa.status = c.decisione["stato"]
                    da_salvare.append(stessa)
                continue
            if (p.pk, *tratto, self._scheda(scelta)) in self.sciolti or any(x.status != ReviewStatus.UNREVIEWED for x in sopra):
                continue
            conflitti.apri(
                versione=self.a, dalla_versione=self.da, tipo=c.tipo, segmento_id=p.pk, start=tratto[0], end=tratto[1],
                caso=Conflitto.Caso.ALTRA_SCHEDA if sopra else Conflitto.Caso.NON_MARCATA, vale=c.vale,
                descrizione=c.descrizione, passo_prima=c.passo_prima, decisione=c.decisione, fonte_prima=c.fonte_prima,
                fonte_ora=conflitti.fotografa(sopra))
            self.in_conflitto["menzioni"] += 1

    def _base(self, m: Mention) -> list | None:
        """Che cosa marcava la fonte dove ``m`` la corregge; None se non è registrato."""
        return self.basi.di(m, self.proposte_di.get(m.pk))

    # ---- menzioni
    def menzioni(self) -> None:
        riviste = ~Q(status=ReviewStatus.UNREVIEWED) | Q(provenance=Provenance.INTERPRETATION)
        qs = Mention.objects.filter(riviste if self.copia else riviste | Q(resp__startswith="non-marcati "),
                                    segment__document__in=self.vecchi)
        if not self.copia:                                 # quelle delle proposte accettate si rimettono da sé
            qs = qs.exclude(pk__in=PropostaMenzione.objects.filter(
                versione=self.da, stato=PropostaMenzione.Stato.ACCETTATA, menzione_creata__isnull=False).values("menzione_creata"))
        self.proposte_di = {x.menzione_creata_id: x for x in PropostaMenzione.objects.filter(
            menzione_creata__segment__document__in=self.vecchi, stato=PropostaMenzione.Stato.ACCETTATA).select_related("decisa_da")}
        coppie = []
        for m in qs.select_related("segment__document", "entity").order_by("segment__document_id", "segment__index", "start", "pk"):
            umana = m.status != ReviewStatus.UNREVIEWED or m.provenance == Provenance.INTERPRETATION
            coppie.append((m, umana, self.passi.trova(m.segment_id, m.segment.document_id, anche_simile=umana)))
        self._carica_menzioni(p.pk for _, _, p in coppie if p)
        self.tolte: list[int] = []
        da_salvare: list[Mention] = []                     # menzioni nuove che ricevono uno stato
        da_mettere: list[Mention] = []
        for m, umana, p in coppie:
            tratto = p.tratto(m.start, m.end) if p else None
            del_portale = m.provenance == Provenance.INTERPRETATION or m.resp.startswith(MODULI_SUI_NOMI)
            if tratto is None:
                motivo = "il passo non c'è più" if p is None else "le parole marcate non sono più nel passo"
            elif del_portale:
                motivo = self._rimetti(m, p, tratto, da_salvare, da_mettere)
            else:
                motivo = self._ritrova(m, p, tratto, da_salvare)
            if motivo in (CONFLITTO, SCIOLTO):
                continue
            if motivo == SUPERATA:
                self.superate += 1
                continue
            if umana:
                if motivo:
                    self._perso("menzione", m.segment, f"«{m.surface}» → {m.entity.label}: {m.status}", motivo,
                                {"entita": m.entity_id, "start": m.start, "end": m.end, "surface": m.surface,
                                 "status": m.status, "provenance": m.provenance, "resp": m.resp, "cert": m.cert})
                else:
                    self.conti["menzioni"] += 1
        self._dove_conta_la_fonte(da_salvare)
        Mention.objects.filter(pk__in=self.tolte).delete()
        Mention.objects.bulk_update(da_salvare, ["status", "entity"], batch_size=A_BLOCCHI)
        if self.copia:
            for (vecchia, nuova) in zip([m._da for m in da_mettere],
                                        Mention.objects.bulk_create(da_mettere, batch_size=A_BLOCCHI)):
                self.menzioni_di[vecchia] = nuova.pk
        else:
            Mention.objects.bulk_update(da_mettere, ["segment", "start", "end"], batch_size=A_BLOCCHI)

    def _ritrova(self, m: Mention, p: Passo, tratto, da_salvare) -> str:
        """Una menzione letta dalla fonte: il connettore l'ha riletta, le si ridà lo stato."""
        qui = self.menzioni_nuove[p.pk]
        n = next((x for x in qui if (x.start, x.end) == tratto and self._scheda(x.entity_id) == self._scheda(m.entity_id)), None)
        sopra = [x for x in qui if x.start < tratto[1] and x.end > tratto[0]]
        # la fonte ha solo allungato o accorciato la marcatura della stessa scheda
        n = n or next((x for x in sopra if self._scheda(x.entity_id) == self._scheda(m.entity_id)), None)
        n = n or next((x for x in qui if (x.start, x.end) == tratto and m.status == ReviewStatus.CORRECTED), None)
        if n is None:
            if m.status == ReviewStatus.REJECTED:          # rifiutata, e ora la fonte non la dà più
                return SUPERATA
            if (p.pk, *tratto, self._scheda(m.entity_id)) in self.sciolti:
                return SCIOLTO
            if any(x.status != ReviewStatus.UNREVIEWED for x in sopra):
                return "nel passo c'è già una menzione rivista sulle stesse parole"
            corretta = m.status == ReviewStatus.CORRECTED
            return self._conflitto(m, p, tratto, Conflitto.Caso.ALTRA_SCHEDA if sopra else Conflitto.Caso.NON_MARCATA,
                                   Conflitto.Vale.FONTE, self._base(m) if corretta else conflitti.fotografa([m]), sopra)
        if n.status == ReviewStatus.UNREVIEWED or not self.copia:
            if m.status == ReviewStatus.CORRECTED and self._altra_lettura(m, n):
                if self._conflitto(m, p, tratto, Conflitto.Caso.ALTRA_SCHEDA, Conflitto.Vale.DECISIONE,
                                   self._base(m), [n]) == SCIOLTO:
                    return SCIOLTO
            n.status = m.status
            if m.status == ReviewStatus.CORRECTED:         # corretta a mano: vale la scheda scelta da chi ha corretto
                n.entity_id = m.entity_id
            da_salvare.append(n)
        self.menzioni_di[m.pk] = n.pk
        return ""

    def _altra_lettura(self, m: Mention, n: Mention) -> bool:
        """La fonte dà alla menzione corretta ``m`` una scheda nuova, né quella che dava prima né quella scelta?"""
        ora = self._scheda(n.entity_id)
        if ora == self._scheda(m.entity_id):
            return False
        if (base := self._base(m)) is not None:
            return ora not in {self._scheda(f["entita"]) for f in base}
        if (divisa := m.entity.attrs.get(DIVISA_DA)) is not None:                 # corretta dividendo una scheda
            return ora != self._scheda(divisa)
        return bool(m.source_key and n.source_key) and m.source_key != n.source_key

    def _rimetti(self, m: Mention, p: Passo, tratto, da_salvare, da_mettere) -> str:
        """Una menzione aggiunta dal portale o da uno studioso: la fonte non la contiene, va rimessa sul passo."""
        a, b = tratto
        qui = self.menzioni_nuove[p.pk]
        sopra = [x for x in qui if x.start < b and x.end > a]
        stessa = next((x for x in sopra if self._scheda(x.entity_id) == self._scheda(m.entity_id)
                       and (x.start, x.end) == tratto), None)
        if stessa is not None:                             # ora la marca anche la fonte, o è già stata riportata
            if stessa.status == ReviewStatus.UNREVIEWED and m.status != ReviewStatus.UNREVIEWED:
                stessa.status = m.status
                da_salvare.append(stessa)
            self.menzioni_di[m.pk] = stessa.pk
            return ""
        if sopra and m.provenance == Provenance.INTERPRETATION:
            if any(x.status != ReviewStatus.UNREVIEWED for x in sopra):
                if (p.pk, a, b, self._scheda(m.entity_id)) in self.sciolti:
                    return SCIOLTO
                return "nel passo c'è già una menzione rivista sulle stesse parole"
            base, ora = self._base(m), conflitti.letture(conflitti.fotografa(sopra), self._scheda)
            if {e for _, e in ora} - {self._scheda(m.entity_id)} and not (
                    base is not None and ora <= conflitti.letture(base, self._scheda)):
                if self._conflitto(m, p, tratto, Conflitto.Caso.MARCATURA, Conflitto.Vale.DECISIONE, base, sopra) == SCIOLTO:
                    return SCIOLTO
            self.tolte += [x.pk for x in sopra]            # come quando la proposta è stata accettata
            self.menzioni_nuove[p.pk] = qui = [x for x in qui if x not in sopra]
        elif sopra:
            if m.status == ReviewStatus.UNREVIEWED or any(x.status != ReviewStatus.UNREVIEWED for x in sopra):
                return "ora la fonte marca queste parole in un altro modo"
            if m.status == ReviewStatus.REJECTED:
                return SUPERATA
            return self._conflitto(m, p, tratto, Conflitto.Caso.MARCATURA, Conflitto.Vale.FONTE, [], sopra)
        if self.copia:
            n = Mention(entity_id=m.entity_id, surface=m.surface, source_key=m.source_key, provenance=m.provenance,
                        resp=m.resp, cert=m.cert, status=m.status)
            n._da = m.pk
        else:
            n = m
        n.segment_id, n.start, n.end = p.pk, a, b
        qui.append(n)
        da_mettere.append(n)
        return ""

    # ---- relazioni e atti
    def relazioni(self) -> None:
        from apps.factoids.relazioni import DALLA_FONTE, MODULO, chiave_del_modulo, date_del_documento
        from apps.quality.models import Anomaly
        decise = {int(t.removeprefix("fattoide-")): None for t in Anomaly.objects.filter(
            target__startswith="fattoide-", decision_status=Anomaly.DecisionStatus.REVIEWED).values_list("target", flat=True)
            if t.removeprefix("fattoide-").isdigit()}
        # le relazioni che la fonte marca le ha già riscritte il connettore: passano solo le decisioni su di loro
        qs = Factoid.objects.filter(segment__document__in=self.vecchi).exclude(
            Q(role=DALLA_FONTE, status=ReviewStatus.UNREVIEWED) & ~Q(pk__in=decise))
        rilette = {chiave_del_modulo(x, segmento=-1, scheda=self._scheda): x for x in Factoid.objects.filter(
            segment__document__in=self.nuovi, role=DALLA_FONTE).select_related("segment").order_by("-pk")}
        doppie: list[int] = []
        if self.copia:
            qs = qs.filter(~Q(status=ReviewStatus.UNREVIEWED) | ~Q(resp__startswith=MODULO) | Q(pk__in=decise))
        else:
            self._eventi()
        coppie = []
        for f in qs.select_related("segment__document", "subject", "obj", "relation_type", "decisa_da", "event").order_by(
                "segment__document_id", "segment__index", "pk"):
            umana = f.status != ReviewStatus.UNREVIEWED or not f.resp.startswith(MODULO) or f.pk in decise
            p = self.passi.trova(f.segment_id, f.segment.document_id, anche_simile=umana)
            if f.role == DALLA_FONTE:
                x = rilette.get(chiave_del_modulo(f, segmento=-1, scheda=self._scheda))
                if x is None and f.status == ReviewStatus.REJECTED:      # rifiutata, e ora la fonte non la dà più
                    self.superate += 1
                    continue
                if x is not None and not self.copia:       # la riga con la decisione prende il posto di quella appena riletta
                    doppie.append(x.pk)
                if x is not None and (p is None or p.pk != x.segment_id):  # la fonte la dà ancora, ma in un altro passo
                    p = Passo(x.segment_id, x.segment.document_id, x.segment.index, f.segment.text, x.segment.text)
            coppie.append((f, umana, p))
        riviste = [(f, p) for f, umana, p in coppie if p and umana]
        citate: dict[int, dict[int, list[Mention]]] = defaultdict(lambda: defaultdict(list))
        for m in Mention.objects.filter(segment_id__in={f.segment_id for f, _ in riviste}).select_related("entity"):
            citate[m.segment_id][self._scheda(m.entity_id)].append(m)
        self._carica_menzioni(p.pk for _, p in riviste)
        date_nuove = {d.pk: d for d in Document.objects.filter(
            pk__in={p.documento for _, _, p in coppie if p}).only("pk", "attrs", "date_not_before", "date_not_after", "date_cert")}
        spostate, ridatate, copie = [], [], []
        for f, umana, p in coppie:
            motivo = "" if p else "il passo non c'è più"
            if p and p.simile:                             # testo cambiato: le schede della relazione devono esserci ancora
                ora = {self._scheda(m.entity_id) for m in self.menzioni_nuove[p.pk]}
                if ({self._scheda(x) for x in (f.subject_id, f.obj_id) if x} & set(citate[f.segment_id])) - ora:
                    motivo = "il testo del passo è cambiato e non cita più le stesse schede"
            if motivo:
                if umana:
                    tipo = f.relation_type.label if f.relation_type else f.role or f.kind
                    self._perso("relazione", f.segment, f"{f.subject.label} – {tipo} – {f.obj.label if f.obj else f.value}: {f.status}",
                                motivo, {
                        "kind": f.kind, "soggetto": f.subject_id, "oggetto": f.obj_id, "valore": f.value, "ruolo": f.role,
                        "tipo": f.relation_type.code if f.relation_type else "", "status": f.status, "nota": f.nota,
                        "cert": f.cert, "provenance": f.provenance, "resp": f.resp,
                        "decisa_da": f.decisa_da.get_username() if f.decisa_da else None,
                        "decisa_il": f.decisa_il.isoformat() if f.decisa_il else None,
                        **({"data_del_fatto": [str(f.not_before), str(f.not_after), f.date_cert, f.date_nota]}
                           if f.date_origine == DateOrigine.STUDIOSO else {})})
                continue
            self.conti["relazioni"] += umana
            # la data è quella del documento che attesta: se la lettura nuova l'ha cambiata, la relazione la segue
            vecchio, nuovo = f.segment.document, date_nuove[p.documento]
            if f.date_origine == DateOrigine.DOCUMENTO and not any("date_originali" in (d.attrs or {}) for d in (vecchio, nuovo)) and (
                    f.not_before, f.not_after) == (vecchio.date_not_before, vecchio.date_not_after):
                if (f.not_before, f.not_after, f.date_cert) != date_del_documento(nuovo):
                    f.not_before, f.not_after, f.date_cert = date_del_documento(nuovo)
                    ridatate.append(f)
            # decisa in Revisione, da un'anomalia: si rivede lì
            dubbio = (self._dubbio(f, p, citate[f.segment_id]) if f.status != ReviewStatus.UNREVIEWED and f.pk not in decise
                      else None)
            if (aperto := self.di_relazione.get(f.pk)) is not None:
                ora = dubbio or {"caso": aperto.caso, "fonte_ora": aperto.fonte_ora}
                tornato = ora["caso"] == Conflitto.Caso.TESTO == aperto.caso and conflitti.stesse_parole(
                    ora["fonte_ora"][0]["testo"], aperto.fonte_prima[0]["testo"])
                dubbio = None if tornato else {**ora, "fonte_prima": aperto.fonte_prima, "passo_prima": aperto.passo_prima}
            if self.copia:
                copie.append((f, p, dubbio))
            else:
                if dubbio:
                    self._conflitto_di_relazione(f, f, p, dubbio)
                f.segment_id = p.pk
                spostate.append(f)
        Factoid.objects.filter(pk__in=doppie).delete()
        Factoid.objects.bulk_update(spostate, ["segment"], batch_size=A_BLOCCHI)
        if not self.copia:
            Factoid.objects.bulk_update(ridatate, ["not_before", "not_after", "date_cert"], batch_size=A_BLOCCHI)
        self._copia_relazioni(copie, decise)

    def _dubbio(self, f: Factoid, p: Passo, citate: dict[int, list[Mention]]) -> dict | None:
        """La fonte ha cambiato ciò su cui si regge la relazione? Che cosa diceva e che cosa dice, se sì."""
        qui: dict[int, list[Mention]] = defaultdict(list)
        for m in self.menzioni_nuove[p.pk]:
            qui[self._scheda(m.entity_id)].append(m)
        schede = [self._scheda(x) for x in (f.subject_id, f.obj_id) if x]
        # conta solo ciò che marcava la fonte: le menzioni dei moduli e delle proposte accettate tornano sul passo più tardi
        sparite = [m for e in schede if e in citate and e not in qui for m in citate[e] if conflitti.della_fonte(m)]
        if sparite:
            if f.status == ReviewStatus.REJECTED:          # non dice più nemmeno le schede: il rifiuto resta e basta
                return None
            tratti = [t for m in sparite if (t := p.tratto(m.start, m.end))]
            ora = [x for x in self.menzioni_nuove[p.pk] if any(x.start < b and x.end > a for a, b in tratti)]
            return {"caso": Conflitto.Caso.SCHEDE_DEL_PASSO, "fonte_prima": conflitti.fotografa(sparite),
                    "fonte_ora": conflitti.fotografa(ora)}
        if not p.simile:
            return None
        def prova(testo, menzioni):
            tratti = [[(m.start, m.end) for m in menzioni.get(e, [])] for e in schede]
            return conflitti.prova_di_relazione(testo, tratti[0], tratti[1] if len(tratti) > 1 else tratti[0])
        prima, ora = prova(p.prima, citate), prova(p.testo, qui)
        if conflitti.stesse_parole(prima, ora):
            return None
        return {"caso": Conflitto.Caso.TESTO, "fonte_prima": [{"testo": prima}], "fonte_ora": [{"testo": ora}]}

    def _conflitto_di_relazione(self, f: Factoid, porta: Factoid, p: Passo, dubbio: dict) -> None:
        """``porta`` è la relazione che ha la decisione nella versione nuova: ``f`` stessa in una rilettura."""
        tipo = f.relation_type.label if f.relation_type else f.role or f.kind
        conflitti.apri(
            versione=self.a, dalla_versione=self.da, tipo=Conflitto.Tipo.RELAZIONE, segmento_id=p.pk, fattoide=porta,
            vale=Conflitto.Vale.DECISIONE, **{"passo_prima": p.prima, **dubbio},
            descrizione=f"{f.subject.label} – {tipo} – {f.obj.label if f.obj else f.value}",
            decisione={"stato": f.status, "schede": [x for x in (f.subject_id, f.obj_id) if x], "etichetta": tipo, "nota": f.nota,
                       "chi": f.decisa_da.get_username() if f.decisa_da else None,
                       "quando": f.decisa_il.isoformat() if f.decisa_il else None})
        self.in_conflitto["relazioni"] += 1

    def _eventi(self) -> None:
        for ev in Event.objects.filter(document__in=self.vecchi).only("pk", "document_id"):
            if nuovo := self.passi.documenti.get(ev.document_id):
                Event.objects.filter(pk=ev.pk).update(document_id=nuovo)

    def _copia_relazioni(self, copie, decise) -> None:
        from apps.factoids.relazioni import chiave_del_modulo
        from apps.quality.models import Anomaly


        def evento(x: Factoid) -> int | None:
            """L'evento fa parte della chiave solo se non è un atto: l'atto è un altro in ogni versione (REQ-MOD-04)."""
            return x.event_id if x.event_id and x.event.document_id is None else None
        presenti: dict[tuple, Factoid] = {}
        for pezzo in _a_blocchi({p.pk for _, p, _ in copie}):
            for x in Factoid.objects.filter(segment_id__in=pezzo).select_related("event").order_by("pk"):
                presenti.setdefault((chiave_del_modulo(x, scheda=self._scheda), x.provenance, evento(x)), x)
        nate: dict[int, int] = {}
        eventi: dict[tuple, Event] = {}
        for f, p, dubbio in copie:
            k = (chiave_del_modulo(f, segmento=p.pk, scheda=self._scheda), f.provenance, evento(f))
            campi = {c: getattr(f, c) for c in ("status", "nota", "decisa_da_id", "decisa_il", "relation_type_id",
                                                "tipo_proposto_id", "valore_proposto", "role", "value", "cert")}
            x = presenti.get(k)
            if x is not None:
                nate[f.pk] = x.pk
                # vale la decisione più recente: chi ha già deciso di nuovo sulla versione nuova non si tocca
                sciolta = self.relazioni_sciolte.get(x.pk)       # seguita la fonte, può essere tornata da rivedere
                if sciolta and not (f.decisa_il and f.decisa_il > sciolta):
                    continue
                if x.status == ReviewStatus.UNREVIEWED or (f.decisa_il and x.decisa_il and f.decisa_il > x.decisa_il):
                    for c, v in campi.items():
                        setattr(x, c, v)
                    x.save(update_fields=[c.removesuffix("_id") for c in campi])
                    if f.date_origine == DateOrigine.STUDIOSO:       # la data scritta da uno studioso è parte della decisione
                        Factoid.objects.filter(pk=x.pk).update(**{c: getattr(f, c) for c in DATE_A_MANO})
                    if dubbio:
                        self._conflitto_di_relazione(f, x, p, dubbio)
                continue
            ev = None
            if evento(f):
                ev = f.event
            elif f.event_id:
                chi = (f.event_id, p.documento)
                if chi not in eventi:
                    e = f.event
                    eventi[chi] = (Event.objects.filter(document_id=p.documento, event_type=e.event_type, resp=e.resp).first()
                                   or Event.objects.create(
                        document_id=p.documento, **{c: getattr(e, c) for c in (
                            "event_type", "label", "place_id", "not_before", "not_after", "provenance", "resp", "cert")}))
                ev = eventi[chi]
            x = Factoid.objects.create(segment_id=p.pk, event=ev, **campi, **{c: getattr(f, c) for c in (
                "kind", "subject_id", "obj_id", "sign", *DATE_A_MANO,
                "provenance", "resp")})
            presenti[k], nate[f.pk] = x, x.pk
            if dubbio:
                self._conflitto_di_relazione(f, x, p, dubbio)
        # le decisioni sulle anomalie di una relazione la nominano per numero: la copia ha le sue
        for a in Anomaly.objects.filter(target__in=[f"fattoide-{v}" for v in nate if v in decise],
                                        decision_status=Anomaly.DecisionStatus.REVIEWED):
            nuovo = nate[int(a.target.removeprefix("fattoide-"))]
            a.pk, a.target = None, f"fattoide-{nuovo}"
            a.key = Anomaly.make_key(a.rule, a.target)
            a.evidence = {**(a.evidence or {}), "fattoide": nuovo}
            if not Anomaly.objects.filter(version=a.version_id, key=a.key).exists():
                a.save(force_insert=True)
        self._voci("relazione", nate)

    # ---- indizi delle appartenenze (REQ-MOD-04)
    def indizi(self) -> None:
        """L'appartenenza è una sola per tutte le versioni: i suoi indizi seguono il passo in quella in uso."""
        if self.copia and not self.in_uso:
            return
        cambiati = []
        for i in Indizio.objects.filter(segment__document__in=self.vecchi).select_related(
                "segment__document", "fattoide", "appartenenza__person", "appartenenza__group").order_by("pk"):
            p = self.passi.trova(i.segment_id, i.segment.document_id, anche_simile=True)
            if p is None:
                m = i.appartenenza
                self._perso("indizio", i.segment, f"{m.person.label} – {m.group.label}: {i.tipo}", "il passo non c'è più",
                            {"appartenenza": m.pk, "indizio": i.pk, "tipo": i.tipo, "contrario": i.contrario, "nota": i.nota})
                continue
            i.segment_id = p.pk
            if self.copia and (f := i.fattoide):           # la stessa relazione, nella versione nuova
                i.fattoide = Factoid.objects.filter(
                    segment_id=p.pk, kind=f.kind, subject_id=f.subject_id, obj_id=f.obj_id, relation_type_id=f.relation_type_id).first()
            cambiati.append(i)
            self.conti["indizi"] += 1
        Indizio.objects.bulk_update(cambiati, ["segment", "fattoide"], batch_size=A_BLOCCHI)

    # ---- date trovate nel testo
    def date(self) -> None:
        S = DataNelTesto.Stato
        qs = DataNelTesto.objects.filter(segmento__document__in=self.vecchi)
        if self.copia:
            qs = qs.exclude(stato=S.PROPOSTA)
        nate: dict[int, int] = {}
        periodi: dict[int, tuple] = {}
        for d in qs.select_related("segmento__document", "decisa_da").order_by("segmento__document_id", "segmento__index", "start", "pk"):
            umana = d.stato != S.PROPOSTA
            p = self.passi.trova(d.segmento_id, d.segmento.document_id, anche_simile=umana)
            tratto = p.tratto(d.start, d.end) if p else None
            motivo = ("il passo non c'è più" if p is None else "la data non è più scritta così nel passo" if tratto is None else "")
            if not motivo:
                stessa = DataNelTesto.objects.filter(segmento_id=p.pk, start=tratto[0], end=tratto[1],
                                                     not_before=d.not_before, not_after=d.not_after).first()
                if d.stato == S.ACCETTATA and d.del_passo and DataNelTesto.objects.filter(
                        segmento_id=p.pk, stato=S.ACCETTATA, del_passo=True).exclude(pk=stessa.pk if stessa else None).exists():
                    d.del_passo = False                    # il passo nuovo ha già la sua: questa resta tra le altre
                if stessa is not None and stessa.stato == S.PROPOSTA:
                    stessa.delete()                        # proposta di nuovo dal modulo: vale la decisione già presa
                elif stessa is not None:
                    nate[d.pk] = stessa.pk
                    self.conti["date"] += umana
                    continue
            if motivo:
                if umana:
                    self._perso("data", d.segmento, f"«{d.testo}» = {d.not_before}–{d.not_after}: {d.stato}", motivo, {
                        "start": d.start, "end": d.end, "not_before": str(d.not_before), "not_after": str(d.not_after),
                        "stato": d.stato, "motivazione": d.motivazione,
                        "decisa_da": d.decisa_da.get_username() if d.decisa_da else None,
                        "decisa_il": d.decisa_il.isoformat() if d.decisa_il else None})
                continue
            self.conti["date"] += umana
            vecchia, creata_il, documento, passo_prima = d.pk, d.creata_il, d.segmento.document, d.segmento.text
            if self.copia:
                d.pk, d._state.adding = None, True
            d.segmento_id, d.start, d.end = p.pk, *tratto
            d.save()
            if self.copia:
                DataNelTesto.objects.filter(pk=d.pk).update(creata_il=creata_il)
                nate[vecchia] = d.pk
            if d.stato == S.ACCETTATA and d.del_passo:     # è la data propria del passo (REQ-ARR-32)
                Segment.objects.filter(pk=p.pk).update(date_not_before=d.not_before, date_not_after=d.not_after)
                if p.documento not in periodi:
                    periodi[p.documento] = Document.objects.values_list("date_not_before", "date_not_after").get(pk=p.documento)
                prima, ora = (documento.date_not_before, documento.date_not_after), periodi[p.documento]
                aperto = self.di_data.get(vecchia)
                if conflitti.fuori(d, ora) and (aperto is not None or (ora != prima and not conflitti.fuori(d, prima))):
                    conflitti.apri(
                        versione=self.a, dalla_versione=self.da, tipo=Conflitto.Tipo.DATA, caso=Conflitto.Caso.DATA_DOCUMENTO,
                        segmento_id=p.pk, data=d, passo_prima=passo_prima, vale=Conflitto.Vale.DECISIONE,
                        fonte_prima=aperto.fonte_prima if aperto else [{"testo": _periodo(prima)}],
                        fonte_ora=[{"testo": _periodo(ora)}],
                        descrizione=f"«{d.testo}» = {_periodo((d.not_before, d.not_after))}",
                        decisione={"stato": d.stato, "schede": [], "etichetta": _periodo((d.not_before, d.not_after)),
                                   "parole": d.testo, "nota": d.motivazione,
                                   "chi": d.decisa_da.get_username() if d.decisa_da else None,
                                   "quando": d.decisa_il.isoformat() if d.decisa_il else None})
                    self.in_conflitto["date"] += 1
        self._voci("data", nate)
        from apps.factoids.date_dei_fatti import ridata
        ridata(segment__document__in=self.nuovi)           # i passi hanno ritrovato le loro date: i fatti le seguono

    # ---- concordanze
    def concordanze(self) -> None:
        S, doc = Concordanza.Stato, self.passi.documenti
        qs = Concordanza.objects.filter(Q(documento_a__in=self.vecchi) | Q(documento_b__in=self.vecchi))
        if self.copia:
            qs = qs.exclude(stato=S.PROPOSTA)
        propri = set(self.vecchi.values_list("pk", flat=True))
        for c in qs.select_related("documento_a", "documento_b", "decisa_da").order_by("pk"):
            nuovi = [doc.get(x) if x in propri else x for x in (c.documento_a_id, c.documento_b_id)]
            if None in nuovi:
                if c.stato != S.PROPOSTA:
                    self._perso("concordanza", None, f"{c}", "uno dei documenti non c'è più", {
                        "documenti": [c.documento_a.xml_id, c.documento_b.xml_id], "relazione": c.relazione, "tavola": c.tavola,
                        "stato": c.stato, "motivazione": c.motivazione,
                        "decisa_da": c.decisa_da.get_username() if c.decisa_da else None})
                continue
            a, b = sorted(nuovi)
            self.conti["concordanze"] += c.stato != S.PROPOSTA
            gia = Concordanza.objects.filter(documento_a__in=(a, b), documento_b__in=(a, b), relazione=c.relazione).exclude(
                pk=None if self.copia else c.pk).first()
            if gia is not None:
                if gia.stato != S.PROPOSTA:
                    continue
                gia.delete()
            creata_il = c.creata_il
            if self.copia:
                c.pk, c._state.adding = None, True
            c.documento_a_id, c.documento_b_id = a, b
            c.save()
            Concordanza.objects.filter(pk=c.pk).update(creata_il=creata_il)

    # ---- proposte di marcatura
    def proposte(self) -> None:
        """Le proposte seguono la versione in uso: chi le decide lavora su quella. Il loro stato non cambia."""
        if self.copia and not self.in_uso:
            return
        qs = PropostaMenzione.objects.filter(versione=self.da).select_related("menzione")
        righe = []
        chiavi = {(x, i): (s, d) for s, d, x, i in Segment.objects.filter(document__in=self.vecchi).order_by("-pk").values_list(
            "pk", "document_id", "document__xml_id", "index")} if qs.exists() else {}
        propri = {s: d for s, d in chiavi.values()}
        for q in qs.order_by("pk"):
            s = q.segmento_id if q.segmento_id in propri else (chiavi.get((q.documento_xml_id, q.indice_segmento)) or (None,))[0]
            if s is not None and (p := self.passi.trova(s, propri[s], anche_simile=True)):
                righe.append((q, p))
        self._carica_menzioni(p.pk for _, p in righe)
        for q, p in righe:
            campi = {"segmento_id": p.pk, "indice_segmento": p.indice, "versione_id": self.a.pk}
            tratto = p.tratto(q.start, q.end)
            if tratto:
                campi.update(start=tratto[0], end=tratto[1])
            if q.menzione_id:
                t = p.tratto(q.menzione.start, q.menzione.end)
                campi["menzione_id"] = next((m.pk for m in self.menzioni_nuove[p.pk] if (m.start, m.end) == t and m.pk), None)
            if self.copia and q.menzione_creata_id:
                campi["menzione_creata_id"] = self.menzioni_di.get(q.menzione_creata_id)
            PropostaMenzione.objects.filter(pk=q.pk).update(**campi)
            self.conti["proposte"] += 1

    # ---- voci inviate a Textor
    def _voci(self, origine: str, nate: dict[int, int]) -> None:
        """Una cosa già proposta a Textor non si ripropone: la voce segue la riga che ne porta la decisione."""
        if not nate or (self.copia and not self.in_uso):
            return
        for v in VoceTextor.objects.filter(origine=origine, origine_id__in=list(nate)):
            nuovo = nate[v.origine_id]
            if nuovo != v.origine_id and not VoceTextor.objects.filter(
                    origine=origine, origine_id=nuovo, edizione=v.edizione).exists():
                VoceTextor.objects.filter(pk=v.pk).update(origine_id=nuovo)

    def _voci_delle_anomalie(self) -> None:
        """Le anomalie si ritrovano per chiave: la versione nuova ha già le sue, con le decisioni ereditate."""
        from apps.quality.models import Anomaly
        if not self.copia:                                     # in una rilettura le righe sono le stesse
            return
        inviate = VoceTextor.objects.filter(origine="anomalia").values("origine_id")
        vecchie = dict(Anomaly.objects.filter(version=self.da, pk__in=inviate).values_list("key", "pk"))
        self._voci("anomalia", {vecchie[k]: pk for k, pk in Anomaly.objects.filter(
            version=self.a, key__in=list(vecchie)).values_list("key", "pk")})

    def esegui(self) -> dict:
        self._voci_delle_anomalie()
        self.menzioni()
        self._voci("menzione", self.menzioni_di)
        self._voci("marcatura", self.menzioni_di)
        self.relazioni()
        self.indizi()
        self.date()
        self.concordanze()
        self.proposte()
        gia = set(LavoroNonRitrovato.objects.filter(versione=self.a, dalla_versione=self.da).values_list(
            "tipo", "descrizione", "passo")) if self.copia and self.persi else set()      # riportando di nuovo
        self.persi = [x for x in self.persi if (x.tipo, x.descrizione, x.passo) not in gia]
        LavoroNonRitrovato.objects.bulk_create(self.persi, batch_size=A_BLOCCHI)
        per_tipo = Counter(x.tipo for x in self.persi)
        if self.persi:
            from apps.notifications.models import Notifica
            from apps.notifications.servizi import ad_amministratori
            ad_amministratori(Notifica.Tipo.VERSIONE, f"«{self.a.source.title}»: {len(self.persi)} decisioni non ritrovate nel testo nuovo",
                              testo="; ".join(f"{x.descrizione} ({x.motivo})" for x in self.persi[:5])[:300],
                              collegamento=f"/admin/sources/lavorononritrovato/?versione__id__exact={self.a.pk}",
                              esito=Notifica.Esito.ERRORE)
        return {"conservati": {k: v for k, v in sorted(self.conti.items()) if v}, "non_ritrovati": dict(per_tipo),
                **({"in_conflitto": dict(self.in_conflitto)} if self.in_conflitto else {}),
                **({"superate": self.superate} if self.superate else {})}


def sposta(version: SourceVersion, vecchi: list[int], tenuti: Iterable[int] = ()) -> dict:
    """Durante una rilettura, quando la versione ha insieme i documenti di prima (``vecchi``) e quelli nuovi: il lavoro
    passa ai nuovi, e i vecchi si eliminano. I ``tenuti`` non sono stati rifatti e non si toccano (REQ-AGG-04)."""
    prima = Document.objects.filter(version=version, pk__in=vecchi)
    esito = _Trasferimento(version, version, prima, Document.objects.filter(version=version).exclude(pk__in=[*vecchi, *tenuti]),
                           copia=False, in_uso=True).esegui()
    prima.delete()
    return esito


@transaction.atomic
def riporta(da: SourceVersion, a: SourceVersion) -> dict:
    """Copia nella versione ``a`` ciò che è stato deciso sulla versione ``da`` della stessa fonte. Si può ripetere: ciò
    che c'è già non si raddoppia. I moduli già passati su ``da`` lavorano in ``a`` solo sui documenti cambiati
    (``apps.sources.mirata``)."""
    from apps.sources import mirata
    from apps.networks.cache import invalida
    from apps.sources.versioni import in_uso
    usata = in_uso(a.source) == a
    esito = _Trasferimento(da, a, Document.objects.filter(version=da), Document.objects.filter(version=a), copia=True,
                           in_uso=usata).esegui()
    fatto = mirata.moduli(da, a)
    conflitti.chiudi_superati(versione=a)
    a.meta = {**(a.meta or {}), "lavoro_riportato": {"da": da.pk, **esito}, "mirata": fatto}
    a.save(update_fields=["meta"])
    invalida(versioni=[a.pk])
    if usata:                                              # prima di entrare in uso non si decidono
        conflitti.avvisa(a)
    return esito


@contextmanager
def segue_la_versione_in_uso(fonti):
    """Se ciò che si fa qui dentro cambia la versione in uso di una fonte, le decisioni prese su quella di prima passano
    a quella che ne prende il posto."""
    from apps.sources.versioni import versioni_in_uso
    fonti = list({getattr(f, "pk", f) for f in fonti})
    with transaction.atomic():
        prima = {v.source_id: v for v in versioni_in_uso(fonti, anche_disattivate=True)}
        yield
        for v in versioni_in_uso(fonti, anche_disattivate=True):
            if v.source_id in prima and prima[v.source_id].pk != v.pk:
                riporta(prima[v.source_id], v)
