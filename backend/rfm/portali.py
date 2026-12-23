"""Cataloghi e scaricamento delle edizioni dai portali (Textor di CESURA, Mezzogiorno medievale, openMGH).

Ogni portale espone una pagina con l'elenco delle edizioni; da lì si ricava un catalogo (titolo, curatori,
periodo, consistenza, DOI, indirizzo di scaricamento) e si scarica un'edizione nella forma che il
connettore già legge:

- Textor: il teiCorpus dell'edizione, `sito.php?e=<edizione>&data=tei`;
- Mezzogiorno medievale: l'archivio `tei_<sigla>.zip` più gli authority file `luoghi.xml` e
  `persone.xml`, messi nella stessa cartella perché i documenti li citano come `../luoghi.xml`;
- openMGH: l'archivio `bsb<numero>.zip` del volume, dall'elenco dei Monumenta Germaniae Historica.

Le richieste vanno solo agli indirizzi dei portali, con un limite di dimensione; il contenuto
scaricato è trattato come dato e lo valida il connettore all'importazione. La funzione di rete è un
parametro (`fetch`), così i test lavorano su pagine salvate senza rete.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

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


def http_fetch(url: str, attempts: int = 3) -> bytes:   # pragma: no cover - rete
    """GET verso uno dei portali, con limite di dimensione e qualche nuovo tentativo sugli errori 5xx."""
    if urllib.parse.urlsplit(url).netloc not in HOST_AMMESSI or not url.startswith("https://"):
        raise ErrorePortale(f"indirizzo non ammesso: {url}")
    req = urllib.request.Request(url, headers={"User-Agent": user_agent()})
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(req, timeout=120) as res:
                data = res.read(LIMITE_BYTE + 1)
                if len(data) > LIMITE_BYTE:
                    raise ErrorePortale(f"{url}: più di {LIMITE_BYTE // 2**20} MB")
                return data
        except urllib.error.HTTPError as exc:
            if exc.code < 500 or attempt == attempts - 1:
                raise ErrorePortale(f"{url}: HTTP {exc.code}") from exc
        except urllib.error.URLError as exc:
            if attempt == attempts - 1:
                raise ErrorePortale(f"{url}: {exc.reason}") from exc
        time.sleep(5 * (attempt + 1))
    raise ErrorePortale(f"{url}: non raggiungibile")


def _testo(el) -> str:
    return re.sub(r"\s+", " ", el.text_content() if el is not None else "").strip()


# il tipo proposto è solo un punto di partenza: si corregge nella scheda della fonte
EPISTOLARE = re.compile(r"\b(epistol\w*|briefe|lettere|dictamina|registrum epistolarum)\b", re.I)


# ------------------------------------------------------------------------------------------- Textor
class Textor:
    nome = "textor"
    base = TEXTOR_BASE

    def url_tei(self, codice: str) -> str:
        return f"{self.base}sito.php?{urllib.parse.urlencode({'e': codice, 'data': 'tei'})}"

    def catalogo(self, fetch: Fetch) -> list[VoceCatalogo]:
        """Le edizioni della biblioteca (`/textor/biblioteca`, dal rinnovo del sito di dicembre 2026) o, se manca,
        della pagina principale: ogni scheda `div.ed-body` con titolo, autore, genere, curatori e dati."""
        for url in (f"{self.base}biblioteca", self.base):
            try:
                voci = self._schede(fetch(url))
            except ErrorePortale:
                continue
            if voci:
                return voci
        raise ErrorePortale("Textor: nessuna edizione riconosciuta nella biblioteca né nella pagina principale")

    @staticmethod
    def _tipo(titolo: str, codice: str, genere: str) -> str:
        if "fonti documentarie" in genere:
            return "documentaria"
        if "epistolografia" in genere or EPISTOLARE.search(f"{titolo} {codice.replace('-', ' ')}"):
            return "epistolare"
        return "narrativa"

    def _schede(self, pagina: bytes) -> list[VoceCatalogo]:
        doc = lhtml.fromstring(pagina)
        voci = []
        for body in doc.xpath('//div[contains(concat(" ", normalize-space(@class), " "), " ed-body ")]'):
            a = body.xpath(".//h3/a[@href]")
            if not a:
                continue
            m = re.fullmatch(r"/textor/([a-z0-9][a-z0-9-]*)/?", a[0].get("href"))
            if not m:
                continue
            codice = m.group(1)
            meta = body.xpath('.//p[contains(@class, "ed-meta")]')
            meta_txt = _testo(meta[0]) if meta else ""
            doi = body.xpath('.//p[contains(@class, "ed-meta")]//a[contains(@href, "doi.org/")]/@href')
            parti = [p.strip() for p in meta_txt.split("·")]
            curatori = _testo(next(iter(body.xpath('.//p[contains(@class, "ed-ed")]')), None))
            genere = _testo(next(iter(body.xpath('.//p[contains(@class, "ed-genre")]')), None)).lower()
            autore_el = next(iter(body.xpath('.//p[contains(@class, "ed-author")]')), None)
            autore = re.sub(r"\s+", " ", autore_el.text or "").strip() if autore_el is not None else ""
            titolo = _testo(a[0])
            if autore and autore.lower() not in titolo.lower():
                titolo = f"{autore}, {titolo}"
            voci.append(VoceCatalogo(
                portale=self.nome, codice=codice, titolo=titolo, url=f"{self.base}{codice}",
                gruppo="Edizioni", curatori=re.sub(r"^a cura di\s+", "", curatori),
                periodo=next((p for p in parti if p.startswith("sec.")), ""),
                consistenza=next((p for p in parti if re.search(r"\btest[oi]\b", p)), ""),
                doi=doi[0].split("doi.org/", 1)[1] if doi else "",
                note=_testo(next(iter(body.xpath('.//p[contains(@class, "ed-sub")]')), None)),
                tipo=self._tipo(_testo(a[0]), codice, genere)))
        return voci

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

