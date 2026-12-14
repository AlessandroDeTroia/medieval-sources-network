"""Validità dei file di una fonte rispetto allo schema che la fonte stessa dichiara (REQ-VAL-11).

Un file TEI dichiara i suoi schemi con l'istruzione ``<?xml-model href="…" schematypens="…"?>``
(W3C, «Associating Schemas with XML documents», 2012): RELAX NG per la grammatica, Schematron per
le regole aggiuntive. Qui si controlla ogni file della versione conservata (un XML, ogni XML di un
archivio zip o di una cartella) contro ciò che dichiara, e niente di più: la validità rispetto allo
schema non dice che due codifiche TEI siano interoperabili (Bauman 2011, doi:10.4242/BalisageVol7.Bauman01;
Cummings 2019, doi:10.1093/llc/fqy071), dice solo che il file rispetta le regole che il suo autore si è dato.

Che cosa vale come risultato:

- uno schema che non si può leggere o eseguire (rete assente, Schematron in XSLT 2) è «non verificabile»
  e lo si dice: non conta né come valido né come non valido;
- uno schema dichiarato con un percorso relativo che il pacchetto non contiene si cerca nella tavola
  ``config/schemi.json`` (per esempio ``tei_all.rng`` → la versione pubblicata dal TEI); il sostituto si
  dichiara, perché la versione esatta che la fonte usava non è nota;
- la conformità è la quota di file validi rispetto a tutti gli schemi verificabili che dichiarano;
  senza schemi dichiarati o verificabili vale None e non incide sull'esito.

Gli schemi scaricati si conservano (con impronta e data) nella cartella indicata, così i ricontrolli
non dipendono dalla rete e si sa contro quale testo dello schema si è validato.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import hashlib
import json
import posixpath
import time
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Callable, Iterator

from lxml import etree, isoschematron

NS_RELAXNG = "http://relaxng.org/ns/structure/1.0"
NS_SCHEMATRON = "http://purl.oclc.org/dsdl/schematron"
NS_SCHEMATRON_OLD = "http://www.ascc.net/xml/schematron"
NS_XSD = "http://www.w3.org/2001/XMLSchema"

ERRORI_PER_FILE = 5
ERRORI_MAX = 50
FILE_MAX = 200

TAVOLA = Path(__file__).parent / "config" / "schemi.json"


@dataclass
class Dichiarazione:
    href: str
    tipo: str               # relaxng | schematron | xsd | sconosciuto


def _tipo(pseudo: dict) -> str:
    ns = (pseudo.get("schematypens") or "").strip()
    href = (pseudo.get("href") or "").lower()
    if ns == NS_RELAXNG or (not ns and href.endswith(".rng")):
        return "relaxng"
    if ns in (NS_SCHEMATRON, NS_SCHEMATRON_OLD) or (not ns and href.endswith((".sch", ".isosch"))):
        return "schematron"
    if ns == NS_XSD or (not ns and href.endswith(".xsd")):
        return "xsd"
    return "sconosciuto"


def dichiarati(doc: etree._ElementTree) -> list[Dichiarazione]:
    """Gli schemi associati con ``<?xml-model?>`` prima dell'elemento radice."""
    out = []
    for pi in doc.getroot().itersiblings(preceding=True):
        if isinstance(pi, etree._ProcessingInstruction) and pi.target == "xml-model" and pi.get("href"):
            out.append(Dichiarazione(pi.get("href").strip(), _tipo(dict(pi.attrib))))
    return list(reversed(out))


def file_xml(percorso: Path) -> Iterator[tuple[str, bytes, Callable[[str], bytes | None]]]:
    """Ogni file XML della versione conservata: nome, contenuto e un lettore per i percorsi relativi."""
    percorso = Path(percorso)
    if percorso.is_dir():
        radice = percorso.resolve()
        for f in sorted(percorso.rglob("*.xml")):
            nome = f.relative_to(percorso).as_posix()

            def leggi(rel, base=f.parent):
                p = (base / rel).resolve()
                return p.read_bytes() if p.is_relative_to(radice) and p.is_file() else None
            yield nome, f.read_bytes(), leggi
    elif zipfile.is_zipfile(percorso):
        with zipfile.ZipFile(percorso) as z:
            nomi = set(z.namelist())
            for nome in sorted(n for n in nomi if n.lower().endswith(".xml") and not n.startswith("__MACOSX/")):
                def leggi(rel, base=posixpath.dirname(nome)):
                    p = posixpath.normpath(posixpath.join(base, rel))
                    return z.read(p) if p in nomi else None
                yield nome, z.read(nome), leggi
    else:
        def leggi(rel, base=percorso.parent):
            p = base / rel
            return p.read_bytes() if p.is_file() else None
        yield percorso.name, percorso.read_bytes(), leggi


def scarica(url: str, timeout: int = 60, tentativi: int = 3, attesa: float = 2.0) -> bytes:
    """Scarica uno schema; una connessione interrotta si ritenta (fino a ``tentativi`` volte)."""
    req = urllib.request.Request(url, headers={"User-Agent": "MedievalSourcesNetwork/1 (validazione schemi)"})
    for n in range(1, tentativi + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:   # noqa: S310 – solo http(s), controllato prima
                return r.read()
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            if n == tentativi:
                raise
            time.sleep(attesa * n)
    raise AssertionError("non raggiunto")   # pragma: no cover


@dataclass
class Schemi:
    """Recupera e compila gli schemi, con una copia conservata per ognuno."""
    cartella: Path | None = None
    scaricatore: Callable[[str], bytes] | None = None      # None: ``scarica`` di questo modulo
    tavola: dict = field(default_factory=lambda: json.loads(TAVOLA.read_text(encoding="utf-8"))
                         if TAVOLA.exists() else {})
    _compilati: dict = field(default_factory=dict)
    _info: dict = field(default_factory=dict)

    def _remoto(self, url: str) -> bytes:
        if not url.startswith(("http://", "https://")):
            raise ValueError(f"indirizzo non ammesso: {url}")
        chiave = hashlib.sha256(url.encode()).hexdigest()[:24]
        if self.cartella:
            copia = Path(self.cartella) / f"{chiave}.schema"
            nota = Path(self.cartella) / f"{chiave}.json"
            if copia.exists():
                return copia.read_bytes()
        dati = (self.scaricatore or scarica)(url)
        if self.cartella:
            Path(self.cartella).mkdir(parents=True, exist_ok=True)
            copia.write_bytes(dati)
            nota.write_text(json.dumps({"url": url, "scaricato_il": date.today().isoformat(),
                                        "sha256": hashlib.sha256(dati).hexdigest()}), encoding="utf-8")
        return dati

    def carica(self, d: Dichiarazione, leggi: Callable[[str], bytes | None]) -> tuple[bytes, dict]:
        """Il testo dello schema e da dove viene; solleva un'eccezione se non si trova."""
        if d.href.startswith(("http://", "https://")):
            return self._remoto(d.href), {"origine": d.href, "sostituto": False}
        dati = leggi(d.href)
        if dati is not None:
            return dati, {"origine": "pacchetto della fonte", "sostituto": False}
        nome = posixpath.basename(d.href)
        if nome in self.tavola:
            url = self.tavola[nome]["url"]
            return self._remoto(url), {"origine": url, "sostituto": True, "nota": self.tavola[nome].get("nota", "")}
        raise FileNotFoundError(f"lo schema «{d.href}» non è nel pacchetto e non ha un sostituto noto")

    def validatore(self, d: Dichiarazione, leggi):
        """Un oggetto con ``validate`` ed ``error_log``, più le informazioni sullo schema usato."""
        dati, info = self.carica(d, leggi)
        impronta = hashlib.sha256(dati).hexdigest()
        if impronta in self._compilati:
            return self._compilati[impronta], self._info[impronta]
        albero = etree.fromstring(dati, etree.XMLParser(resolve_entities=False, no_network=True)).getroottree()
        if d.tipo == "relaxng":
            v = etree.RelaxNG(albero)
        elif d.tipo == "xsd":
            v = etree.XMLSchema(albero)
        elif d.tipo == "schematron":
            legame = albero.getroot().get("queryBinding") or "xslt"
            if legame.lower() not in ("xslt", "xslt1", "xpath", "exslt"):
                raise NotImplementedError(
                    f"lo Schematron usa queryBinding «{legame}»: serve un processore XSLT 2 o 3, che il portale non ha")
            v = isoschematron.Schematron(albero, store_report=True)
        else:
            raise NotImplementedError("tipo di schema non riconosciuto")
        info = {**info, "sha256": impronta}
        self._compilati[impronta], self._info[impronta] = v, info
        return v, info


def _errori_schematron(v) -> list[tuple[int | None, str]]:
    rep = getattr(v, "validation_report", None)
    if rep is None:
        return []
    ns = {"svrl": "http://purl.oclc.org/dsdl/svrl"}
    return [(None, " ".join((x.findtext("svrl:text", namespaces=ns) or "").split()))
            for x in rep.xpath("//svrl:failed-assert|//svrl:successful-report[not(@role='nonfatal')]", namespaces=ns)]


def verifica(percorso: Path, schemi: Schemi | None = None) -> dict:
    """Controlla ogni file XML della versione contro gli schemi che dichiara."""
    schemi = schemi or Schemi()
    esito = {"file_controllati": 0, "file_validi": 0, "file_senza_schema": 0, "file_non_leggibili": 0,
             "schemi": {}, "errori": [], "file_non_validi": [], "conformita": None}
    for nome, dati, leggi in file_xml(percorso):
        try:
            doc = etree.fromstring(dati, etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=True)).getroottree()
        except etree.XMLSyntaxError as exc:
            esito["file_non_leggibili"] += 1
            esito["file_controllati"] += 1
            esito["file_non_validi"].append(nome)
            if len(esito["errori"]) < ERRORI_MAX:
                esito["errori"].append({"file": nome, "schema": "XML ben formato", "riga": exc.lineno, "messaggio": str(exc)[:300]})
            continue
        dich = dichiarati(doc)
        if not dich:
            esito["file_senza_schema"] += 1
            continue
        verificati, valido, errori_file = 0, True, []
        for d in dich:
            voce = esito["schemi"].setdefault(d.href, {"href": d.href, "tipo": d.tipo, "file": 0, "non_validi": 0})
            voce["file"] += 1
            if voce.get("stato") == "non verificabile":
                continue
            try:
                v, info = schemi.validatore(d, leggi)
            except Exception as exc:                     # rete, schema assente, processore mancante
                voce.update(stato="non verificabile", motivo=f"{exc}"[:300])
                continue
            voce.update(stato="verificato", **info)
            verificati += 1
            if not v.validate(doc):
                valido = False
                voce["non_validi"] += 1
                righe = ([(e.line, e.message) for e in v.error_log] if d.tipo != "schematron" else _errori_schematron(v))
                errori_file += [{"file": nome, "schema": d.href, "riga": r, "messaggio": m[:300]} for r, m in righe[:ERRORI_PER_FILE]]
        if not verificati:
            continue
        esito["file_controllati"] += 1
        if valido:
            esito["file_validi"] += 1
        else:
            if len(esito["file_non_validi"]) < FILE_MAX:
                esito["file_non_validi"].append(nome)
            esito["errori"] += errori_file[:max(0, ERRORI_MAX - len(esito["errori"]))]
    esito["schemi"] = list(esito["schemi"].values())
    if esito["file_controllati"]:
        esito["conformita"] = round(esito["file_validi"] / esito["file_controllati"], 4)
    return esito


def segnalazioni(esito: dict) -> list[dict]:
    """Le segnalazioni per la validazione: file non validi, schemi non verificabili o sostituiti."""
    out = []
    errori = {}
    for e in esito.get("errori", []):
        errori.setdefault(e["file"], []).append(e)
    for nome in esito.get("file_non_validi", []):
        es = errori.get(nome, [])
        out.append({"level": "edizione", "rule": "schema_non_valido", "target": f"file:{nome}",
                    "message": f"«{nome}» non è valido rispetto allo schema che dichiara"
                               + (f": {es[0]['messaggio']}" if es else ""),
                    "evidence": {"errori": es[:ERRORI_PER_FILE]}})
    for s in esito.get("schemi", []):
        if s.get("stato") == "non verificabile":
            out.append({"level": "edizione", "rule": "schema_non_verificabile", "target": f"schema:{s['href']}",
                        "message": f"Lo schema «{s['href']}» dichiarato da {s['file']} file non si è potuto verificare: {s.get('motivo', '')}",
                        "evidence": {"schema": s}})
        elif s.get("sostituto"):
            out.append({"level": "edizione", "rule": "schema_sostituito", "target": f"schema:{s['href']}",
                        "message": f"Lo schema «{s['href']}» non è nel pacchetto: si è usato {s['origine']}",
                        "evidence": {"schema": s}})
    return out
