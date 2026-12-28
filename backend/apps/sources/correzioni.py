"""Le correzioni decise nel portale su un'edizione, per i suoi curatori (REQ-ARR-06, docs/correzioni-curatori.md).

Entra solo ciò che una persona ha deciso e che la versione in uso non dice ancora:

- nomi: marcature proposte e accettate (REQ-MOD-13), nomi non marcati convalidati, menzioni ricondotte a un'altra scheda o
  rifiutate;
- date scritte nel testo e accettate (REQ-ARR-32);
- voci dell'indice: unioni, identificazioni che ne seguono e cambi di tipo;
- relazioni marcate dalla fonte e poi corrette o rifiutate (REQ-ARR-17);
- anomalie dell'edizione riviste (REQ-VAL-G9): date messe da parte, difetti di marcatura e del file.

Il testo non si corregge (REQ-CON-04). Restano fuori ciò che è rinviato, ciò che è in conflitto con la fonte aggiornata
(REQ-AGG-05) e le unioni fatte da una regola. I nomi di chi ha deciso non escono, i motivi sì.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass

from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from apps.factoids.citazioni import TIPI as NOMI_TIPI
from apps.factoids.models import Conflitto, Factoid, Mention, PropostaMenzione, Provenance, ReviewStatus
from apps.factoids.relazioni import DALLA_FONTE
from apps.prosopography.divisioni import DIVISA_DA
from apps.prosopography.models import Entity, ExternalId
from apps.quality.effetti import D, oggetti
from apps.quality.models import Anomaly
from apps.sources import conflitti
from apps.sources.models import DataNelTesto, Document, Segment, Source, SourceVersion, VoceTextor
from apps.sources.non_marcate import _canoniche
from apps.sources.versioni import in_uso
from rfm.correzioni import FORMATI, TIPI, Correzione, scrivi
from rfm.errori import DatiNonValidi

INTORNO = 90                 # caratteri del passo prima e dopo le parole
CERTEZZE = {"high": "alta", "medium": "media", "low": "bassa"}
#: chi firma nella storia di una scheda le unioni che nessuno ha deciso (``unioni_automatiche``)
REGOLA = "regola"
UNIONI = {"unisci", "separa", "inverti", "sposta"}
_WD = re.compile(r"(Q\d+)$")
_EREDITATA = re.compile(r"^(dalla versione \d+: )+")
#: regole per cui solo queste decisioni dicono che l'edizione va corretta: «va bene» direbbe il contrario
SE_DECISO = {
    **dict.fromkeys(("clausola_discordante", "indizione_discordante", "anno_di_regno_discordante", "intervallo_date_invertito",
                     "data_implausibile", "data_fuori_arco_edizione", "marcatura_tipo_sospetto", "luogo_senza_riferimento"), {D.REJECT}),
    **dict.fromkeys(("voce_di_rinvio", "identificativo_condiviso_persone", "identificativo_condiviso_luoghi",
                     "identificativo_condiviso_luoghi_variante"), {D.KEEP_BOTH}),
}
#: difetti del file: c'è solo da prenderne visione, e chi li ha visti senza rinviarli li conferma
DIFETTI = {"riferimento_rotto", "riferimento_luogo_locale", "riferimento_persona_sconosciuto", "menzione_senza_sameAs",
           "coordinate_non_valide", "uri_segnaposto", "certezza_non_riconosciuta", "responsabile_non_descritto",
           "relazione_scheda_ignota", "relazione_incompleta", "data_non_normalizzabile", "metadati_mancanti", "schema_non_valido"}


def _giorno(quando) -> str:
    return timezone.localtime(quando).date().isoformat() if quando else ""


def _periodo(da, a) -> str:
    return str(da or a or "") if da == a or not (da and a) else f"{da} – {a}"


@dataclass
class Decisione:
    """Una correzione con ciò che serve a proporla a Textor (``verso_textor``)."""
    correzione: Correzione
    #: come si chiama tra le voci inviate a Textor: prima il nome di chi la propone già, per ultimo il suo
    chiavi: list[tuple[str, int]]
    segmento: Segment | None = None
    tratto: tuple[int, int] | None = None
    documento: int | None = None           # per ciò che riguarda un documento intero


class _Raccolta:
    def __init__(self, v: SourceVersion, canon: dict[int, int] | None = None):
        self.v, self.slug = v, v.source.slug
        self.righe: list[tuple[tuple, Decisione]] = []
        self.canon = _canoniche() if canon is None else canon
        self.membri: dict[int, set[int]] = defaultdict(set)
        for pk, c in self.canon.items():
            self.membri[c] |= {pk, c}
        aperti = Conflitto.objects.filter(versione=v, stato=Conflitto.Stato.APERTO)
        self.sospese = aperti.count()
        self.tratti = {(c.segmento_id, c.start, c.end) for c in aperti if c.tipo == Conflitto.Tipo.MENZIONE}
        self.in_conflitto = {(c.tipo, c.data_id or c.fattoide_id) for c in aperti}
        edizioni = v.source.edizioni.filter(portale="textor").values("codice")
        self.inviate = {(x.origine, x.origine_id): x for x in VoceTextor.objects.filter(edizione__in=edizioni)
                        .select_related("invio").order_by("pk")}

    # ---- schede
    def scheda(self, pk: int) -> int:
        return self.canon.get(pk, pk)

    def gruppo(self, pk: int) -> set[int]:
        return self.membri.get(self.scheda(pk)) or {pk}

    def _carica_schede(self) -> None:
        """Le schede che l'edizione cita o elenca, con quelle unite a loro."""
        citate = set(Mention.objects.filter(segment__document__version=self.v).values_list("entity_id", flat=True).distinct())
        elencate = set(ExternalId.objects.filter(scheme="source", value__startswith=f"{self.slug}#").values_list("entity_id", flat=True))
        della_fonte = set(self._della_fonte().values_list("entity_id", flat=True).distinct())
        self.dell_edizione = della_fonte | elencate
        tutte = {x for pk in citate | elencate for x in self.gruppo(pk)}
        self.schede = Entity.objects.in_bulk(tutte)
        self.chiavi: dict[int, list[str]] = defaultdict(list)
        self.wd: dict[int, dict[str, int]] = defaultdict(dict)
        for pk, eid, schema, valore in ExternalId.objects.filter(
                entity_id__in=tutte, scheme__in=("source", "wikidata"), ignored=False).order_by("pk").values_list(
                "pk", "entity_id", "scheme", "value"):
            if schema == "source":
                self.chiavi[eid].append(valore)
            elif q := _WD.search(valore.strip()):
                self.wd[eid].setdefault(q.group(1), pk)

    def _della_fonte(self):
        """Le menzioni che marca la fonte, senza quelle dei moduli e degli studiosi."""
        moduli = Q(provenance=Provenance.INTERPRETATION)
        for m in conflitti.MODULI_SUI_NOMI:
            moduli |= Q(resp__startswith=m)
        return Mention.objects.filter(segment__document__version=self.v).exclude(moduli)

    def _primi_passi(self, schede: set[int]) -> dict[int, Mention]:
        """Per ogni scheda, il primo passo in cui la fonte la marca."""
        if not schede:
            return {}
        return {m.entity_id: m for m in self._della_fonte().filter(entity_id__in=schede).select_related(
            "segment__document").order_by("entity_id", "segment__index", "start").distinct("entity_id")}

    def voce(self, pk: int) -> str:
        """La voce dell'indice dell'edizione, o dell'indice comune del portale d'origine, che sta su questa scheda. Le chiavi
        con una barra le costruisce il connettore per i nomi senza indice: per i curatori non sono voci."""
        for valore in self.chiavi[pk]:
            fonte, _, chiave = valore.partition("#")
            if chiave and "/" not in chiave and (fonte == self.slug or (
                    fonte.startswith("mm-") and self.v.source.connector == "mezzogiorno-medievale")):
                return f"#{chiave}" if fonte == self.slug else valore
        return ""

    def descrivi(self, pk: int, tipo: bool = True) -> str:
        """Nome, tipo, voce dell'indice e Wikidata di una scheda, per chi non vede il portale."""
        e = self.schede.get(self.scheda(pk)) or Entity.objects.filter(pk=self.scheda(pk)).first()
        if e is None:
            return "una scheda che non c'è più"
        gruppo = sorted(self.gruppo(pk), key=lambda x: (x != e.pk, x))
        voci = [x for g in gruppo if (x := self.voce(g))]
        qid = {q for g in gruppo for q in self.wd[g]}
        dettagli = [*([NOMI_TIPI.get(e.kind, e.kind)] if tipo else []), *([f"voce {', '.join(voci)}"] if voci else []),
                    *([f"Wikidata {next(iter(qid))}"] if len(qid) == 1 else [])]
        return e.label + (f" ({'; '.join(dettagli)})" if dettagli else "")

    # ---- righe
    def aggiungi(self, tipo: str, cosa: str, numero: int, nell_edizione: str, proposta: str, seg: Segment | None = None,
                 tratto: tuple[int, int] | None = None, textor: list[tuple[str, int]] | None = None, doc: int | None = None,
                 **altro) -> None:
        c = Correzione(f"{cosa}:{numero}", tipo, nell_edizione, proposta, **altro)
        if seg is not None:
            c.documento, c.titolo, c.passo = seg.document.xml_id, seg.document.title, self._passo(seg)
            if tratto:
                a, b = tratto
                t = seg.text
                i, j = max(0, a - INTORNO), min(len(t), b + INTORNO)
                c.prima, c.parole, c.dopo = ("…" if i else "") + t[i:a], t[a:b], t[b:j] + ("…" if j < len(t) else "")
                c.occorrenza = sum(1 for m in re.finditer(f"(?={re.escape(c.parole)})", t) if m.start() <= a)
        chiavi = textor or [(cosa, numero)]
        if x := next((self.inviate[k] for k in chiavi if k in self.inviate), None):
            c.textor = f"inviata il {_giorno(x.invio.inviato_il)}: {x.esito or 'esito da leggere'}" if x.invio.inviato_il else ""
        posto = (seg.index if seg is not None else -1, tratto[0] if tratto else 0, numero)
        self.righe.append(((list(TIPI).index(tipo), *posto), Decisione(c, chiavi, seg, tratto, doc)))

    @staticmethod
    def _passo(seg: Segment) -> str:
        if ref := (seg.riferimento or {}).get("ref"):
            return ref
        division = "" if seg.division.endswith(seg.document.xml_id) else seg.division     # «documento ed01-1» ripete la chiave
        return ", ".join(x for x in (division, f"paragrafo {seg.paragraph}" if seg.paragraph else "") if x)

    def nomi(self) -> None:
        riviste = Mention.objects.filter(segment__document__version=self.v).exclude(
            status__in=[ReviewStatus.UNREVIEWED, ReviewStatus.DEFERRED])
        proposte = {p.menzione_creata_id: p for p in PropostaMenzione.objects.filter(
            menzione_creata__segment__document__version=self.v, stato=PropostaMenzione.Stato.ACCETTATA)}
        basi = conflitti.Basi(self.v, self.scheda, "fonte_ora")
        S, P = ReviewStatus, Provenance
        for m in riviste.select_related("segment__document", "entity"):
            if (m.segment_id, m.start, m.end) in self.tratti:
                continue
            del_modulo = m.resp.startswith(conflitti.MODULI_SUI_NOMI) or m.provenance == P.INFERENCE
            p = proposte.get(m.pk)
            dove = {"seg": m.segment, "tratto": (m.start, m.end)}
            if m.provenance == P.INTERPRETATION:
                if m.status == S.REJECTED:
                    continue
                base = basi.di(m, p)
                prima = [f for f in base or [] if f["provenance"] != P.INTERPRETATION and not f["resp"].startswith(conflitti.MODULI_SUI_NOMI)]
                nell_edizione = "; ".join(f"«{f['surface']}» marcato come {f['label']} ({NOMI_TIPI.get(f['kind'], f['kind'])})" for f in prima)
                self.aggiungi("marcatura", "citazione" if p else "menzione", p.pk if p else m.pk,
                              nell_edizione or ("non registrato" if base is None else "non marcato"), self.descrivi(m.entity_id), **dove,
                              motivo=(p.motivazione or p.nota) if p else "", decisa_il=_giorno(p.decisa_il) if p else "",
                              origine="letta da uno studioso e accettata nel portale", textor=None if p else [("marcatura", m.pk)])
            elif del_modulo:
                if m.status != S.REJECTED:               # rifiutare un'inferenza non tocca l'edizione
                    self.aggiungi("marcatura", "menzione", m.pk, "non marcato", self.descrivi(m.entity_id), **dove,
                                  certezza=CERTEZZE.get(m.cert, ""), origine=f"trovata da {m.resp} e convalidata nel portale")
            elif m.status == S.REJECTED:
                self.aggiungi("togliere", "menzione", m.pk, f"marcato come {self.descrivi(m.entity_id)}", "togliere la marcatura",
                              **dove, origine="rivista nel portale", textor=[("marcatura", m.pk)])
            elif m.status == S.CORRECTED:
                base, divisa = basi.di(m), m.entity.attrs.get(DIVISA_DA)
                era = base[0]["label"] if base else self.descrivi(divisa) if divisa else m.source_key or "un'altra voce"
                motivo, il = self._divisione(m.entity) if divisa and not base else ("", "")
                self.aggiungi("marcatura", "menzione", m.pk, f"marcato come {era}", self.descrivi(m.entity_id), **dove, motivo=motivo,
                              decisa_il=il, origine="scheda divisa nel portale: riuniva più persone" if motivo else "corretta nel portale",
                              textor=[("marcatura", m.pk)])

    @staticmethod
    def _divisione(e: Entity) -> tuple[str, str]:
        x = next((x for x in reversed(e.attrs.get("storia") or []) if x.get("tipo") == "dividi"), {})
        return x.get("motivo") or "", (x.get("il") or "")[:10]

    def date(self) -> None:
        for d in DataNelTesto.objects.filter(stato=DataNelTesto.Stato.ACCETTATA, segmento__document__version=self.v
                                             ).select_related("segmento__document"):
            if (Conflitto.Tipo.DATA, d.pk) in self.in_conflitto:
                continue
            self.aggiungi("data", "data", d.pk, "non marcata", f"{_periodo(d.not_before, d.not_after)} (precisione: {d.precisione})",
                          d.segmento, (d.start, d.end), certezza=CERTEZZE.get(d.certezza, d.certezza), motivo=d.motivazione,
                          decisa_il=_giorno(d.decisa_il), origine=f"trovata da {d.resp}"
                          + (", corretta" if (d.evidenza or {}).get("proposta") else "") + " e accettata nel portale")

    # ---- voci dell'indice
    def _deciso(self, *schede: int) -> dict | None:
        """La decisione di una persona che tiene insieme queste schede; None se le ha unite solo una regola o la fonte."""
        for pk in schede:
            visti = set()
            while (e := self.schede.get(pk)) is not None and e.merged_into_id and pk not in visti:
                visti.add(pk)
                ultima = next((x for x in reversed(e.attrs.get("storia") or []) if x.get("tipo") in UNIONI), None)
                if ultima and ultima["tipo"] != "separa" and ultima.get("da") not in (None, "", REGOLA):
                    return ultima
                pk = e.merged_into_id
        return None

    def voci(self) -> None:
        righe: list[tuple[int, tuple, dict]] = []

        def aggiungi(pk: int, *cosa, **altro) -> None:
            righe.append((pk, cosa, altro))
        proposte = self._motivi_delle_proposte()
        for pk in sorted(self.dell_edizione):
            e = self.schede.get(pk)
            if e is None:
                continue
            nome = f"{e.label}" + (f" (voce {self.voce(pk)})" if self.voce(pk) else "")
            self._tipo(e, nome, aggiungi)
            gruppo = self.gruppo(pk)
            # la voce che resta: la principale se è dell'indice, altrimenti la prima
            tiene = next((x for x in sorted(gruppo, key=lambda x: (x != self.scheda(pk), x)) if self.voce(x)), None)
            if tiene is not None and tiene != pk:
                if d := self._deciso(pk, tiene):
                    motivo = d.get("motivo") or proposte.get(d.get("proposta"), "")
                    comune = {"motivo": motivo, "decisa_il": (d.get("il") or "")[:10], "origine": "schede unite nel portale"}
                    altra = f"{self.schede[tiene].label} (voce {self.voce(tiene)})"
                    if self.voce(pk):
                        aggiungi(pk, "unione", "voce", pk, f"{nome} e {altra} sono due voci", f"una voce sola: {altra}", **comune,
                                 textor=[*([("unione", d["proposta"])] if d.get("proposta") else []), ("voce", pk)])
                    else:
                        aggiungi(pk, "identificazione", "voce", pk, f"{nome}: senza voce dell'indice", altra, **comune)
                continue
            qid = {q: (x, n) for x in sorted(gruppo) for q, n in self.wd[x].items()}
            if self.wd[pk] or len(qid) != 1:               # già identificata, o identificativi in contrasto
                continue
            q, (x, n) = next(iter(qid.items()))
            if d := self._deciso(pk, x):
                aggiungi(pk, "identificazione", "voce", pk, f"{nome}: senza Wikidata", f"{self.schede[x].label}, https://www.wikidata.org/wiki/{q}",
                         motivo=d.get("motivo") or proposte.get(d.get("proposta"), ""), decisa_il=(d.get("il") or "")[:10],
                         origine="unita nel portale a una scheda già identificata", textor=[("wikidata", n)])
        # il passo d'esempio, il primo in cui l'edizione cita la voce, si legge solo per le righe che ci sono
        esempi = self._primi_passi({pk for pk, _, _ in righe})
        for pk, cosa, altro in righe:
            m = esempi.get(pk)
            self.aggiungi(*cosa, **({"seg": m.segment, "tratto": (m.start, m.end)} if m else {}), **altro)

    def _motivi_delle_proposte(self) -> dict[int, str]:
        from apps.prosopography.models import Proposta
        ids = {x["proposta"] for e in self.schede.values() for x in e.attrs.get("storia") or [] if x.get("proposta")}
        return {pk: a or b for pk, a, b in Proposta.objects.filter(pk__in=ids).values_list("pk", "motivazione", "nota")}

    def _tipo(self, e: Entity, nome: str, aggiungi) -> None:
        cambi = [x for x in e.attrs.get("storia") or [] if x.get("tipo") == "cambia-tipo"]
        if cambi and cambi[0]["da_tipo"] != e.kind:
            aggiungi(e.pk, "tipo", "tipo", e.pk, f"{nome}: {NOMI_TIPI.get(cambi[0]['da_tipo'])}", NOMI_TIPI.get(e.kind, e.kind),
                     motivo=cambi[-1].get("motivo") or "", decisa_il=(cambi[-1].get("il") or "")[:10], origine="tipo cambiato nel portale")

    # ---- relazioni e anomalie
    def relazioni(self, riviste: dict[str, Anomaly]) -> None:
        qs = Factoid.objects.filter(segment__document__version=self.v, role=DALLA_FONTE, status__in=[
            ReviewStatus.CORRECTED, ReviewStatus.REJECTED]).select_related("segment__document", "subject", "obj", "relation_type", "tipo_proposto")
        for f in qs:
            if (Conflitto.Tipo.RELAZIONE, f.pk) in self.in_conflitto:
                continue
            frase = lambda tipo: f"{f.subject.label} – {tipo.label if tipo else '?'} – {f.obj.label if f.obj else f.value}"
            corretta = f.status == ReviewStatus.CORRECTED
            a = None if f.decisa_il else riviste.get(f"fattoide-{f.pk}")          # rifiutata da un'anomalia: il motivo è lì
            self.aggiungi("relazione", "relazione", f.pk, frase(f.tipo_proposto or f.relation_type),
                          frase(f.relation_type) if corretta else "togliere la relazione", f.segment,
                          motivo=a.reason if a else f.nota if f.decisa_il else "", decisa_il=_giorno(a.decided_at if a else f.decisa_il),
                          origine="rivista nel portale")

    def anomalie(self) -> None:
        riviste = [a for a in Anomaly.objects.filter(version=self.v, active=True, decision_status=Anomaly.DecisionStatus.REVIEWED,
                                                     rule__in=[*SE_DECISO, *DIFETTI])
                   if a.decision != D.DEFER and a.decision in SE_DECISO.get(a.rule, {a.decision})]
        if not riviste:
            return
        # che cosa indicano, i documenti e i passi d'esempio si leggono insieme, non un'anomalia alla volta
        indicano = oggetti(riviste)
        documenti = Document.objects.in_bulk({o["ids"][0] for o in indicano if o["tipo"] == "documento"})
        esempi = self._primi_passi({x for o in indicano if o["tipo"] != "documento" for x in o["ids"]})
        for a, ogg in zip(riviste, indicano):
            casi = [str(x) for k, v in (a.evidence or {}).items() if isinstance(v, list) and k != "voci" for x in v
                    if isinstance(x, (str, int, float))]
            comune = {"motivo": _EREDITATA.sub("", a.reason), "decisa_il": _giorno(a.decided_at),
                      "origine": f"controllo «{a.rule.replace('_', ' ')}» rivisto nel portale"}
            detto = a.message.rstrip(". ") + "."
            if casi and a.rule in DIFETTI and a.rule != "metadati_mancanti":        # quelli sono già nel messaggio
                detto += f" Casi: {'; '.join(casi)}."
            if a.rule in DIFETTI:
                proposta = "da controllare nell'edizione"
            elif ogg["tipo"] == "documento":
                proposta = "la data non regge: da rivedere"
            elif a.decision == D.KEEP_BOTH:
                proposta = "voci distinte: il rinvio o l'identificativo in comune va corretto"
            else:
                proposta = "la marcatura non regge: da rivedere"
            seg = tratto = documento = None
            if ogg["tipo"] == "documento":
                doc = documenti[ogg["ids"][0]]
                letta = doc.attrs.get("date_originali") or [doc.date_not_before, doc.date_not_after]
                detto += f" Data nell'edizione: {_periodo(*letta)}." if any(letta) else ""
                comune |= {"documento": doc.xml_id, "titolo": doc.title}
                documento = doc.pk
            elif ogg["ids"]:
                m = min((esempi[x] for x in ogg["ids"] if x in esempi), key=lambda m: (m.segment.index, m.start), default=None)
                seg, tratto = (m.segment, (m.start, m.end)) if m else (None, None)
            self.aggiungi("segnalazione", "anomalia", a.pk, detto, proposta, seg, tratto, doc=documento, **comune)


def decisioni(v: SourceVersion, canon: dict[int, int] | None = None) -> tuple[list[Decisione], int]:
    """Le correzioni di una versione, nell'ordine di lettura, e quante restano fuori perché in conflitto con la fonte
    aggiornata. ``canon``: le schede unite, se chi chiama le ha già lette."""
    r = _Raccolta(v, canon)
    r._carica_schede()
    r.nomi()
    r.date()
    r.voci()
    r.relazioni({a.target: a for a in Anomaly.objects.filter(target__startswith="fattoide-", decision=D.REJECT,
                                                             decision_status=Anomaly.DecisionStatus.REVIEWED).order_by("pk")})
    r.anomalie()
    return [d for _, d in sorted(r.righe, key=lambda x: x[0])], r.sospese


def raccogli(v: SourceVersion) -> tuple[list[Correzione], int]:
    """Come ``decisioni``, solo ciò che va nel file."""
    righe, sospese = decisioni(v)
    return [d.correzione for d in righe], sospese


def _versione(fonte: Source) -> SourceVersion:
    v = in_uso(fonte)
    if v is None:
        raise DatiNonValidi("la fonte non ha una versione in uso")
    return v


def riepilogo(fonte: Source) -> dict:
    """Quante correzioni ci sono, per tipo, prima di scaricarle."""
    righe, sospese = raccogli(_versione(fonte))
    n = Counter(c.tipo for c in righe)
    return {"totale": len(righe), "in_conflitto": sospese, "inviate_a_textor": sum(bool(c.textor) for c in righe),
            "per_tipo": [{"tipo": t, "nome": nome, "n": n[t]} for t, (nome, _) in TIPI.items() if n[t]]}


def esporta(fonte: Source, formato: str) -> tuple[bytes, str, str]:
    """Il file per i curatori: (contenuto, tipo MIME, nome del file)."""
    if formato not in FORMATI:
        raise DatiNonValidi(f"formato non previsto: {formato} (disponibili: {', '.join(FORMATI)})")
    v = _versione(fonte)
    righe, sospese = raccogli(v)
    testata = {"edizione": fonte.titolo_portale or fonte.title, "curatori": fonte.editor, "portale": fonte.portal,
               "indirizzo": fonte.portal_url, "versione": v.label or v.sha256[:12], "DOI": v.doi,
               "importata_il": _giorno(v.retrieved_at), "impronta_del_file_(SHA-256)": v.sha256,
               "correzioni": str(len(righe)), "in_sospeso": f"{sospese}, in conflitto con la versione nuova e non comprese" if sospese else "",
               "preparato_da": settings.MSN_PROJECT["name"], "il": _giorno(timezone.now())}
    return scrivi(testata, righe, formato), FORMATI[formato], f"msn-correzioni-{fonte.slug[:80]}-{v.pk}.{formato}"
