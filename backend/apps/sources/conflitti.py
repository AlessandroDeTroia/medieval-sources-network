"""Conflitti tra la fonte aggiornata e ciò che è stato deciso (REQ-AGG-05, docs/versioni-e-schema.md).

Le decisioni prese sui passi seguono il testo da una lettura all'altra (``apps.sources.conservazione``). Qui si guarda
se la fonte, nel frattempo, ha cambiato proprio ciò su cui si era deciso. È un confronto a tre, come quando si uniscono
due modifiche dello stesso testo (Khanna, Kunal, Pierce 2007, doi:10.1007/978-3-540-77050-3_40): com'era la fonte
quando si è deciso, che cosa si è deciso, che cosa dice la fonte adesso.

- la fonte non è cambiata in quel punto: vale la decisione, senza chiedere nulla;
- la fonte è cambiata e ora dice ciò che si era deciso: nessun conflitto;
- la fonte è cambiata e dice un'altra cosa: è un :class:`~apps.factoids.models.Conflitto`, che un amministratore scioglie
  dalla casella delle proposte, tenendo la decisione o seguendo la fonte, con il motivo.

Chi rimette a posto il punto da un'altra parte (il Lettore, le relazioni, l'unione di due schede) ha già scelto: il
conflitto si chiude da sé (:func:`chiudi_superati`).

Finché non si sceglie contano la decisione, se correggeva la fonte, e la fonte, se la decisione ne aveva solo
confermato una lettura che ora non c'è più.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Callable
from datetime import datetime

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.factoids.citazioni import foto, principale, toccate
from apps.factoids.models import (FUORI_DALLE_RETI, Cert, Conflitto, Mention, PropostaMenzione, Provenance,
                                  ReviewStatus)
from apps.prosopography.models import Entity
from apps.sources.models import DataNelTesto, Segment, SourceVersion
from rfm.errori import DatiNonValidi

#: menzioni aggiunte dai moduli del portale, non lette dalla fonte
MODULI_SUI_NOMI = ("rfm.coref", "non-marcati ")
PAROLE_INTORNO = 5           # quante parole prima e dopo le due schede contano come prova di una relazione
_PAROLA = re.compile(r"\w+")


# ------------------------------------------------------------------ che cosa dice la fonte
def _parole(testo: str) -> list[str]:
    """Le parole senza maiuscole, punteggiatura e varianti solo grafiche (u/v, i/j)."""
    return _PAROLA.findall(testo.casefold().replace("j", "i").replace("v", "u"))


def letture(foto_menzioni: list[dict], scheda: Callable[[int], int]) -> set[tuple]:
    """Che cosa marca la fonte: parole e scheda principale, senza ciò che hanno aggiunto il portale o gli studiosi."""
    return {(" ".join(_parole(f["surface"])), scheda(f["entita"])) for f in foto_menzioni
            if f["provenance"] != Provenance.INTERPRETATION and not f["resp"].startswith(MODULI_SUI_NOMI)}


def prova_di_relazione(testo: str, soggetto: list[tuple[int, int]], oggetto: list[tuple[int, int]]) -> str:
    """Il tratto del passo su cui si regge una relazione: dalle due schede più vicine, con qualche parola intorno. Tutto
    il passo, se una delle due non vi è marcata."""
    if not soggetto or not oggetto:
        return testo
    _, a, b = min((max(s[0], o[0]) - min(s[1], o[1]), min(s[0], o[0]), max(s[1], o[1])) for s in soggetto for o in oggetto)
    prima = list(_PAROLA.finditer(testo, 0, a))[-PAROLE_INTORNO:]
    dopo = list(_PAROLA.finditer(testo, b))[:PAROLE_INTORNO]
    return testo[prima[0].start() if prima else a:dopo[-1].end() if dopo else b]


def stesse_parole(a: str, b: str) -> bool:
    return _parole(a) == _parole(b)


def della_fonte(m: Mention) -> bool:
    """La marca la fonte, non un modulo del portale né uno studioso."""
    return m.provenance != Provenance.INTERPRETATION and not m.resp.startswith(MODULI_SUI_NOMI)


def fuori(d: DataNelTesto, periodo: tuple) -> bool:
    """La data del passo sta tutta fuori dal periodo del documento? Senza periodo non si può dire."""
    da, a = periodo
    return bool((da and d.not_after < da) or (a and d.not_before > a))


class Basi:
    """Che cosa diceva la fonte dove una decisione la corregge: ciò che si è visto tenendo la decisione l'ultima volta, in
    qualunque versione, o ciò che mostra il conflitto ancora aperto su ``versione``. Senza, la stessa lettura già
    scartata tornerebbe a ogni versione nuova."""

    def __init__(self, versione: SourceVersion, scheda: Callable[[int], int], aperti: str):
        self.scheda, self.per = scheda, defaultdict(list)
        self.altrove: dict[tuple, list] = defaultdict(list)            # marcate di nuovo: la scheda scelta è un'altra
        S = Conflitto.Stato
        for c in Conflitto.objects.filter(versione__source=versione.source_id, tipo=Conflitto.Tipo.MENZIONE, segmento__isnull=False
                                          ).filter(Q(stato__in=[S.TENUTA, S.ALTROVE]) | Q(stato=S.APERTO, versione=versione)).select_related("segmento__document"):
            d = c.decisione
            self.per[self._chiave(c.segmento, d["parole"], d["schede"][0])].append(
                (c.segmento.index, c.pk, getattr(c, aperti) if c.stato == S.APERTO else c.fonte_ora))
            if c.stato == S.ALTROVE:
                self.altrove[c.segmento.document.xml_id, d["parole"]].append((c.segmento.index, c.pk, c.fonte_ora))

    def _chiave(self, segmento: Segment, parole: str, scheda: int) -> tuple:
        return segmento.document.xml_id, parole, self.scheda(scheda)

    def di(self, m: Mention, proposta: PropostaMenzione | None = None) -> list | None:
        """None se non è registrato."""
        trovate = (self.per.get(self._chiave(m.segment, m.surface, m.entity_id))
                   or self.altrove.get((m.segment.document.xml_id, m.surface)))
        if trovate:                                        # le stesse parole più volte nel documento: il passo più vicino
            return min(trovate, key=lambda x: (abs(x[0] - m.segment.index), -x[1]))[2]
        return proposta.sostituite if proposta is not None else None


# ------------------------------------------------------------------ registrare
def apri(**campi) -> Conflitto:
    """Registra un conflitto; se sullo stesso punto ce n'è già uno aperto, prende il suo posto."""
    stesso = Conflitto.objects.filter(versione=campi["versione"], tipo=campi["tipo"], stato=Conflitto.Stato.APERTO)
    if campi.get("fattoide"):
        stesso = stesso.filter(fattoide=campi["fattoide"])
    elif campi.get("data"):
        stesso = stesso.filter(data=campi["data"])
    else:
        stesso = stesso.filter(segmento_id=campi["segmento_id"], start=campi["start"], end=campi["end"])
    stesso.delete()
    campi["descrizione"] = campi["descrizione"][:500]
    return Conflitto.objects.create(**campi)


def di_una_menzione(m: Mention, versione: SourceVersion, segmento_id: int, tratto: tuple[int, int], *, passo_prima: str,
                    dalla: SourceVersion, caso: str, vale: str, fonte_prima: list | None, fonte_ora: list[dict],
                    proposta: PropostaMenzione | None = None) -> Conflitto:
    decisione = {"stato": m.status, "schede": [m.entity_id], "etichetta": m.entity.label, "parole": m.surface}
    if proposta is not None:
        decisione |= {"nota": proposta.motivazione or proposta.nota,
                      "chi": proposta.decisa_da.get_username() if proposta.decisa_da else None,
                      "quando": proposta.decisa_il.isoformat() if proposta.decisa_il else None}
    elif m.provenance == Provenance.INTERPRETATION:
        decisione["chi"] = m.resp
    return apri(versione=versione, dalla_versione=dalla, tipo=Conflitto.Tipo.MENZIONE, caso=caso, segmento_id=segmento_id,
                start=tratto[0], end=tratto[1], passo_prima=passo_prima, decisione=decisione, fonte_prima=fonte_prima,
                fonte_ora=fonte_ora, vale=vale, descrizione=f"«{m.surface}» → {m.entity.label}")


def basi_della_rilettura(versione: SourceVersion) -> Basi:
    from apps.sources.non_marcate import _canoniche
    canon = _canoniche()
    return Basi(versione, lambda pk: canon.get(pk, pk), "fonte_ora")


def rimarcata(p: PropostaMenzione, creata: Mention, tolte: list[dict], basi: Basi) -> None:
    """Dopo una rilettura una proposta accettata torna sul passo al posto di ciò che la fonte vi marca (``tolte``): se
    non è più ciò che marcava quando la si è accettata, è un conflitto."""
    prima, ora = basi.di(creata, p), letture(tolte, basi.scheda)
    if prima and not letture(prima, basi.scheda):          # correggeva un'altra correzione: la fonte lì sotto non è registrata
        return
    if ora <= letture(prima, basi.scheda) or {e for _, e in ora} == {basi.scheda(creata.entity_id)}:
        return
    di_una_menzione(creata, p.versione, creata.segment_id, (creata.start, creata.end), passo_prima=creata.segment.text,
                    dalla=p.versione, caso=Conflitto.Caso.MARCATURA, vale=Conflitto.Vale.DECISIONE, fonte_prima=prima,
                    fonte_ora=tolte, proposta=p)


def aperti(versione: SourceVersion):
    return Conflitto.objects.filter(versione=versione, stato=Conflitto.Stato.APERTO)


def avvisa(versione: SourceVersion) -> None:
    from apps.notifications.models import Notifica
    from apps.notifications.servizi import ad_amministratori
    n = aperti(versione).count()
    if n:
        ad_amministratori(
            Notifica.Tipo.VERSIONE,
            f"«{versione.source.title}»: {n} {'decisione' if n == 1 else 'decisioni'} in conflitto con la fonte aggiornata",
            testo="; ".join(f"{c.descrizione} ({c.get_caso_display()})" for c in aperti(versione)[:5])[:300],
            collegamento=f"/amministrazione?scheda=proposte&tipi=conflitto&fonte={versione.source_id}", esito=Notifica.Esito.ERRORE)


# ------------------------------------------------------------------ chiudere ciò che è già a posto
def superato(c: Conflitto, menzioni: list[Mention], scheda: Callable[[int], int]) -> str:
    """Perché non c'è più nulla da scegliere; vuoto se il conflitto c'è ancora. ``menzioni`` sono quelle del passo adesso."""
    if c.tipo == Conflitto.Tipo.MENZIONE:
        return _menzione_superata(c, menzioni, scheda)
    if c.tipo == Conflitto.Tipo.DATA:
        doc = c.data.segmento.document
        if c.data.stato != c.decisione["stato"] or not fuori(c.data, (doc.date_not_before, doc.date_not_after)):
            return "la data del passo e quella del documento non si contraddicono più"
        return ""
    f, quando = c.fattoide, c.decisione.get("quando")
    if f.status != c.decisione["stato"] or f.decisa_il != (datetime.fromisoformat(quando) if quando else None):
        return "la relazione è stata decisa di nuovo"
    if c.caso == Conflitto.Caso.SCHEDE_DEL_PASSO and c.segmento_id and stesse_parole(c.passo_prima, c.segmento.text):
        ora = {scheda(m.entity_id) for m in menzioni if m.status != ReviewStatus.REJECTED}
        if {scheda(x["entita"]) for x in c.fonte_prima or []} <= ora:
            return "il passo cita di nuovo le schede della relazione"
    return ""


def _menzione_superata(c: Conflitto, menzioni: list[Mention], scheda: Callable[[int], int]) -> str:
    if c.segmento_id is None:
        return ""
    scelta, ora = scheda(c.decisione["schede"][0]), {scheda(x["entita"]) for x in c.fonte_ora}
    if ora == {scelta}:
        return "le due schede sono state unite"
    riviste = [m for m in menzioni if m.start < c.end and m.end > c.start and m.status != ReviewStatus.UNREVIEWED]
    if c.vale == Conflitto.Vale.DECISIONE:                 # la decisione è sul passo, finché qualcuno non la cambia
        cambiata = riviste and all(scheda(m.entity_id) != scelta for m in riviste)
    else:                                                  # sul passo c'è la lettura della fonte, non ancora rivista
        letta = {(x["start"], x["end"], scheda(x["entita"])) for x in c.fonte_ora}
        cambiata = riviste and not any(m.status == ReviewStatus.UNREVIEWED and (m.start, m.end, scheda(m.entity_id)) in letta
                                       for m in menzioni)
    return "le parole sono state marcate di nuovo" if cambiata else ""


def chiudi_superati(utente=None, motivazione: str = "", *, Menzioni=Mention, padri: Callable | None = None, tra=None,
                    **dove) -> list[int]:
    """Chiude i conflitti aperti (tutti, o quelli di ``dove``) su cui non c'è più nulla da scegliere, perché il punto è
    stato messo a posto altrove. Restituisce i loro numeri. ``Menzioni``, ``padri`` e ``tra`` servono alle migrazioni."""
    tra = Conflitto.objects.all() if tra is None else tra
    aperti_ora = list(tra.filter(stato=Conflitto.Stato.APERTO, **dove).select_related(
        "segmento", "fattoide", "data__segmento__document"))
    if not aperti_ora:
        return []
    if padri is None:
        from apps.sources.non_marcate import _canoniche as padri
    canon = padri()

    def scheda(pk: int) -> int:
        return canon.get(pk, pk)
    nel_passo: dict[int, list] = defaultdict(list)
    for m in Menzioni.objects.filter(segment__in={c.segmento_id for c in aperti_ora if c.segmento_id}):
        nel_passo[m.segment_id].append(m)
    chiusi = []
    for c in aperti_ora:
        perche = superato(c, nel_passo[c.segmento_id], scheda)
        if not perche:
            continue
        if c.tipo == Conflitto.Tipo.MENZIONE and c.vale == Conflitto.Vale.FONTE:
            # unite le due schede, la lettura della fonte è quella che si era deciso: riprende lo stato della decisione
            stesse = [m.pk for m in nel_passo[c.segmento_id] if m.start < c.end and m.end > c.start
                      and m.status == ReviewStatus.UNREVIEWED and scheda(m.entity_id) == scheda(c.decisione["schede"][0])]
            Menzioni.objects.filter(pk__in=stesse).update(status=c.decisione["stato"])
        c.stato, c.decisa_da, c.decisa_il = Conflitto.Stato.ALTROVE, utente, timezone.now()
        c.motivazione = f"{perche}: {motivazione}" if motivazione else perche
        c.save(update_fields=["stato", "motivazione", "decisa_da", "decisa_il"])
        chiusi.append(c.pk)
    return chiusi


def schede_unite(principale_: Entity, motivazione: str = "") -> list[int]:
    """Dopo un'unione: i conflitti in cui la scheda decisa e quella della fonte ora sono la stessa."""
    if not Conflitto.objects.filter(stato=Conflitto.Stato.APERTO).exists():
        return []
    famiglia = [principale_.pk, *Entity.objects.filter(merged_into=principale_).values_list("pk", flat=True)]
    sue = Q()
    for pk in famiglia:
        sue |= Q(decisione__schede__contains=[pk])
    return chiudi_superati(None, motivazione, tra=Conflitto.objects.filter(sue))


# ------------------------------------------------------------------ sciogliere
@transaction.atomic
def decidi(c: Conflitto, utente, tieni: bool, motivazione: str) -> Conflitto:
    """Tiene la decisione o segue la fonte. In tutti e due i casi il motivo è obbligatorio: si scavalca il lavoro di
    qualcuno, il curatore dell'edizione o chi aveva deciso."""
    from apps.networks.cache import invalida
    c = Conflitto.objects.select_for_update().get(pk=c.pk)
    if c.stato != Conflitto.Stato.APERTO:
        raise DatiNonValidi(f"il conflitto è già sciolto: {c.stato}")
    motivazione = (motivazione or "").strip()
    if not motivazione:
        raise DatiNonValidi("serve una motivazione")
    if c.tipo == Conflitto.Tipo.MENZIONE:
        _su_menzione(c, utente, tieni, motivazione)
    elif not tieni:                                        # relazioni e date: la decisione è già al suo posto
        _togli(c, utente, motivazione)
    c.stato = Conflitto.Stato.TENUTA if tieni else Conflitto.Stato.SEGUITA
    c.motivazione, c.decisa_da, c.decisa_il = motivazione, utente, timezone.now()
    c.save(update_fields=["stato", "motivazione", "decisa_da", "decisa_il"])
    if c.tipo == Conflitto.Tipo.MENZIONE and c.segmento_id:  # rimesso il nome, tornano a posto anche le sue relazioni
        chiudi_superati(utente, motivazione, segmento=c.segmento_id)
    transaction.on_commit(invalida)                        # menzioni, relazioni e date entrano in reti e schede
    return c


def _su_menzione(c: Conflitto, utente, tieni: bool, motivazione: str) -> None:
    if tieni == (c.vale == Conflitto.Vale.DECISIONE):      # ciò che si sceglie conta già
        if not tieni and c.segmento_id:                    # la lettura nuova della fonte è stata vista da qualcuno
            toccate(c.segmento, c.start, c.end).filter(status=ReviewStatus.UNREVIEWED).update(status=ReviewStatus.VALIDATED)
        return
    if c.segmento_id is None:
        raise DatiNonValidi("il passo non c'è più nella versione riletta: non si può più cambiare la sua marcatura")
    qui = toccate(c.segmento, c.start, c.end)
    if tieni:
        scheda = Entity.objects.filter(pk=c.decisione["schede"][0]).first()
        if scheda is None:
            raise DatiNonValidi("la scheda scelta non esiste più: si può solo seguire la fonte")
        rinviata = c.decisione["stato"] == ReviewStatus.DEFERRED
        della_fonte = qui.filter(start=c.start, end=c.end).exclude(provenance=Provenance.INTERPRETATION).first()
        if della_fonte is not None:                        # come una menzione corretta: la marca la fonte, la scheda no
            Mention.objects.filter(pk__in=[m.pk for m in qui if m.pk != della_fonte.pk]).delete()
            della_fonte.entity = principale(scheda)
            della_fonte.status = ReviewStatus.DEFERRED if rinviata else ReviewStatus.CORRECTED
            della_fonte.save(update_fields=["entity", "status"])
            return
        Mention.objects.filter(pk__in=[m.pk for m in qui]).delete()
        Mention.objects.create(
            segment=c.segmento, entity=principale(scheda), start=c.start, end=c.end, surface=c.segmento.text[c.start:c.end],
            provenance=Provenance.INTERPRETATION, cert=Cert.HIGH, resp=f"conflitto {c.pk}, deciso da {utente.get_username()}"[:200],
            status=ReviewStatus.DEFERRED if rinviata else ReviewStatus.VALIDATED)
        return
    if len(schede := set(Entity.objects.filter(pk__in={f["entita"] for f in c.fonte_ora}).values_list("pk", flat=True))) < len(
            {f["entita"] for f in c.fonte_ora}):
        raise DatiNonValidi("una scheda della fonte non esiste più: rileggere la versione, poi decidere")
    nostre = [m.pk for m in qui]
    # la proposta accettata non deve tornare alla prossima rilettura
    PropostaMenzione.objects.filter(menzione_creata__in=nostre, stato=PropostaMenzione.Stato.ACCETTATA).update(
        stato=PropostaMenzione.Stato.RIFIUTATA, motivazione=f"seguita la fonte aggiornata: {motivazione}", decisa_da=utente,
        decisa_il=timezone.now(), menzione_creata=None)
    Mention.objects.filter(pk__in=nostre).delete()
    Mention.objects.bulk_create([Mention(
        segment=c.segmento, status=ReviewStatus.VALIDATED, entity_id=f["entita"],
        **{k: f[k] for k in ("start", "end", "surface", "source_key", "provenance", "resp", "cert")})
        for f in c.fonte_ora if f["entita"] in schede])


def _togli(c: Conflitto, utente, motivazione: str) -> None:
    motivo = f"seguita la fonte aggiornata: {motivazione}"
    if c.tipo == Conflitto.Tipo.RELAZIONE:
        f = c.fattoide
        if f.status in FUORI_DALLE_RETI:                   # era rifiutata su un testo che non è più quello: si rivede
            f.status, f.nota, f.decisa_da, f.decisa_il = ReviewStatus.UNREVIEWED, "", None, None
        else:
            f.status, f.nota, f.decisa_da, f.decisa_il = ReviewStatus.REJECTED, motivo, utente, timezone.now()
        f.save(update_fields=["status", "nota", "decisa_da", "decisa_il"])
        return
    d = c.data
    d.stato, d.motivazione, d.decisa_da, d.decisa_il = DataNelTesto.Stato.RIFIUTATA, motivo, utente, timezone.now()
    d.save(update_fields=["stato", "motivazione", "decisa_da", "decisa_il"])
    Segment.objects.filter(pk=d.segmento_id).update(date_not_before=None, date_not_after=None)
    from apps.factoids.date_dei_fatti import ridata
    ridata(segment=d.segmento_id)                          # i fatti di quel passo tornano alla data del documento


def fotografa(menzioni) -> list[dict]:
    return [foto(m) for m in menzioni]
