"""Modulo Regesta Imperii: presenze datate dei sovrani nelle loro schede (REQ-CON-06, REQ-ARR-23).

- Ogni regesto con data e luogo di un sovrano che il portale ha in una scheda (stesso QID Wikidata)
  diventa un ``DatoEsterno`` di tipo «presenza»: archivio ``regesta-imperii``, elemento il codice del
  regesto, etichetta il luogo, ``tempo`` con date, precisione, coordinate, GeoNames e collegamento.
- Il luogo si collega a una scheda luogo del portale con GeoNames o con nome e distanza (``rfm.regesta``);
  senza collegamento la presenza resta con il nome e le coordinate del regesto.
- Le presenze sono informative: dicono dove i Regesta mettono il sovrano, non entrano nella base comune.
  Un amministratore le può accettare o rifiutare una per una, motivando; rileggere i dati conserva le
  decisioni prese (REQ-ARR-20). I regesti che mettono il sovrano lo stesso giorno in luoghi lontani
  si segnalano in ``tempo["incompatibile_con"]`` senza scegliere.

Il modulo ``collega_geonames`` aggiunge gli identificativi GeoNames (P1566) dei luoghi che hanno un QID,
come identificativi esterni di certezza media, accanto a quelli della fonte (che non tocca); in
``attrs["geonames"]`` restano modulo, QID, data e gli identificativi aggiunti, i soli che una nuova
lettura può togliere. Wikidata dà spesso più identificativi per lo stesso luogo (comune e città).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
from datetime import date

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.prosopography import wikidata as wdp
from apps.prosopography.decisioni import canoniche, codice, identificativi, messi_da_parte
from apps.prosopography.models import DatoEsterno, Entity, ExternalId
from rfm import geo
from rfm.avanzamento import ciclo
from rfm import regesta as ri

ARCHIVIO = "regesta-imperii"
PROPRIETA = "emissione"
MODULO_GEONAMES = "geonames-wikidata"
VERSIONE = "0.1.0"


def luoghi() -> list[ri.Luogo]:
    """Luoghi del portale (non ricondotti) con nomi normalizzati, coordinate e GeoNames."""
    out = []
    noti = identificativi(["geonames"])                          # anche quelli delle schede unite (REQ-ARR-38)
    for e in Entity.objects.filter(kind=Entity.Kind.PLACE, merged_into__isnull=True).prefetch_related("variants"):
        nomi = {ri.normalizza(e.label), *(ri.normalizza(v.form) for v in e.variants.all())}
        gn = {ri.geonames_id(x.value) for x in noti.get(e.pk, ())}
        gn.discard("")
        out.append(ri.Luogo(e.pk, frozenset(n for n in nomi if n), e.latitude, e.longitude, frozenset(gn)))
    return out


def sovrani(config: dict | None = None) -> dict[str, int]:
    """Nome del sovrano nei dati → scheda del portale con lo stesso QID."""
    cfg = config or ri.configurazione()
    schede = wdp.identificate()
    return {nome: schede[q] for nome, q in cfg["sovrani"].items() if q in schede}


@transaction.atomic
def importa(regesti: Iterable[ri.Regesto], da: int | None = None, a: int | None = None,
            config: dict | None = None, letto_il=None) -> dict:
    cfg = config or ri.configurazione()
    mappa = sovrani(cfg)
    indice = ri.Indice(luoghi(), km=cfg.get("distanza_nome_km", 10), km_vicinanza=cfg.get("distanza_vicinanza_km", 1.5))
    adesso = letto_il or timezone.now()
    conteggi: Counter = Counter()

    scelti: list[ri.Regesto] = []
    visti: set[str] = set()
    for r in regesti:
        if (da is not None and r.a.year < da) or (a is not None and r.da.year > a):
            continue
        if r.sovrano not in mappa:
            conteggi["sovrano_senza_scheda"] += 1
            continue
        if r.uri in visti:
            conteggi["doppi"] += 1
            continue
        visti.add(r.uri)
        scelti.append(r)

    conflitti: dict[str, list[str]] = defaultdict(list)
    for x, y, _km in ri.incompatibili(scelti, km=cfg.get("incompatibili_km", 60)):
        conflitti[x].append(y)
        conflitti[y].append(x)

    schede = set(mappa[r.sovrano] for r in scelti)
    scheda = wdp.scheda_principale()
    decisi = {d.chiave(scheda): d for d in DatoEsterno.objects.filter(
        archivio=ARCHIVIO, stato__in=[DatoEsterno.Stato.ACCETTATO, DatoEsterno.Stato.RIFIUTATO])}
    DatoEsterno.objects.filter(archivio=ARCHIVIO, entita_id__in=schede).exclude(
        stato__in=[DatoEsterno.Stato.ACCETTATO, DatoEsterno.Stato.RIFIUTATO]).delete()

    nuovi = []
    for r in ciclo(scelti, fase="presenze dei sovrani"):
        c = indice.trova(r)
        tempo = {**r.tempo(), "lat": r.lat, "lon": r.lon, "geonames": r.geonames, "url": r.url,
                 "sovrano_nei_dati": r.sovrano}
        if c:
            tempo["collegamento"] = {"metodo": c.metodo, "distanza_km": c.distanza_km}
            conteggi["luogo_collegato_" + c.metodo.replace(" ", "_")] += 1
        else:
            conteggi["luogo_non_collegato"] += 1
        if conflitti.get(r.uri):
            tempo["incompatibile_con"] = sorted(conflitti[r.uri])
            conteggi["incompatibili"] += 1
        dato = DatoEsterno(
            entita_id=mappa[r.sovrano], archivio=ARCHIVIO, elemento=r.uri, letto_il=adesso,
            proprieta=PROPRIETA, tipo=DatoEsterno.Tipo.PRESENZA, rapporto="luogo di emissione",
            oggetto_qid=f"geonames:{r.geonames}" if r.geonames else "", oggetto_id=c.luogo if c else None,
            etichetta=r.luogo[:300], anno_da=r.da.year, anno_a=r.a.year, tempo=tempo)
        if dato.chiave(scheda) in decisi:
            conteggi["gia_decisi"] += 1
            continue
        nuovi.append(dato)
        conteggi["presenze"] += 1
    DatoEsterno.objects.bulk_create(nuovi, batch_size=1000)
    conteggi["schede"] = len(schede)
    return dict(conteggi)


@transaction.atomic
def collega_geonames(fetch: geo.Fetch = geo.http_fetch, pause: float = 1.0, today: date | None = None) -> dict:
    """GeoNames (P1566) da Wikidata per i luoghi con QID; si aggiorna solo ciò che il modulo ha scritto.

    Un codice che qualcuno ha messo da parte, o rifiutato come proposta, non torna (REQ-ARR-38)."""
    luoghi_qid = []
    di_wikidata = identificativi(["wikidata"])
    canon = canoniche()
    scartati = messi_da_parte("geonames") | {(canon.get(e, e), x) for e, x in DatoEsterno.objects.filter(
        tipo=DatoEsterno.Tipo.LUOGO, archivio="geonames", stato=DatoEsterno.Stato.RIFIUTATO).values_list("entita_id", "elemento")}
    for e in Entity.objects.filter(kind=Entity.Kind.PLACE, merged_into__isnull=True):
        qids = [geo.qid(x.value) for x in di_wikidata.get(e.pk, ())]
        qids = [q for q in qids if q]
        if qids:
            luoghi_qid.append((e, qids[0]))
    letti = geo.lookup([q for _, q in luoghi_qid], fetch, pause, estrai=geo.geonames)
    stats = Counter(candidati=len(luoghi_qid))
    for e, q in luoghi_qid:
        vecchi = (e.attrs.get("geonames") or {}).get("aggiunti", [])
        if vecchi:                                   # si tolgono solo quelli che il modulo stesso aveva aggiunto
            e.external_ids.filter(scheme="geonames", value__in=vecchi, ignored=False).delete()
        della_fonte = {ri.geonames_id(x.value) for x in ExternalId.objects.filter(
            Q(entity=e) | Q(entity__merged_into=e), scheme__iexact="geonames")}
        valori = [v for v in letti.get(q) or [] if (e.pk, codice("geonames", v)) not in scartati]
        aggiunti = [v for v in valori if v not in della_fonte]
        if not valori:
            stats["senza_P1566"] += 1
        elif not aggiunti:
            stats["gia_presenti"] += 1
        for v in aggiunti:
            ExternalId.objects.create(entity=e, scheme="geonames", value=v, cert="medium")
        if aggiunti:
            e.attrs = {**e.attrs, "geonames": {"modulo": f"{MODULO_GEONAMES} v{VERSIONE}", "fonte": "wikidata",
                                               "qid": q, "proprieta": "P1566", "aggiunti": aggiunti,
                                               "data": (today or date.today()).isoformat()}}
            stats["collegati"] += 1
        elif "geonames" in e.attrs:
            e.attrs.pop("geonames")
        else:
            continue
        e.save(update_fields=["attrs"])
    return dict(stats)


def tappe_da_presenze(voci: list[dict]) -> list[dict]:
    """Tappe dalle presenze come le restituisce l'API (con ``da``, ``a``, ``luogo``, coordinate, GeoNames)."""
    regesti, schede = [], {}
    for v in voci:
        if not v.get("da") or v.get("lat") is None or v.get("lon") is None:
            continue
        r = ri.Regesto(uri=v["regesto"], sovrano="", persona="", da=date.fromisoformat(v["da"]),
                       a=date.fromisoformat(v.get("a") or v["da"]), luogo=v.get("luogo") or "",
                       lat=v["lat"], lon=v["lon"], geonames=v.get("geonames") or "")
        regesti.append(r)
        schede[r.uri] = (v.get("scheda_luogo"), v.get("scheda_luogo_nome") or "")
    out = []
    chiave = lambda r: ("scheda", schede[r.uri][0]) if schede[r.uri][0] else ri.chiave_luogo(r)
    for t in ri.tappe(regesti, chiave=chiave):
        d = t.come_dict()
        d["scheda_luogo"], d["scheda_luogo_nome"] = schede.get(t.regesti[0], (None, ""))
        out.append(d)
    return out
