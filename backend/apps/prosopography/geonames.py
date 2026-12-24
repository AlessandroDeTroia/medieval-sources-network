"""Modulo «geo-geonames»: luoghi localizzati interrogando direttamente GeoNames (REQ-ARR-16).

Due passaggi, con regole diverse:

1. **Luoghi con un identificativo GeoNames e senza coordinate**: si leggono le coordinate di quell'identificativo. Il
   luogo è già identificato, quindi si scrivono subito, come inferenza, con modulo, data e certezza in
   ``attrs["coordinate"]``. Le coordinate della fonte e quelle di Wikidata non si toccano mai.
2. **Luoghi senza identificativo e senza coordinate**: si cerca il nome vicino ai luoghi citati negli stessi passi
   (``rfm.geonames.scegli``). Un nome può sbagliare luogo, quindi ne viene solo una **proposta** (``DatoEsterno`` di tipo
   «luogo», in Amministrazione → Proposte → Archivi esterni). Accettandola la scheda riceve identificativo e
   coordinate; una proposta rifiutata non torna.

GeoNames concede 1.000 richieste l'ora: il modulo si ferma al numero massimo delle opzioni, o quando GeoNames dice
basta, conservando ciò che ha fatto. La ricerca già fatta resta in ``attrs["geonames_ricerca"]``, così un nuovo avvio
riprende dai luoghi che mancano, prima i più citati.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import time
from collections import Counter, defaultdict
from datetime import date

from django.db import transaction
from django.utils import timezone

from apps.factoids.models import Mention, ReviewStatus
from apps.prosopography.models import DatoEsterno, Entity, ExternalId
from apps.prosopography.schede import id_versioni_in_uso
from rfm import geonames as gn
from rfm.avanzamento import ciclo, fasi
from rfm.regesta import geonames_id

MODULO = "geo-geonames"
VERSIONE = "0.1.0"
ARCHIVIO = "geonames"
#: identificativi che dicono già quale luogo è: per questi il nome non si cerca
IDENTIFICANO = {"wikidata", "geonames", "pleiades"}
FORME_PER_LUOGO = 3
CERTEZZE = {"high": 0, "medium": 1, "low": 2}


class _Basta(Exception):
    """Raggiunto il numero massimo di richieste di questo avvio."""


def _contatore(fetch: gn.Fetch, massimo: int, pause: float) -> tuple[gn.Fetch, Counter]:
    """Il lettore con una pausa tra le richieste e un tetto al loro numero."""
    conto: Counter = Counter()

    def conta(servizio: str, parametri: dict) -> dict:
        if conto["richieste"] >= massimo:
            raise _Basta
        if conto["richieste"] and pause:
            time.sleep(pause)
        conto["richieste"] += 1
        return fetch(servizio, parametri)
    return conta, conto


def _nostre(e: Entity) -> bool:
    c = e.attrs.get("coordinate") or {}
    return c.get("modulo", "").startswith(MODULO) and not c.get("convalidate_da")


def _scrivi_coordinate(e: Entity, lat: float, lon: float, **dettagli) -> None:
    e.latitude, e.longitude = lat, lon
    e.attrs = {**e.attrs, "coordinate": {"modulo": f"{MODULO} v{VERSIONE}", "fonte": "geonames", **dettagli}}
    e.save(update_fields=["latitude", "longitude", "attrs"])


def _identificativi(e: Entity) -> list[str]:
    """Identificativi GeoNames non messi da parte, prima i più certi (quelli della fonte)."""
    voci = sorted((x for x in e.external_ids.all() if x.scheme.lower() == "geonames" and not x.ignored),
                  key=lambda x: (CERTEZZE.get(x.cert, 3), x.pk))
    return list(dict.fromkeys(i for x in voci if (i := geonames_id(x.value))))


def _da_identificativo(luoghi: list[Entity], fetch: gn.Fetch, rileggi: bool, oggi: date, stats: Counter) -> None:
    da_leggere = [(e, ids) for e in luoghi if (e.latitude is None or (rileggi and _nostre(e)))
                  and (ids := _identificativi(e))]
    stats["con_identificativo"] = len(da_leggere)
    for e, ids in ciclo(da_leggere, fase="coordinate da GeoNames"):
        v = next((v for i in ids if (v := gn.leggi(i, fetch))), None)
        if v is None:
            stats["identificativo_non_trovato"] += 1
            if e.latitude is not None:                       # erano nostre, e GeoNames non le ha più
                e.latitude = e.longitude = None
                e.attrs.pop("coordinate", None)
                e.save(update_fields=["latitude", "longitude", "attrs"])
            continue
        _scrivi_coordinate(e, v.lat, v.lon, geonames=v.id, tipo=v.codice, data=oggi.isoformat(), certezza="medium",
                           provenienza="prov-inference")
        stats["con_coordinate"] += 1


class _Passi:
    """Quanto sono citati i luoghi da cercare, con quali forme, e quali luoghi con coordinate hanno accanto."""

    def __init__(self, cercati: set[int], punti: dict[int, tuple[float, float]], canon: dict[int, int]):
        self.punti = punti
        self.menzioni: Counter = Counter()
        self.forme: dict[int, Counter] = defaultdict(Counter)
        passi: dict[int, set[int]] = defaultdict(set)
        documenti: dict[int, set[int]] = defaultdict(set)
        self.per_passo: dict[int, set[int]] = defaultdict(set)
        self.per_documento: dict[int, set[int]] = defaultdict(set)
        for e, forma, passo, doc in (Mention.objects.filter(
                entity__kind=Entity.Kind.PLACE, segment__document__version_id__in=id_versioni_in_uso())
                .exclude(status=ReviewStatus.REJECTED)
                .values_list("entity_id", "surface", "segment_id", "segment__document_id")):
            e = canon.get(e, e)
            if e in cercati:
                self.menzioni[e] += 1
                self.forme[e][forma] += 1
                passi[e].add(passo)
                documenti[e].add(doc)
            elif e in punti:
                self.per_passo[passo].add(e)
                self.per_documento[doc].add(e)
        self.passi, self.documenti = passi, documenti

    def contesto(self, e: int) -> tuple[gn.Contesto | None, list[int], str]:
        """I luoghi citati negli stessi passi; se non ce ne sono, quelli degli stessi documenti."""
        for dove, gruppi, per in (("passo", self.passi[e], self.per_passo), ("documento", self.documenti[e], self.per_documento)):
            vicini = sorted({x for g in gruppi for x in per.get(g, ())})
            if vicini:
                return gn.contesto(self.punti[x] for x in vicini), vicini, dove
        return None, [], ""


def _canoniche() -> dict[int, int]:
    padre = dict(Entity.objects.filter(kind=Entity.Kind.PLACE, merged_into__isnull=False).values_list("pk", "merged_into_id"))
    out = {}
    for i in padre:
        j, viste = i, set()
        while j in padre and j not in viste:
            viste.add(j)
            j = padre[j]
        out[i] = j
    return out


def _nomi(e: Entity, forme: Counter) -> list[str]:
    """La forma preferita e poi le più citate, senza doppioni; non i nomi comuni («castrum») né le sigle."""
    out: dict[str, str] = {}
    for n in [e.label, *(f for f, _ in forme.most_common())]:
        n = " ".join((n or "").split())
        k = gn.normalizza(n)
        if len(k) >= 3 and n[:1].isupper():
            out.setdefault(k, n)
    return list(out.values())[:FORME_PER_LUOGO]


def _dal_nome(luoghi: list[Entity], fetch: gn.Fetch, rileggi: bool, oggi: date, raggio: float, stats: Counter) -> None:
    cercati = {e.pk: e for e in luoghi if e.latitude is None and not (e.attrs or {}).get("escluso_dalle_reti")
               and not any(x.scheme.lower() in IDENTIFICANO and not x.ignored for x in e.external_ids.all())}
    canon = _canoniche()
    passi = _Passi(set(cercati), {e.pk: (e.latitude, e.longitude) for e in luoghi
                                  if e.latitude is not None and e.longitude is not None}, canon)
    citati = [pk for pk, _ in sorted(passi.menzioni.items(), key=lambda x: (-x[1], x[0]))]
    da_cercare = [pk for pk in citati if rileggi or "geonames_ricerca" not in cercati[pk].attrs]
    nomi_di = {e.pk: e.label for e in luoghi}
    rifiutati = {(canon.get(e, e), x) for e, x in DatoEsterno.objects.filter(
        archivio=ARCHIVIO, stato=DatoEsterno.Stato.RIFIUTATO).values_list("entita_id", "elemento")}
    stats["senza_identificativo"] = len(citati)
    stats["nomi_da_cercare"] = len(da_cercare)
    for pk in ciclo(da_cercare, fase="ricerca dei nomi su GeoNames"):
        e = cercati[pk]
        c, vicini, dove = passi.contesto(pk)
        nomi = _nomi(e, passi.forme[pk])
        if c is None or c.scarto_km > raggio or not nomi:
            # non si segna come cercato: il contesto può arrivare con altre coordinate, e non è costato richieste
            stats["senza_contesto" if c is None else "contesto_disperso" if nomi else "nome_non_adatto"] += 1
            continue
        scelta, nome = gn.Scelta("nessuno"), ""
        for nome in nomi:
            voci = [v for v in gn.cerca(nome, c, raggio, fetch) if (pk, v.id) not in rifiutati]
            scelta = gn.scegli(voci, c)
            if scelta.esito != "nessuno":
                break
        DatoEsterno.objects.filter(entita=e, archivio=ARCHIVIO, stato=DatoEsterno.Stato.PROPOSTA).delete()
        e.attrs = {**e.attrs, "geonames_ricerca": {"modulo": f"{MODULO} v{VERSIONE}", "data": oggi.isoformat(),
                                                   "esito": scelta.esito, "nomi": nomi}}
        e.save(update_fields=["attrs"])
        stats[{"trovato": "proposte", "ambiguo": "nomi_ambigui", "nessuno": "nomi_senza_risultato"}[scelta.esito]] += 1
        if scelta.voce is None:
            continue
        v = scelta.voce
        DatoEsterno.objects.create(
            entita=e, archivio=ARCHIVIO, elemento=v.id, letto_il=timezone.now(), proprieta="geonameId",
            tipo=DatoEsterno.Tipo.LUOGO, rapporto="luogo di GeoNames", etichetta=v.etichetta[:300],
            stato=DatoEsterno.Stato.PROPOSTA,
            tempo={"lat": v.lat, "lon": v.lon, "codice": v.codice, "nome_cercato": nome, "certezza": scelta.certezza,
                   "distanza_km": scelta.distanza_km, "contesto": dove, "luoghi_vicini": len(vicini),
                   "vicini": [nomi_di[x] for x in vicini[:8]],
                   "altri": [{"id": x.id, "etichetta": x.etichetta} for x in scelta.altre[:5]]})


@transaction.atomic
def localizza(cerca_nomi: bool = True, rileggi: bool = False, fetch: gn.Fetch | None = None, pause: float = 0.5,
              oggi: date | None = None) -> dict:
    from apps.sources.opzioni import valori
    op = valori("enricher", MODULO)
    if fetch is None:
        gn.utente()                                  # senza nome utente ci si ferma prima di cominciare
        fetch = gn.http_fetch
    leggi, conto = _contatore(fetch, int(op["massimo_richieste"]), pause)
    oggi = oggi or date.today()
    stats: Counter = Counter(con_coordinate=0, proposte=0)
    fermato = ""

    luoghi = list(Entity.objects.filter(kind=Entity.Kind.PLACE, merged_into__isnull=True).prefetch_related("external_ids"))
    try:
        with fasi("coordinate da GeoNames", "ricerca dei nomi", pesi=(1, 3)) as fase:
            _da_identificativo(luoghi, leggi, rileggi, oggi, stats)
            fase("ricerca dei nomi")
            if cerca_nomi:
                _dal_nome(luoghi, leggi, rileggi, oggi, float(op["raggio_km"]), stats)
    except _Basta:
        fermato = "numero massimo di richieste per avvio: riavvia tra un'ora per continuare"
    except gn.Fermata as e:
        fermato = f"{e}: riavvia più tardi per continuare"
    return {**stats, "richieste": conto["richieste"], **({"fermato": fermato} if fermato else {})}


def applica(dato: DatoEsterno, utente) -> None:
    """Una proposta accettata: identificativo e coordinate nella scheda (o in quella a cui è stata ricondotta).

    Coordinate arrivate nel frattempo da un'altra parte restano."""
    e, viste = dato.entita, set()
    while e.merged_into_id and e.pk not in viste:
        viste.add(e.pk)
        e = e.merged_into
    if not any(geonames_id(x.value) == dato.elemento for x in e.external_ids.filter(scheme__iexact="geonames")):
        ExternalId.objects.create(entity=e, scheme="geonames", value=gn.uri(dato.elemento), cert="high")
    if e.latitude is None:
        _scrivi_coordinate(e, dato.tempo["lat"], dato.tempo["lon"], geonames=dato.elemento, tipo=dato.tempo.get("codice", ""),
                           data=timezone.localdate().isoformat(), certezza="high", provenienza="prov-interpretation",
                           convalidate_da=utente.get_username())
