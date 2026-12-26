"""Rielaborare solo i documenti cambiati (REQ-AGG-04, docs/versioni-e-schema.md).

Di ogni documento si conserva l'impronta di ciò che il connettore vi ha letto: testo dei passi, marcature con la scheda a
cui portano, relazioni marcate, date e metadati (:func:`impronte`). Due letture con la stessa impronta hanno dato lo
stesso documento, qualunque sia il file da cui vengono. Serve in due casi:

- **rilettura** (``services.rielabora_versione``): i documenti con la stessa impronta restano dove sono, con i loro
  numeri e con tutto ciò che vi è stato deciso; si rifanno solo gli altri;
- **versione nuova** (:func:`moduli`): i risultati dei moduli non ancora rivisti (nomi e date non marcati, coreferenza,
  relazioni dalle formule) passano dai documenti uguali com'erano, e i moduli lavorano solo su quelli cambiati o nuovi.
  Le decisioni degli studiosi le porta ``apps.sources.conservazione``, da tutti i documenti.

Nel dubbio si rifà: un documento senza impronta (letto prima che si conservasse) o con la chiave ripetuta nella fonte conta
come cambiato, e se un modulo ha cambiato versione rilegge tutta l'edizione.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from django.conf import settings
from django.db.models import F, Min

from apps.factoids.models import Event, Factoid, Mention, PropostaMenzione, ReviewStatus
from apps.sources.models import DataNelTesto, Document, Segment, SourceVersion

#: da aumentare quando ``services._costruisci`` salva in modo diverso ciò che il connettore legge: i documenti si rifanno.
#: Un campo nuovo in ``rfm.model`` o tra i metadati di un documento entra nell'impronta da sé.
LETTURA = 1
#: numeri progressivi nella fonte e dati del file: cambiano anche se il documento è lo stesso
_DEL_DOCUMENTO = {"file", "sha256"}
_DEL_PASSO = {"id", "source_id", "index"}
_DELLA_MENZIONE = {"id", "segment_id"}
_DELLA_RELAZIONE = {"segment_id"}
A_BLOCCHI = 200              # documenti alla volta


# ------------------------------------------------------------------ che cosa si è letto in un documento
def _senza(x, campi: set[str]) -> dict:
    return {k: v for k, v in vars(x).items() if k not in campi}


def impronte(corpus, schede: dict, date_tenute: set[str]) -> dict[str, str]:
    """L'impronta di ogni documento letto, per sezione (``Segment.div``). ``schede`` dà la scheda del portale di ogni voce:
    se una voce porta ora a un'altra scheda, il documento che la cita è cambiato."""
    passi, menzioni, relazioni = defaultdict(list), defaultdict(list), defaultdict(list)
    for s in corpus.segments:
        passi[s.div].append(s)
    for m in corpus.mentions:
        menzioni[m.segment_id].append(m)
    for r in corpus.relations:
        relazioni[r.segment_id].append(r)

    def scheda(voce):
        return schede[voce].pk if voce in schede else None

    out = {}
    for div in [*corpus.documents, *(d for d in passi if d not in corpus.documents)]:
        d = corpus.documents.get(div)
        h = hashlib.sha256()

        def scrivi(*dati):
            h.update(json.dumps(dati, ensure_ascii=False, sort_keys=True, default=_ordinato).encode())
            h.update(b"\n")
        scrivi(LETTURA, div, div in date_tenute)
        if d is None:                                      # una sezione di cronaca: il titolo viene dall'opera
            scrivi(corpus.meta.get("title", ""))
        else:
            scrivi({k: v for k, v in d.items() if k not in _DEL_DOCUMENTO}, scheda((d.get("attrs") or {}).get("luogo")))
        primo = passi[div][0].index if passi[div] else 0
        for s in passi[div]:
            scrivi(s.index - primo, _senza(s, _DEL_PASSO))
            for m in menzioni[s.id]:
                scrivi("menzione", _senza(m, _DELLA_MENZIONE), scheda(m.entity_id))
            for r in relazioni[s.id]:
                scrivi("relazione", _senza(r, _DELLA_RELAZIONE), scheda(r.subject_id), scheda(r.object_id))
        out[div] = h.hexdigest()
    return out


def _ordinato(x):
    return sorted(x) if isinstance(x, (set, frozenset)) else str(x)


def _per_chiave(versione: SourceVersion) -> dict[str, tuple]:
    """I documenti che si possono riconoscere: chiave non ripetuta e impronta conservata."""
    righe = list(versione.documents.values_list("xml_id", "pk", "impronta", "date_not_before", "date_not_after", "date_cert"))
    quante = Counter(r[0] for r in righe)
    return {r[0]: r[1:] for r in righe if quante[r[0]] == 1 and r[2]}


# ------------------------------------------------------------------ rilettura
def da_tenere(versione: SourceVersion, chiavi: dict[str, str], lette: dict[str, str]) -> dict[str, int]:
    """Sezione → documento già nel portale, per quelli in cui la rilettura non cambia niente. ``chiavi`` dà la chiave
    (``xml_id``) di ogni sezione letta."""
    quante, presenti = Counter(chiavi.values()), _per_chiave(versione)
    return {div: presenti[x][0] for div, x in chiavi.items()
            if quante[x] == 1 and x in presenti and presenti[x][1] == lette[div]}


def riallinea(versione: SourceVersion, tenuti: dict[int, int]) -> None:
    """I passi sono numerati di seguito in tutta la fonte: se un documento prima si allunga o si accorcia, quelli dopo
    cambiano solo numero. ``tenuti`` dà per ogni documento il numero che il suo primo passo ha adesso."""
    primi = dict(Segment.objects.filter(document__version=versione).order_by().values_list("document_id").annotate(Min("index")))
    chiavi = dict(versione.documents.values_list("pk", "xml_id"))
    for doc, primo in tenuti.items():
        if scarto := primo - primi.get(doc, primo):
            Segment.objects.filter(document=doc).update(index=F("index") + scarto)
            PropostaMenzione.objects.filter(versione=versione, documento_xml_id=chiavi[doc]).update(
                indice_segmento=F("indice_segmento") + scarto)


# ------------------------------------------------------------------ versione nuova
@dataclass(frozen=True)
class Differenza:
    """I documenti di una versione rispetto a quelli di un'altra della stessa fonte."""
    uguali: dict[int, int]       # documento di prima → lo stesso nella versione nuova
    da_rifare: list[int]         # documenti della versione nuova, cambiati o mai visti
    nuovi: int
    tolti: int

    def conti(self) -> dict[str, int]:
        return {"uguali": len(self.uguali), "cambiati": len(self.da_rifare) - self.nuovi, "nuovi": self.nuovi, "tolti": self.tolti}


def differenza(da: SourceVersion, a: SourceVersion) -> Differenza:
    prima, ora = _per_chiave(da), _per_chiave(a)
    # la data conta com'è adesso: una decisione può averla tolta o rimessa in una sola delle due versioni
    uguali = {prima[x][0]: ora[x][0] for x in ora if x in prima and prima[x][1:] == ora[x][1:]}
    presi = set(uguali.values())
    chiavi_da, chiavi_a = (dict(v.documents.values_list("pk", "xml_id")) for v in (da, a))
    prima_c, ora_c = Counter(chiavi_da.values()), Counter(chiavi_a.values())
    return Differenza(uguali, [pk for pk in sorted(chiavi_a) if pk not in presi],
                      (ora_c - prima_c).total(), (prima_c - ora_c).total())


def _clona(x, **campi):
    """Una riga nuova uguale a ``x``, salvo ``campi``."""
    tipo = type(x)
    return tipo(**{f.attname: getattr(x, f.attname) for f in tipo._meta.concrete_fields if not f.primary_key} | campi)


class _Copia:
    """Porta nei documenti uguali ciò che i moduli avevano trovato e nessuno ha ancora rivisto."""

    def __init__(self, uguali: dict[int, int]):
        self.uguali = uguali

    def _blocchi(self):
        vecchi = sorted(self.uguali)
        for i in range(0, len(vecchi), A_BLOCCHI):
            pezzo = vecchi[i:i + A_BLOCCHI]
            passi: dict[int, list[int]] = defaultdict(list)
            for pk, doc in Segment.objects.filter(document__in=[*pezzo, *(self.uguali[d] for d in pezzo)]).order_by(
                    "document_id", "index", "pk").values_list("pk", "document_id"):
                passi[doc].append(pk)
            yield pezzo, {x: y for d in pezzo for x, y in zip(passi[d], passi[self.uguali[d]], strict=True)}

    def menzioni(self, resp: str) -> int:
        n = 0
        for _, passo in self._blocchi():
            nuove = [_clona(m, segment_id=passo[m.segment_id]) for m in Mention.objects.filter(
                segment__in=list(passo), resp=resp, status=ReviewStatus.UNREVIEWED).order_by("pk")]
            n += len(Mention.objects.bulk_create(nuove, batch_size=2000))
        return n

    def date(self) -> int:
        n = 0
        for _, passo in self._blocchi():
            nuove = [_clona(d, segmento_id=passo[d.segmento_id]) for d in DataNelTesto.objects.filter(
                segmento__in=list(passo), stato=DataNelTesto.Stato.PROPOSTA).order_by("pk")]
            n += len(DataNelTesto.objects.bulk_create(nuove, batch_size=2000))
        return n

    def relazioni(self) -> int:
        """Relazioni e atti del modulo. Ciò che è già stato portato con una decisione non si raddoppia."""
        from apps.factoids.relazioni import MODULO, chiave_del_modulo
        n = 0
        for pezzo, passo in self._blocchi():
            gia = {(e.document_id, e.event_type): e.pk for e in Event.objects.filter(
                document__in=[self.uguali[d] for d in pezzo], resp__startswith=MODULO)}
            atti: dict[int, int] = {}
            da_creare = []
            for e in Event.objects.filter(document__in=pezzo, resp__startswith=MODULO).order_by("pk"):
                nuovo = self.uguali[e.document_id]
                if (nuovo, e.event_type) in gia:
                    atti[e.pk] = gia[nuovo, e.event_type]
                else:
                    da_creare.append((e.pk, _clona(e, document_id=nuovo)))
            Event.objects.bulk_create([e for _, e in da_creare], batch_size=2000)
            atti |= {pk: e.pk for pk, e in da_creare}
            presenti = {chiave_del_modulo(f) for f in Factoid.objects.filter(segment__in=list(passo.values()), resp__startswith=MODULO)}
            nuovi = [_clona(f, segment_id=passo[f.segment_id], event_id=atti.get(f.event_id, f.event_id))
                     for f in Factoid.objects.filter(segment__in=list(passo), resp__startswith=MODULO,
                                                     status=ReviewStatus.UNREVIEWED).order_by("pk")
                     if chiave_del_modulo(f, segmento=passo[f.segment_id]) not in presenti]
            n += len(Factoid.objects.bulk_create(nuovi, batch_size=2000))
        return n


def moduli(da: SourceVersion, a: SourceVersion) -> dict:
    """I moduli già passati su ``da`` valgono anche per ``a``: copia dai documenti uguali, lavoro nuovo sugli altri. Un
    modulo già passato su ``a`` non si ripete. Non parte nessun modulo che su ``da`` non fosse mai stato usato.

    I nomi mai visti e le menzioni tra schede omonime restano fuori: le loro proposte seguono già la versione in uso, ma
    per cercarne altre rileggono tutto il portale e portano il nome di chi li avvia."""
    fatti = dict(((a.meta or {}).get("mirata") or {}).get("moduli") or {})
    diff = differenza(da, a)
    copia, tutti = _Copia(diff.uguali), [*diff.uguali.values(), *diff.da_rifare]
    for nome, passo in (("coreferenza", _coreferenza), ("nomi", _nomi), ("date", _date), ("relazioni", _relazioni)):
        if nome not in fatti and (esito := passo(da, a, copia, diff.da_rifare, tutti)) is not None:
            fatti[nome] = esito
    return {"rispetto_a": da.pk, "documenti": diff.conti(), "moduli": fatti}


def _coreferenza(da, a, copia: _Copia, da_rifare, tutti) -> dict | None:
    from apps.sources.enrichment import apply_coreference_rule
    usate = set(Mention.objects.filter(segment__document__version=da, resp__startswith="rfm.coref").values_list(
        "resp", flat=True).distinct())
    if not usate or Mention.objects.filter(segment__document__version=a, resp__startswith="rfm.coref",
                                           status=ReviewStatus.UNREVIEWED).exists():
        return None
    copiate = trovate = 0
    for path in sorted(Path(settings.RFM_CONFIG_DIR).glob("coref_*.json")):
        regola = json.loads(path.read_text(encoding="utf-8"))
        resp = f"{regola['module']} v{regola['version']}"
        stessa = resp in usate
        if not stessa and not any(r.startswith(f"{regola['module']} v") for r in usate):
            continue
        if stessa:
            copiate += copia.menzioni(resp)
        try:
            trovate += apply_coreference_rule(a, path, da_rifare if stessa else tutti)
        except ValueError:                                 # la fonte non ha più la voce a cui la regola riconduce
            continue
    return {"copiate": copiate, "trovate": trovate}


def _passi(documenti: list[int]) -> list[tuple[int, str]]:
    return list(Segment.objects.filter(document__in=documenti).order_by("pk").values_list("pk", "text"))


def _nomi(da, a, copia: _Copia, da_rifare, tutti) -> dict | None:
    from apps.sources import non_marcate as modulo
    from apps.sources.opzioni import valori
    da_rivedere = {"resp__startswith": f"{modulo.NOME} ", "status": ReviewStatus.UNREVIEWED}
    usati = Mention.objects.filter(segment__document__version=da, resp__startswith=f"{modulo.NOME} ")
    if not usati.exists() or Mention.objects.filter(segment__document__version=a, **da_rivedere).exists():
        return None
    resp = modulo.resp_dei_nomi()
    stesso = not usati.filter(status=ReviewStatus.UNREVIEWED).exclude(resp=resp).exists()
    if not valori("enricher", modulo.NOME)["nomi"]:        # spento nelle opzioni: resta ciò che c'era
        return {"copiati": copia.menzioni(resp), "trovati": 0}
    copiati = copia.menzioni(resp) if stesso else 0
    documenti = da_rifare if stesso else tutti
    trovati = modulo.nomi(a, _passi(documenti), documenti)["menzioni_inferite"] if documenti else 0
    return {"copiati": copiati, "trovati": trovati}


def _date(da, a, copia: _Copia, da_rifare, tutti) -> dict | None:
    from apps.sources import non_marcate as modulo
    from apps.sources.opzioni import valori
    S = DataNelTesto.Stato
    usate = DataNelTesto.objects.filter(segmento__document__version=da)
    if not usate.exists() or DataNelTesto.objects.filter(segmento__document__version=a, stato=S.PROPOSTA).exists():
        return None
    op = valori("enricher", modulo.NOME)
    if not op["date"]:
        return {"copiate": copia.date(), "trovate": 0}
    stesso = not usate.filter(stato=S.PROPOSTA).exclude(resp=modulo.resp_delle_date()).exists()
    copiate = copia.date() if stesso else 0
    documenti = da_rifare if stesso else tutti
    trovate = modulo.date(a, _passi(documenti), **modulo.opzioni_delle_date(op), documenti=documenti)["date_proposte"] if documenti else 0
    return {"copiate": copiate, "trovate": trovate}


def _relazioni(da, a, copia: _Copia, da_rifare, tutti) -> dict | None:
    from apps.factoids import relazioni as modulo
    usato = (da.meta or {}).get("relazioni")
    if not usato or (a.meta or {}).get("relazioni"):
        return None
    if not modulo.e_attuale(usato):                        # il modulo è cambiato: rilegge tutto
        esito = modulo.applica(a)
        return {"copiate": 0, "trovate": _trovate(esito)}
    copiate = copia.relazioni()
    return {"copiate": copiate, "trovate": _trovate(modulo.applica(a, documenti=da_rifare))}


def _trovate(esito: dict) -> int:
    return sum(v for k, v in esito.items() if isinstance(v, int) and k not in (
        "atti", "luogo_di_emissione", "gia_rivisti", "gia_nella_fonte"))
