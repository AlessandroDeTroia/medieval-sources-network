"""Ciò che le persone hanno già deciso sulle citazioni di una versione, per tutti i moduli (REQ-ARR-38).

Vale citazione per citazione: rifiutare «Troia» come Troia nella Troade in un passo non dice nulla degli altri passi. In un
passo non si propone di nuovo:

- la scheda (o quella a cui è stata ricondotta) che lì qualcuno ha rifiutato, in una proposta o segnando la menzione;
- niente, dove una persona ha già rivisto o scritto la marcatura, o dove una proposta aspetta una risposta.

I moduli salvano le loro proposte solo con :meth:`DecisioniSulPasso.salva`, che scarta quelle già decise. Il passo si
riconosce da documento e posto, che restano gli stessi dopo una rilettura; ciò che cambia in una versione nuova lo dice
``apps.sources.conservazione``.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import defaultdict

from django.db.models import Q

from apps.factoids.models import Mention, PropostaMenzione, Provenance, ReviewStatus
from apps.prosopography.decisioni import canoniche

#: i moduli che propongono marcature: si riconoscono dal codice nel primo avviso
MODULI = ("disambiguazione", "tipo-citazioni", "nomi-nuovi")
#: marcature su cui si è espressa una persona
RIVISTE = Q(status__in=(ReviewStatus.VALIDATED, ReviewStatus.CORRECTED, ReviewStatus.DEFERRED)) | (
    Q(provenance=Provenance.INTERPRETATION) & ~Q(status=ReviewStatus.REJECTED))


class DecisioniSulPasso:
    """Le decisioni sulle citazioni di una versione. ``documenti`` (xml:id) restringe la lettura a quelli."""

    def __init__(self, versione: int, canon: dict[int, int] | None = None, documenti=None):
        self.canon = canoniche() if canon is None else canon
        S = PropostaMenzione.Stato
        proposte = PropostaMenzione.objects.filter(versione_id=versione).exclude(stato=S.ACCETTATA)
        menzioni = Mention.objects.filter(segment__document__version_id=versione)
        if documenti is not None:
            proposte = proposte.filter(documento_xml_id__in=documenti)
            menzioni = menzioni.filter(segment__document__xml_id__in=documenti)
        #: posto → tratti con una proposta in attesa
        self.aspettano: dict[tuple, list[tuple]] = defaultdict(list)
        #: posto → (inizio, fine, scheda principale o None, tipo proposto o «»)
        self.rifiutate: dict[tuple, list[tuple]] = defaultdict(list)
        #: posto → tratti che una persona ha già rivisto
        self.riviste: dict[tuple, list[tuple]] = defaultdict(list)
        for p in proposte.select_related("entita").only("documento_xml_id", "indice_segmento", "start", "end", "stato",
                                                         "nuova_kind", "entita__kind"):
            posto = (p.documento_xml_id, p.indice_segmento)
            if p.stato == S.IN_ATTESA:
                self.aspettano[posto].append((p.start, p.end))
            else:
                self.rifiutate[posto].append((p.start, p.end, self.scheda(p.entita_id),
                                              p.entita.kind if p.entita_id else p.nuova_kind))
        campi = ("segment__document__xml_id", "segment__index", "start", "end")
        for doc, i, a, b, e in menzioni.filter(status=ReviewStatus.REJECTED).values_list(*campi, "entity_id"):
            # la marcatura rifiutata dice che lì non è quella scheda, non che non sia una cosa dello stesso tipo
            self.rifiutate[doc, i].append((a, b, self.scheda(e), ""))
        for doc, i, a, b in menzioni.filter(RIVISTE).values_list(*campi):
            self.riviste[doc, i].append((a, b))

    def scheda(self, pk: int | None) -> int | None:
        return self.canon.get(pk, pk)

    def rifiutati(self, posto: tuple) -> list[tuple[int, int, int]]:
        """I tratti del passo in cui una scheda è stata rifiutata: (inizio, fine, scheda)."""
        return [(a, b, e) for a, b, e, _ in self.rifiutate.get(posto, ()) if e is not None]

    def gia_deciso(self, posto: tuple, start: int, end: int, scheda: int | None = None, tipo: str = "",
                   in_attesa: bool = True) -> str:
        """Perché qui non si propone, o «». ``tipo``: anche una scheda diversa dello stesso tipo è già stata rifiutata.
        Con ``in_attesa`` falso non contano le proposte che aspettano una risposta."""
        def tocca(a: int, b: int) -> bool:
            return start < b and a < end
        if any(tocca(a, b) for a, b in self.riviste.get(posto, ())):
            return "già rivista"
        if in_attesa and any(tocca(a, b) for a, b in self.aspettano.get(posto, ())):
            return "già proposta"
        e = self.scheda(scheda)
        if any(tocca(a, b) and ((e is not None and x == e) or (tipo and t == tipo))
               for a, b, x, t in self.rifiutate.get(posto, ())):
            return "già rifiutata"
        return ""

    def salva(self, nuove: list[PropostaMenzione]) -> list[PropostaMenzione]:
        """Salva le proposte di un modulo tranne quelle già decise; restituisce le salvate."""
        buone = [p for p in nuove if not self.gia_deciso(
            (p.documento_xml_id, p.indice_segmento), p.start, p.end, p.entita_id, "" if p.entita_id else p.nuova_kind)]
        # bulk_create non manda i segnali: una notifica sola, quella dell'arricchimento finito, e non una per proposta
        return PropostaMenzione.objects.bulk_create(buone, batch_size=1000)


def citazioni_superate() -> list[int]:
    """Toglie le proposte dei moduli in attesa su un punto che nel frattempo qualcuno ha deciso; dice quali."""
    dei_moduli = Q()
    for m in MODULI:
        dei_moduli |= Q(avvisi__contains=[{"codice": m}])
    per_versione = defaultdict(list)
    for p in PropostaMenzione.objects.filter(dei_moduli, stato=PropostaMenzione.Stato.IN_ATTESA).select_related(
            "menzione__entity", "entita").order_by("pk"):
        per_versione[p.versione_id].append(p)
    if not per_versione:
        return []
    canon, via = canoniche(), []
    for versione, proposte in per_versione.items():
        d = DecisioniSulPasso(versione, canon, {p.documento_xml_id for p in proposte})
        for p in proposte:
            posto, m = (p.documento_xml_id, p.indice_segmento), p.menzione
            tipo = p.entita.kind if p.entita_id else p.nuova_kind
            if d.gia_deciso(posto, p.start, p.end, p.entita_id, "" if p.entita_id else tipo, in_attesa=False) or (
                    m is not None and p.entita_id and d.scheda(m.entity_id) == d.scheda(p.entita_id)) or (
                    m is not None and m.entity.kind == tipo and p.avvisi[0].get("codice") == "tipo-citazioni"):
                via.append(p.pk)
    PropostaMenzione.objects.filter(pk__in=via).delete()
    return via
