"""Modulo Wikidata: legge i dati biografici delle schede identificate e prepara le proposte.

- Scheda identificata: persona del portale (non ricondotta) con un identificativo Wikidata non
  messo da parte da una decisione.
- Ogni dato letto diventa un ``DatoEsterno`` con elemento, revisione e data di lettura.
- Diventano proposte per gli amministratori (REQ-ARR-21) una parentela verso un'altra scheda del portale che il
  portale non conosce ancora, una carica, un evento e un identificativo VIAF o GND che la scheda non ha. Le date
  restano informative, come le cariche e gli eventi fuori dalla vita che lo stesso elemento dichiara.
- Rileggere sostituisce i dati non decisi e conserva quelli accettati o rifiutati: una proposta
  già decisa non torna in coda (REQ-ARR-20).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.factoids.models import Factoid, ReviewStatus
from apps.prosopography.decisioni import canoniche, identificativi
from apps.prosopography.models import DatoEsterno, Entity, ExternalId
from rfm import geo
from rfm.avanzamento import ciclo
from rfm import wikidata as wd
from rfm.errori import DatiNonValidi

# parentela di un archivio esterno → tipo di relazione del portale, con il verso: (codice, la scheda è soggetto?)
CORRISPONDENZE = {"P22": ("figlio-di", True), "P25": ("figlio-di", True), "P40": ("figlio-di", False),
                  "P26": ("coniuge-di", True), "P3373": ("fratello-di", True)}
CORRISPONDENZE |= {rapporto: CORRISPONDENZE[p] for p, rapporto in wd.PARENTI.items()}    # e con il nome del rapporto


#: dati con una datazione propria che diventano proposte
FATTI = (DatoEsterno.Tipo.CARICA, DatoEsterno.Tipo.EVENTO)
#: relazioni delle fonti da mettere accanto a una carica proposta
UFFICI = ("ufficio-in", "signore-di")


def _proponi(dato: DatoEsterno, conteggi: Counter) -> None:
    dato.stato = DatoEsterno.Stato.PROPOSTA
    conteggi["proposte"] += 1


def identificate() -> dict[str, int]:
    """QID → scheda principale delle persone identificate.

    Vale anche l'identificativo portato da una scheda unita a questa, se la principale non ne ha uno suo (REQ-ARR-38)."""
    out = {}
    persone = set(Entity.objects.filter(kind=Entity.Kind.PERSON, merged_into__isnull=True).values_list("pk", flat=True))
    for pk, voci in sorted(identificativi(["wikidata"]).items()):
        if pk not in persone:
            continue
        propri = [x for x in voci if x.entity_id == pk]
        for x in propri or voci[:1]:
            if q := geo.qid(x.value):
                out.setdefault(q, pk)
    return out


def chiave_parentela(proprieta: str, entita: int, oggetto: int) -> tuple:
    codice, soggetto = CORRISPONDENZE[proprieta]
    s, o = (entita, oggetto) if soggetto else (oggetto, entita)
    return (codice, *sorted((s, o))) if codice in ("coniuge-di", "fratello-di") else (codice, s, o)


def gia_nota(entita: int, altra: int, codice: str, soggetto: bool) -> bool:
    """Il portale ha già la relazione tra le due schede (in qualunque verso se simmetrica), non rifiutata."""
    s, o = (entita, altra) if soggetto else (altra, entita)
    qs = Factoid.objects.filter(relation_type__code=codice).exclude(status=ReviewStatus.REJECTED)

    def lega(a: int, b: int) -> Q:                               # le fonti possono citare una variante della scheda
        return (Q(subject_id=a) | Q(subject__merged_into_id=a)) & (Q(obj_id=b) | Q(obj__merged_into_id=b))
    return qs.filter(lega(s, o) | lega(o, s) if codice in ("coniuge-di", "fratello-di") else lega(s, o)).exists()


def scheda_principale() -> Callable[[int], int]:
    """La scheda a cui ognuna è ricondotta: le decisioni prese su una variante valgono per la principale."""
    canon = canoniche()
    return lambda pk: canon.get(pk, pk)


def parentele_viste(archivio: str, scheda: Callable[[int], int]) -> set[tuple]:
    """Parentele che ``archivio`` non deve riproporre: quelle già decise, da qualunque archivio vengano, e quelle
    che un altro archivio ha già in attesa (REQ-ARR-21, REQ-ARR-34)."""
    qs = DatoEsterno.objects.filter(tipo=DatoEsterno.Tipo.PARENTELA, oggetto__isnull=False).filter(
        Q(stato__in=[DatoEsterno.Stato.ACCETTATO, DatoEsterno.Stato.RIFIUTATO])
        | (Q(stato=DatoEsterno.Stato.PROPOSTA) & ~Q(archivio=archivio)))
    return {chiave_parentela(r, scheda(e), scheda(o)) for r, e, o in qs.values_list("rapporto", "entita_id", "oggetto_id")
            if r in CORRISPONDENZE}


def codice(valore: str) -> str:
    """La parte che identifica: le fonti scrivono un indirizzo intero, Wikidata il solo codice."""
    return valore.rstrip("/").rsplit("/", 1)[-1]


def _con_varianti(entita: int) -> set[int]:
    return {entita, *Entity.objects.filter(merged_into_id=entita).values_list("pk", flat=True)}


def identificativi_noti(schede) -> dict[tuple[int, str], set[str]]:
    """(scheda, archivio) → codici che la scheda o le sue varianti hanno già, anche messi da parte: una decisione di
    validazione su un codice vale come risposta, e la proposta non lo rimette in discussione."""
    schede = set(schede)
    archivi = [a for a, _, _ in wd.IDENTIFICATIVI.values()]
    out = defaultdict(set)
    for e, principale, archivio, valore in (ExternalId.objects.filter(scheme__in=archivi)
                                            .values_list("entity_id", "entity__merged_into_id", "scheme", "value")):
        if (canonica := principale or e) in schede:
            out[(canonica, archivio)].add(codice(valore))
    return out


def stesso_periodo(x: tuple, y: tuple) -> bool:
    """Due intervalli di anni, aperti dove manca un estremo, che possono essere lo stesso scritto con più o meno
    precisione. Due mandati di fila (1190–1194 e 1194–1197) si toccano ma restano distinti."""
    if any(a is not None and a == b for a, b in zip(x, y)):
        return True
    (da_x, a_x), (da_y, a_y) = ((float("-inf") if da is None else da, float("inf") if a is None else a) for da, a in (x, y))
    return da_x < a_y and da_y < a_x


@transaction.atomic
def aggiorna(fetch=wd.http_fetch, pause: float = 1.0) -> dict:
    schede = identificate()
    letti = wd.leggi(schede, fetch=fetch, pause=pause)
    adesso = timezone.now()
    scheda = scheda_principale()
    decisi = {d.chiave(scheda): d for d in DatoEsterno.objects.filter(
        archivio="wikidata", stato__in=[DatoEsterno.Stato.ACCETTATO, DatoEsterno.Stato.RIFIUTATO])}
    # anche i dati letti quando la scheda era un'altra, o di un'identificazione messa da parte
    DatoEsterno.objects.filter(archivio="wikidata").exclude(
        stato__in=[DatoEsterno.Stato.ACCETTATO, DatoEsterno.Stato.RIFIUTATO]).delete()

    conteggi: Counter = Counter()
    nuovi = []
    # P22 sul figlio e P40 sul padre sono la stessa proposta; una parentela già decisa, o già proposta da un altro
    # archivio, non torna in coda da nessuna delle due schede
    proposte_viste = parentele_viste("wikidata", scheda)
    noti = identificativi_noti(schede.values())
    # un codice già deciso vale per la scheda, anche se allora si leggeva da un altro elemento
    codici_decisi = {(scheda(d.entita_id), d.rapporto, d.etichetta) for d in decisi.values()
                     if d.tipo == DatoEsterno.Tipo.IDENTIFICATIVO}
    # una carica o un evento già deciso non torna in coda se in Wikidata ne cambia solo la datazione
    fatti_decisi = defaultdict(list)
    for d in decisi.values():
        if d.tipo in FATTI:
            fatti_decisi[(scheda(d.entita_id), d.tipo, d.oggetto_qid)].append((d.anno_da, d.anno_a))
    fatti_visti = set()
    for q, entita in ciclo(list(schede.items()), fase="schede su Wikidata"):
        letto = letti.get(q)
        if letto is None:
            conteggi["elementi_mancanti"] += 1
            continue
        conteggi["schede_lette"] += 1
        for d in letto["dati"]:
            t = d.get("tempo") or d.get("inizio") or {}
            fine = d.get("fine") or d.get("tempo") or {}
            oggetto = schede.get(d.get("oggetto", ""))
            dato = DatoEsterno(
                entita_id=entita, elemento=q, revisione=letto["revisione"], letto_il=adesso,
                proprieta=d["proprieta"], tipo=d["tipo"], rapporto=d.get("rapporto", d["tipo"]),
                oggetto_qid=d.get("oggetto", ""), oggetto_id=oggetto,
                etichetta=(d.get("codice") or d.get("etichetta", ""))[:300],
                anno_da=t.get("da"), anno_a=fine.get("a"),
                tempo={k: d[k] for k in ("tempo", "inizio", "fine") if k in d},
                rango=d["rango"], riferimenti=d["riferimenti"])
            chiave = None
            if d["tipo"] == "parentela" and oggetto and oggetto != entita and d["proprieta"] in CORRISPONDENZE:
                codice, soggetto = CORRISPONDENZE[d["proprieta"]]
                chiave = chiave_parentela(d["proprieta"], entita, oggetto)
            if dato.chiave(scheda) in decisi or (d["tipo"] == "identificativo"
                                                 and (entita, d["rapporto"], d["codice"]) in codici_decisi):
                conteggi["gia_decisi"] += 1
                continue
            if d["tipo"] == "identificativo":
                if d["codice"] in noti[(entita, d["rapporto"])]:
                    conteggi["identificativi_gia_presenti"] += 1
                    continue
                noti[(entita, d["rapporto"])].add(d["codice"])
                _proponi(dato, conteggi)
            elif d["tipo"] in FATTI:
                fatto, anni = (entita, d["tipo"], dato.oggetto_qid), (dato.anno_da, dato.anno_a)
                if wd.fuori_dalla_vita(d, letto["dati"]):
                    conteggi["fuori_dalla_vita"] += 1
                elif any(stesso_periodo(anni, x) for x in fatti_decisi[fatto]):
                    conteggi["gia_decisi"] += 1
                elif (fatto, anni) not in fatti_visti:       # la stessa battaglia può stare in P1344 e in P607
                    fatti_visti.add((fatto, anni))
                    _proponi(dato, conteggi)
            if chiave:
                if chiave not in proposte_viste and not gia_nota(entita, oggetto, codice, soggetto):
                    _proponi(dato, conteggi)
                proposte_viste.add(chiave)
            nuovi.append(dato)
            conteggi[d["tipo"]] += 1
    DatoEsterno.objects.bulk_create(nuovi, batch_size=1000)
    from apps.networks.cache import invalida
    invalida(versioni=())                                       # bulk_create non manda i segnali
    return dict(conteggi)


@transaction.atomic
def decidi(dato: DatoEsterno, utente, accetta: bool, motivazione: str) -> DatoEsterno:
    dato.stato = DatoEsterno.Stato.ACCETTATO if accetta else DatoEsterno.Stato.RIFIUTATO
    dato.motivazione, dato.decisa_da, dato.decisa_il = motivazione, utente, timezone.now()
    dato.save(update_fields=["stato", "motivazione", "decisa_da", "decisa_il"])
    if accetta and dato.tipo == DatoEsterno.Tipo.LUOGO:          # GeoNames: identificativo e coordinate nella scheda
        from apps.prosopography.geonames import applica
        applica(dato, utente)
    elif accetta and dato.tipo == DatoEsterno.Tipo.IDENTIFICATIVO:
        _scrivi_identificativo(dato)
    return dato


def _principale(e: Entity) -> Entity:
    viste = set()
    while e.merged_into_id and e.pk not in viste:
        viste.add(e.pk)
        e = e.merged_into
    return e


def _scrivi_identificativo(dato: DatoEsterno) -> None:
    """Un identificativo accettato entra nella scheda, o in quella a cui nel frattempo è stata ricondotta."""
    e = _principale(dato.entita)
    gia = [x for x in ExternalId.objects.filter(entity_id__in=_con_varianti(e.pk), scheme=dato.rapporto)
           if codice(x.value) == dato.etichetta]
    if any(not x.ignored for x in gia):
        return
    if gia:
        raise DatiNonValidi("la scheda ha già questo identificativo, messo da parte da una decisione di validazione: "
                            "si riprende da lì, oppure si rifiuta la proposta")
    indirizzo = next(u for a, _, u in wd.IDENTIFICATIVI.values() if a == dato.rapporto)
    ExternalId.objects.create(entity=e, scheme=dato.rapporto, value=indirizzo + dato.etichetta, cert="high")


def avvisi(dato: DatoEsterno) -> list[str]:
    """Che cosa sa già il portale, da leggere prima di decidere una carica o un identificativo in attesa."""
    if dato.stato != DatoEsterno.Stato.PROPOSTA or dato.archivio != "wikidata":
        return []
    if dato.tipo == DatoEsterno.Tipo.CARICA:
        from apps.sources.versioni import id_in_uso
        passi = Counter(Factoid.objects.filter(
            subject_id__in=_con_varianti(dato.entita_id), relation_type__code__in=UFFICI, obj__isnull=False,
            segment__document__version_id__in=id_in_uso()).exclude(status=ReviewStatus.REJECTED)
            .values_list("relation_type__label", "obj__label"))
        if not passi:
            return []
        voci = [f"{tipo} {luogo} ({n} {'passo' if n == 1 else 'passi'})" for (tipo, luogo), n in passi.most_common(5)]
        altri = f" e altri {len(passi) - 5}" if len(passi) > 5 else ""
        return [f"Uffici e signorie già letti nelle fonti: {'; '.join(voci)}{altri}."]
    if dato.tipo != DatoEsterno.Tipo.IDENTIFICATIVO:
        return []
    nome, proprie, out = dato.rapporto.upper(), _con_varianti(_principale(dato.entita).pk), []
    altre = {_principale(x.entity) for x in ExternalId.objects.filter(
        scheme=dato.rapporto, value__endswith=dato.etichetta, ignored=False).exclude(entity_id__in=proprie)
        .select_related("entity") if codice(x.value) == dato.etichetta}
    for e in sorted(altre, key=lambda e: e.pk):
        out.append(f"Lo stesso {nome} è già nella scheda «{e.label}» ({e.pk}): forse è la stessa persona, "
                   "o una delle due identificazioni è sbagliata.")
    if dato.rapporto == "gnd":                       # VIAF ha spesso più codici per la stessa persona, GND uno solo
        diversi = sorted({codice(v) for v in ExternalId.objects.filter(
            entity_id__in=proprie, scheme="gnd", ignored=False).values_list("value", flat=True)} - {dato.etichetta})
        if diversi:
            out.append(f"La scheda ha già un altro GND: {', '.join(diversi)}. Accettandolo i due sono in contrasto.")
    return out
