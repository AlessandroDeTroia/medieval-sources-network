"""Gruppi, luoghi e persone nelle citazioni di una fonte (REQ-ARR-36): il modulo «tipo-citazioni».

``rfm.tipo_citazione`` legge ogni citazione e dice se il nome indica un popolo o altro; Wikidata dice che cosa è la scheda a
cui è ricondotta. Dove le due cose non vanno insieme si propone un'altra scheda per **quella** citazione (REQ-MOD-13):

- **da luogo o persona a gruppo**: «Gallicorum» marcato come Francia;
- **da gruppo a luogo**: «Franciam» marcato come i Franchi;
- **da luogo a persona**: «Manfredus» marcato come un luogo che nessun archivio conosce, se nell'edizione una sola persona è
  citata così; e **da persona a luogo**: «Capuam» marcato come una persona di cui tutte le forme sono nomi di luogo.

La scheda del gruppo: quella nata per lo stesso luogo, poi quella che le fonti citano con lo stesso etnico, poi quella che si
chiama come gli abitanti in Wikidata. Se non c'è si propone una scheda nuova, che nasce con la prima citazione accettata e vale
per tutte le altre (``apps.factoids.citazioni``).

Cautele: niente cambia da solo; le citazioni riviste, corrette o messe da uno studioso non si toccano; un tipo rifiutato in un
punto non torna in quel punto; le proposte in attesa del modulo si rifanno a ogni avvio. Se è Wikidata a dire che la **scheda** è
di un altro tipo, le sue citazioni non si spostano: si dice quale scheda guardare, e il tipo si cambia da lì (REQ-MOD-12).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later.
"""
from __future__ import annotations

import http.client
import json
import time
from collections import Counter, defaultdict

from django.db import transaction

from apps.factoids.citazioni import foto
from apps.factoids.models import Mention, PropostaMenzione, Provenance, ReviewStatus
from apps.prosopography.decisioni import Decisioni
from apps.prosopography.models import Arricchimento, Entity, ExternalId
from apps.prosopography.schede import id_versioni_in_uso
from apps.sources.decisioni import DecisioniSulPasso
from apps.sources.models import Segment, Source
from apps.sources.non_marcate import TIPI
from rfm import abbinamento
from rfm import tipo_citazione as tc
from rfm.avanzamento import ciclo, fasi
from rfm.errori import DatiNonValidi
from rfm.geo import BATCH, qid
from rfm.wikidata import http_fetch

NOME = "tipo-citazioni"
NOMI = {"person": "una persona", "place": "un luogo", "group": "un gruppo"}
PREVALENZA = 0.8                     # quota delle citazioni con cui una forma indica un luogo tra più omonimi


def leggi_wikidata(qids, pausa: float = 1.0) -> tuple[dict[str, dict], str]:
    """QID → tipo e abitanti, e perché ci si è fermati prima, se è successo. Una richiesta ogni 50 elementi, una alla volta:
    se Wikidata smette di rispondere vale ciò che si è già letto."""
    out, tutti = {}, sorted(qids)
    for i in ciclo(range(0, len(tutti), BATCH), fase="elementi di Wikidata"):
        if i and pausa:
            time.sleep(pausa)
        try:
            elementi = http_fetch(tutti[i:i + BATCH], "claims").get("entities", {})
        except (OSError, http.client.HTTPException, json.JSONDecodeError, RuntimeError) as exc:
            return out, str(exc)
        out |= {q: tc.leggi_elemento(elementi[q]) for q in tutti[i:i + BATCH] if "missing" not in elementi.get(q, {"missing": ""})}
    return out, ""


class Base:
    """Le schede del portale, le forme con cui le fonti in uso le citano e ciò che ne dice Wikidata."""

    def __init__(self, versione, autore=None):
        self.decisioni = Decisioni(autore)
        self.canon = self.decisioni.canon
        self.schede = {pk: (kind, label, attrs or {}) for pk, kind, label, attrs in Entity.objects.filter(
            kind__in=TIPI, merged_into__isnull=True).values_list("pk", "kind", "label", "attrs")}
        self.escluse = {pk for pk, (_, _, attrs) in self.schede.items() if attrs.get("escluso_dalle_reti")}
        versioni = set(id_versioni_in_uso()) | {versione.pk}
        # le inferenze non riviste del modulo «non-marcati» vengono da queste stesse forme: non sono una prova in più
        righe = [(self.canon.get(e, e), v, forma) for e, v, forma in
                 Mention.objects.filter(segment__document__version_id__in=versioni, entity__kind__in=TIPI)
                 .exclude(status=ReviewStatus.REJECTED).exclude(resp__startswith="non-marcati ", status=ReviewStatus.UNREVIEWED)
                 .values_list("entity_id", "segment__document__version_id", "surface")]
        self.forme: dict[int, Counter] = defaultdict(Counter)
        self.persone_qui: dict[str, set[int]] = defaultdict(set)
        self.luoghi_qui: dict[str, Counter] = defaultdict(Counter)       # forma → luoghi che indica in questa edizione
        for e, v, forma in righe:
            if e not in self.schede:
                continue
            self.forme[e][forma] += 1
            if v == versione.pk and self.schede[e][0] == "person":
                self.persone_qui[abbinamento.ortografia(forma)].add(e)
            elif v == versione.pk and self.schede[e][0] == "place":
                self.luoghi_qui[abbinamento.ortografia(forma)][e] += 1
        self.etnici = tc.Etnici(f for e, c in self.forme.items() if self.schede[e][0] != "person" for f in c)
        #: radici con un genitivo «-orum»: un «-os» da solo può essere un nome greco («Atropos»)
        self.con_orum = {w[:-4] for c in self.forme.values() for f in c if (w := abbinamento.ortografia(f)).endswith("orum")}
        self.gruppi: dict[str, set[int]] = defaultdict(set)              # radice dell'etnico → schede di gruppo
        self.per_nome: dict[str, set[int]] = defaultdict(set)            # nome → schede di gruppo
        self.nati_da: dict[int, set[int]] = defaultdict(set)             # scheda di partenza → gruppo nato da una proposta
        self.popoli_di: dict[int, set[int]] = defaultdict(set)           # gruppo → schede da cui è nato, sue o delle varianti
        self.senza_gruppo: set[int] = set()                              # il loro gruppo è stato escluso dalle reti
        self.luoghi: dict[str, Counter] = defaultdict(Counter)           # forma → luoghi che indica, con quante citazioni
        # il gruppo nato da una proposta può essere stato unito a un altro: vale quello a cui è ricondotto (REQ-ARR-38)
        for pk, da in Entity.objects.filter(attrs__has_key="popolo_di").values_list("pk", "attrs__popolo_di"):
            g, da = self.canon.get(pk, pk), self.canon.get(da, da)
            if self.schede.get(g, ("",))[0] != "group":
                continue
            self.popoli_di[g].add(da)
            if g in self.escluse:
                self.senza_gruppo.add(da)
            else:
                self.nati_da[da].add(g)
        for pk, (kind, label, attrs) in self.schede.items():
            if pk in self.escluse:
                continue
            if kind == "group":
                for f in (label, *(attrs.get("forme") or [])):          # anche i nomi delle schede unite a questa
                    self.per_nome[abbinamento.ortografia(f)].add(pk)
                for f in {label, *self.forme[pk]}:
                    if r := self.etnici.radice(f):
                        self.gruppi[r].add(pk)
            elif kind == "place":
                for f, n in self.forme[pk].items():
                    if f[:1].isupper() and not self.etnici.indica_un_popolo(f, label):
                        self.luoghi[abbinamento.ortografia(f)][pk] += n
        self.qid: dict[int, str] = {}
        for e, valore in ExternalId.objects.filter(scheme__iexact="wikidata", ignored=False).order_by("pk").values_list(
                "entity_id", "value"):
            if q := qid(valore):
                self.qid.setdefault(self.canon.get(e, e), q)
        self.wikidata: dict[str, dict] = {}

    def tipo_wikidata(self, e: int) -> str:
        return self.wikidata.get(self.qid.get(e, ""), {}).get("tipo", "")

    def luogo(self, forma: str) -> tuple[int | None, bool]:
        """(il luogo che la forma indica nelle fonti, se la scelta è chiara): prima in questa edizione, poi nelle altre; tra
        omonimi solo uno che prevale nettamente."""
        chiave = abbinamento.ortografia(forma)
        tutti = self.luoghi.get(chiave, Counter())
        for c in (Counter({e: n for e, n in self.luoghi_qui.get(chiave, {}).items() if e in tutti}), tutti):
            if c:
                e, n = c.most_common(1)[0]
                if n >= PREVALENZA * sum(c.values()):
                    return e, True
        return None, not tutti

    def diversi(self, a: int, b: int) -> bool:
        """Due schede di cui si sa che sono cose diverse, dall'identificativo di Wikidata o da una decisione."""
        return a != b and (self.decisioni.tenute_distinte(a, b)
                           or a in self.qid and b in self.qid and self.qid[a] != self.qid[b])

    def _vale(self, gruppo: int, da: int) -> bool:
        """Un gruppo nato per un altro luogo non vale per questo: i Romani dell'Impero bizantino non sono quelli di Roma."""
        altri = self.popoli_di.get(gruppo)
        return not altri or any(not self.diversi(altro, da) for altro in altri)

    def tipo_gia_deciso(self, e: int, tipo: str) -> bool:
        """Qualcuno ha già risposto sul tipo della scheda: non è ``tipo`` (glielo ha tolto), oppure è proprio quello che ha,
        o la scheda è stata esclusa dalle reti e le sue citazioni non si propongono per altro."""
        d = self.decisioni
        return d.tipo_gia_scartato(e, tipo) or e in d.escluse or (e in d.confermate and self.schede[e][0] == "person")

    def gruppo(self, da: int, radice: str) -> tuple[int | None, bool]:
        """(scheda del gruppo o None se non c'è, se la scelta è chiara)."""
        if nati := self.nati_da.get(da):
            return (min(nati), True) if len(nati) == 1 else (None, False)
        note = {g for g in self.gruppi.get(radice, ()) if self._vale(g, da)}
        abitanti = {abbinamento.ortografia(a) for a in self.wikidata.get(self.qid.get(da, ""), {}).get("abitanti", [])}
        con_nome = {g for a in abitanti for g in self.per_nome.get(a, ()) if self._vale(g, da)}
        for insieme in (note & con_nome, note, con_nome):
            if insieme:
                return (min(insieme), True) if len(insieme) == 1 else (None, False)
        return None, True


PIU_SCHEDE = "più schede"            # il tipo è un altro, ma le schede possibili sono più d'una


def _giudica(base: Base, m: Mention, e: int, testo: str, titoli: bool):
    """(tipo che la citazione indica, scheda o None se nuova o da scegliere, lettura), oppure None se il tipo regge."""
    kind, label, _ = base.schede[e]
    forma = testo[m.start:m.end]
    x = base.etnici.leggi(testo, m.start, m.end, label)
    if x.che == "popolo" or x.che == "titolo" and titoli:
        if kind == "group":
            return None
        w = abbinamento.ortografia(forma)
        if kind == "person" and not (x.prove and x.prove[0].startswith("desinenza") and (
                not w.endswith("os") or w[:-2] in base.con_orum or w[:-2] in base.etnici.cfg["_etnici"])):
            return None                                       # «Normanni», «Romanis»: può essere il cognome di uno solo
        return "group", None, x
    if x.che or " " in forma.strip() or not forma[:1].isupper():
        return x
    chiave = abbinamento.ortografia(forma)
    if kind == "group":
        luogo, chiaro = base.luogo(forma)
        if luogo is None:
            return None if chiaro else PIU_SCHEDE
        etnico = any(base.etnici.radice(f) for f in {label, *base.forme[e]})
        x.prove = [f"nelle fonti «{forma}» è il nome di un luogo ({base.luoghi[chiave][luogo]} citazioni)"]
        # un monastero o un ordine può chiamarsi come il suo luogo: solo il gruppo che è un popolo dà una prova
        x.certezza = "low" if not etnico else "high" if base.tipo_wikidata(luogo) == "place" else "medium"
        return "place", luogo, x
    if kind == "place" and e not in base.qid and len(base.persone_qui.get(chiave, ())) == 1:
        altri = set(base.luoghi.get(chiave, ())) - {e}
        if altri:
            return None
        persona = next(iter(base.persone_qui[chiave]))
        x.prove, x.certezza = [f"in questa edizione «{forma}» è anche una persona, e nessun archivio conosce il luogo"], "medium"
        return "person", persona, x
    if kind == "person" and base.tipo_wikidata(e) != "person" and chiave not in abbinamento.carica()["_nomi_esatti"]:
        luogo, _ = base.luogo(forma)
        if luogo is None or base.tipo_wikidata(luogo) != "place" or not all(
                abbinamento.ortografia(f) in base.luoghi for f in base.forme[e]):
            return None
        x.prove, x.certezza = [f"nelle fonti «{forma}» è il nome di un luogo ({base.luoghi[chiave][luogo]} citazioni)"], "medium"
        return "place", luogo, x
    return None


def controlla(lavoro: Arricchimento) -> dict:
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

    esito = {"fonte": fonte.title, "versione": versione.pk, "citazioni_guardate": 0, "proposte": 0, "proposte_per_passaggio": {},
             "per_certezza": {}, "gruppi_nuovi_proposti": 0, "incerte": 0, "con_piu_schede_possibili": 0, "popoli_in_un_titolo": 0,
             "popoli_al_singolare": 0, "aggettivi": 0, "gia_proposte_o_rifiutate": 0, "proposte_rifatte": 0, "wikidata": "non letto"}
    with fasi("schede e forme", "elementi di Wikidata", "citazioni", pesi=(2, 3, 2)) as fase:
        base = Base(versione, autore)
        fase("elementi di Wikidata")
        menzioni = list(Mention.objects.filter(segment__document__version=versione, entity__kind__in=TIPI)
                        .exclude(status=ReviewStatus.REJECTED).select_related("entity").order_by("segment_id", "start"))
        qui = {base.canon.get(m.entity_id, m.entity_id) for m in menzioni}
        if op["wikidata"]:
            # le schede citate e i luoghi che le loro forme indicano: ciò che serve a decidere, non tutto il portale
            servono = qui | {pk for e in qui if e in base.schede for f in base.forme[e]
                             for pk in base.luoghi.get(abbinamento.ortografia(f), ())}
            chiesti = {base.qid[e] for e in servono if e in base.qid}
            base.wikidata, errore = leggi_wikidata(chiesti)
            esito["wikidata"] = f"{len(base.wikidata)} elementi letti su {len(chiesti)}" + (
                f"; poi non ha risposto ({errore}): conviene riavviare più tardi" if errore else "")
        fase("citazioni")
        with transaction.atomic():
            _proponi(base, versione, autore, menzioni, op, esito)
    contrasti = [f"{base.schede[e][1]} (qui {NOMI[base.schede[e][0]]}, in Wikidata {NOMI[t]})" for e in sorted(qui & base.schede.keys())
                 if (t := base.tipo_wikidata(e)) and t != base.schede[e][0] and not base.tipo_gia_deciso(e, t)]
    esito["schede_con_un_altro_tipo_in_wikidata"] = len(contrasti)
    if contrasti:
        esito["da_guardare"] = "; ".join(contrasti[:30]) + ("…" if len(contrasti) > 30 else "")
    return esito


def _proponi(base: Base, versione, autore, menzioni, op, esito) -> None:
    proprie = PropostaMenzione.objects.filter(versione=versione, avvisi__contains=[{"codice": NOME}])
    esito["proposte_rifatte"] = proprie.filter(stato=PropostaMenzione.Stato.IN_ATTESA).delete()[0]
    decisi = DecisioniSulPasso(versione.pk, base.canon)
    segmenti = {s["pk"]: s for s in Segment.objects.filter(document__version=versione).values(
        "pk", "index", "text", "document__xml_id")}
    minima = tc.ORDINE.index(op["certezza_minima"])
    passaggi, certezze = Counter(), Counter()
    trovate = []
    for m in ciclo(menzioni, fase="citazioni"):
        e = base.canon.get(m.entity_id, m.entity_id)
        if m.status != ReviewStatus.UNREVIEWED or m.provenance == Provenance.INTERPRETATION or e not in base.schede:
            continue
        esito["citazioni_guardate"] += 1
        seg = segmenti[m.segment_id]
        g = _giudica(base, m, e, seg["text"], op["titoli"])
        if g is None:
            continue
        if g == PIU_SCHEDE:
            esito["con_piu_schede_possibili"] += 1
            continue
        if isinstance(g, tc.Lettura):                          # riconosciuto, ma non dice un'altra scheda
            if base.schede[e][0] != "group":
                esito[{"titolo": "popoli_in_un_titolo", "singolo": "popoli_al_singolare"}.get(g.che, "aggettivi")] += bool(g.che)
            continue
        tipo, scheda, x = g
        wiki = base.tipo_wikidata(e)
        if wiki and wiki == tipo:
            continue                                           # è la scheda ad avere il tipo sbagliato: si corregge quella
        if tc.ORDINE.index(x.certezza) < minima:
            esito["incerte"] += 1
            continue
        posto = (seg["document__xml_id"], seg["index"])
        if base.tipo_gia_deciso(e, tipo) or tipo == "group" and e in base.senza_gruppo or decisi.gia_deciso(
                posto, m.start, m.end, scheda, tipo):
            esito["gia_proposte_o_rifiutate"] += 1
            continue
        trovate.append((m, e, seg, posto, tipo, scheda, x))

    # il nome di un gruppo nuovo si sceglie una volta per scheda, dall'etnico più citato
    radici: dict[int, Counter] = defaultdict(Counter)
    latini: dict[tuple[int, str], Counter] = defaultdict(Counter)
    for m, e, _, _, tipo, _, x in trovate:
        if tipo == "group":
            radici[e][x.radice] += 1
            latini[e, x.radice][tc.nominativo(m.surface)] += 1
    nomi: dict[int, tuple[str, bool, int]] = {}            # nome, se viene da Wikidata, scheda che lo ha preso per prima
    presi: dict[str, int] = {}
    for e, c in sorted(radici.items(), key=lambda v: (-sum(v[1].values()), v[0])):
        r = c.most_common(1)[0][0]
        nome, da_wikidata = tc.nome_del_gruppo(r, latini[e, r].most_common(1)[0][0],
                                               base.wikidata.get(base.qid.get(e, ""), {}).get("abitanti", []))
        prima = presi.get(abbinamento.ortografia(nome), e)
        if base.diversi(prima, e) or base.per_nome.get(abbinamento.ortografia(nome)):
            nome, prima = f"{nome} ({base.schede[e][1]})", e  # un altro gruppo si chiama già così
        presi.setdefault(abbinamento.ortografia(nome), prima)
        nomi[e] = nome[:300], da_wikidata, prima

    nuove, gruppi_nuovi = [], set()
    for m, e, seg, posto, tipo, scheda, x in trovate:
        nome, da_wikidata, da = "", False, e
        if tipo == "group":
            scheda, chiaro = base.gruppo(e, x.radice)
            if not chiaro:
                esito["con_piu_schede_possibili"] += 1
                continue
            if scheda is not None and decisi.gia_deciso(posto, m.start, m.end, scheda):
                esito["gia_proposte_o_rifiutate"] += 1
                continue
            if scheda is None:
                nome, da_wikidata, da = nomi[e]
                gruppi_nuovi.add(da)
        nuove.append(PropostaMenzione(
            autore=autore, versione=versione, segmento_id=m.segment_id, documento_xml_id=posto[0], indice_segmento=posto[1],
            start=m.start, end=m.end, testo=seg["text"][m.start:m.end][:500], entita_id=scheda, nuova_label=nome,
            nuova_kind=tipo if nome else "", menzione=m, prima=[foto(m)], avvisi=[_avviso(base, e, da, tipo, scheda, x)],
            nota=_nota(base, m, e, tipo, x, nome, da_wikidata)))
        passaggi[f"da {TIPI_BREVI[base.schede[e][0]]} a {TIPI_BREVI[tipo]}"] += 1
        certezze[tc.CERTEZZE[x.certezza]] += 1
    esito.update(proposte=len(decisi.salva(nuove)), proposte_per_passaggio=dict(passaggi), per_certezza=dict(certezze),
                 gruppi_nuovi_proposti=len(gruppi_nuovi))


TIPI_BREVI = {"person": "persona", "place": "luogo", "group": "gruppo"}


def _avviso(base: Base, e: int, da: int, tipo: str, scheda: int | None, x: tc.Lettura) -> dict:
    """Ciò che la casella mostra: certezza, prove e che cosa sono le schede per Wikidata. Il messaggio è nella nota."""
    wikidata = [{"id": base.qid[s], "scheda": base.schede[s][1], "tipo": base.tipo_wikidata(s)}
                for s in (e, scheda) if s in base.qid and base.tipo_wikidata(s)]
    return {"codice": NOME, "livello": "info", "messaggio": "", "modulo": f"{NOME} {tc.VERSIONE}", "certezza": x.certezza,
            "tipo": tipo, "prove": x.prove, "wikidata": wikidata, **({"da_scheda": da} if tipo == "group" else {})}


def _nota(base: Base, m: Mention, e: int, tipo: str, x: tc.Lettura, nome: str, da_wikidata: bool) -> str:
    out = (f"Proposta dal modulo «{NOME}»: qui «{m.surface}» indica {'un popolo' if tipo == 'group' else NOMI[tipo]}, non "
           f"{NOMI[base.schede[e][0]]}.")
    if nome:
        out += (f" La scheda «{nome}» nasce con la prima citazione accettata e vale per le altre; il nome viene "
                + ("dagli abitanti in Wikidata." if da_wikidata else "dalla forma latina."))
    return out
