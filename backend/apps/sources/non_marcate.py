"""Nomi e date non marcati in una fonte (REQ-ARR-10, REQ-ARR-32): il modulo «non-marcati».

Per la versione in uso di una fonte:
- **nomi**: cerca nei passi le forme con cui le schede del portale sono state lette nelle fonti
  (``rfm.non_marcate``) e ne fa menzioni inferite, con modulo, versione e certezza. Non entrano nelle reti finché
  non le si include di proposito o uno studioso non le convalida (REQ-ARR-03, REQ-RET-03);
- **date**: cerca nei passi le date scritte e non marcate (``rfm.date_nel_testo``) e ne fa proposte
  (``DataNelTesto``): accettata, una data diventa la data propria del passo.

Si può rieseguire: le menzioni inferite non ancora riviste e le date ancora in attesa si rifanno; quelle convalidate,
corrette o rifiutate restano. Una proposta rifiutata torna **solo se cambia il bersaglio**: sullo stesso tratto di
testo si propone un'altra scheda, o un'altra data, mai di nuovo quella rifiutata.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import defaultdict

from django.db import transaction
from django.utils import timezone

from apps.factoids.models import Cert, Mention, Provenance, ReviewStatus
from apps.networks.cache import invalida
from apps.prosopography.models import Arricchimento, Entity
from apps.sources.models import DataNelTesto, Segment, Source
from rfm import date_nel_testo, non_marcate
from rfm.avanzamento import ciclo, fasi

NOME = "non-marcati"
TIPI = ("person", "place", "group")


def _canoniche() -> dict[int, int]:
    padre = dict(Entity.objects.filter(merged_into__isnull=False).values_list("pk", "merged_into"))
    out = {}
    for i in padre:
        j, vista = i, set()
        while j in padre and j not in vista:
            vista.add(j)
            j = padre[j]
        out[i] = j
    return out


def dizionario() -> non_marcate.Dizionario:
    """Le forme di tutte le schede principali: etichetta, forme registrate e forme marcate nelle fonti attive.

    Le schede escluse dalle reti restano fuori: sono spesso errori di individuazione."""
    canon = _canoniche()
    schede = {pk: (kind, label, attrs or {}) for pk, kind, label, attrs in
              Entity.objects.filter(kind__in=TIPI, merged_into__isnull=True).values_list("pk", "kind", "label", "attrs")}
    forme: dict[int, set[str]] = defaultdict(set)
    for pk, (_, label, attrs) in schede.items():
        if not attrs.get("escluso_dalle_reti"):
            forme[pk] |= {label, *(attrs.get("forme") or [])}
    marcate = (Mention.objects.filter(entity__kind__in=TIPI, segment__document__version__source__attiva=True)
               .exclude(provenance=Provenance.INFERENCE).values_list("entity_id", "surface").distinct())
    for e, forma in marcate:
        pk = canon.get(e, e)
        if pk in forme:
            forme[pk].add(forma)
    return non_marcate.Dizionario((pk, schede[pk][0], f) for pk, f in forme.items())


def _resp(modulo: str, versione: str) -> str:
    return f"{modulo} {versione}"


@transaction.atomic
def nomi(versione, segmenti) -> dict:
    """Menzioni inferite per i nomi noti non marcati nei passi della versione."""
    diz = dizionario()
    resp = _resp(NOME, non_marcate.VERSIONE)
    rifatte = Mention.objects.filter(segment__document__version=versione, resp__startswith=f"{NOME} ",
                                     status=ReviewStatus.UNREVIEWED).delete()[1].get("factoids.Mention", 0)
    occupati: dict[int, list[tuple[int, int]]] = defaultdict(list)
    rifiutati: dict[int, list[tuple[int, int, int]]] = defaultdict(list)     # stesso tratto, stessa scheda: non torna
    canon = _canoniche()
    for seg, a, b, e, stato in (Mention.objects.filter(segment__document__version=versione)
                                .values_list("segment_id", "start", "end", "entity_id", "status")):
        if stato == ReviewStatus.REJECTED:
            rifiutati[seg].append((a, b, canon.get(e, e)))
        else:
            occupati[seg].append((a, b))
    nuove, per_tipo = [], defaultdict(int)
    for seg_id, testo in ciclo(segmenti, fase="nomi nei passi"):
        for t in diz.trova(testo, occupati.get(seg_id, ()), rifiutati.get(seg_id, ())):
            nuove.append(Mention(segment_id=seg_id, entity_id=t.scheda, start=t.start, end=t.end, surface=t.forma[:500],
                                 source_key="", provenance=Provenance.INFERENCE, resp=resp,
                                 cert=Cert.MEDIUM if t.cert == "medium" else Cert.LOW))
            per_tipo[t.tipo] += 1
    Mention.objects.bulk_create(nuove, batch_size=2000)
    invalida()                                   # bulk_create non manda i segnali: le cache vanno rifatte
    return {"forme_nel_dizionario": len(diz), "forme_scartate": diz.scartate, "menzioni_inferite": len(nuove),
            "per_tipo": dict(per_tipo), "inferite_rifatte": rifatte}


@transaction.atomic
def date(versione, segmenti, anno_minimo: int, anno_massimo: int, stile: str) -> dict:
    """Proposte di data per le date scritte e non marcate nei passi della versione."""
    resp = _resp(NOME, date_nel_testo.VERSIONE)
    rifatte, _ = DataNelTesto.objects.filter(segmento__document__version=versione, stato=DataNelTesto.Stato.PROPOSTA).delete()
    decise: dict[int, list[tuple[int, int]]] = defaultdict(list)
    rifiutate: dict[int, list[tuple[int, int, str, str]]] = defaultdict(list)   # stesso tratto, stessa data: non torna
    for seg, a, b, stato, nb, na in (DataNelTesto.objects.filter(segmento__document__version=versione)
                                     .values_list("segmento_id", "start", "end", "stato", "not_before", "not_after")):
        if stato == DataNelTesto.Stato.RIFIUTATA:
            rifiutate[seg].append((a, b, str(nb), str(na)))
        else:
            decise[seg].append((a, b))
    nuove, per_precisione, discordi = [], defaultdict(int), 0
    for seg_id, testo in ciclo(segmenti, fase="date nei passi"):
        for d in date_nel_testo.trova(testo, anno_minimo, anno_massimo, stile, decise.get(seg_id, ())):
            if any(d.start < y and x < d.end and (str(d.not_before), str(d.not_after)) == (nb, na)
                   for x, y, nb, na in rifiutate.get(seg_id, ())):
                continue
            nuove.append(DataNelTesto(segmento_id=seg_id, start=d.start, end=d.end, testo=d.testo[:500],
                                      not_before=d.not_before, not_after=d.not_after, precisione=d.precisione,
                                      certezza=d.certezza, metodo=d.metodo, evidenza=d.evidenza, resp=resp))
            per_precisione[d.precisione] += 1
            discordi += not d.evidenza.get("indizione", {}).get("concorda", True)
    DataNelTesto.objects.bulk_create(nuove, batch_size=2000)
    return {"date_proposte": len(nuove), "per_precisione": dict(per_precisione),
            "indizione_discorde": discordi, "date_rifatte": rifatte}


def cerca(lavoro: Arricchimento) -> dict:
    from apps.sources.opzioni import valori
    from apps.sources.versioni import in_uso
    op = valori("enricher", NOME)
    fonte = Source.objects.get(pk=lavoro.parametri["fonte"])
    versione = in_uso(fonte)
    if versione is None:
        raise ValueError(f"«{fonte.title}» non ha versioni importate")
    esito = {"fonte": fonte.title, "versione": versione.pk}
    with fasi("lettura dei passi", "nomi nei passi", "date nei passi", pesi=(1, 6, 2)) as fase:
        segmenti = list(Segment.objects.filter(document__version=versione).order_by("pk").values_list("pk", "text"))
        esito["passi"] = len(segmenti)
        fase("nomi nei passi")
        if op["nomi"]:
            esito["nomi"] = nomi(versione, segmenti)
        fase("date nei passi")
        if op["date"]:
            esito["date"] = date(versione, segmenti, int(op["anno_minimo"]), int(op["anno_massimo"]), op["stile_indizione"])
    return esito


@transaction.atomic
def decidi_data(d: DataNelTesto, utente, accetta: bool, motivazione: str) -> DataNelTesto:
    """Accettata, la data diventa la data propria del passo; un passo ha una data propria sola."""
    if d.stato != DataNelTesto.Stato.PROPOSTA:
        raise ValueError(f"non è una proposta in attesa (stato: {d.stato})")
    if not motivazione.strip():
        raise ValueError("serve una motivazione")
    if accetta:
        seg = Segment.objects.select_for_update().get(pk=d.segmento_id)
        altra = DataNelTesto.objects.filter(segmento=seg, stato=DataNelTesto.Stato.ACCETTATA).exclude(pk=d.pk).first()
        if altra:
            raise ValueError(f"il passo ha già la data «{altra.testo}» ({altra.not_before}–{altra.not_after}): "
                             "un passo ha una data propria sola")
        seg.date_not_before, seg.date_not_after = d.not_before, d.not_after
        seg.save(update_fields=["date_not_before", "date_not_after"])
        invalida()                               # le date dei passi entrano in Esplora e nei profili
    d.stato = DataNelTesto.Stato.ACCETTATA if accetta else DataNelTesto.Stato.RIFIUTATA
    d.motivazione, d.decisa_da, d.decisa_il = motivazione.strip(), utente, timezone.now()
    d.save()
    return d
