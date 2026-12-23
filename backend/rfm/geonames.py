"""Interrogazione diretta di GeoNames (REQ-ARR-16): coordinate da un identificativo e luoghi candidati da un nome.

Solo funzioni pure e un lettore HTTP sostituibile: niente Django, così il modulo si prova senza rete.

- ``getJSON`` legge un luogo dal suo identificativo; ``searchJSON`` cerca un nome esatto dentro un riquadro.
- Ogni richiesta vuole un **nome utente** gratuito, che il server legge da ``MSN_GEONAMES_UTENTE``. Un nome utente ha
  1.000 crediti l'ora e 10.000 al giorno; le due richieste ne costano uno ciascuna.
- GeoNames segnala gli errori con ``{"status": {"value": …, "message": …}}``: qui diventano «nessun risultato», un
  errore di configurazione (nome utente) o un :class:`Fermata`, che dice al modulo di tenere ciò che ha già letto.

**Un nome non basta a dire quale luogo è**: gli omonimi sono la regola. :func:`scegli` accetta solo candidati che
portano davvero quel nome (anche tra le forme in altre lingue) e sono vicini ai luoghi citati negli stessi passi
(i luoghi di un testo di solito stanno insieme: la «minimalità geometrica» di Leidner 2006); se restano due luoghi plausibili non ne sceglie nessuno.

Dati di GeoNames, CC BY 4.0: https://www.geonames.org/export/ . GeoNames è un gazetteer moderno e collaborativo:
dice dov'è oggi un luogo con quel nome, non che sia lo stesso luogo della fonte.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import json
import math
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from statistics import median

from rfm.errori import DatiNonValidi
from rfm.geo import user_agent
from rfm.regesta import distanza_km, normalizza

API = "https://secure.geonames.org"
VARIABILE = "MSN_GEONAMES_UTENTE"
#: centri abitati e circoscrizioni: gli altri tipi (alberghi, stazioni, uffici) portano spesso il nome di un luogo
CLASSI = ("P", "A")
#: stati, regioni e province, anche storiche
CIRCOSCRIZIONI_AMPIE = {"PCLI", "PCLH", "ADM1", "ADM1H", "ADM2", "ADM2H"}
MASSIMO_RISULTATI = 100
#: entro questa distanza due voci con lo stesso nome sono lo stesso luogo (il comune e il suo centro abitato)
STESSO_LUOGO_KM = 10.0
#: il candidato più vicino al contesto vince sugli altri solo se è almeno tante volte più vicino
STACCO = 3.0

NESSUN_RISULTATO = {11, 15}
LIMITI = {18: "limite giornaliero", 19: "limite orario", 20: "limite settimanale"}
PASSEGGERI = {13, 22}

Fetch = Callable[[str, dict], dict]


class UtenteNonValido(DatiNonValidi):
    """Manca il nome utente, o GeoNames lo rifiuta."""


class Fermata(Exception):
    """GeoNames non risponde più (limite raggiunto o servizio sovraccarico): si conserva ciò che è già letto."""


def utente() -> str:
    nome = os.environ.get(VARIABILE, "").strip()
    if not nome:
        raise UtenteNonValido(f"serve un nome utente di GeoNames: è gratuito, si crea su https://www.geonames.org/login, "
                              f"si abilita ai servizi web dalla pagina dell'account e si scrive in {VARIABILE} nel file "
                              ".env del server")
    return nome


def http_fetch(servizio: str, parametri: dict, tentativi: int = 3) -> dict:
    """Una richiesta a GeoNames. Gli errori HTTP portano nel corpo lo stesso ``status``: si legge anche lì."""
    query = urllib.parse.urlencode({**parametri, "username": utente()}, doseq=True)
    req = urllib.request.Request(f"{API}/{servizio}?{query}", headers={"User-Agent": user_agent()})
    motivo = ""
    for tentativo in range(tentativi):
        if tentativo:
            time.sleep(5 * tentativo)
        try:
            with urllib.request.urlopen(req, timeout=60) as res:
                dati = json.loads(res.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            try:
                dati = json.loads(exc.read().decode("utf-8"))
            except ValueError:
                dati = {}
            if not (isinstance(dati, dict) and dati.get("status")):
                if exc.code == 401:
                    dati = {"status": {"value": 10}}
                else:
                    motivo = f"GeoNames risponde con l'errore HTTP {exc.code}"
                    continue
        except (OSError, ValueError):                # rete, tempo scaduto, risposta che non è JSON
            motivo = "GeoNames non è raggiungibile"
            continue
        if (dati.get("status") or {}).get("value") in PASSEGGERI:
            motivo = "GeoNames è sovraccarico"
            continue
        return dati
    raise Fermata(motivo)


def controlla(risposta: dict) -> dict:
    """La risposta senza errori; ``{}`` se GeoNames non ha trovato nulla."""
    stato = risposta.get("status")
    if not stato:
        return risposta
    codice = stato.get("value")
    if codice in NESSUN_RISULTATO:
        return {}
    if codice == 10:
        raise UtenteNonValido(f"GeoNames non accetta il nome utente di {VARIABILE}: controlla che sia giusto e che "
                              "l'account sia abilitato ai servizi web (https://www.geonames.org/manageaccount)")
    if codice in LIMITI:
        raise Fermata(f"{LIMITI[codice]} delle richieste raggiunto")
    raise Fermata(f"GeoNames risponde con l'errore {codice}")


@dataclass(frozen=True)
class Voce:
    """Un luogo di GeoNames."""
    id: str
    nome: str
    lat: float
    lon: float
    classe: str = ""
    codice: str = ""
    paese: str = ""
    provincia: str = ""
    nomi: frozenset[str] = frozenset()          # normalizzati: nome, toponimo e forme in altre lingue

    @property
    def etichetta(self) -> str:
        dove = ", ".join(x for x in (self.provincia, self.paese) if x and x != self.nome)
        return f"{self.nome} ({dove})" if dove else self.nome


def uri(identificativo: str) -> str:
    """La forma canonica, la stessa del gazetteer di Mezzogiorno medievale."""
    return f"https://sws.geonames.org/{identificativo}/"


def voce(d: dict) -> Voce | None:
    try:
        lat, lon = round(float(d["lat"]), 6), round(float(d["lng"]), 6)
        identificativo = str(int(d["geonameId"]))
    except (KeyError, TypeError, ValueError):
        return None
    nome = str(d.get("name") or d.get("toponymName") or "")
    # tra gli «alternateNames» ci sono anche collegamenti, codici postali e simili: non sono nomi
    altri = [a.get("name") for a in d.get("alternateNames") or []
             if isinstance(a, dict) and a.get("lang") not in ("link", "post", "wkdt", "iata", "icao", "unlc")]
    nomi = {normalizza(str(n)) for n in (nome, d.get("toponymName"), *altri) if n} - {""}
    return Voce(identificativo, nome, lat, lon, str(d.get("fcl") or ""), str(d.get("fcode") or ""),
                str(d.get("countryName") or ""), str(d.get("adminName2") or d.get("adminName1") or ""), frozenset(nomi))


def leggi(identificativo: str, fetch: Fetch = http_fetch) -> Voce | None:
    """Il luogo con quell'identificativo; None se GeoNames non lo ha (più)."""
    return voce(controlla(fetch("getJSON", {"geonameId": identificativo, "style": "FULL", "lang": "it"})))


@dataclass(frozen=True)
class Contesto:
    """Dove stanno i luoghi citati insieme a quello che si cerca: il centro (mediana) e quanti sono."""
    lat: float
    lon: float
    luoghi: int
    scarto_km: float                            # distanza mediana dei luoghi dal centro


def contesto(punti: Iterable[tuple[float, float]]) -> Contesto | None:
    punti = list(punti)
    if not punti:
        return None
    lat, lon = median(p[0] for p in punti), median(p[1] for p in punti)
    return Contesto(lat, lon, len(punti), round(median(distanza_km(lat, lon, *p) for p in punti), 1))


def riquadro(c: Contesto, km: float) -> dict:
    dlat = km / 111.0
    dlon = km / (111.0 * max(0.1, math.cos(math.radians(c.lat))))
    return {"north": round(min(90.0, c.lat + dlat), 4), "south": round(max(-90.0, c.lat - dlat), 4),
            "east": round(min(180.0, c.lon + dlon), 4), "west": round(max(-180.0, c.lon - dlon), 4)}


def cerca(nome: str, c: Contesto, km: float, fetch: Fetch = http_fetch) -> list[Voce]:
    """I luoghi di GeoNames che portano esattamente quel nome entro ``km`` dal contesto."""
    risposta = controlla(fetch("searchJSON", {"name_equals": nome, "featureClass": list(CLASSI), "style": "FULL", "lang": "it",
                                              "maxRows": MASSIMO_RISULTATI, **riquadro(c, km)}))
    n = normalizza(nome)
    voci = [v for v in map(voce, risposta.get("geonames") or []) if v]
    return [v for v in voci if n in v.nomi and distanza_km(c.lat, c.lon, v.lat, v.lon) <= km]


@dataclass(frozen=True)
class Scelta:
    esito: str                                  # «trovato», «ambiguo» o «nessuno»
    voce: Voce | None = None
    distanza_km: float | None = None
    certezza: str = ""                          # «medium» con almeno due luoghi vicini nel contesto, altrimenti «low»
    altre: list[Voce] = field(default_factory=list)


def scegli(voci: Iterable[Voce], c: Contesto) -> Scelta:
    """Il candidato più vicino al contesto, se nessun altro luogo con lo stesso nome gli sta alla pari."""
    def distanza(v: Voce) -> float:
        return distanza_km(c.lat, c.lon, v.lat, v.lon)

    unici = list({v.id: v for v in voci}.values())
    # la provincia di Napoli porta anche il nome «Napoli», ma il suo centro è lontano dalla città: regioni e province
    # contano solo se nessun centro abitato o comune ha quel nome
    if any(v.codice not in CIRCOSCRIZIONI_AMPIE for v in unici):
        unici = [v for v in unici if v.codice not in CIRCOSCRIZIONI_AMPIE]
    # il centro abitato rappresenta anche il comune che porta il suo nome
    restano = sorted(unici, key=lambda v: (v.classe != "P", distanza(v), int(v.id)))
    luoghi: list[Voce] = []
    for v in restano:
        if all(distanza_km(v.lat, v.lon, x.lat, x.lon) > STESSO_LUOGO_KM for x in luoghi):
            luoghi.append(v)
    if not luoghi:
        return Scelta("nessuno")
    luoghi.sort(key=distanza)
    primo, altri = luoghi[0], luoghi[1:]
    d = distanza(primo)
    # sotto STESSO_LUOGO_KM la distanza dal centro non distingue: si confronta almeno con quella
    if altri and distanza(altri[0]) < STACCO * max(d, STESSO_LUOGO_KM):
        return Scelta("ambiguo", altre=luoghi)
    return Scelta("trovato", primo, round(d, 1), "medium" if c.luoghi >= 2 else "low", altri)
