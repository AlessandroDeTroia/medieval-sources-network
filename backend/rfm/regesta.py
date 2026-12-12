"""Presenze datate dei sovrani dai Regesta Imperii (REQ-CON-06, REQ-ARR-23, REQ-ANA-24).

Un regesto dei Regesta Imperii registra un atto o un'attività del sovrano con data e, quasi sempre,
luogo. Il luogo di emissione è un legame di *presenza*: il sovrano (o la sua cancelleria) era lì in
quei giorni. Ordinati per data, i regesti danno l'itinerario.

Questo modulo legge i regesti già datati e localizzati pubblicati con Müller-Crepon, Neupert-Wentz,
Kokkonen e Møller 2025 (doi:10.1111/ajps.70047; dati doi:10.7910/DVN/PZ2VKQ, file
``regesta_raw.rds``), che li hanno presi dal sito dei Regesta Imperii (Akademie der Wissenschaften
und der Literatur Mainz, lettura del 14 gennaio 2022) e ne hanno normalizzato il luogo con
coordinate e identificativo GeoNames. Il sito dei Regesta oggi non si lascia leggere da un programma
(verifica anti-robot; l'interfaccia ``/cei/`` descritta da Westrich e Weber 2018 non risponde più).

Scelte, tutte dichiarate nei dati che il modulo produce:

- La data resta quella scritta nel regesto (calendario della fonte, di norma giuliano): i giorni
  del file R sono convertiti all'indietro con la stessa aritmetica con cui erano stati prodotti,
  quindi l'etichetta ``1292-05-10`` torna ``1292-05-10``. La precisione è giorno, mese, anno o
  intervallo, secondo l'ampiezza dichiarata.
- Un regesto senza luogo non è una presenza: si conta e si scarta.
- Le tappe uniscono regesti consecutivi nello stesso luogo, come nella ricostruzione degli
  itinerari di Opitz e coautori 2019 (doi:10.1145/3322905.3322921): la tappa va dal primo
  all'ultimo giorno attestato e si interrompe dopo 30 giorni senza regesti; due regesti incompatibili nel tempo (lo stesso giorno in luoghi
  lontani) restano tutti e due e si segnalano, senza scegliere.
- Il collegamento al luogo del portale usa prima l'identificativo GeoNames; poi il nome normalizzato
  insieme alla distanza (10 km); infine la sola vicinanza, ma solo entro 1,5 km e con un unico luogo
  del portale in quel raggio, perché i Regesta scrivono i nomi in tedesco («Neapel», «Tarent») e un
  regesto può nominare una regione («Kampanien») con le coordinate del suo centro, lontane da ogni
  città. Il metodo usato resta scritto nel dato.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import csv
import json
import math
import re
import unicodedata
from collections.abc import Callable, Iterable, Iterator
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from pathlib import Path

CONFIG = Path(__file__).parent / "config" / "regesta.json"
URL = "https://www.regesta-imperii.de/id/"
_EPOCA = date(1970, 1, 1).toordinal()            # origine delle date di R (classe Date)


def configurazione() -> dict:
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def da_giorni(n) -> date | None:
    """Giorni dal 1970-01-01 (classe Date di R) → data con la stessa etichetta del regesto."""
    if n is None or (isinstance(n, float) and math.isnan(n)):
        return None
    return date.fromordinal(_EPOCA + int(n))


def precisione(da: date, a: date) -> str:
    if da == a:
        return "giorno"
    if (da.year, da.month) == (a.year, a.month) and da.day == 1 and (a + timedelta(days=1)).day == 1:
        return "mese"
    if da.year == a.year and (da.month, da.day) == (1, 1) and (a.month, a.day) == (12, 31):
        return "anno"
    return "intervallo"


_GEONAMES = re.compile(r"(\d+)/?(?:about\.rdf)?$")


def geonames_id(valore) -> str:
    """Identificativo GeoNames numerico da un codice o da un URI (``https://sws.geonames.org/123/``)."""
    m = _GEONAMES.search(str(valore or "").strip())
    return m.group(1) if m else ""


def normalizza(nome: str) -> str:
    s = unicodedata.normalize("NFKD", (nome or "").casefold())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join("".join(c if c.isalnum() else " " for c in s).split())


def distanza_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distanza sulla sfera (formula dell'emisenoverso), raggio medio 6371 km."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0 * math.asin(min(1.0, math.sqrt(h)))


@dataclass(frozen=True)
class Regesto:
    uri: str
    sovrano: str
    persona: str                 # identificativo del sovrano nella genealogia di Marek usata dagli autori
    da: date
    a: date
    luogo: str
    lat: float
    lon: float
    geonames: str = ""

    @property
    def url(self) -> str:
        return URL + self.uri

    @property
    def precisione(self) -> str:
        return precisione(self.da, self.a)

    def tempo(self) -> dict:
        return {"da": self.da.isoformat(), "a": self.a.isoformat(), "precisione": self.precisione,
                "calendario": "come nel regesto"}


def _numero(v) -> float | None:
    if v is None or v == "":
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) else f


def _testo(v) -> str:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return ""
    s = str(v).strip()
    return "" if s in ("<NA>", "nan", "NA") else s


def leggi_righe(righe: Iterable[dict], conteggi: dict | None = None) -> Iterator[Regesto]:
    """Righe con le colonne di ``regesta_raw`` → regesti con data e luogo; il resto si conta."""
    c = conteggi if conteggi is not None else {}
    for r in righe:
        c["righe"] = c.get("righe", 0) + 1
        da, a = da_giorni(_numero(r.get("date_min"))), da_giorni(_numero(r.get("date_max")))
        lat, lon, luogo = _numero(r.get("lat")), _numero(r.get("lon")), _testo(r.get("locnorm"))
        if da is None:
            c["senza_data"] = c.get("senza_data", 0) + 1
            continue
        if lat is None or lon is None or not luogo:
            c["senza_luogo"] = c.get("senza_luogo", 0) + 1
            continue
        a = a or da
        if a < da:
            da, a = a, da
        geo = _testo(r.get("geonamesid"))
        yield Regesto(uri=_testo(r.get("uri")), sovrano=_testo(r.get("issuer_clean")),
                      persona=_testo(r.get("Person.ID")), da=da, a=a, luogo=luogo,
                      lat=round(lat, 6), lon=round(lon, 6), geonames=geo.split(".")[0] if geo else "")


def righe_da_file(percorso: str | Path) -> Iterator[dict]:   # pragma: no cover - dipende dal formato scaricato
    """Righe da ``regesta_raw.rds`` (con il pacchetto ``rdata``) o da un CSV con le stesse colonne."""
    p = Path(percorso)
    if p.suffix.lower() == ".rds":
        try:
            import rdata                                 # licenza MIT; serve solo per il file R
        except ImportError as e:
            raise RuntimeError("Per leggere un file .rds serve il pacchetto rdata (pip install rdata), "
                               "oppure si converte il file in CSV con le stesse colonne") from e
        df = rdata.read_rds(str(p))
        yield from df.to_dict("records")
        return
    with p.open(encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f)


@dataclass
class Tappa:
    luogo: str
    lat: float
    lon: float
    geonames: str
    da: date
    a: date
    regesti: list[str] = field(default_factory=list)
    incerta: bool = False         # almeno un regesto datato solo al mese, all'anno o a un intervallo

    def come_dict(self) -> dict:
        d = asdict(self)
        d["da"], d["a"] = self.da.isoformat(), self.a.isoformat()
        return d


def chiave_luogo(r: Regesto) -> str:
    return f"g:{r.geonames}" if r.geonames else f"n:{normalizza(r.luogo)}"


def tappe(regesti: Iterable[Regesto], chiave: Callable[[Regesto], object] = chiave_luogo,
          giorni_max: int = 30) -> list[Tappa]:
    """Itinerario: regesti in ordine di data, uniti in tappe se consecutivi nello stesso luogo.

    Si ordina per primo giorno e, a parità, per ampiezza: un regesto datato al giorno precede uno
    datato al mese. Lo stesso luogo vale per la ``chiave`` (GeoNames o nome; il portale passa la
    scheda luogo collegata). Un regesto apre una tappa nuova anche nello stesso luogo se tra la fine
    della tappa e il suo inizio passano più di ``giorni_max`` giorni: di quel tempo non si sa nulla.
    Un regesto datato solo al mese, all'anno o a un intervallo rende la tappa incerta.
    """
    out: list[Tappa] = []
    ultima = None
    for r in sorted(regesti, key=lambda x: (x.da, x.a - x.da, x.uri)):
        t = out[-1] if out else None
        k = chiave(r)
        if t and k == ultima and (r.da - t.a).days <= giorni_max:
            t.a = max(t.a, r.a)
            t.regesti.append(r.uri)
            t.incerta = t.incerta or r.precisione != "giorno"
            continue
        out.append(Tappa(luogo=r.luogo, lat=r.lat, lon=r.lon, geonames=r.geonames, da=r.da, a=r.a,
                         regesti=[r.uri], incerta=r.precisione != "giorno"))
        ultima = k
    return out


def incompatibili(regesti: Iterable[Regesto], km: float = 60.0) -> list[tuple[str, str, float]]:
    """Coppie di regesti dello stesso sovrano datati allo stesso giorno in luoghi più lontani di ``km``.

    Non si sceglie quale sia giusto: può essere un errore di data, un atto emesso a nome del sovrano
    altrove o una data di azione diversa dalla data di emissione. Si segnala soltanto.
    """
    per_giorno: dict[tuple[str, date], list[Regesto]] = {}
    for r in regesti:
        if r.precisione == "giorno":
            per_giorno.setdefault((r.sovrano, r.da), []).append(r)
    out = []
    for gruppo in per_giorno.values():
        for i, x in enumerate(gruppo):
            for y in gruppo[i + 1:]:
                d = distanza_km(x.lat, x.lon, y.lat, y.lon)
                if d > km:
                    out.append((x.uri, y.uri, round(d, 1)))
    return out


@dataclass(frozen=True)
class Luogo:
    """Un luogo del portale con ciò che serve per riconoscerlo."""
    pk: int
    nomi: frozenset[str]          # nomi normalizzati (forma preferita e varianti)
    lat: float | None
    lon: float | None
    geonames: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Collegamento:
    luogo: int
    metodo: str                   # "geonames", "nome e distanza" oppure "vicinanza"
    distanza_km: float | None


class Indice:
    """Ricerca dei luoghi del portale per GeoNames e per nome; la distanza conferma il nome."""

    def __init__(self, luoghi: Iterable[Luogo], km: float = 10.0, km_vicinanza: float = 1.5):
        self.km, self.km_vicinanza = km, km_vicinanza
        self.con_coordinate: list[Luogo] = []
        self.per_geonames: dict[str, list[Luogo]] = {}
        self.per_nome: dict[str, list[Luogo]] = {}
        for l in luoghi:
            for g in l.geonames:
                self.per_geonames.setdefault(g, []).append(l)
            for n in l.nomi:
                self.per_nome.setdefault(n, []).append(l)
            if l.lat is not None and l.lon is not None:
                self.con_coordinate.append(l)

    def trova(self, r: Regesto) -> Collegamento | None:
        """GeoNames (un solo luogo); poi il nome uguale entro ``km``, il più vicino; poi un unico luogo vicinissimo."""
        g = self.per_geonames.get(r.geonames, []) if r.geonames else []
        if len(g) == 1:
            l = g[0]
            d = distanza_km(r.lat, r.lon, l.lat, l.lon) if l.lat is not None and l.lon is not None else None
            return Collegamento(l.pk, "geonames", None if d is None else round(d, 1))
        vicini = []
        for l in self.per_nome.get(normalizza(r.luogo), []):
            if l.lat is None or l.lon is None:
                continue
            d = distanza_km(r.lat, r.lon, l.lat, l.lon)
            if d <= self.km:
                vicini.append((d, l.pk))
        if vicini:
            d, pk = min(vicini)
            return Collegamento(pk, "nome e distanza", round(d, 1))
        prossimi = [(distanza_km(r.lat, r.lon, l.lat, l.lon), l.pk) for l in self.con_coordinate
                    if abs(l.lat - r.lat) < 0.05 and abs(l.lon - r.lon) < 0.07]
        prossimi = [(d, pk) for d, pk in prossimi if d <= self.km_vicinanza]
        if len({pk for _, pk in prossimi}) == 1:
            d, pk = prossimi[0]
            return Collegamento(pk, "vicinanza", round(d, 1))
        return None
