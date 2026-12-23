"""Disambiguazione delle menzioni di una fonte tra schede omonime (REQ-ARR-11): il modulo «disambiguazione».

Per la versione in uso di una fonte si guardano le menzioni il cui nome porta a più schede del portale, e i nomi non
marcati con lo stesso problema (il modulo «non-marcati» li scarta perché ambigui). Per ognuna ``rfm.disambiguazione``
dà a ogni scheda una probabilità con le sue prove. Ne vengono **proposte** sulle citazioni (REQ-MOD-13), con il grado
di certezza e le altre candidate, da decidere in Amministrazione → Proposte; nessuna menzione cambia da sola.

Cautele:
- una menzione già marcata si propone di spostarla solo se il contesto parla **contro** la scheda attuale (data,
  distanza, «ducatus» o «insula» prima del nome), o se si sa che le due schede sono distinte (identificativi diversi nello stesso archivio, unione
  rifiutata). Altrimenti due schede doppie della stessa persona si scambierebbero le menzioni: lì serve un'unione, e
  la cerca il «confronto di una fonte con le schede»;
- le menzioni convalidate, corrette o messe da uno studioso non si toccano;
- una proposta rifiutata torna solo verso un'altra scheda; quelle in attesa del modulo si rifanno a ogni avvio.

**Accordo con la fonte.** Per le menzioni ambigue già marcate il modulo sceglie anche senza guardare la marcatura, e
conta quante volte arriva alla stessa scheda: è la misura di quanto fidarsi delle proposte in quella fonte. Una scelta
diversa tra due schede che potrebbero essere la stessa cosa non è un errore e si conta a parte.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import replace

from django.db import transaction

from apps.factoids.citazioni import foto
from apps.factoids.models import Mention, PropostaMenzione, Provenance, ReviewStatus
from apps.prosopography.models import Arricchimento, DatoEsterno, Entity, ExternalId, Proposta
from apps.prosopography.schede import id_versioni_in_uso
from apps.quality.portal import POSTUMO, VICINI
from apps.sources.models import Document, Segment, Source
from apps.sources.non_marcate import TIPI, _canoniche
from rfm import abbinamento
from rfm import disambiguazione as dis
from rfm.avanzamento import ciclo, fasi
from rfm.errori import DatiNonValidi
from rfm.regesta import geonames_id

NOME = "disambiguazione"
#: archivi in cui due identificativi diversi vogliono dire due cose diverse
ESTERNI_CERTI = {"wikidata", "viaf", "gnd", "geonames", "pleiades"}


def _anni(da, a) -> tuple[int, int] | None:
    if da is None and a is None:
        return None
    return (da or a).year, (a or da).year


def _vite(canon: dict[int, int]) -> dict[int, tuple[int | None, int | None]]:
    """Anno di nascita e di morte dai dati esterni non rifiutati, con l'intervallo più largo."""
    vite: dict[int, list] = defaultdict(lambda: [None, None])
    for e, tipo, da, a in (DatoEsterno.objects.filter(tipo__in=["nascita", "morte"])
                           .exclude(stato=DatoEsterno.Stato.RIFIUTATO).values_list("entita_id", "tipo", "anno_da", "anno_a")):
        v = vite[canon.get(e, e)]
        if tipo == "nascita" and da is not None:
            v[0] = da if v[0] is None else min(v[0], da)
        if tipo == "morte" and a is not None:
            v[1] = a if v[1] is None else max(v[1], a)
    return {e: tuple(v) for e, v in vite.items()}


class Base:
    """Ciò che il portale sa delle schede omonime, letto una volta per tutta l'esecuzione."""

    def __init__(self, versione):
        self.cfg = abbinamento.carica()
        self.canon = _canoniche()
        self.schede = {pk: (kind, label, attrs or {}, lat, lon) for pk, kind, label, attrs, lat, lon in
                       Entity.objects.filter(kind__in=TIPI, merged_into__isnull=True)
                       .values_list("pk", "kind", "label", "attrs", "latitude", "longitude")
                       if not (attrs or {}).get("escluso_dalle_reti")}
        # tutte le menzioni che contano: versioni in uso, non rifiutate, senza le inferenze ancora da rivedere del
        # modulo «non-marcati», che vengono da questo stesso dizionario
        versioni = set(id_versioni_in_uso()) | {versione.pk}
        self.menzioni = [(self.canon.get(e, e), seg, doc, forma) for e, seg, doc, forma in
                         Mention.objects.filter(entity__kind__in=TIPI, segment__document__version_id__in=versioni)
                         .exclude(status=ReviewStatus.REJECTED)
                         .exclude(resp__startswith="non-marcati ", status=ReviewStatus.UNREVIEWED)
                         .values_list("entity_id", "segment_id", "segment__document_id", "surface")]
        forme: dict[int, set[str]] = {pk: {label, *(attrs.get("forme") or [])}
                                      for pk, (_, label, attrs, _, _) in self.schede.items()}
        for e, _, _, forma in self.menzioni:
            if e in forme:
                forme[e].add(forma)
        self.indice = dis.Indice(((pk, self.schede[pk][0], f) for pk, f in forme.items()), self.cfg)
        ambigue = self.indice.ambigue()
        self.troppe = {k for k, s in ambigue.items() if len(s) > dis.MASSIMO_CANDIDATE}
        self.ambigue = {k: s for k, s in ambigue.items() if k not in self.troppe}
        self._candidate(forme)
        self._distinte()

    def _candidate(self, forme: dict[int, set[str]]) -> None:
        interessano = {e for s in self.ambigue.values() for e in s}
        vite = _vite(self.canon)
        self.candidate: dict[int, dis.Candidata] = {}
        for e in interessano:
            tipo, label, _, lat, lon = self.schede[e]
            titoli = set()
            if tipo == "person":
                for f in forme[e]:
                    titoli |= abbinamento.analizza(f, self.cfg).titoli
            self.candidate[e] = dis.Candidata(e, tipo, label, vite.get(e, (None, None)), lat=lat, lon=lon,
                                              titoli=titoli - dis.CORTESIA)
        self.nel_passo: dict[int, set[int]] = defaultdict(set)
        self.luoghi_del_documento: dict[int, set[int]] = defaultdict(set)
        docs = set()
        for e, seg, doc, forma in self.menzioni:
            if e not in self.schede:
                continue
            self.nel_passo[seg].add(e)
            if self.schede[e][0] == "place" and self.schede[e][3] is not None:
                self.luoghi_del_documento[doc].add(e)
            c = self.candidate.get(e)
            if c is None:
                continue
            docs.add(doc)
            k = self.indice.chiave(c.tipo, forma)
            if k is None:
                continue
            if len(self.indice.schede[k]) == 1:
                c.solo_sua.add(doc)
            per_doc = c.frequenza.setdefault(k, {})
            per_doc[doc] = per_doc.get(doc, 0) + 1
        anni = {pk: x for pk, da, a in Document.objects.filter(pk__in=docs, date_not_before__isnull=False)
                .values_list("pk", "date_not_before", "date_not_after") if (x := _anni(da, a))}
        visti = set()
        for e, seg, doc, _ in self.menzioni:
            c = self.candidate.get(e)
            if c is None or (e, seg) in visti:
                continue
            visti.add((e, seg))
            if doc in anni:
                c.anni[doc] = anni[doc]
            for y in self.nel_passo[seg]:
                if y != e:
                    c.accanto.setdefault(y, set()).add(doc)

    def _distinte(self) -> None:
        """Le coppie che si sanno distinte e quelle di cui si è già proposta l'unione."""
        self.esterni: dict[int, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
        for e, schema, valore in ExternalId.objects.filter(ignored=False, scheme__in=ESTERNI_CERTI).values_list(
                "entity_id", "scheme", "value"):
            e = self.canon.get(e, e)
            if e in self.candidate:
                self.esterni[e][schema].add(geonames_id(valore) or valore if schema == "geonames" else valore)
        self.rifiutate, self.da_unire = set(), set()
        for a, b, stato in Proposta.objects.filter(tipo="unisci", bersaglio__isnull=False).values_list(
                "entita_id", "bersaglio_id", "stato"):
            coppia = frozenset((self.canon.get(a, a), self.canon.get(b, b)))
            if stato == Proposta.Stato.RIFIUTATA:
                self.rifiutate.add(coppia)
            elif stato == Proposta.Stato.IN_ATTESA:
                self.da_unire.add(coppia)

    def distinte(self, a: int, b: int) -> bool:
        if frozenset((a, b)) in self.rifiutate:
            return True
        x, y = self.esterni.get(a, {}), self.esterni.get(b, {})
        return any(not (x[s] & y[s]) for s in x.keys() & y.keys())

    def contesto(self, seg: dict, start: int, end: int, k, attuale=None, dall_edizione=False) -> dis.Contesto:
        candidate = self.ambigue[k]
        accanto = self.nel_passo.get(seg["pk"], set()) - candidate
        x = dis.Contesto(seg["document_id"], k, attuale=attuale, dall_edizione=dall_edizione, accanto=accanto,
                         anni=_anni(seg["date_not_before"], seg["date_not_after"])
                         or _anni(seg["document__date_not_before"], seg["document__date_not_after"]))
        testo = seg["text"]
        if k[0] == "person":
            x.postumo = bool(POSTUMO.search(testo[max(0, start - VICINI):start]))
            propri = abbinamento.analizza(testo[start:end], self.cfg).titoli      # quelli dentro il nome li hanno tutte
            x.titoli = dis.titoli_accanto(testo, start, end, seg["tratti"], self.cfg) - propri
        elif k[0] == "place":
            x.qualifica = dis.qualifica_prima(testo, start)
            qui = {e for e in accanto if self.schede[e][0] == "place" and self.schede[e][3] is not None}
            altri = qui or (self.luoghi_del_documento.get(seg["document_id"], set()) - candidate)
            x.luoghi = [self.schede[e][3:5] for e in altri if self.schede[e][4] is not None]
        return x

    def giudica(self, x: dis.Contesto) -> dis.Esito:
        return dis.giudica(x, [self.candidate[e] for e in sorted(self.ambigue[x.chiave])])


def _avviso(e: dis.Esito) -> dict:
    """Ciò che la casella delle proposte mostra: certezza, candidate e prove. Il messaggio è nella nota."""
    return {"codice": NOME, "livello": "info", "messaggio": "", "modulo": f"{NOME} {dis.VERSIONE}",
            "certezza": e.certezza, "probabilita": e.migliore.probabilita, "nessuna": e.nessuna,
            "candidate": [{"id": v.scheda.id, "label": v.scheda.etichetta, "probabilita": v.probabilita,
                           "prove": [{"nome": c["nome"], "valore": c["valore"], "peso": c["peso"]} for c in v.campi]}
                          for v in e.voti]}


@transaction.atomic
def disambigua(lavoro: Arricchimento) -> dict:
    from apps.sources.opzioni import valori
    from apps.sources.versioni import in_uso
    op = valori("enricher", NOME)
    autore = lavoro.avviato_da
    if autore is None:
        raise DatiNonValidi("serve l'amministratore che avvia il modulo: le proposte portano il suo nome")
    fonte = Source.objects.get(pk=lavoro.parametri["fonte"])
    versione = in_uso(fonte)
    if versione is None:
        raise DatiNonValidi(f"«{fonte.title}» non ha versioni importate")
    soglia = float(op["soglia_proposta"])
    in_attesa = PropostaMenzione.objects.filter(versione=versione, stato=PropostaMenzione.Stato.IN_ATTESA)
    rifatte = in_attesa.filter(avvisi__contains=[{"codice": NOME}]).delete()[0]

    with fasi("schede omonime", "menzioni e contesto", pesi=(2, 3)) as fase:
        base = Base(versione)
        canon = base.canon
        # tratti con una proposta di qualcuno in attesa, e tratti rifiutati per una scheda; dal documento e dal posto
        # del passo, che restano gli stessi anche dopo una rielaborazione
        aspettano, rifiutate = defaultdict(list), defaultdict(list)
        for p in PropostaMenzione.objects.filter(versione=versione).exclude(stato=PropostaMenzione.Stato.ACCETTATA):
            posto = (p.documento_xml_id, p.indice_segmento)
            if p.stato == PropostaMenzione.Stato.IN_ATTESA:
                aspettano[posto].append((p.start, p.end))
            else:
                rifiutate[posto].append((p.start, p.end, canon.get(p.entita_id, p.entita_id)))
        per_passo = defaultdict(list)
        for m in Mention.objects.filter(segment__document__version=versione).select_related("entity"):
            per_passo[m.segment_id].append(m)

        fase("menzioni e contesto")
        esito = {"fonte": fonte.title, "versione": versione.pk, "nomi_ambigui": len(base.ambigue),
                 "nomi_con_troppe_schede": len(base.troppe), "menzioni_ambigue": 0, "nomi_non_marcati_ambigui": 0,
                 "proposte": 0, "di_cui_correzioni": 0, "per_certezza": {}, "incerte": 0, "forse_schede_doppie": 0,
                 "gia_proposte_o_rifiutate": 0, "proposte_rifatte": rifatte,
                 "accordo_con_la_fonte": {"concordi": 0, "discordi": 0, "forse_schede_doppie": 0, "senza_scelta": 0}}
        per_certezza: dict[str, int] = defaultdict(int)
        nuove: list[PropostaMenzione] = []
        segmenti = list(Segment.objects.filter(document__version=versione).order_by("pk").values(
            "pk", "index", "text", "document_id", "date_not_before", "date_not_after", "document__xml_id",
            "document__date_not_before", "document__date_not_after"))

        def diverse(e: dis.Esito, attuale: int) -> bool:
            """La scheda attuale e la migliore sono davvero due cose diverse, o forse due schede della stessa?"""
            migliore = e.migliore.scheda.id
            return frozenset((attuale, migliore)) not in base.da_unire and (
                next(y for y in e.voti if y.scheda.id == attuale).contro or base.distinte(attuale, migliore))

        def scegli(seg: dict, start: int, end: int, k, m: Mention | None) -> None:
            attuale = canon.get(m.entity_id, m.entity_id) if m else None
            x = base.contesto(seg, start, end, k, attuale, bool(m) and m.provenance != Provenance.INFERENCE)
            if m:
                senza = base.giudica(replace(x, attuale=None))
                accordo = esito["accordo_con_la_fonte"]
                if senza.certezza == "low":
                    accordo["senza_scelta"] += 1
                elif senza.migliore.scheda.id == attuale:
                    accordo["concordi"] += 1
                else:
                    accordo["discordi" if diverse(senza, attuale) else "forse_schede_doppie"] += 1
            e = base.giudica(x)
            v = e.migliore
            if v.probabilita < soglia or not v.a_favore:
                esito["incerte"] += 1
                return
            if v.scheda.id == attuale:
                return                                                # la marcatura della fonte regge
            if m:
                ora = next(y for y in e.voti if y.scheda.id == attuale)
                if not diverse(e, attuale):
                    esito["forse_schede_doppie"] += 1
                    return
            posto = (seg["document__xml_id"], seg["index"])
            if any(start < b and a < end for a, b in aspettano[posto]) or any(
                    start < b and a < end and s == v.scheda.id for a, b, s in rifiutate[posto]):
                esito["gia_proposte_o_rifiutate"] += 1
                return
            nota = (f"Proposta dal modulo «{NOME}»: {dis.descrivi(e)}. "
                    + (f"Contro la scheda attuale: {_contro(ora)}." if m and ora.contro else ""))
            nuove.append(PropostaMenzione(
                autore=autore, versione=versione, segmento_id=seg["pk"], documento_xml_id=posto[0], indice_segmento=posto[1],
                start=start, end=end, testo=seg["text"][start:end][:500], entita_id=v.scheda.id, menzione=m,
                prima=[foto(m)] if m else [], avvisi=[_avviso(e)], nota=nota.strip()))
            per_certezza[dis.CERTEZZE[e.certezza]] += 1
            esito["di_cui_correzioni"] += bool(m)

        for seg in ciclo(segmenti, fase="menzioni e contesto"):
            menzioni = per_passo.get(seg["pk"], [])
            seg["tratti"] = [(m.start, m.end) for m in menzioni if m.status != ReviewStatus.REJECTED]
            for m in menzioni:
                if m.status != ReviewStatus.UNREVIEWED or m.provenance == Provenance.INTERPRETATION:
                    continue
                k = base.indice.chiave(m.entity.kind, m.surface)
                if k not in base.ambigue or canon.get(m.entity_id, m.entity_id) not in base.ambigue[k]:
                    continue
                esito["menzioni_ambigue"] += 1
                scegli(seg, m.start, m.end, k, m)
            if op["non_marcati"]:
                for start, end, k in base.indice.trova(seg["text"], seg["tratti"]):
                    if k in base.ambigue:
                        esito["nomi_non_marcati_ambigui"] += 1
                        scegli(seg, start, end, k, None)
        # bulk_create non manda i segnali: una notifica sola, quella dell'arricchimento finito, e non una per proposta
        PropostaMenzione.objects.bulk_create(nuove, batch_size=1000)
        esito["proposte"], esito["per_certezza"] = len(nuove), dict(per_certezza)
    return esito


def _contro(v: dis.Voto) -> str:
    return "; ".join(f"{c['nome']}: {c['valore']}" for c in v.campi if c["peso"] < 0 and c["campo"] in dis.CONTRARI)
