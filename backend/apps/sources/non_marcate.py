"""Nomi e date non marcati in una fonte (REQ-ARR-10, REQ-ARR-32): il modulo «non-marcati».

Per la versione in uso di una fonte:
- **nomi**: cerca nei passi le forme con cui le schede del portale sono state lette nelle fonti
  (``rfm.non_marcate``) e ne fa menzioni inferite, con modulo, versione e certezza. Non entrano nelle reti finché
  non le si include di proposito o uno studioso non le convalida (REQ-ARR-03, REQ-RET-03);
- **nomi mai visti**: cerca nomi che nessuna fonte ha ancora marcato e ne fa proposte (``apps.sources.nomi_nuovi``);
- **date**: cerca nei passi le date scritte e non marcate (``rfm.date_nel_testo``) e ne fa proposte
  (``DataNelTesto``): accettata, una data diventa la data propria del passo; se il passo ne ha già una, resta
  registrata come letta bene.

Si può rieseguire: le menzioni inferite non ancora riviste e le date ancora in attesa si rifanno; quelle convalidate,
corrette o rifiutate restano. Una proposta rifiutata torna **solo se cambia il bersaglio**: sullo stesso tratto di
testo si propone un'altra scheda, o un'altra data, mai di nuovo quella rifiutata.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import defaultdict

from django.db import transaction
from django.utils import timezone

from apps.factoids.date_dei_fatti import ridata
from apps.factoids.models import Cert, Mention, Provenance, ReviewStatus
from apps.networks.cache import invalida
from apps.prosopography.decisioni import canoniche as _canoniche
from apps.prosopography.models import Arricchimento, Entity
from apps.sources.decisioni import DecisioniSulPasso
from apps.sources.models import DataNelTesto, Document, Segment, Source
from rfm import date_nel_testo, non_marcate, stili_anno
from rfm.avanzamento import ciclo, fasi
from rfm.dates import indiction_in_text, indictions_in, parse_w3c
from rfm.errori import DatiNonValidi

NOME = "non-marcati"
TIPI = ("person", "place", "group")


def forme_note(escluse: bool = False) -> dict[int, tuple[str, set[str]]]:
    """Tipo e forme di tutte le schede principali: etichetta, forme registrate e forme marcate nelle fonti attive.

    Le schede escluse dalle reti e le marcature rifiutate restano fuori, salvo ``escluse``: sono errori di individuazione."""
    canon = _canoniche()
    schede = {pk: (kind, label, attrs or {}) for pk, kind, label, attrs in
              Entity.objects.filter(kind__in=TIPI, merged_into__isnull=True).values_list("pk", "kind", "label", "attrs")}
    forme: dict[int, set[str]] = defaultdict(set)
    for pk, (_, label, attrs) in schede.items():
        if escluse or not attrs.get("escluso_dalle_reti"):
            forme[pk] |= {label, *(attrs.get("forme") or [])}
    marcate = (Mention.objects.filter(entity__kind__in=TIPI, segment__document__version__source__attiva=True)
               .exclude(provenance=Provenance.INFERENCE).values_list("entity_id", "surface").distinct())
    if not escluse:                                  # rifiutata: lì la fonte non parlava di quella scheda
        marcate = marcate.exclude(status=ReviewStatus.REJECTED)
    for e, forma in marcate:
        pk = canon.get(e, e)
        if pk in forme:
            forme[pk].add(forma)
    return {pk: (schede[pk][0], f) for pk, f in forme.items()}


def dizionario() -> non_marcate.Dizionario:
    """Le forme con cui le schede sono già state lette, senza quelle delle schede escluse dalle reti."""
    return non_marcate.Dizionario((pk, tipo, f) for pk, (tipo, f) in forme_note().items())


def _resp(modulo: str, versione: str) -> str:
    return f"{modulo} {versione}"


def resp_dei_nomi() -> str:
    return _resp(NOME, non_marcate.VERSIONE)


def resp_delle_date() -> str:
    return _resp(NOME, date_nel_testo.VERSIONE)


def opzioni_delle_date(op: dict) -> dict:
    return {"anno_minimo": int(op["anno_minimo"]), "anno_massimo": int(op["anno_massimo"]), "stile": op["stile_indizione"],
            "stile_anno": op["stile_anno"]}


@transaction.atomic
def nomi(versione, segmenti, documenti: list[int] | None = None) -> dict:
    """Menzioni inferite per i nomi noti non marcati nei passi della versione, o dei soli ``documenti`` (REQ-AGG-04)."""
    diz = dizionario()
    resp = resp_dei_nomi()
    qui = {"segment__document__version": versione} if documenti is None else {"segment__document__in": documenti}
    rifatte = Mention.objects.filter(**qui, resp__startswith=f"{NOME} ",
                                     status=ReviewStatus.UNREVIEWED).delete()[1].get("factoids.Mention", 0)
    occupati: dict[int, list[tuple[int, int]]] = defaultdict(list)
    rifiutati: dict[int, list[tuple[int, int, int]]] = defaultdict(list)     # stesso tratto, stessa scheda: non torna
    canon = _canoniche()
    for seg, a, b, e, stato in (Mention.objects.filter(**qui)
                                .values_list("segment_id", "start", "end", "entity_id", "status")):
        if stato == ReviewStatus.REJECTED:
            rifiutati[seg].append((a, b, canon.get(e, e)))
        else:
            occupati[seg].append((a, b))
    # e nemmeno la scheda rifiutata in una proposta su quel tratto, di chiunque fosse (REQ-ARR-38)
    decisi = DecisioniSulPasso(versione.pk, canon)
    if decisi.rifiutate:
        for seg, doc, i in Segment.objects.filter(document__version=versione, document__xml_id__in={
                doc for doc, _ in decisi.rifiutate}).values_list("pk", "document__xml_id", "index"):
            if qui_no := decisi.rifiutati((doc, i)):
                rifiutati[seg] = qui_no
    nuove, per_tipo = [], defaultdict(int)
    for seg_id, testo in ciclo(segmenti, fase="nomi nei passi"):
        for t in diz.trova(testo, occupati.get(seg_id, ()), rifiutati.get(seg_id, ())):
            nuove.append(Mention(segment_id=seg_id, entity_id=t.scheda, start=t.start, end=t.end, surface=t.forma[:500],
                                 source_key="", provenance=Provenance.INFERENCE, resp=resp,
                                 cert=Cert.MEDIUM if t.cert == "medium" else Cert.LOW))
            per_tipo[t.tipo] += 1
    Mention.objects.bulk_create(nuove, batch_size=2000)
    invalida(versioni=[versione.pk])             # bulk_create non manda i segnali: le cache vanno rifatte
    return {"forme_nel_dizionario": len(diz), "forme_scartate": diz.scartate, "menzioni_inferite": len(nuove),
            "per_tipo": dict(per_tipo), "inferite_rifatte": rifatte}


@transaction.atomic
def date(versione, segmenti, anno_minimo: int, anno_massimo: int, stile: str, stile_anno: str = stili_anno.AUTO,
         documenti: list[int] | None = None) -> dict:
    """Proposte di data per le date scritte e non marcate nei passi della versione, o dei soli ``documenti``."""
    resp = resp_delle_date()
    qui = {"segmento__document__version": versione} if documenti is None else {"segmento__document__in": documenti}
    rifatte, _ = DataNelTesto.objects.filter(**qui, stato=DataNelTesto.Stato.PROPOSTA).delete()
    decise: dict[int, list[tuple[int, int]]] = defaultdict(list)
    rifiutate: dict[int, list[tuple[int, int, str, str]]] = defaultdict(list)   # stesso tratto, stessa data: non torna
    for seg, a, b, stato, nb, na, ev in (DataNelTesto.objects.filter(**qui)
                                         .values_list("segmento_id", "start", "end", "stato", "not_before", "not_after",
                                                      "evidenza")):
        if stato == DataNelTesto.Stato.RIFIUTATA:
            rifiutate[seg].append((a, b, str(nb), str(na)))
        else:
            decise[seg].append((a, b))
            if letta := (ev or {}).get("proposta"):          # corretta: neanche il tratto letto dal modulo torna
                decise[seg].append((letta["start"], letta["end"]))
    # il luogo e la data che l'edizione dà al documento: servono a scegliere lo stile dell'anno, non si correggono
    documenti = {pk: ((attrs or {}).get("luogo_testo") or None, (da, a) if da and a else None) for pk, attrs, da, a in
                 Document.objects.filter(version=versione).values_list("pk", "attrs", "date_not_before", "date_not_after")}
    documento_di = dict(Segment.objects.filter(document__version=versione).values_list("pk", "document_id"))
    nuove, per_precisione, per_stile, discordi = [], defaultdict(int), defaultdict(int), 0
    for seg_id, testo in ciclo(segmenti, fase="date nei passi"):
        luogo, data_editore = documenti[documento_di[seg_id]]
        for d in date_nel_testo.trova(testo, anno_minimo, anno_massimo, stile, decise.get(seg_id, ()),
                                      stile_anno, luogo, data_editore):
            if any(d.start < y and x < d.end and (str(d.not_before), str(d.not_after)) == (nb, na)
                   for x, y, nb, na in rifiutate.get(seg_id, ())):
                continue
            nuove.append(DataNelTesto(segmento_id=seg_id, start=d.start, end=d.end, testo=d.testo[:500],
                                      not_before=d.not_before, not_after=d.not_after, precisione=d.precisione,
                                      certezza=d.certezza, metodo=d.metodo, evidenza=d.evidenza, resp=resp))
            per_precisione[d.precisione] += 1
            if letto := d.evidenza.get("stile_anno"):
                per_stile[letto["esito"]] += 1
            discordi += not d.evidenza.get("indizione", {}).get("concorda", True)
    DataNelTesto.objects.bulk_create(nuove, batch_size=2000)
    return {"date_proposte": len(nuove), "per_precisione": dict(per_precisione),
            "per_stile_anno": dict(per_stile), "indizione_discorde": discordi, "date_rifatte": rifatte}


def cerca(lavoro: Arricchimento) -> dict:
    from apps.sources.opzioni import valori
    from apps.sources.versioni import in_uso
    op = valori("enricher", NOME)
    fonte = Source.objects.get(pk=lavoro.parametri["fonte"])
    versione = in_uso(fonte)
    if versione is None:
        raise DatiNonValidi(f"«{fonte.title}» non ha versioni importate")
    esito = {"fonte": fonte.title, "versione": versione.pk}
    with fasi("lettura dei passi", "nomi nei passi", "nomi mai visti", "date nei passi", pesi=(1, 6, 30, 2)) as fase:
        segmenti = list(Segment.objects.filter(document__version=versione).order_by("pk").values_list("pk", "text"))
        esito["passi"] = len(segmenti)
        fase("nomi nei passi")
        if op["nomi"]:
            esito["nomi"] = nomi(versione, segmenti)
        fase("nomi mai visti")
        if op["nomi_nuovi"]:                         # dopo i nomi noti: ciò che è appena stato riconosciuto è occupato
            from apps.sources.nomi_nuovi import proponi
            esito["nomi_nuovi"] = proponi(versione, segmenti, lavoro.avviato_da, float(op["precisione_minima"]))
        fase("date nei passi")
        if op["date"]:
            esito["date"] = date(versione, segmenti, **opzioni_delle_date(op))
    return esito


TESTO_MASSIMO = DataNelTesto._meta.get_field("testo").max_length


def _precisione(da, a) -> str:
    """giorno, mese o anno se l'intervallo è proprio quello; altrimenti «intervallo»."""
    for valore, nome in ((da.isoformat(), "giorno"), (da.isoformat()[:7], "mese"), (da.isoformat()[:4], "anno")):
        if parse_w3c(valore)[:2] == (da, a):
            return nome
    return "intervallo"


def leggi_correzione(d: DataNelTesto, corretta) -> dict:
    """I campi della proposta con il tratto e la data dati da chi decide; ValueError se non vanno bene.

    ``corretta`` ha ``start`` e ``end`` (il tratto nel testo del passo) e ``da`` e ``a`` (AAAA, AAAA-MM o
    AAAA-MM-GG; senza ``a`` vale il solo ``da``). Ciò che manca resta come nella proposta. L'indizione si rilegge
    nel tratto nuovo e si confronta con la data nuova; la lettura del modulo resta in ``evidenza["proposta"]``."""
    if not isinstance(corretta, dict):
        raise DatiNonValidi("«data_corretta» vuole un oggetto con start, end, da, a")
    testo = d.segmento.text
    start, end = corretta.get("start", d.start), corretta.get("end", d.end)
    if type(start) is not int or type(end) is not int or not 0 <= start < end <= len(testo):
        raise DatiNonValidi("il tratto non sta nel passo")
    tratto = testo[start:end]
    start, end = start + len(tratto) - len(tratto.lstrip()), end - (len(tratto) - len(tratto.rstrip()))
    if start >= end:
        raise DatiNonValidi("il tratto è vuoto")
    if end - start > TESTO_MASSIMO:
        raise DatiNonValidi(f"il tratto è troppo lungo: al più {TESTO_MASSIMO} caratteri")
    da, a = d.not_before, d.not_after
    if corretta.get("da") or corretta.get("a"):
        prima = parse_w3c(str(corretta.get("da") or ""))
        ultima = parse_w3c(str(corretta.get("a") or corretta.get("da") or ""))
        if prima is None or ultima is None:
            raise DatiNonValidi("data non valida: si scrive AAAA, AAAA-MM o AAAA-MM-GG")
        da, a = prima[0], ultima[1]
    if da > a:
        raise DatiNonValidi("la fine dell'intervallo viene prima dell'inizio")
    data_cambiata = (da, a) != (d.not_before, d.not_after)
    if not data_cambiata and (start, end) == (d.start, d.end):
        raise DatiNonValidi("la correzione è uguale alla proposta: basta accettarla")
    if DataNelTesto.objects.filter(segmento=d.segmento_id, start=start, end=end, not_before=da, not_after=a
                                   ).exclude(pk=d.pk).exists():
        raise DatiNonValidi("per questo tratto c'è già una proposta con la stessa data")

    vecchia = d.evidenza or {}
    evidenza = {k: v for k, v in vecchia.items() if k != "indizione"} if not data_cambiata else {}
    certezza = "medium"
    if citata := indiction_in_text(testo[start:end]):
        from apps.sources.opzioni import valori
        stile = (vecchia.get("indizione") or {}).get("stile") or valori("enricher", NOME)["stile_indizione"]
        attese = indictions_in(da.isoformat(), a.isoformat(), stile)
        evidenza["indizione"] = {"citata": citata, "stile": stile, "attesa": sorted(attese), "concorda": citata in attese}
        certezza = "high" if citata in attese else "low"
    elif not data_cambiata and "indizione" not in vecchia:
        certezza = d.certezza                    # stessa data e nessuna indizione da pesare: resta la certezza di prima
    evidenza["proposta"] = {"start": d.start, "end": d.end, "testo": d.testo, "not_before": d.not_before.isoformat(),
                            "not_after": d.not_after.isoformat(), "precisione": d.precisione, "certezza": d.certezza,
                            "metodo": d.metodo, "evidenza": vecchia}
    return {"start": start, "end": end, "testo": testo[start:end], "not_before": da, "not_after": a,
            "precisione": _precisione(da, a) if data_cambiata else d.precisione, "certezza": certezza,
            "metodo": "corretta da chi amministra" if data_cambiata else d.metodo, "evidenza": evidenza}


def data_del_passo(segmento: int) -> DataNelTesto | None:
    """La data accettata che è la data propria del passo."""
    return DataNelTesto.objects.filter(segmento=segmento, stato=DataNelTesto.Stato.ACCETTATA, del_passo=True).first()


def avvisi_data(d: DataNelTesto) -> list[str]:
    """Che cosa sapere prima di accettare una data in attesa."""
    if d.stato != DataNelTesto.Stato.PROPOSTA or (altra := data_del_passo(d.segmento_id)) is None:
        return []
    return [f"Il passo ha già la sua data, «{altra.testo}» ({altra.not_before}–{altra.not_after}). Accettando, questa resta "
            "registrata come letta bene ma non la cambia."]


@transaction.atomic
def decidi_data(d: DataNelTesto, utente, accetta: bool, motivazione: str, corretta: dict | None = None) -> DataNelTesto:
    """Accettata, la data diventa la data propria del passo. Un passo ne ha una sola: se c'è già, questa resta accettata
    come una delle altre date che il passo nomina, e il modulo non la ripropone.

    Con ``corretta`` si accetta la lettura di chi decide al posto di quella del modulo (``leggi_correzione``)."""
    if d.stato != DataNelTesto.Stato.PROPOSTA:
        raise DatiNonValidi(f"non è una proposta in attesa (stato: {d.stato})")
    if not motivazione.strip():
        raise DatiNonValidi("serve una motivazione")
    if accetta and corretta is not None:
        for campo, valore in leggi_correzione(d, corretta).items():
            setattr(d, campo, valore)
    if accetta:
        seg = Segment.objects.select_for_update().get(pk=d.segmento_id)
        d.del_passo = data_del_passo(seg.pk) is None
        if d.del_passo:
            seg.date_not_before, seg.date_not_after = d.not_before, d.not_after
            seg.save(update_fields=["date_not_before", "date_not_after"])
    d.stato = DataNelTesto.Stato.ACCETTATA if accetta else DataNelTesto.Stato.RIFIUTATA
    d.motivazione, d.decisa_da, d.decisa_il = motivazione.strip(), utente, timezone.now()
    d.save()
    if accetta and d.del_passo:
        ridata(segment=d.segmento_id)            # i fatti detti in quel passo hanno ora la sua data (REQ-MOD-06)
        invalida()                               # le date dei passi entrano in Esplora e nei profili
    return d
