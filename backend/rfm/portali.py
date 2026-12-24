"""Cataloghi e scaricamento delle edizioni dai portali (Textor di CESURA, Mezzogiorno medievale, openMGH).

Ogni portale espone l'elenco delle edizioni, in una pagina o in un'API; da lì si ricava un catalogo (titolo,
curatori, periodo, consistenza, DOI, indirizzo di scaricamento) e si scarica un'edizione nella forma che il
connettore già legge:

- Textor: l'elenco dell'API JSON, `api/v1/editions`, e il teiCorpus dell'edizione, `sito.php?e=<edizione>&data=tei`;
- Mezzogiorno medievale: l'archivio `tei_<sigla>.zip` più gli authority file `luoghi.xml` e
  `persone.xml`, messi nella stessa cartella perché i documenti li citano come `../luoghi.xml`;
- openMGH: l'archivio `bsb<numero>.zip` del volume, dall'elenco dei Monumenta Germaniae Historica.

Le richieste vanno solo agli indirizzi dei portali, con un limite di dimensione; il contenuto
scaricato è trattato come dato e lo valida il connettore all'importazione. La funzione di rete è un
parametro (`fetch`), così i test lavorano su pagine salvate senza rete.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import http.client
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

from lxml import html as lhtml

from rfm.errori import ErrorePubblico
from rfm.geo import user_agent

Fetch = Callable[[str], bytes]
LIMITE_BYTE = 300 * 1024 * 1024          # un'edizione di Mezzogiorno pesa al più qualche decina di MB

TEXTOR_BASE = "https://www.cesura.info/textor/"
MEZZOGIORNO_BASE = "https://mezzogiornomedievale.unina.it/download/"
OPENMGH_ELENCO = "https://mgh.de/en/digital-mgh/openmgh/mgh-editions-in-openmgh"
OPENMGH_BASE = "https://data.mgh.de/openmgh/"
HOST_AMMESSI = {urllib.parse.urlsplit(u).netloc for u in (TEXTOR_BASE, MEZZOGIORNO_BASE, OPENMGH_ELENCO, OPENMGH_BASE)}


class ErrorePortale(ErrorePubblico):
    pass


@dataclass
class VoceCatalogo:
    """Un'edizione elencata da un portale."""
    portale: str                 # nome del connettore: "textor", "mezzogiorno-medievale" o "openmgh"
    codice: str                  # identificativo nel portale: "pseudo-iamsilla-historia", "ra04", "bsb00000461"
    titolo: str
    url: str                     # pagina dell'edizione (Textor) o archivio da scaricare (Mezzogiorno, openMGH)
    gruppo: str = ""
    curatori: str = ""
    periodo: str = ""
    consistenza: str = ""
    doi: str = ""
    dimensione: str = ""
    note: str = ""
    tipo: str = "documentaria"   # tipo di fonte proposto (narrativa, documentaria, epistolare)
    extra: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return asdict(self)


def http_fetch(url: str, attempts: int = 3) -> bytes:
    """GET verso uno dei portali, con limite di dimensione e qualche nuovo tentativo sugli errori 5xx e di rete.

    Una risposta interrotta a metà è un errore: letta come intera, farebbe sparire dal catalogo ciò che manca."""
    if urllib.parse.urlsplit(url).netloc not in HOST_AMMESSI or not url.startswith("https://"):
        raise ErrorePortale(f"indirizzo non ammesso: {url}")
    req = urllib.request.Request(url, headers={"User-Agent": user_agent()})
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(req, timeout=120) as res:
                data = res.read(LIMITE_BYTE + 1)
                if len(data) > LIMITE_BYTE:
                    raise ErrorePortale(f"{url}: più di {LIMITE_BYTE // 2**20} MB")
                # con un limite, read() restituisce i byte arrivati senza dire che ne mancano
                attesi = res.headers.get("Content-Length")
                if attesi and len(data) < int(attesi):
                    raise http.client.IncompleteRead(data, int(attesi) - len(data))
                return data
        except urllib.error.HTTPError as exc:
            if exc.code < 500 or attempt == attempts - 1:
                raise ErrorePortale(f"{url}: HTTP {exc.code}") from exc
        except http.client.IncompleteRead as exc:
            if attempt == attempts - 1:
                raise ErrorePortale(f"{url}: risposta interrotta") from exc
        except (OSError, http.client.HTTPException) as exc:      # URLError, connessione chiusa, tempo scaduto
            if attempt == attempts - 1:
                raise ErrorePortale(f"{url}: {getattr(exc, 'reason', None) or exc}") from exc
        time.sleep(5 * (attempt + 1))
    raise ErrorePortale(f"{url}: non raggiungibile")


def _testo(el) -> str:
    return re.sub(r"\s+", " ", el.text_content() if el is not None else "").strip()


# il tipo proposto è solo un punto di partenza: si corregge nella scheda della fonte
EPISTOLARE = re.compile(r"\b(epistol\w*|briefe|lettere|dictamina|registrum epistolarum)\b", re.I)


# ------------------------------------------------------------------------------------------- Textor
SECOLI = ("I II III IV V VI VII VIII IX X XI XII XIII XIV XV XVI XVII XVIII XIX XX XXI").split()


def _periodo(secoli: list[str]) -> str:
    """«sec. XIII», «sec. XII, XIII», e «sec. XI–XIV» per tre o più secoli di seguito, come nelle schede di Textor."""
    if not secoli:
        return ""
    n = [SECOLI.index(s) if s in SECOLI else -1 for s in secoli]
    if len(n) > 2 and n[0] >= 0 and n == list(range(n[0], n[0] + len(n))):
        return f"sec. {secoli[0]}–{secoli[-1]}"
    return f"sec. {', '.join(secoli)}"


class Textor:
    nome = "textor"
    base = TEXTOR_BASE
    elenco = f"{TEXTOR_BASE}api/v1/editions"
    non_dichiarati = ("consistenza",)       # l'API non dice quanti testi ha un'edizione: resta il valore già noto

    def url_tei(self, codice: str) -> str:
        return f"{self.base}sito.php?{urllib.parse.urlencode({'e': codice, 'data': 'tei'})}"

    def catalogo(self, fetch: Fetch) -> list[VoceCatalogo]:
        """Tutte le edizioni dall'API JSON (`/textor/api/v1/editions`), che resta la stessa quando cambia il sito.

        La pagina della biblioteca non basta: dal dicembre 2026 contiene solo le prime 60 edizioni e carica le altre
        a scorrimento. L'elenco vale solo se è intero (`count` dice quante sono): non c'è un'alternativa parziale."""
        try:
            dati = json.loads(fetch(self.elenco))
        except ValueError as exc:
            raise ErrorePortale("Textor: l'elenco delle edizioni non è un JSON leggibile") from exc
        edizioni = dati.get("editions") if isinstance(dati, dict) else None
        if not isinstance(edizioni, list):
            raise ErrorePortale("Textor: l'elenco delle edizioni non ha il formato atteso")
        if dati.get("count") != len(edizioni):
            raise ErrorePortale(f"Textor: elenco incompleto, {len(edizioni)} edizioni su {dati.get('count')} dichiarate")
        voci = {v.codice: v for e in edizioni if isinstance(e, dict) and (v := self._voce(e))}
        if not voci:
            raise ErrorePortale("Textor: nessuna edizione riconosciuta nell'elenco")
        return list(voci.values())

    @staticmethod
    def _tipo(titolo: str, codice: str, genere: str) -> str:
        if "fonti documentarie" in genere:
            return "documentaria"
        if "epistolografia" in genere or EPISTOLARE.search(f"{titolo} {codice.replace('-', ' ')}"):
            return "epistolare"
        return "narrativa"

    def _voce(self, e: dict) -> VoceCatalogo | None:
        def campo(nome: str) -> str:
            return re.sub(r"\s+", " ", str(e.get(nome) or "")).strip()
        codice, titolo, autore = campo("slug"), campo("title"), campo("author")
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", codice) or not titolo:
            return None
        return VoceCatalogo(
            portale=self.nome, codice=codice, url=f"{self.base}{codice}", gruppo="Edizioni",
            titolo=f"{autore}, {titolo}" if autore and autore.lower() not in titolo.lower() else titolo,
            curatori=campo("editors"), periodo=_periodo([str(s) for s in e.get("centuries") or []]),
            doi=campo("doi").split("doi.org/")[-1], note=campo("subtitle"),
            tipo=self._tipo(titolo, codice, campo("genre").lower()))

    def scarica(self, voce: VoceCatalogo, cartella: Path, fetch: Fetch) -> Path:
        dati = fetch(self.url_tei(voce.codice))
        if b"<teiCorpus" not in dati[:4096] and b"<TEI" not in dati[:4096]:
            raise ErrorePortale(f"Textor: {voce.codice} non ha restituito un TEI")
        dest = cartella / f"{voce.codice}.xml"
        dest.write_bytes(dati)
        return dest


# ----------------------------------------------------------------------------- Mezzogiorno medievale
class Mezzogiorno:
    nome = "mezzogiorno-medievale"
    base = MEZZOGIORNO_BASE
    autorita = ("luoghi.xml", "persone.xml")

    def catalogo(self, fetch: Fetch) -> list[VoceCatalogo]:
        """Le righe delle tabelle «Sorgenti TEI P5»: titolo, periodo, documenti, archivio, note, dimensione."""
        doc = lhtml.fromstring(fetch(self.base))
        voci = []
        for tr in doc.xpath("//table//tr[td]"):
            celle = tr.xpath("./td")
            zips = tr.xpath('.//a[re:test(@href, "^tei_[A-Za-z0-9_-]+\\.zip$")]/@href',
                            namespaces={"re": "http://exslt.org/regular-expressions"})
            if len(celle) < 5 or not zips:
                continue
            codice = re.fullmatch(r"tei_(.+)\.zip", zips[0]).group(1)
            h2 = tr.xpath("preceding::h2[1]")
            gruppo = re.sub(r"^Sorgenti TEI P5:\s*", "", _testo(h2[0])) if h2 else ""
            titolo = _testo(celle[0])
            # nella cella dei collegamenti, ciò che non è l'archivio o il LOD è una nota del curatore
            note = [p.strip() for p in _testo(celle[3]).split("·")]
            note = [n for n in note if n and not n.startswith("tei_") and n != "LOD (Turtle)"]
            voci.append(VoceCatalogo(
                portale=self.nome, codice=codice, titolo=titolo, url=urllib.parse.urljoin(self.base, zips[0]),
                gruppo=gruppo, periodo=_testo(celle[1]), consistenza=_testo(celle[2]),
                dimensione=_testo(celle[4]), note="; ".join(note),
                tipo="epistolare" if EPISTOLARE.search(titolo) else "documentaria"))
        if not voci:
            raise ErrorePortale("Mezzogiorno medievale: nessuna edizione riconosciuta nella pagina di download")
        return voci

    def scarica(self, voce: VoceCatalogo, cartella: Path, fetch: Fetch) -> Path:
        """L'archivio dell'edizione e, accanto, gli authority file aggiornati dello stesso giorno."""
        dati = fetch(voce.url)
        if not dati.startswith(b"PK"):
            raise ErrorePortale(f"Mezzogiorno medievale: {voce.codice} non ha restituito un archivio zip")
        dest = cartella / f"tei_{voce.codice}.zip"
        dest.write_bytes(dati)
        for nome in self.autorita:
            (cartella / nome).write_bytes(fetch(urllib.parse.urljoin(self.base, nome)))
        return dest


# ------------------------------------------------------------------------------------------- openMGH
class OpenMGH:
    nome = "openmgh"
    base = OPENMGH_BASE
    elenco = OPENMGH_ELENCO

    @staticmethod
    def _tipo(titolo: str, sezione: str) -> str:
        if sezione == "Diplomata":
            return "documentaria"
        return "epistolare" if EPISTOLARE.search(titolo) else "narrativa"

    def catalogo(self, fetch: Fetch) -> list[VoceCatalogo]:
        """L'elenco dei volumi per sezione (h2) e collana (h3): titolo con la sigla, archivio da scaricare."""
        doc = lhtml.fromstring(fetch(self.elenco).decode("utf-8", "replace"))
        voci: dict[str, VoceCatalogo] = {}
        for a in doc.xpath("//li/a[@href]"):
            url = urllib.parse.urljoin(self.elenco, a.get("href").strip())
            m = re.fullmatch(re.escape(self.base) + r"(bsb\d+)\.zip", url)
            if not m or m.group(1) in voci:
                continue
            h2, h3 = a.xpath("preceding::h2[1]"), a.xpath("preceding::h3[1]")
            sezione, titolo = _testo(h2[0]) if h2 else "", _testo(a)
            # gli anni di un volume di diplomi sono il periodo degli atti; nelle altre opere possono essere altro
            anni = re.search(r"(?<![\d/])(\d{3,4})\s*[-–]\s*(\d{3,4})(?!\d)", titolo) if sezione == "Diplomata" else None
            voci[m.group(1)] = VoceCatalogo(
                portale=self.nome, codice=m.group(1), titolo=titolo, url=url, gruppo=_testo(h3[0]) if h3 else sezione,
                periodo=f"{anni.group(1)}-{anni.group(2)}" if anni else "", tipo=self._tipo(titolo, sezione))
        if not voci:
            raise ErrorePortale("openMGH: nessuna edizione riconosciuta nell'elenco dei volumi")
        return list(voci.values())

    def scarica(self, voce: VoceCatalogo, cartella: Path, fetch: Fetch) -> Path:
        dati = fetch(voce.url)
        if not dati.startswith(b"PK"):
            raise ErrorePortale(f"openMGH: {voce.codice} non ha restituito un archivio zip")
        dest = cartella / f"{voce.codice}.zip"
        dest.write_bytes(dati)
        return dest


PORTALI = {p.nome: p for p in (Textor(), Mezzogiorno(), OpenMGH())}


def da_dict(d: dict) -> VoceCatalogo:
    return VoceCatalogo(**{k: v for k, v in d.items() if k in VoceCatalogo.__dataclass_fields__})

