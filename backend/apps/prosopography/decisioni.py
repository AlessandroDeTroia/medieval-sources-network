"""Ciò che le persone hanno già deciso sulle schede, in un posto solo per tutti i moduli (REQ-ARR-38).

La regola: un modulo di arricchimento, di adesso o di domani, non ripropone ciò su cui qualcuno ha già deciso e parte
dalle unioni e dalle divisioni già fatte. Si ripropone solo se il testo cambia in una versione nuova della fonte, e di
questo si occupa ``apps.sources.conservazione``. Le decisioni sulle singole citazioni stanno in
``apps.sources.decisioni``.

Una decisione vale per la scheda principale di oggi, non per il numero di scheda su cui fu presa: rifiutata l'unione di
A e B, se poi A è ricondotta a C non si propone nemmeno C con B. Se invece A e B sono state unite dopo, vale l'unione.

Due schede si sanno distinte (:attr:`Decisioni.distinte`) se:

- una proposta di unirle è stata rifiutata, o accettata e poi disfatta;
- un'anomalia sulla coppia è stata rivista senza unirle;
- qualcuno ha separato una dall'altra, o ha diviso la scheda da cui vengono.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable

from django.db.models import Q

from apps.prosopography.models import DatoEsterno, DecisionePersonale, Entity, ExternalId, Proposta
from rfm.regesta import geonames_id

#: il modulo che propone unioni ed esclusioni di schede: si riconosce negli avvisi delle sue proposte
CONFRONTO = "confronto-fonte-schede"
#: anomalie su una coppia di schede: riviste senza unire, le due schede restano distinte
REGOLE_DI_COPPIA = ("duplicato_candidato", "doppione_stessa_fonte", "identificativo_condiviso_portale")
#: anomalie che chiedono se la scheda è davvero quella cosa: «va bene» vuol dire che lo è
REGOLE_DI_TIPO = ("marcatura_tipo_sospetto", "figura_non_storica")


def canoniche(tipo: str | None = None) -> dict[int, int]:
    """Scheda ricondotta → scheda principale, seguendo la catena. Le schede principali non ci sono."""
    schede = Entity.objects.filter(merged_into__isnull=False)
    padre = dict((schede.filter(kind=tipo) if tipo else schede).values_list("pk", "merged_into"))
    out = {}
    for i in padre:
        j, viste = i, set()
        while j in padre and j not in viste:
            viste.add(j)
            j = padre[j]
        out[i] = j
    return out


def codice(archivio: str, valore: str) -> str:
    """La parte che identifica: le fonti scrivono un indirizzo intero, gli archivi il solo codice."""
    if archivio.lower() == "geonames" and (g := geonames_id(valore)):
        return g
    return valore.strip().rstrip("/").rsplit("/", 1)[-1]


def identificativi(archivi: Iterable[str], tipo: str | None = None) -> dict[int, list[ExternalId]]:
    """Scheda principale → identificativi suoi e delle schede ricondotte a lei, prima i suoi.

    Un codice messo da parte su una qualsiasi di queste schede non c'è: la decisione vale per tutte."""
    canon = canoniche()
    q = Q()
    for a in archivi:
        q |= Q(scheme__iexact=a)
    righe = ExternalId.objects.filter(q).order_by("pk")
    if tipo:
        righe = righe.filter(entity__kind=tipo)
    per_scheda: dict[int, list[ExternalId]] = defaultdict(list)
    da_parte = set()
    for x in righe:
        e = canon.get(x.entity_id, x.entity_id)
        if x.ignored:
            da_parte.add((e, x.scheme.lower(), codice(x.scheme, x.value)))
        else:
            per_scheda[e].append(x)
    out = {}
    for e, voci in per_scheda.items():
        buone = [x for x in voci if (e, x.scheme.lower(), codice(x.scheme, x.value)) not in da_parte]
        if buone:
            out[e] = sorted(buone, key=lambda x: x.entity_id != e)
    return out


def messi_da_parte(archivio: str) -> set[tuple[int, str]]:
    """(scheda principale, codice) che qualcuno ha messo da parte: non si aggiungono né si propongono di nuovo."""
    canon = canoniche()
    return {(canon.get(e, e), codice(archivio, v)) for e, v in
            ExternalId.objects.filter(scheme__iexact=archivio, ignored=True).values_list("entity_id", "value")}


class Decisioni:
    """Le decisioni sulle schede com'erano quando si legge. Con ``utente`` contano anche le sue decisioni personali: chi
    avvia un modulo non si vede proporre ciò che ha già scelto nella propria vista."""

    def __init__(self, utente=None):
        self.canon = canoniche()
        #: coppie rifiutate, tenute distinte, separate o divise
        self.distinte: set[frozenset[int]] = set()
        #: coppie nate da una divisione: lì anche le citazioni sono già state assegnate, scheda per scheda
        self.divise: set[frozenset[int]] = set()
        #: coppie di cui l'unione è già proposta e aspetta una risposta
        self.in_attesa: set[frozenset[int]] = set()
        #: coppie che ``utente`` ha già unito nella sua vista
        self.unite_per_me: set[frozenset[int]] = set()
        self._per_regola: dict[str, set[frozenset[int]]] = defaultdict(set)
        self._schede = self._leggi_schede()
        self._proposte()
        self._anomalie()
        if utente is not None:
            self._personali(utente)

    # ---------------------------------------------------------------- lettura
    def scheda(self, pk: int) -> int:
        """La scheda principale."""
        return self.canon.get(pk, pk)

    def coppia(self, a: int, b: int) -> frozenset[int] | None:
        """Le due schede principali, o None se ormai sono una sola."""
        c = frozenset((self.scheda(a), self.scheda(b)))
        return c if len(c) == 2 else None

    def _distinte(self, a: int, b: int, regola: str = "") -> None:
        if c := self.coppia(a, b):
            self.distinte.add(c)
            if regola:
                self._per_regola[regola].add(frozenset((a, b)))

    def _leggi_schede(self) -> None:
        """Separazioni, divisioni, cambi di tipo e presenza nelle reti, dalla storia delle schede."""
        from apps.prosopography.divisioni import coppie_divise
        self.divise = coppie_divise()
        self.distinte |= self.divise
        #: scheda → ultimo cambio di tipo fatto da una persona: (da, a)
        self.tipi: dict[int, tuple[str, str]] = {}
        #: schede che qualcuno ha tenuto nelle reti, o rimesso, o ha detto essere ciò che sono
        self.confermate: set[int] = set()
        #: schede che ``utente`` ha già escluso o incluso nella sua vista
        self.scelte_per_me: set[int] = set()
        #: schede che una persona ha escluso dalle reti
        self.escluse: set[int] = set()
        for pk, attrs in Entity.objects.filter(attrs__has_key="storia").values_list("pk", "attrs"):
            padre = None
            for v in attrs.get("storia") or []:
                tipo = v.get("tipo")
                if tipo in ("unisci", "sposta"):
                    padre = v.get("bersaglio") or padre
                elif tipo == "separa":
                    # le proposte accettate prima di REQ-ARR-38 non dicono da quale scheda: lo dice l'unione precedente
                    if da := v.get("bersaglio") or v.get("da_scheda") or padre:
                        self._distinte(pk, da)
                    padre = None
                elif tipo == "cambia-tipo":
                    self.tipi[self.scheda(pk)] = (v.get("da_tipo", ""), v.get("a_tipo", ""))
                elif tipo == "includi":
                    self.confermate.add(self.scheda(pk))
                elif tipo == "escludi" and attrs.get("escluso_dalle_reti"):
                    self.escluse.add(self.scheda(pk))

    def _proposte(self) -> None:
        S = Proposta.Stato
        #: schede di cui l'esclusione è già proposta
        self.esclusioni_in_attesa: set[int] = set()
        for tipo, a, b, stato in Proposta.objects.values_list("tipo", "entita_id", "bersaglio_id", "stato"):
            if tipo == "unisci" and b is not None:
                if stato == S.IN_ATTESA:
                    if c := self.coppia(a, b):
                        self.in_attesa.add(c)
                else:                                        # accettata, ma le schede non sono unite: è stata disfatta
                    self._distinte(a, b)
            elif tipo == "escludi" and stato == S.IN_ATTESA:
                self.esclusioni_in_attesa.add(self.scheda(a))
            elif (tipo, stato) in (("escludi", S.RIFIUTATA), ("includi", S.ACCETTATA)):
                self.confermate.add(self.scheda(a))

    def _anomalie(self) -> None:
        from apps.quality.effetti import _ENTITA, correzione
        from apps.quality.models import Anomaly
        D = Anomaly.Decision
        riviste = Anomaly.objects.filter(decision_status=Anomaly.DecisionStatus.REVIEWED)
        for a in riviste.filter(Q(rule__in=REGOLE_DI_COPPIA) | Q(decision=D.KEEP_BOTH)).exclude(decision=D.MERGE).only(
                "rule", "target", "evidence"):
            ids = (a.evidence or {}).get("entita")
            if isinstance(ids, list) and len(ids) == 2:
                self._distinte(*ids, regola=a.rule)
            elif a.rule not in REGOLE_DI_COPPIA:             # voci di rinvio e varianti: la coppia la dice la correzione
                for v, p in correzione(a):
                    self._distinte(v.pk, p.pk, regola=a.rule)
        # il bersaglio è una scheda del portale («entita-12») o la voce dell'edizione da cui viene
        bersagli = set(riviste.filter(rule__in=REGOLE_DI_TIPO, decision=D.ACCEPT).values_list("target", flat=True))
        self.confermate |= {self.scheda(int(m.group(1))) for t in bersagli if (m := _ENTITA.fullmatch(t.strip()))}
        self.confermate |= {self.scheda(e) for e in ExternalId.objects.filter(scheme="source", value__in=bersagli)
                            .values_list("entity_id", flat=True)}
        # escluse da un'anomalia che qualcuno ha rivisto, non dalla sola decisione predefinita dell'importazione
        da_anomalia = {pk: x for pk, x in Entity.objects.filter(attrs__has_key="esclusa_da_anomalia").values_list(
            "pk", "attrs__esclusa_da_anomalia")}
        if da_anomalia:
            decise = set(riviste.filter(pk__in=set(da_anomalia.values())).values_list("pk", flat=True))
            self.escluse |= {self.scheda(pk) for pk, x in da_anomalia.items() if x in decise}

    def _personali(self, utente) -> None:
        for tipo, a, b in DecisionePersonale.objects.filter(utente=utente).values_list("tipo", "entita_id", "bersaglio_id"):
            if tipo == "unisci" and b is not None and (c := self.coppia(a, b)):
                self.unite_per_me.add(c)
            elif tipo in ("escludi", "includi"):
                self.scelte_per_me.add(self.scheda(a))

    # ---------------------------------------------------------------- domande
    def gia_decisa(self, a: int, b: int) -> bool:
        """L'unione delle due schede non si propone: sono già una, si sanno distinte, o la proposta c'è già."""
        c = self.coppia(a, b)
        return c is None or c in self.distinte or c in self.in_attesa or c in self.unite_per_me

    def tenute_distinte(self, a: int, b: int) -> bool:
        c = self.coppia(a, b)
        return c is not None and c in self.distinte

    def decisa_altrove(self, a: int, b: int, regola: str) -> bool:
        """La coppia si sa distinta, e non solo per la decisione sull'anomalia di ``regola`` che la riguarda.

        Un controllo salta queste coppie; la sua, già rivista, la ritrova: così resta in elenco con la sua decisione."""
        c = self.coppia(a, b)
        return c is not None and c in self.distinte and c not in self._per_regola[regola]

    def tipo_gia_scartato(self, pk: int, tipo: str) -> bool:
        """Qualcuno ha già detto che la scheda non è di questo tipo, cambiandoglielo."""
        da, a = self.tipi.get(self.scheda(pk), ("", ""))
        return bool(da) and tipo == da and tipo != a

    # ---------------------------------------------------------------- cambiamenti e proposte
    def unite(self, variante: int, principale: int) -> None:
        """Dopo un'unione fatta dal modulo: le decisioni su una scheda valgono per quella che la riceve, senza rileggere."""
        v, p = self.scheda(variante), self.scheda(principale)
        if v == p:
            return
        self.canon |= {k: p for k, c in self.canon.items() if c == v} | {v: p}
        for nome in ("distinte", "divise", "in_attesa", "unite_per_me"):
            coppie = {frozenset(p if x == v else x for x in c) for c in getattr(self, nome)}
            setattr(self, nome, {c for c in coppie if len(c) == 2})

    def proponi_unione(self, autore, variante: Entity, principale: Entity, nota: str, avvisi: list[dict]) -> Proposta | None:
        """La proposta di unire, se nessuno ha già deciso sulla coppia."""
        if self.gia_decisa(variante.pk, principale.pk):
            return None
        self.in_attesa.add(self.coppia(variante.pk, principale.pk))
        return Proposta.objects.create(autore=autore, entita=variante, tipo="unisci", bersaglio=principale, nota=nota,
                                       avvisi=avvisi)

    def esclusione_gia_decisa(self, pk: int) -> bool:
        e = self.scheda(pk)
        return e in (self.confermate | self.escluse | self.esclusioni_in_attesa | self.scelte_per_me) or (
            self.tipi.get(e, ("", ""))[1] == "person")

    def proponi_esclusione(self, autore, scheda: Entity, nota: str, avvisi: list[dict]) -> Proposta | None:
        """La proposta di escludere dalle reti, se nessuno ha già deciso che la scheda vi resti."""
        if self.esclusione_gia_decisa(scheda.pk):
            return None
        self.esclusioni_in_attesa.add(self.scheda(scheda.pk))
        return Proposta.objects.create(autore=autore, entita=scheda, tipo="escludi", nota=nota, avvisi=avvisi)


# ------------------------------------------------------------------ proposte in attesa che una decisione ha superato
def togli_superate() -> dict[str, list[int]]:
    """Toglie dalla casella le proposte dei moduli che una decisione presa altrove ha reso inutili: unire due schede già
    unite o tenute distinte, escludere una scheda già esclusa, spostare una citazione già rivista, una parentela tra
    due schede che ora sono una. Le proposte scritte da una persona restano sempre. Restituisce quali, per tipo."""
    from apps.sources.decisioni import citazioni_superate
    out = {"scheda": _schede_superate(), "citazione": citazioni_superate(), "wikidata": _dati_superati()}
    return {k: v for k, v in out.items() if v}


def _schede_superate() -> list[int]:
    mie = list(Proposta.objects.filter(stato=Proposta.Stato.IN_ATTESA, avvisi__contains=[{"modulo": CONFRONTO}])
               .select_related("entita", "bersaglio").order_by("pk"))
    if not mie:
        return []
    d = Decisioni()
    escluse = set(Entity.objects.filter(attrs__escluso_dalle_reti=True).values_list("pk", flat=True))
    viste, via = set(), []
    for p in mie:
        if p.tipo == "unisci":
            c = d.coppia(p.entita_id, p.bersaglio_id) if p.bersaglio_id else None
            superata = c is None or c in d.distinte or c in viste or p.entita.kind != p.bersaglio.kind
            viste.add(c)
        else:
            e = d.scheda(p.entita_id)
            superata = e in escluse or e in d.confermate or ("escludi", e) in viste or p.entita.kind != "person"
            viste.add(("escludi", e))
        if superata:
            via.append(p.pk)
    Proposta.objects.filter(pk__in=via).delete()
    return via


def _dati_superati() -> list[int]:
    from apps.factoids.models import Factoid, ReviewStatus
    from apps.prosopography.wikidata import CORRISPONDENZE, chiave_parentela
    T, S = DatoEsterno.Tipo, DatoEsterno.Stato
    mie = list(DatoEsterno.objects.filter(stato=S.PROPOSTA, tipo__in=[T.PARENTELA, T.IDENTIFICATIVO, T.LUOGO]).order_by("pk"))
    if not mie:
        return []
    canon = canoniche()

    def scheda(pk: int) -> int:
        return canon.get(pk, pk)
    noti = {(scheda(e), a.lower(), codice(a, v)) for e, a, v in
            ExternalId.objects.filter(scheme__in={"geonames", *(d.rapporto for d in mie if d.tipo == T.IDENTIFICATIVO)})
            .values_list("entity_id", "scheme", "value")}
    decise = {chiave_parentela(r, scheda(e), scheda(o)) for r, e, o in DatoEsterno.objects.filter(
        tipo=T.PARENTELA, oggetto__isnull=False, stato__in=[S.ACCETTATO, S.RIFIUTATO]).values_list(
        "rapporto", "entita_id", "oggetto_id") if r in CORRISPONDENZE}
    # le relazioni delle fonti, nella stessa forma: «figlio-di» è P22, «coniuge-di» P26, «fratello-di» P3373
    proprieta = {"figlio-di": "P22", "coniuge-di": "P26", "fratello-di": "P3373"}
    decise |= {chiave_parentela(proprieta[t], scheda(s), scheda(o)) for t, s, o in Factoid.objects.filter(
        relation_type__code__in=proprieta, obj__isnull=False).exclude(status=ReviewStatus.REJECTED)
        .values_list("relation_type__code", "subject_id", "obj_id")}
    via = []
    for d in mie:
        e = scheda(d.entita_id)
        if d.tipo == T.IDENTIFICATIVO:
            k = (e, d.rapporto.lower(), d.etichetta)
            superato = k in noti
            noti.add(k)
        elif d.tipo == T.LUOGO:
            k = (e, "geonames", d.elemento)
            superato = k in noti
            noti.add(k)
        elif d.oggetto_id is None or d.rapporto not in CORRISPONDENZE:
            continue
        else:
            o = scheda(d.oggetto_id)
            k = chiave_parentela(d.rapporto, e, o)
            superato = e == o or k in decise
            decise.add(k)
        if superato:
            via.append(d.pk)
    # il dato resta accanto alla scheda, da leggere: non aspetta più una risposta
    DatoEsterno.objects.filter(pk__in=via).exclude(tipo__in=[T.LUOGO, T.IDENTIFICATIVO]).update(stato=S.INFORMATIVO)
    DatoEsterno.objects.filter(pk__in=via, tipo__in=[T.LUOGO, T.IDENTIFICATIVO]).delete()
    return via
