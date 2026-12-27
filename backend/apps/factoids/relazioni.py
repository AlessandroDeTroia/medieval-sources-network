"""Modulo delle relazioni: applica le regole di ``rfm.relazioni`` a una versione importata.

Produce fattoidi di relazione (parentela, fedeltà, gruppi, uffici e signorie, origine, possesso e presenza nei luoghi) e, per i documenti, l'atto
come evento con il luogo di emissione e chi vi partecipa: il destinatario e, nelle fonti che non sono racconti, autore,
esecutore, beneficiario, giudice, notaio, cancelliere e testimoni (REQ-ARR-12, regole in ``rfm.ruoli``). Di un testimone il
valore del fattoide dice la cerchia, dell'autore o del beneficiario, quando si sa. Tutto ciò che produce è un'inferenza
(provenienza «prov-inference»), con il modulo e la sua versione come responsabile, la regola e la
certezza; non tocca le menzioni né i dati della fonte.

Legge anche i titoli di una persona che non dicono né luogo né gruppo: fattoidi di attributo, una volta per
documento, con le regole di ``rfm.titoli`` (REQ-MOD-03). Nelle fonti narrative legge anche chi fa che cosa a chi, con il segno
(REQ-ARR-22, ``rfm.azioni``).

Si può riapplicare: ciò che il modulo (in qualunque sua versione) aveva prodotto e ritrova resta lo
stesso fattoide, con il suo numero, così le anomalie che lo nominano valgono ancora; ciò che non
ritrova e nessuno ha rivisto si toglie; ciò che uno studioso ha convalidato, corretto o rifiutato
resta e non si ricrea, nemmeno con il tipo, il ruolo o il titolo che aveva prima della correzione né se intanto una delle
sue schede è stata ricondotta a un'altra. Usa solo le menzioni
che vengono dalla fonte (anche quelle che la fonte stessa dichiara inferite dalla sua procedura),
non quelle aggiunte dai moduli del portale e non riviste, per non costruire inferenze del portale
su altre inferenze del portale. Una relazione che la fonte ha già marcato nello stesso passo non si ripete.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable
from pathlib import Path

from django.db import transaction

from apps.factoids import date_dei_fatti
from apps.factoids.models import Event, Factoid, Provenance, RelationType, ReviewStatus
from apps.prosopography.models import Entity
from apps.sources.models import Document, Segment, Source, SourceVersion
from rfm import azioni, ruoli, titoli
from rfm import relazioni as regole
from rfm.avanzamento import ciclo

TIPO_ATTO = "atto"
MODULO = "rfm.relazioni.formule v"                   # ogni versione del modulo
#: ruolo delle relazioni che la fonte stessa marca: le scrive il connettore, che le rifà a ogni lettura
DALLA_FONTE = "marcata dalla fonte"


#: ciò che il modulo riscrive su un fattoide non rivisto che ritrova
AGGIORNATI = ["subject_id", "obj_id", "event_id", "not_before", "not_after", "date_cert", "date_origine", "resp", "cert",
              "sign", "value"]
#: le relazioni di un atto che dicono di chi è la cerchia di un testimone
LEGAMI_DI_CERCHIA = ("parentela", "fedelta", "emittente")


def resp_di(cfg: dict) -> str:
    return f"{cfg['module']} v{cfg['version']}"


def assicura_vocabolario(cfg: dict) -> dict[str, RelationType]:
    """Tipi di relazione con livelli, lettura inversa e tipo d'oggetto (idempotente)."""
    out = {}
    for t in cfg["tipi"]:
        out[t["code"]], _ = RelationType.objects.update_or_create(code=t["code"], defaults={
            "label": t["label"], "inverse_label": t["inverso"], "livelli": t["livelli"],
            "core_category": t["livelli"][0], "symmetric": t["simmetrico"], "oggetto": t["oggetto"],
            "area": "comune"})
    for t in cfg["tipi"]:                            # i padri dopo, quando ci sono tutti (REQ-MOD-05)
        padre = out.get(t.get("padre"))
        if out[t["code"]].parent_id != (padre.pk if padre else None):
            out[t["code"]].parent = padre
            out[t["code"]].save(update_fields=["parent"])
    return out


def tipo_del_vocabolario(codice: str) -> RelationType | None:
    """Il tipo da dare a una relazione, da chi la rivede o la aggiunge; nessuno se è sconosciuto o serve solo a raggruppare.

    I tipi arrivano nel database quando gira il modulo: uno nuovo del vocabolario entra qui, se lo si sceglie prima."""
    cfg = regole.carica()
    voce = next((t for t in cfg["tipi"] if t["code"] == codice), None)
    if voce is not None and not voce["assegnabile"]:
        return None
    rt = RelationType.objects.filter(code=codice).first()
    return rt or (assicura_vocabolario(cfg)[codice] if voce is not None else None)


def _chiave(segment_id, kind, subject_id, obj_id, type_id, role, value) -> tuple:
    return (segment_id, kind, subject_id, obj_id, type_id, role or "", value or "")


def chiave_del_modulo(f: Factoid, segmento: int | None = None, scheda: Callable[[int], int] = int) -> tuple:
    """La chiave di un fattoide con il tipo che gli aveva dato chi l'ha prodotto, prima di una correzione. ``scheda`` dà la
    scheda principale: la stessa relazione resta la stessa anche dopo un'unione."""
    ruolo, valore = f.role, f.value
    if f.kind == Factoid.Kind.PARTICIPATION and f.resp.startswith(MODULO):   # è la cerchia di un testimone: può cambiare
        valore = ""
    if f.valore_proposto and f.kind == Factoid.Kind.PARTICIPATION:
        ruolo = f.valore_proposto
    elif f.valore_proposto:
        valore = f.valore_proposto
    return _chiave(segmento or f.segment_id, f.kind, scheda(f.subject_id), scheda(f.obj_id) if f.obj_id else None,
                   f.tipo_proposto_id or f.relation_type_id, ruolo, valore)


def crea_dalla_fonte(corpus, passi: dict[str, Segment], schede: dict[str, Entity]) -> int:
    """Le relazioni che la fonte ha già marcato (REQ-ARR-17): asserzioni sue, non inferenze del portale."""
    if not corpus.relations:
        return 0
    tipi = assicura_vocabolario(regole.carica())
    fattoidi = []
    for r in corpus.relations:
        if r.segment_id not in passi:                            # in un documento rimasto uguale: c'è già (REQ-AGG-04)
            continue
        a, b, seg = schede[r.subject_id], schede[r.object_id], passi[r.segment_id]
        if a.pk == b.pk:                                         # due voci della fonte, una scheda sola nel portale
            continue
        da, al, cert = date_del_documento(seg.document)
        fattoidi.append(Factoid(
            kind=Factoid.Kind.RELATION, segment=seg, subject=a, obj=b, relation_type=tipi[r.type], role=DALLA_FONTE,
            not_before=da, not_after=al, date_cert=cert, provenance=r.provenance, resp=r.resp[:200], cert=r.cert,
            nota=f"Nella fonte: «{r.name}»" if r.name else ""))
    Factoid.objects.bulk_create(fattoidi, batch_size=2000)
    return len(fattoidi)


def e_attuale(usato: dict) -> bool:
    """Il modulo che ha dato ``usato`` (``SourceVersion.meta["relazioni"]``) è quello di adesso, con titoli e ruoli?"""
    resp = resp_di(regole.carica())
    return (usato.get("modulo"), usato.get("modulo_titoli"), usato.get("modulo_ruoli")) == (resp, titoli.resp(resp), ruoli.resp(resp))


def date_del_documento(doc: Document) -> tuple:
    return doc.date_not_before, doc.date_not_after, doc.date_cert or ""


@transaction.atomic
def applica(version: SourceVersion, path: str | Path = regole.CONFIG,
            documenti: list[int] | None = None) -> dict:
    """Con ``documenti`` il modulo legge e rifà solo quelli: il resto della versione resta com'è (REQ-AGG-04)."""
    from apps.sources.non_marcate import _canoniche
    cfg = regole.carica(path)
    resp = resp_di(cfg)
    canon = _canoniche()

    def scheda(pk: int) -> int:
        return canon.get(pk, pk)

    tipi = assicura_vocabolario(cfg)
    scelti = Document.objects.filter(version=version)
    if documenti is not None:
        scelti = scelti.filter(pk__in=documenti)

    modulo = f"{cfg['module']} v"                    # ogni versione del modulo: la nuova sostituisce le vecchie
    prodotti = Factoid.objects.filter(segment__document__in=scelti, resp__startswith=modulo)
    rivisti: set[tuple] = set()
    corretti_senza_origine: set[tuple] = set()       # corretti prima che si ricordasse il tipo del modulo
    simmetrici = set(RelationType.objects.filter(symmetric=True).values_list("pk", flat=True))
    da_rivedere: dict[tuple, list[Factoid]] = defaultdict(list)
    titoli_rivisti: set[tuple] = set()               # documento, scheda, titolo: valgono per tutto il documento
    ruoli_rivisti: set[tuple] = set()                # lo stesso per documento, scheda, ruolo
    for f in prodotti.select_related("segment").order_by("pk"):
        k = chiave_del_modulo(f, scheda=scheda)
        if f.status == ReviewStatus.UNREVIEWED:
            da_rivedere[k].append(f)
            continue
        rivisti.add(k)
        if f.obj_id and k[4] in simmetrici:          # «A fratello di B» deciso vale anche per «B fratello di A»
            rivisti.add((*k[:2], k[3], k[2], *k[4:]))
        if f.kind == Factoid.Kind.ATTRIBUTE:
            titoli_rivisti.add((f.segment.document_id, scheda(f.subject_id), f.valore_proposto or f.value))
        elif f.kind == Factoid.Kind.PARTICIPATION:
            ruoli_rivisti |= {(f.segment.document_id, scheda(f.subject_id), x) for x in (f.role, f.valore_proposto) if x}
        if f.status == ReviewStatus.CORRECTED and f.tipo_proposto_id is None:
            corretti_senza_origine.add((*k[:4], *k[5:]))
    ritrovati: list[Factoid] = []
    dichiarate: set[tuple] = set()                   # ciò che la fonte marca già, nei due sensi se è simmetrico
    for f in Factoid.objects.filter(segment__document__in=scelti, role=DALLA_FONTE).select_related("relation_type"):
        a, b = scheda(f.subject_id), scheda(f.obj_id)
        for t in {f.relation_type_id, f.tipo_proposto_id or f.relation_type_id}:
            dichiarate |= {(f.segment_id, t, a, b)} | ({(f.segment_id, t, b, a)} if f.relation_type.symmetric else set())

    kinds = dict(Entity.objects.filter(mentions__segment__document__in=scelti)
                 .values_list("pk", "kind").distinct())
    conteggi: Counter = Counter()
    nuovi: list[Factoid] = []
    certezze = date_dei_fatti.certezze_dei_passi(Segment.objects.filter(document__in=scelti).values("pk"))

    def aggiungi(f: Factoid, regola: str) -> None:
        if f.kind != Factoid.Kind.PARTICIPATION:     # la data del passo, se ne ha una sua (REQ-MOD-06)
            date_dei_fatti.assegna(f, certezze)
        k = chiave_del_modulo(f, scheda=scheda)
        if f.obj_id and (f.segment_id, f.relation_type_id, scheda(f.subject_id), scheda(f.obj_id)) in dichiarate:
            conteggi["gia_nella_fonte"] += 1
            return
        if k in rivisti or (*k[:4], *k[5:]) in corretti_senza_origine:
            conteggi["gia_rivisti"] += 1
            return
        if da_rivedere.get(k):                       # lo stesso di prima: resta lui, aggiornato
            stesse = [(x.subject_id, x.obj_id) == (f.subject_id, f.obj_id) for x in da_rivedere[k]]
            vecchio = da_rivedere[k].pop(stesse.index(True) if any(stesse) else 0)
            if any(getattr(vecchio, c) != getattr(f, c) for c in AGGIORNATI):
                for c in AGGIORNATI:
                    setattr(vecchio, c, getattr(f, c))
                ritrovati.append(vecchio)
        else:
            nuovi.append(f)
        conteggi[regola] += 1

    def relazione(seg: Segment, a: regole.Asserzione) -> None:
        if scheda(a.soggetto) == scheda(a.oggetto):  # due voci della fonte che ora sono una scheda sola (REQ-ARR-38)
            return
        doc = seg.document
        aggiungi(Factoid(kind=Factoid.Kind.RELATION, segment=seg, subject_id=a.soggetto, obj_id=a.oggetto,
                         relation_type=tipi[a.tipo], value=a.valore,
                         not_before=None if a.passato else doc.date_not_before, not_after=doc.date_not_after,
                         date_cert=doc.date_cert or "", provenance=Provenance.INFERENCE, resp=resp, cert=a.certezza), a.regola)

    def azione(seg: Segment, x: azioni.Azione) -> None:
        doc = seg.document
        aggiungi(Factoid(kind=Factoid.Kind.RELATION, segment=seg, subject_id=x.soggetto, obj_id=x.oggetto,
                         relation_type=tipi[x.tipo], value=x.valore, sign=x.segno,
                         not_before=doc.date_not_before, not_after=doc.date_not_after, date_cert=doc.date_cert or "",
                         provenance=Provenance.INFERENCE, resp=resp, cert=x.certezza), "azioni")

    narrativa = version.source.kind == Source.Kind.NARRATIVA     # negli atti le stesse parole sono formule, non racconto
    segmenti = (Segment.objects.filter(document__in=scelti).select_related("document")
                .prefetch_related("mentions").order_by("document_id", "index"))
    per_documento: dict[int, list[tuple[Segment, list[regole.M]]]] = {}
    legami: dict[int, set[tuple[int, int]]] = defaultdict(set)
    resp_titoli, resp_ruoli = titoli.resp(resp), ruoli.resp(resp)
    detti: set[tuple] = set()                        # titoli già letti: uno per persona e documento
    for seg in ciclo(segmenti.iterator(chunk_size=2000), totale=segmenti.count(), fase="frasi"):
        ms = [regole.M(m.start, m.end, kinds.get(m.entity_id, ""), m.entity_id) for m in seg.mentions.all()
              if not m.resp.startswith("rfm.") and m.status != ReviewStatus.REJECTED
              and not (m.resp.startswith("non-marcati ") and m.status == ReviewStatus.UNREVIEWED)]
        per_documento.setdefault(seg.document_id, []).append((seg, ms))
        doc = seg.document
        asserzioni = regole.asserzioni_segmento(seg.text, ms, cfg)
        for a in asserzioni:
            relazione(seg, a)
            if a.regola in LEGAMI_DI_CERCHIA:
                legami[seg.document_id].add((a.soggetto, a.oggetto))
        if narrativa:
            for x in azioni.azioni(seg.text, ms):
                if scheda(x.soggetto) != scheda(x.oggetto):          # due voci della fonte per la stessa persona
                    azione(seg, x)
        # titoli senza luogo né gruppo (REQ-MOD-03); quelli che una relazione dice già non si ripetono
        for t in titoli.titoli_segmento(seg.text, ms, asserzioni):
            if (chi := (seg.document_id, scheda(t.soggetto), t.valore)) in detti:
                continue
            detti.add(chi)
            if chi in titoli_rivisti:
                conteggi["gia_rivisti"] += 1
                continue
            aggiungi(Factoid(kind=Factoid.Kind.ATTRIBUTE, segment=seg, subject_id=t.soggetto, value=t.valore,
                             not_before=doc.date_not_before, not_after=doc.date_not_after, date_cert=doc.date_cert or "",
                             provenance=Provenance.INFERENCE, resp=resp_titoli, cert=t.certezza), "titoli")

    luoghi = set(Entity.objects.filter(kind=Entity.Kind.PLACE).values_list("pk", flat=True))
    atti_esistenti = {e.document_id: e for e in Event.objects.filter(document__in=scelti, resp__startswith=modulo)}
    atti_ritrovati: set[int] = set()
    rivisti_negli_atti = set(prodotti.filter(event__isnull=False).exclude(status=ReviewStatus.UNREVIEWED)
                             .values_list("event_id", flat=True))
    for doc in ciclo(list(scelti.order_by("pk")), fase="atti"):
        luogo = (doc.attrs or {}).get("luogo")
        luogo = luogo if luogo in luoghi else None
        dest = None
        passi = per_documento.get(doc.pk, [])
        if chi := regole.emittente([(seg.text, ms) for seg, ms in passi], cfg):      # «fidelis noster»: di chi emette l'atto
            for seg, ms in passi:
                for a in regole.fedeli_dell_emittente(seg.text, ms, chi, cfg):
                    relazione(seg, a)
                    legami[doc.pk].add((a.soggetto, a.oggetto))
        for seg, ms in passi:
            d = regole.destinatario(seg.text, ms, cfg["atto"])
            if d:
                dest = (seg, d)
                break
        # chi altro partecipa: un racconto non è un atto, e lì «Ego» e «presentibus» sono parole dei personaggi (REQ-ARR-12)
        altri = [] if narrativa else ruoli.partecipazioni([(seg.text, ms) for seg, ms in passi], chi, legami[doc.pk])
        if luogo is None and dest is None and not altri:
            continue
        ev = atti_esistenti.get(doc.pk)
        if ev is None:
            ev = Event.objects.create(event_type=TIPO_ATTO, label=doc.title[:300], place_id=luogo,
                                      not_before=doc.date_not_before, not_after=doc.date_not_after, document=doc,
                                      provenance=Provenance.INFERENCE, resp=resp, cert=cfg["atto"]["certezza_luogo"])
        elif ev.pk not in rivisti_negli_atti:
            Event.objects.filter(pk=ev.pk).update(label=doc.title[:300], place_id=luogo, not_before=doc.date_not_before,
                                                  not_after=doc.date_not_after, resp=resp,
                                                  cert=cfg["atto"]["certezza_luogo"])
        atti_ritrovati.add(ev.pk)
        conteggi["atti"] += 1
        if luogo:
            conteggi["luogo_di_emissione"] += 1
        presi: set[tuple] = set()

        def partecipa(seg: Segment, soggetto: int, ruolo: str, certezza: str, di_chi: str, cerchia: str = "") -> None:
            """Una persona ha un ruolo una volta sola in un atto, anche se due voci della fonte sono la stessa scheda."""
            k = (doc.pk, scheda(soggetto), ruolo)
            if k in presi:
                return
            presi.add(k)
            if k in ruoli_rivisti:
                conteggi["gia_rivisti"] += 1
                return
            aggiungi(Factoid(kind=Factoid.Kind.PARTICIPATION, segment=seg, subject_id=soggetto, event=ev, role=ruolo, value=cerchia,
                             not_before=doc.date_not_before, not_after=doc.date_not_after, date_cert=doc.date_cert or "",
                             provenance=Provenance.INFERENCE, resp=di_chi, cert=certezza), ruolo)

        if dest:
            partecipa(dest[0], dest[1].soggetto, "destinatario", dest[1].certezza, resp)
        for p in altri:
            partecipa(passi[p.segmento][0], p.soggetto, p.ruolo, p.certezza, resp_ruoli, p.cerchia)

    Factoid.objects.bulk_update(ritrovati, [c.removesuffix("_id") for c in AGGIORNATI], batch_size=2000)
    Factoid.objects.bulk_create(nuovi, batch_size=2000)
    superati = [f.pk for ff in da_rivedere.values() for f in ff]
    for i in range(0, len(superati), 5000):
        Factoid.objects.filter(pk__in=superati[i:i + 5000]).delete()
    # restano gli atti di oggi e quelli a cui è legato qualcosa di rivisto o di aggiunto a mano
    Event.objects.filter(document__in=scelti, resp__startswith=modulo, participations__isnull=True).exclude(
        pk__in=atti_ritrovati).delete()
    from apps.networks.cache import invalida
    invalida(versioni=())                                       # bulk_create non manda i segnali
    version.meta = {**(version.meta or {}), "relazioni": (
        {"modulo": resp, "modulo_titoli": resp_titoli, "modulo_ruoli": resp_ruoli, **dict(conteggi)} if documenti is None else
        {**((version.meta or {}).get("relazioni") or {}), "modulo": resp, "modulo_titoli": resp_titoli, "modulo_ruoli": resp_ruoli,
         "ultima_mirata": {"documenti": len(documenti), **dict(conteggi)}})}
    version.save(update_fields=["meta"])
    return {"modulo": resp, **dict(conteggi)}
