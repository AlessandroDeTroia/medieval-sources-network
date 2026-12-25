"""Appartenenze a gruppi e istituzioni: affermazioni di uno studioso, con ruolo, periodo, passi e indizi (REQ-MOD-04).

Nessun modulo ne crea. Una relazione letta nel testo («appartiene a», «è re, duca o capo di») si propone come possibile
indizio, e diventa un'appartenenza solo se qualcuno la legge e la registra. Il comparire nello stesso passo e le comunità
calcolate non si propongono affatto. Quanto un'appartenenza è sostenuta lo dice ``rfm.appartenenze.sostegno`` dagli indizi
che contano adesso: quelli in una versione in uso, a favore, e non tratti da una relazione poi rifiutata.

Un'appartenenza non crea legami nelle reti.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from datetime import date

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.factoids.date_dei_fatti import certezze_dei_passi, del_passo
from apps.factoids.models import FUORI_DALLE_RETI, Cert, Factoid, Indizio, Mention, ReviewStatus
from apps.prosopography.models import Entity, Membership
from apps.sources.models import Segment
from apps.sources.versioni import id_in_uso
from rfm import appartenenze as regole
from rfm.dates import parse_w3c
from rfm.errori import DatiNonValidi
from rfm.tipi_relazione import compresi, padri

GRUPPI = (Entity.Kind.GROUP, Entity.Kind.INSTITUTION)
GENERALE = "legato-al-gruppo"                        # il tipo di relazione che comprende chi ha un posto in un gruppo
RUOLO_DI = {"a-capo-di": "guida"}
MASSIMO_POSSIBILI = 50
LUNGHEZZA_PASSO = 400


def deve(cond: bool, messaggio: str) -> None:
    if not cond:
        raise DatiNonValidi(messaggio)


# ------------------------------------------------------------------ strumenti comuni con gli eventi
def scheda_principale(pk, cosa: str) -> Entity:
    e = Entity.objects.select_related("merged_into").filter(pk=pk).first() if str(pk or "").isdigit() else None
    deve(e is not None, f"{cosa}: scheda inesistente")
    viste = set()
    while e.merged_into_id and e.pk not in viste:
        viste.add(e.pk)
        e = e.merged_into
    return e


def con_varianti(pk: int) -> list[int]:
    return [pk, *Entity.objects.filter(merged_into_id=pk).values_list("pk", flat=True)]


def passo_in_uso(pk) -> Segment:
    s = (Segment.objects.select_related("document__version__source").filter(pk=pk).first() if str(pk or "").isdigit() else None)
    deve(s is not None, "passo inesistente")
    deve(s.document.version_id in id_in_uso(), "il passo è di una fonte disattivata o di una versione non in uso")
    return s


def estremi(da: str, a: str) -> tuple[date | None, date | None]:
    """Un intervallo scritto AAAA, AAAA-MM o AAAA-MM-GG, anche aperto da un lato: «dal 1250», «fino al 1266»."""
    out = []
    for testo, lato in ((da, 0), (a, 1)):
        testo = str(testo or "").strip()
        letta = parse_w3c(testo) if testo else None
        deve(not testo or letta is not None, "data non valida: si scrive AAAA, AAAA-MM o AAAA-MM-GG")
        out.append(letta[lato] if letta else None)
    deve(not (out[0] and out[1]) or out[0] <= out[1], "la fine del periodo viene prima dell'inizio")
    return out[0], out[1]


def insieme(date_dei_passi: list[tuple]) -> tuple[date | None, date | None]:
    """Dal primo all'ultimo dei passi datati."""
    prime = [x for d in date_dei_passi if (x := d[0] or d[1])]
    ultime = [x for d in date_dei_passi if (x := d[1] or d[0])]
    return (min(prime), max(ultime)) if prime else (None, None)


def riferimento(s: Segment) -> str:
    return f"{s.document.version.source.title} – {s.document}"[:500]


def dove(s: Segment) -> dict:
    d = s.document
    return {"fonte": d.version.source.title, "versione": d.version_id, "documento": d.pk, "titolo": str(d)}


def accorcia(testo: str) -> str:
    return testo if len(testo) <= LUNGHEZZA_PASSO else testo[:LUNGHEZZA_PASSO] + "…"


def _scheda(e: Entity) -> dict:
    return {"id": e.pk, "label": e.label, "kind": e.kind}


def _testo(d: dict, campo: str, massimo: int | None = None) -> str:
    v = str(d.get(campo) or "").strip()
    deve(massimo is None or len(v) <= massimo, f"testo troppo lungo: al massimo {massimo} caratteri")
    return v


# ------------------------------------------------------------------ che cosa conta
def _conta(i: Indizio, versioni: set[int]) -> bool:
    return bool(i.segment_id and i.segment.document.version_id in versioni
                and not (i.fattoide_id and i.fattoide.status in FUORI_DALLE_RETI))


def _indizi(m: Membership) -> list[Indizio]:
    return list(m.indizi.select_related("segment__document__version__source", "fattoide", "aggiunto_da").order_by("pk"))


def giudizio(indizi: list[Indizio], versioni: set[int]) -> tuple[str, int]:
    """Quanto è sostenuta, e quanti indizi contrari ha."""
    validi = [i for i in indizi if _conta(i, versioni)]
    return regole.sostegno((i.tipo, i.segment_id) for i in validi if not i.contrario), sum(i.contrario for i in validi)


def _troppo_certa(cert: str, sostegno: str, contrari: int) -> bool:
    return cert == Cert.HIGH and (sostegno not in regole.SUFFICIENTI or contrari > 0)


def _controlla_certezza(m: Membership) -> None:
    deve(m.cert in Cert.values, f"certezza: {', '.join(Cert.values)}")
    deve(not _troppo_certa(m.cert, *giudizio(_indizi(m), set(id_in_uso()))),
         "la certezza non può essere alta: serve un passo che lo dica, o indizi di natura diversa in passi diversi, e nessuno "
         "contrario. Un titolo o un giuramento da solo è un indizio, non una prova")


# ------------------------------------------------------------------ scrivere
def _annota(m: Membership, utente, che: str, motivo: str = "") -> None:
    m.storia = [*m.storia, {"che": che, "da": utente.get_username(), "motivo": motivo,
                            "il": timezone.now().isoformat(timespec="seconds")}]


def _attiva(m: Membership) -> None:
    deve(m.stato == Membership.Stato.ATTIVA, "l'appartenenza è ritirata: prima si ripristina")


def _senza_doppioni(m: Membership) -> None:
    altre = Membership.objects.filter(
        person_id__in=con_varianti(m.person_id), group_id__in=con_varianti(m.group_id), ruolo=m.ruolo, stato=Membership.Stato.ATTIVA,
        not_before=m.not_before, not_after=m.not_after).exclude(pk=m.pk)
    deve(not altre.exists(), "c'è già un'appartenenza con lo stesso ruolo e lo stesso periodo: si aggiungono gli indizi a quella")


def _metti_campi(m: Membership, d: dict) -> None:
    """Ruolo, periodo, certezza e motivazione, quelli che ci sono in ``d``."""
    if "ruolo" in d:
        deve(d["ruolo"] in regole.etichette("ruoli"), "ruolo sconosciuto")
        m.ruolo = d["ruolo"]
    if "ruolo_nella_fonte" in d:
        m.ruolo_nella_fonte = _testo(d, "ruolo_nella_fonte", 200)
    if "da" in d or "a" in d:
        m.not_before, m.not_after = estremi(d.get("da"), d.get("a"))
        m.periodo_nota = _testo(d, "periodo_nota")
        deve(bool(m.periodo_nota) or not (m.not_before or m.not_after), "per il periodo serve una nota: da dove viene")
    if "certezza" in d:
        m.cert = str(d["certezza"])
    if "motivazione" in d:
        m.motivazione = _testo(d, "motivazione")


def _nuovo_indizio(m: Membership, utente, d: dict) -> Indizio:
    """Un indizio da un passo scelto, o da una relazione letta nel passo: usarla vuol dire averla letta, e la convalida."""
    f, nota = None, _testo(d, "nota")
    if d.get("fattoide"):
        f = Factoid.objects.select_related("relation_type").filter(pk=d["fattoide"]).first() if str(d["fattoide"]).isdigit() else None
        deve(f is not None and f.relation_type is not None and f.relation_type.code in _tipi_del_gruppo(),
             "la relazione non dice un posto in un gruppo")
        deve(f.status not in FUORI_DALLE_RETI, "la relazione è rifiutata o rinviata: prima si decide")
        deve(f.subject_id in con_varianti(m.person_id) and f.obj_id in con_varianti(m.group_id), "la relazione è di altre schede")
        nota = nota or f"nel passo si legge la relazione «{f.relation_type.label}»"
    s = passo_in_uso(f.segment_id if f else d.get("segmento"))
    tipo = "dichiarazione" if f else str(d.get("tipo") or "")
    deve(tipo in regole.etichette("indizi"), "tipo di indizio sconosciuto")
    deve(bool(nota), "serve una nota: che cosa prova il passo. Comparire nello stesso passo non basta")
    deve(Mention.objects.filter(segment=s, entity_id__in=[*con_varianti(m.person_id), *con_varianti(m.group_id)])
         .exclude(status__in=FUORI_DALLE_RETI).exists(), "il passo non cita né la persona né il gruppo")
    contrario = d.get("contrario") is True and f is None
    deve(not m.indizi.filter(segment=s, tipo=tipo, contrario=contrario).exists(), "questo passo è già tra gli indizi, con lo stesso tipo")
    if f and f.status == ReviewStatus.UNREVIEWED:
        from apps.factoids.multilivello import decidi
        decidi(f, utente, ReviewStatus.VALIDATED, "letta per registrare un'appartenenza")
    return Indizio.objects.create(appartenenza=m, tipo=tipo, contrario=contrario, segment=s, fattoide=f, passo=s.text,
                                  riferimento=riferimento(s), nota=nota, aggiunto_da=utente)


@transaction.atomic
def crea(utente, d: dict) -> Membership:
    """Registra un'appartenenza con il suo primo indizio (``indizio``: segmento, tipo, nota; oppure fattoide)."""
    persona, gruppo = scheda_principale(d.get("persona"), "persona"), scheda_principale(d.get("gruppo"), "gruppo")
    deve(persona.kind == Entity.Kind.PERSON, "solo una persona appartiene a un gruppo")
    deve(gruppo.kind in GRUPPI, "si appartiene a un gruppo o a un'istituzione")
    primo = d.get("indizio")
    deve(isinstance(primo, dict), "serve almeno un passo che la sostenga")
    deve(primo.get("contrario") is not True, "il primo indizio deve essere a favore")
    m = Membership(person=persona, group=gruppo, creata_da=utente)
    _metti_campi(m, {"ruolo": "membro", "certezza": "medium", **d})
    _senza_doppioni(m)
    _annota(m, utente, "registrata")
    m.save()
    _nuovo_indizio(m, utente, primo)
    _controlla_certezza(m)
    return m


def _da_cambiare(m: Membership) -> Membership:
    return Membership.objects.select_for_update().get(pk=m.pk)


@transaction.atomic
def modifica(m: Membership, utente, d: dict) -> Membership:
    m = _da_cambiare(m)
    _attiva(m)
    prima = (m.ruolo, m.ruolo_nella_fonte, m.not_before, m.not_after, m.periodo_nota, m.cert, m.motivazione)
    _metti_campi(m, d)
    if (m.ruolo, m.ruolo_nella_fonte, m.not_before, m.not_after, m.periodo_nota, m.cert, m.motivazione) == prima:
        return m
    _senza_doppioni(m)
    _controlla_certezza(m)
    ruolo, _, da, a, _, cert, _ = prima
    _annota(m, utente, "modificata", f"prima: {ruolo}, {da or '…'} – {a or '…'}, certezza {Cert(cert).label if cert in Cert.values else cert}")
    m.save()
    return m


@transaction.atomic
def aggiungi_indizio(m: Membership, utente, d: dict) -> Membership:
    m = _da_cambiare(m)
    _attiva(m)
    i = _nuovo_indizio(m, utente, d)
    if i.contrario and m.cert == Cert.HIGH:          # un passo la contraddice: non può restare certa
        m.cert = Cert.MEDIUM
    _controlla_certezza(m)
    _annota(m, utente, "aggiunto un indizio contrario" if i.contrario else "aggiunto un indizio", i.riferimento)
    m.save()
    return m


@transaction.atomic
def togli_indizio(m: Membership, utente, indizio) -> Membership:
    m = _da_cambiare(m)
    _attiva(m)
    i = m.indizi.filter(pk=indizio).first() if str(indizio or "").isdigit() else None
    deve(i is not None, "l'indizio non è di questa appartenenza")
    deve(i.contrario or m.indizi.filter(contrario=False).exclude(pk=i.pk).exists(),
         "è l'unico indizio a favore: senza, l'appartenenza si ritira")
    _annota(m, utente, "tolto un indizio", f"{regole.etichette('indizi').get(i.tipo, i.tipo)}, {i.riferimento}: {i.nota}")
    i.delete()
    _controlla_certezza(m)
    m.save()
    return m


@transaction.atomic
def ritira(m: Membership, utente, motivo: str) -> Membership:
    m = _da_cambiare(m)
    _attiva(m)
    motivo = str(motivo or "").strip()
    deve(bool(motivo), "serve il motivo")
    m.stato = Membership.Stato.RITIRATA
    _annota(m, utente, "ritirata", motivo)
    m.save()
    return m


@transaction.atomic
def ripristina(m: Membership, utente) -> Membership:
    m = _da_cambiare(m)
    deve(m.stato == Membership.Stato.RITIRATA, "l'appartenenza non è ritirata")
    deve(m.person.kind == Entity.Kind.PERSON and m.group.kind in GRUPPI, "le schede hanno cambiato tipo: non si può ripristinare")
    _senza_doppioni(m)
    m.stato = Membership.Stato.ATTIVA
    _controlla_certezza(m)
    _annota(m, utente, "ripristinata")
    m.save()
    return m


# ------------------------------------------------------------------ leggere
def _voce(m: Membership, versioni: set[int], pubblica: bool) -> dict:
    indizi = _indizi(m)
    sostegno, contrari = giudizio(indizi, versioni)
    certezze = certezze_dei_passi([i.segment_id for i in indizi if i.segment_id])
    righe, tempi = [], []
    for i in indizi:
        conta = _conta(i, versioni)
        if pubblica and not conta:
            continue
        da, a = del_passo(i.segment, certezze)[:2] if conta else (None, None)
        if conta and not i.contrario:
            tempi.append((da, a))
        riga = {"id": i.pk, "tipo": i.tipo, "etichetta": regole.etichette("indizi").get(i.tipo, i.tipo), "contrario": i.contrario,
                "conta": conta, "passo": accorcia(i.segment.text if conta else i.passo), "da": da, "a": a, "nota": i.nota,
                **(dove(i.segment) if conta else {"fonte": i.riferimento, "versione": None, "documento": None, "titolo": ""})}
        if not pubblica:
            riga |= {"cambiato": conta and i.segment.text != i.passo, "da_chi": i.aggiunto_da.get_username() if i.aggiunto_da else None}
        righe.append(riga)
    propria = bool(m.not_before or m.not_after)
    da, a = (m.not_before, m.not_after) if propria else insieme(tempi)
    ruoli, sostegni = regole.etichette("ruoli"), regole.etichette("sostegni")
    voce = {
        "id": m.pk, "persona": _scheda(m.person), "gruppo": _scheda(m.group), "ruolo": m.ruolo, "ruolo_etichetta": ruoli.get(m.ruolo, m.ruolo),
        "ruolo_nella_fonte": m.ruolo_nella_fonte, "certezza": m.cert, "sostegno": sostegno, "sostegno_etichetta": sostegni[sostegno],
        "contrari": contrari, "stato": m.stato, "motivazione": m.motivazione,
        "periodo": {"da": da, "a": a, "origine": "studioso" if propria else "passi", "nota": m.periodo_nota if propria else ""},
        "indizi": righe}
    if pubblica:                                     # le note di lavoro restano a chi ha un account (REQ-NF-23)
        voce |= {"motivazione": "", "periodo": {**voce["periodo"], "nota": ""}, "indizi": [{**r, "nota": ""} for r in righe]}
    else:
        voce |= {"troppo_certa": _troppo_certa(m.cert, sostegno, contrari), "storia": m.storia,
                 "creata_da": m.creata_da.get_username() if m.creata_da else None}
    return voce


def voce(m: Membership) -> dict:
    return _voce(m, set(id_in_uso()), pubblica=False)


def della_scheda(ids: list[int], pubblica: bool = False) -> list[dict]:
    """Le appartenenze di una persona o i membri di un gruppo, in ordine di tempo. A chi non ha un account mancano quelle
    ritirate e quelle che nessun passo delle versioni in uso sostiene."""
    qs = Membership.objects.filter(Q(person_id__in=ids) | Q(group_id__in=ids)).select_related("person", "group", "creata_da")
    if pubblica:
        qs = qs.filter(stato=Membership.Stato.ATTIVA)
    versioni = set(id_in_uso())
    voci = [_voce(m, versioni, pubblica) for m in qs.order_by("pk")]
    if pubblica:
        from config.pubblico import visibili
        mostrabili = visibili({v[k]["id"] for v in voci for k in ("persona", "gruppo")})
        voci = [v for v in voci if v["sostegno"] != "senza" and {v["persona"]["id"], v["gruppo"]["id"]} <= mostrabili]
    return sorted(voci, key=lambda v: (v["stato"] != Membership.Stato.ATTIVA, v["periodo"]["da"] or v["periodo"]["a"] or date.max, v["id"]))


def _tipi_del_gruppo() -> set[str]:
    from apps.factoids.multilivello import vocabolario
    return compresi(GENERALE, padri(vocabolario()[1])) - {GENERALE}


def possibili(ids: list[int]) -> list[dict]:
    """Relazioni con un gruppo lette nei passi e non ancora usate come indizio: da leggere, non appartenenze."""
    qs = (Factoid.objects.filter(Q(subject_id__in=ids) | Q(obj_id__in=ids), kind=Factoid.Kind.RELATION,
                                 relation_type__code__in=_tipi_del_gruppo(), subject__kind=Entity.Kind.PERSON, obj__kind__in=GRUPPI,
                                 segment__document__version_id__in=id_in_uso(), indizi__isnull=True)
          .nelle_reti().select_related("subject", "obj", "relation_type", "segment__document__version__source")
          .order_by("segment__document__date_not_before", "pk"))
    return [{"fattoide": f.pk, "persona": _scheda(f.subject), "gruppo": _scheda(f.obj), "relazione": f.relation_type.label,
             "ruolo": RUOLO_DI.get(f.relation_type.code, "membro"), "stato": f.status, "passo": accorcia(f.segment.text), **dove(f.segment)}
            for f in qs[:MASSIMO_POSSIBILI]]
