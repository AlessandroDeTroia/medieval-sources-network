"""Connettore per le edizioni TEI P5 di «Mezzogiorno medievale».

Il portale (https://mezzogiornomedievale.unina.it/download/) distribuisce ogni edizione come
archivio zip con un file TEI per documento, più gli authority file ``luoghi.xml`` (luoghi
allineati a Wikidata, GeoNames e Pleiades, con coordinate) e ``persone.xml`` in standOff.
Il connettore legge un archivio zip, una cartella di file TEI o un singolo file e traduce
tutto nel modello comune seguendo la mappatura dichiarativa in
``config/mezzogiorno-medievale.json``:

- provenienza delle menzioni dalle categorie ``prov-*`` di ``@ana``, responsabile da ``@resp``
  (risolto nei ``respStmt`` del documento) e certezza da ``@cert`` (TEI P5, cap. 21);
- persone dalle ``persName`` con ``@key``: la chiave è lessicale (nome di battesimo ricavato dal
  corpus, «senza identificazione» secondo la stessa fonte), quindi l'identità di una persona vale
  per impostazione solo dentro il documento (record linkage nominale prudente: Winchester 1970;
  Bradley e Short 2005 sul modello a factoid);
- persone e luoghi con ``@ref`` diretto a Wikidata, identificati a mano dai curatori (edizioni sullo «Studium»):
  una voce per identificativo, comune a tutte le edizioni, con il nome dato dal curatore in ``@key``; se
  l'identificativo è già in ``persone.xml`` o in ``luoghi.xml`` vale quella voce;
- luoghi dalle ``placeName`` con ``@ref`` verso ``luoghi.xml``: etichetta, forme attestate,
  Wikidata, GeoNames, Pleiades e coordinate; un luogo dell'authority file è lo stesso in tutte le
  edizioni del portale (Grossner, Janowicz e Keßler 2016; Simon et al. 2016, Pelagios);
- data del documento come intervallo notBefore/notAfter con precisione e certezza
  (``rfm.dates``), clausola di datazione (``seg[@type='datatio']`` e nota «clausola»);
- tipologia (charta, notitia, tenor, regestum…: Brunner 1880; Pratesi 1979) e tradizione
  (registro originario e perduto, testimoni, manoscritti: Bresslau 1912-1931; Pratesi 1979).

La fonte non viene mai modificata: ogni menzione conserva la forma e la posizione nel segmento;
i problemi di marcatura diventano segnalazioni (``Corpus.issues``) che la validazione trasforma in
anomalie con la decisione predefinita della politica.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
AGPL-3.0-or-later.
"""
from __future__ import annotations

import collections
import contextlib
import hashlib
import json
import os
import re
import unicodedata
import urllib.parse
import zipfile
from datetime import date
from pathlib import Path

from lxml import etree

from rfm import abbinamento, attribuzione, relazioni_fonte
from rfm import datazione_fonte as dz_fonte
from rfm.dates import (STILI_INDIZIONE, anni_di_regno, anno_di_regno_citato, anno_di_regno_in_testo, deduci_data, indiction_in_text,
                        indictions_in, interval)
from rfm.model import Corpus, Entity, Mention, Segment

XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
WS = re.compile(r"\s+")
ENV_AUTHORITY = "MSN_MEZZOGIORNO_AUTORITA"

# Parser prudente: niente entità esterne né accesso alla rete (file scaricati = dati non fidati)
PARSER = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False, remove_blank_text=False)


def _local(el) -> str:
    return etree.QName(el).localname


def _norm(s: str) -> str:
    """Forma di confronto: minuscole, senza diacritici, parentesi e punteggiatura."""
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    return WS.sub(" ", re.sub(r"[\[\]().,;:«»'’\"]", "", s)).strip().lower()


# Varianti grafiche del latino medievale che non distinguono parole diverse (h muta, y/i, j/i, v/u,
# ae/oe/e, ph/f, consonanti doppie): Stotz 1996-2004, vol. 3 (Lautlehre)
_ORTHO = [("ae", "e"), ("oe", "e"), ("ph", "f"), ("y", "i"), ("j", "i"), ("v", "u"), ("h", "")]


def _ortho(s: str) -> str:
    """Forma di confronto per il latino medievale: _norm più le varianti grafiche e le doppie ridotte."""
    s = _norm(s)
    for a, b in _ORTHO:
        s = s.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", s)


def _canonical_wikidata(uri: str, template: str) -> str:
    m = re.search(r"(Q\d+)$", uri.strip())
    return template.format(qid=m.group(1)) if m else uri.strip()


def _di_wikidata(uri: str) -> bool:
    """Vero se l'indirizzo è di Wikidata: conta l'host, non un «wikidata.org» scritto altrove nell'indirizzo."""
    try:
        host = urllib.parse.urlsplit(uri.strip()).hostname or ""
    except ValueError:                              # indirizzo malformato nella fonte
        return False
    return host == "wikidata.org" or host.endswith(".wikidata.org")


def _canonical_geonames(uri: str, template: str) -> str:
    m = re.search(r"geonames\.org/(\d+)", uri)
    return template.format(id=m.group(1)) if m else uri.strip()



@contextlib.contextmanager
def usa_autorita(cartella):
    """Durante il blocco gli authority file si cercano prima in `cartella` (None: nessun cambiamento).

    Serve quando luoghi.xml e persone.xml arrivano con l'edizione (scaricamento dal portale, dati di
    prova) e devono prevalere su quelli configurati per l'installazione. Il valore si appoggia alla
    variabile d'ambiente letta dalla fabbrica del connettore: vale per il processo, non per il thread.
    """
    if cartella is None:
        yield
        return
    prima = os.environ.get(ENV_AUTHORITY)
    os.environ[ENV_AUTHORITY] = str(cartella)
    try:
        yield
    finally:
        if prima is None:
            os.environ.pop(ENV_AUTHORITY, None)
        else:
            os.environ[ENV_AUTHORITY] = prima

class _Buffer:
    """Testo di un segmento con gli spazi normalizzati come nel connettore Textor."""

    def __init__(self):
        self.s = ""

    def add(self, text: str | None) -> None:
        if not text:
            return
        t = WS.sub(" ", text)
        if t.startswith(" ") and (not self.s or self.s.endswith(" ")):
            t = t[1:]
        self.s += t


class MezzogiornoConnector:
    name = "mezzogiorno-medievale"

    def __init__(self, config_path: str | Path, authority_dir: str | Path | None = None):
        self.cfg = json.loads(Path(config_path).read_text(encoding="utf-8"))
        self.ns = self.cfg["namespaces"]
        self.authority_dir = Path(authority_dir) if authority_dir else None
        pl = self.cfg["places"]
        self.place_ref = re.compile(pl["ref"])
        self.person_ref = re.compile(self.cfg["persons"]["authority_ref"])
        self.wikidata_ref = re.compile(self.cfg["curated_refs"]["wikidata"])
        self.placeholder = re.compile(pl["placeholder_uri"])
        self.year_range = re.compile(self.cfg["edition"]["year_range"])
        self.opzioni: dict = {}

    def configura(self, opzioni: dict) -> None:
        """Opzioni scelte nel pannello «Moduli» (REQ-UI-30, ``rfm.plugins``): identità delle persone, identificazione
        dei nomi di una parola, finestra del contesto, forme del controllo dei luoghi."""
        self.opzioni = dict(opzioni)
        pe = self.cfg["persons"]
        if "persone_nomi_pieni" in opzioni:
            pe["identity"] = "qualified_name" if opzioni["persone_nomi_pieni"] == "edizione" else "document_key"
        if "persone_nomi_nudi" in opzioni:
            pe["bare_names"] = "mention" if opzioni["persone_nomi_nudi"] == "menzione" else "document_key"
        ic = pe.get("identification")
        if ic is not None:
            if "identifica_nomi_singoli" in opzioni:
                ic["single_names"] = bool(opzioni["identifica_nomi_singoli"])
            if "finestra_contesto" in opzioni:
                ic["window"] = int(opzioni["finestra_contesto"])
        if "luoghi_controllo_forme" in opzioni:
            self.cfg["places"]["type_check_forms"] = opzioni["luoghi_controllo_forme"]

    # ------------------------------------------------------------------ input
    def authority_names(self) -> set[str]:
        return {self.cfg["places"]["authority"], self.cfg["persons"]["authority"]}

    def members(self, path: Path) -> list[tuple[str, bytes]]:
        """File TEI dell'edizione: archivio zip, cartella o file singolo, in ordine di nome."""
        skip = self.authority_names()
        if path.is_dir():
            files = sorted(p for p in path.rglob("*.xml") if p.name not in skip)
            return [(p.relative_to(path).as_posix(), p.read_bytes()) for p in files]
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as z:
                names = sorted(n for n in z.namelist()
                               if n.endswith(".xml") and Path(n).name not in skip and not n.startswith("__MACOSX"))
                return [(n, z.read(n)) for n in names]
        return [(path.name, path.read_bytes())]

    @staticmethod
    def fingerprint(path: Path, members: list[tuple[str, bytes]]) -> str:
        """Impronta SHA-256: del file così come distribuito, o dell'elenco ordinato dei file di una cartella."""
        if path.is_file():
            return hashlib.sha256(path.read_bytes()).hexdigest()
        h = hashlib.sha256()
        for name, data in members:
            h.update(f"{name}\0{hashlib.sha256(data).hexdigest()}\n".encode())
        return h.hexdigest()

    @staticmethod
    def companion_dir(path: Path) -> Path:
        """Cartella degli authority file conservati con un originale: <originale>-autorita accanto a esso."""
        return path.parent / f"{path.name}-autorita"

    def find_authority(self, path: Path, filename: str) -> Path | None:
        """Authority file: prima la copia conservata con l'originale (riproducibile), poi la cartella indicata,
        la variabile d'ambiente e infine accanto alla fonte (come il @ref ../luoghi.xml)."""
        dirs = [self.companion_dir(path), self.authority_dir,
                Path(os.environ[ENV_AUTHORITY]) if os.environ.get(ENV_AUTHORITY) else None]
        base = path if path.is_dir() else path.parent
        dirs += [base, base.parent]
        for d in dirs:
            if d and (d / filename).is_file():
                return d / filename
        return None

    def authority_used(self, path: Path) -> list[Path]:
        """Gli authority file che l'importazione di ``path`` userebbe: si conservano con l'originale."""
        found = [self.find_authority(path, self.cfg[k]["authority"]) for k in ("places", "persons")]
        return [f for f in found if f]

    # ------------------------------------------------------------- authority
    def _xp(self, el, q):
        return el.xpath(q, namespaces=self.ns)

    def load_places(self, file: Path | None) -> tuple[dict[str, dict], dict]:
        if not file:
            return {}, {"file": None}
        pl = self.cfg["places"]
        root = etree.parse(str(file), PARSER).getroot()
        out: dict[str, dict] = {}
        placeholders = 0
        for item in self._xp(root, pl["items"]):
            xid = item.get(XML_ID)
            ids, ids_cert, coords = [], {}, None
            for scheme, q in pl["idno"].items():
                for idno in self._xp(item, q):
                    v = (idno.text or "").strip()
                    if not v:
                        continue
                    if self.placeholder.search(v):
                        placeholders += 1
                        continue
                    if scheme == "wikidata":
                        v = _canonical_wikidata(v, pl["wikidata_canonical"])
                    elif scheme == "geonames":
                        v = _canonical_geonames(v, pl["geonames_canonical"])
                    ids.append(v)
                    if c := attribuzione.certezza(idno.get("cert")):
                        ids_cert[v] = c
            geo = self._xp(item, pl["geo"]).split()
            if len(geo) == 2:
                try:
                    lat, lon = float(geo[0]), float(geo[1])
                    if -90 <= lat <= 90 and -180 <= lon <= 180:
                        coords = (lat, lon)
                except ValueError:
                    pass
            label = self._xp(item, pl["label"]).strip() or xid
            forms = [WS.sub(" ", "".join(f.itertext())).strip() for f in self._xp(item, pl["forms"])]
            out[xid] = {"label": label, "forms": [f for f in forms if f], "ids": ids, "ids_cert": ids_cert, "coords": coords,
                        "geo_text": " ".join(geo) if geo else ""}
        info = {"file": file.name, "sha256": hashlib.sha256(file.read_bytes()).hexdigest(), "voci": len(out),
                "uri_segnaposto": placeholders, "identificativi_con_cert": sum(len(p["ids_cert"]) for p in out.values())}
        return out, info

    def load_persons(self, file: Path | None) -> tuple[dict[str, dict], dict]:
        if not file:
            return {}, {"file": None}
        pc = self.cfg["persons"]
        root = etree.parse(str(file), PARSER).getroot()
        out = {}
        for item in self._xp(root, pc["authority_items"]):
            ids, ids_cert = [], {}
            for idno in self._xp(item, "tei:idno"):
                v = (idno.text or "").strip()
                if not v or self.placeholder.search(v):
                    continue
                if _di_wikidata(v):
                    v = _canonical_wikidata(v, self.cfg["places"]["wikidata_canonical"])
                ids.append(v)
                if c := attribuzione.certezza(idno.get("cert")):
                    ids_cert[v] = c
            nomi = [re.sub(r"\s+", " ", "".join(n.itertext())).strip() for n in self._xp(item, "tei:persName")]
            nota = " ".join("".join(n.itertext()) for n in self._xp(item, "tei:note"))
            anni = None
            ym = re.search(pc["identification"]["years"], nota) if pc.get("identification") else None
            if ym:
                a, b = int(ym.group(1)), int(ym.group(2)) if ym.group(2) else None
                anni = [None, a] if re.search(r"\(m\.", nota) else [a, b or a]
            out[item.get(XML_ID)] = {"label": self._xp(item, pc["authority_label"]).strip() or item.get(XML_ID),
                                     "ids": ids, "ids_cert": ids_cert, "nomi": [n for n in nomi if n], "anni": anni}
        info = {"file": file.name, "sha256": hashlib.sha256(file.read_bytes()).hexdigest(), "voci": len(out)}
        return out, info

    # ------------------------------------------------- collegamenti dei curatori
    def curated_wikidata(self, el) -> str | None:
        """URI canonico di Wikidata se l'elemento ha un @ref diretto a Wikidata, messo a mano dal curatore."""
        m = self.wikidata_ref.match((el.get("ref") or "").strip())
        return self.cfg["places"]["wikidata_canonical"].format(qid=m.group(1)) if m else None

    @staticmethod
    def _voce_con_id(authority: dict[str, dict], uri: str) -> str | None:
        """La voce dell'authority file con quell'identificativo, se è una sola (alcuni QID sono condivisi)."""
        voci = [k for k, v in authority.items() if uri in v["ids"]]
        return voci[0] if len(voci) == 1 else None

    def _curated_entity(self, corpus, el, kind: str, uri: str, surface: str, source_id: str) -> str:
        """Voce identificata dal curatore: una per identificativo, la stessa in tutte le edizioni del portale."""
        eid = f"mm-wikidata#{kind}/{uri.rsplit('/', 1)[-1]}"
        if eid not in corpus.entities:
            nome = WS.sub(" ", el.get("key") or "").strip()
            corpus.entities[eid] = Entity(eid, kind, nome or surface, source_id, [uri],
                                          {"authority": "wikidata", "identita": "collegamento del curatore", "forme": []})
        self._add_form(corpus.entities[eid], surface)
        return eid

    # ----------------------------------------------------- provenienza e certezza
    def _inherited(self, el, attr: str, inherit: bool) -> str | None:
        if el.get(attr):
            return el.get(attr)
        if inherit:
            for a in el.iterancestors():
                if isinstance(a.tag, str) and a.get(attr):
                    return a.get(attr)
        return None

    def provenance(self, el) -> tuple[str, list[str]]:
        spec = self.cfg["provenance"]
        raw = self._inherited(el, spec["attribute"], spec["inherit"]) or ""
        tokens = [t.lstrip("#") for t in raw.split() if t.lstrip("#").startswith("prov-")]
        for p in spec["precedence"]:
            if p in tokens:
                return p, tokens
        return spec["default"], tokens

    def responsible(self, el, resp_names: dict[str, str]) -> str:
        spec = self.cfg["resp"]
        raw = self._inherited(el, spec["attribute"], spec["inherit"])
        if not raw:
            return spec["default"]
        names = [resp_names.get(t.lstrip("#"), t) for t in raw.split()]
        return " / ".join(names)[:200]

    def certainty(self, el, provenance: str) -> str:
        spec = self.cfg["cert"]
        return (attribuzione.certezza(el.get(spec["attribute"]))
                or spec["default_by_provenance"].get(provenance, spec["default"]))

    # ------------------------------------------------------------------ testo
    def _walk(self, el, buf: _Buffer, spans: list[dict], skip: set[str], mspec: dict) -> None:
        buf.add(el.text)
        for child in el:
            if not isinstance(child.tag, str):          # commenti e istruzioni di elaborazione
                buf.add(child.tail)
                continue
            name = _local(child)
            if name not in skip:
                before = len(buf.s)
                self._walk(child, buf, spans, skip, mspec)
                if name in mspec:
                    raw = buf.s[before:]
                    start = before + (len(raw) - len(raw.lstrip()))
                    end = before + len(raw.rstrip())
                    if end > start:
                        spans.append({"el": child, "kind": mspec[name]["kind"], "start": start, "end": end,
                                      "surface": buf.s[start:end]})
            buf.add(child.tail)

    def _segment_elements(self, container) -> list:
        found = self._xp(container, self.cfg["document"]["segments"])
        chosen = set(found)
        skip = set(self.cfg["skip_elements"])
        out = []
        for el in found:
            anc = [a for a in el.iterancestors() if a is not container]
            if any(a in chosen for a in anc) or any(isinstance(a.tag, str) and _local(a) in skip for a in anc):
                continue
            out.append(el)
        return out

    # ------------------------------------------------------------- documento
    @staticmethod
    def _text(el) -> str:
        return WS.sub(" ", "".join(el.itertext())).strip() if el is not None else ""

    def _tradition(self, root) -> dict:
        t = self.cfg["tradition"]
        first = lambda q: (self._xp(root, q) or [None])[0]
        lost = first(t["lost_register"])
        orig = first(t["original_register"])
        mss = []
        for ms in self._xp(root, t["manuscripts"]):
            mss.append({"tipo": ms.get("type") or "",
                        "segnatura": self._text((self._xp(ms, ".//tei:msIdentifier/tei:idno") or [None])[0]),
                        "luogo": self._text((self._xp(ms, ".//tei:settlement") or [None])[0]),
                        "deposito": self._text((self._xp(ms, ".//tei:repository") or [None])[0])})
        return {
            "registro_originario": self._text(orig),
            "registro_perduto": self._text(lost) or ((lost.get("subtype") or "") if lost is not None else ""),
            "testimoni": [{"testo": self._text(b), "forma": b.get("subtype") or ""} for b in self._xp(root, t["witnesses"])],
            "manoscritti": mss,
            "risoluzione": [self._text(b) for b in self._xp(root, t["resolution"])],
            "archivio": [self._text(i) for i in self._xp(root, t["archive"])],
            "note": [self._text(n) for n in self._xp(root, t["notes"])],
        }

    def _controlla_anno_di_regno(self, dinfo, clause, div, corpus, regno, regno_senza_numero) -> None:
        """Anno di regno della clausola contro la data normalizzata, per i sovrani con un'epoca documentata."""
        cfg = self.cfg["date"].get("regnal_years")
        testo = clause.get("testo") or clause.get("nota") or ""
        n = anno_di_regno_in_testo(testo) if cfg else None
        if not n:
            if cfg and anno_di_regno_citato(testo):
                regno["senza_numero"] += 1           # «R. n. a.» senza il numero: perso nella trascrizione
                regno_senza_numero.append(div)
            return
        nb, na = dinfo["not_before"] or dinfo["not_after"], dinfo["not_after"] or dinfo["not_before"]
        sovrano = next((s for s in cfg["sovereigns"] if s["epoca"] <= nb and na <= s["fine"]), None)
        if sovrano is None:
            regno["senza_sovrano"] += 1
            return
        attesi = anni_di_regno(nb, na, sovrano["epoca"])
        if n in attesi:
            regno["concordi"] += 1
            return
        regno["discordanti"] += 1
        corpus.issues.append({
            "level": "dati estratti", "rule": "anno_di_regno_discordante", "target": div,
            "message": f"La clausola cita l'anno di regno {n} di {sovrano['nome']}, ma la data normalizzata "
                       f"{nb if nb == na else f'{nb} – {na}'} cade nell'anno {', '.join(map(str, sorted(attesi)))} "
                       f"(epoca {sovrano['epoca']})",
            "evidence": {"anno_testo": n, "anni_data": sorted(attesi), "sovrano": sovrano["persona"],
                         "epoca": sovrano["epoca"], "data": [nb, na], "clausola": testo,
                         "riferimento": sovrano["riferimento"]}})

    def _deduci_data(self, dinfo, clause, edition_meta, div, corpus, dedotte) -> None:
        """Data dedotta dalla clausola (giorno, mese, indizione) entro l'arco dell'edizione: un'inferenza del
        portale, con certezza media, distinta dalle date normalizzate dai curatori."""
        arco = (edition_meta or {}).get("arco_cronologico")
        testo = clause.get("testo") or clause.get("nota") or ""
        if not arco or not testo:
            return
        stile = self._indiction_style(edition_meta)
        d = deduci_data(testo, arco[0], arco[1], stile)
        if not d:
            return
        dc = self.cfg["date"]["deduce_from_clause"]
        dinfo.update(not_before=d["data"], not_after=d["data"], precisione="giorno", certezza=dc["cert"],
                     provenienza="prov-inference", resp=f"{dc['module']} v{dc['version']}",
                     dedotta={**d, "clausola": testo, "metodo": dc["method"]})
        dedotte.append({"documento": div, "data": d["data"], "clausola": testo[:200]})

    def _date(self, root, resp_names) -> tuple[dict, dict]:
        """Data della redazione come intervallo e clausola di datazione del testo."""
        d = self.cfg["date"]
        el = (self._xp(root, d["element"]) or [None])[0]
        info = {"testo": "", "precisione": None, "valido": True, "not_before": None, "not_after": None,
                "certezza": "", "provenienza": "", "resp": ""}
        if el is not None:
            info.update(interval(el.get("when"), el.get("notBefore"), el.get("notAfter"), el.get("from"), el.get("to")))
            prov, _ = self.provenance(el)
            info.update(testo=self._text(el), certezza=attribuzione.certezza(el.get("cert")) or "", provenienza=prov,
                        resp=self.responsible(el, resp_names),
                        valore={k: el.get(k) for k in ("when", "notBefore", "notAfter", "from", "to") if el.get(k)})
        seg = (self._xp(root, d["clause_seg"]) or [None])[0]
        note = (self._xp(root, d["clause_note"]) or [None])[0]
        clause = {}
        if seg is not None or note is not None:
            seg_date = (self._xp(seg, ".//tei:date") or [None])[0] if seg is not None else None
            clause = {"testo": self._text(seg), "nota": self._text(note),
                      "when": seg_date.get("when") if seg_date is not None else None}
            if seg_date is not None:
                clause["intervallo"] = interval(seg_date.get("when"), seg_date.get("notBefore"),
                                                seg_date.get("notAfter"), seg_date.get("from"), seg_date.get("to"))
        info["note"] = [self._text(n) for n in self._xp(root, d["dating_notes"])]
        return info, clause

    # --------------------------------------------------------------- lettura
    def load(self, path: str | Path, source_id: str) -> Corpus:
        path = Path(path)
        members = self.members(path)
        places, places_info = self.load_places(self.find_authority(path, self.cfg["places"]["authority"]))
        persons_auth, persons_info = self.load_persons(self.find_authority(path, self.cfg["persons"]["authority"]))
        persons_idx = self._indice_persone(persons_auth)
        esiti_ident: collections.Counter = collections.Counter()
        corpus = Corpus(source_id, {})
        min_len = self.cfg["places"]["min_form_length"]
        place_forms: dict[str, str] = {}
        check_forms = self.cfg["places"]["type_check_forms"]
        form_key = _ortho if self.cfg["places"].get("orthographic_normalization") else _norm
        for pid, p in places.items():
            for f in [p["label"], *(p["forms"] if check_forms == "all" else [])]:
                n = form_key(f)
                if len(n) >= min_len:
                    place_forms.setdefault(n, pid)

        stats = collections.Counter(menzioni_collegate_dal_curatore=0)
        prov_counter = collections.Counter()
        typologies = collections.Counter()
        precision = collections.Counter()
        dedotte: list[dict] = []
        regno: collections.Counter = collections.Counter()
        regno_senza_numero: list[str] = []
        local_refs, unresolved_refs, unknown_people_refs, undeclared = [], [], [], []
        cert_estranei, resp_rotti = [], []
        flagged: set[str] = set()
        identity = self.cfg["persons"]["identity"]
        mspec = self.cfg["mentions"]
        skip = set(self.cfg["skip_elements"])
        edition_meta: dict = {}
        changes: list[str] = []
        seg_index = m_index = 0
        marcate: list[relazioni_fonte.Marcata] = []

        for name, data in members:
            root = etree.fromstring(data, PARSER)
            stats["file"] += 1
            doc_id = self._xp(root, self.cfg["document"]["id"]) or Path(name).stem
            div = f"documento {doc_id}"
            resp_names = {r.get(XML_ID): self._text((self._xp(r, "tei:name") or [None])[0])
                          for r in self._xp(root, "//tei:titleStmt/tei:respStmt") if r.get(XML_ID)}
            marcate += relazioni_fonte.leggi(root, resp_names)
            if not edition_meta:
                edition_meta = self._edition_meta(root)
            changes += [str(c) for c in self._xp(root, self.cfg["edition"]["changes"])]

            # tipologia
            ty = self.cfg["typology"]
            term = self._xp(root, ty["term"]).strip()
            sub = self._xp(root, ty["div_subtype"]).strip()
            doc_type = term or sub
            typologies[doc_type or "non dichiarata"] += 1
            if term and sub and term != sub:
                corpus.issues.append({"level": "edizione", "rule": "tipologia_discordante", "target": div,
                                      "message": f"Tipologia «{term}» nell'intestazione, «{sub}» nella divisione del testo",
                                      "evidence": {"termine": term, "sottotipo": sub}})

            # data, clausola, luogo di redazione
            dinfo, clause = self._date(root, resp_names)
            if not (dinfo["not_before"] or dinfo["not_after"]) and clause and self.cfg["date"].get("deduce_from_clause"):
                self._deduci_data(dinfo, clause, edition_meta, div, corpus, dedotte)
            precision[dinfo["precisione"] or "assente"] += 1
            if not dinfo["valido"]:
                corpus.issues.append({"level": "dati estratti", "rule": "data_non_normalizzabile", "target": div,
                                      "message": f"Data «{dinfo['testo']}» non interpretabile: {dinfo.get('valore')}",
                                      "evidence": {"valore": dinfo.get("valore")}})
            ci = clause.get("intervallo")
            if ci and ci["not_before"] and dinfo["not_before"] and (
                    ci["not_before"] > dinfo["not_after"] or ci["not_after"] < dinfo["not_before"]):
                corpus.issues.append({"level": "dati estratti", "rule": "clausola_discordante", "target": div,
                                      "message": f"La clausola «{clause['testo']}» ({clause['when']}) non concorda con la data "
                                                 f"del documento ({dinfo['not_before']} – {dinfo['not_after']})",
                                      "evidence": {"clausola": clause["when"], "data": [dinfo["not_before"], dinfo["not_after"]]}})
            if dinfo["not_before"] and dinfo["precisione"] in ("giorno", "mese") and clause:
                stile = self._indiction_style(edition_meta)
                n = indiction_in_text(clause.get("testo") or clause.get("nota"))
                found = indictions_in(dinfo["not_before"], dinfo["not_after"], stile) if n else set()
                if n and n not in found:
                    corpus.issues.append({
                        "level": "dati estratti", "rule": "indizione_discordante", "target": div,
                        "message": f"La clausola cita l'indizione {n}, ma la data normalizzata "
                                   f"{dinfo['not_before'][:7] if dinfo['precisione'] == 'mese' else dinfo['not_before']} "
                                   f"cade nell'indizione {', '.join(map(str, sorted(found)))} (stile {stile})",
                        "evidence": {"indizione_testo": n, "indizioni_data": sorted(found), "stile": stile,
                                     "data": [dinfo["not_before"], dinfo["not_after"]],
                                     "clausola": clause.get("testo") or clause.get("nota")}})
            if (dinfo["not_before"] or dinfo["not_after"]) and clause:
                self._controlla_anno_di_regno(dinfo, clause, div, corpus, regno, regno_senza_numero)
            place_el = (self._xp(root, self.cfg["date"]["place"]) or [None])[0]
            place_eid = None
            if place_el is not None:
                place_eid = self._place_entity(corpus, place_el, doc_id, div, places, source_id,
                                               local_refs, unresolved_refs, mention=False)

            corpus.documents[div] = {
                "xml_id": doc_id, "file": name, "sha256": hashlib.sha256(data).hexdigest(),
                "title": self._xp(root, self.cfg["document"]["title"]).strip(),
                "doc_type": doc_type,
                "not_before": dinfo["not_before"], "not_after": dinfo["not_after"],
                "date_cert": dinfo["certezza"] if dinfo["not_before"] or dinfo["not_after"] else "",
                "attrs": {
                    "titolo_breve": self._xp(root, self.cfg["document"]["short_title"]).strip(),
                    "numero": self._xp(root, self.cfg["document"]["number"]).strip(),
                    "tipologia": {"termine": term, "sottotipo_divisione": sub,
                                  "descrizione": ty["vocabulary"].get(doc_type, "")},
                    "data": {k: v for k, v in dinfo.items() if k not in ("not_before", "not_after")},
                    "clausola": clause,
                    "luogo": place_eid,
                    "luogo_testo": self._text(place_el),
                    "tradizione": self._tradition(root),
                    "argomento": " ".join(self._text(a) for a in self._xp(root, self.cfg["document"]["argument"])),
                },
            }

            # testo e menzioni
            containers = self._xp(root, self.cfg["document"]["container"])
            if not containers:
                stats["documenti_senza_testo"] += 1
                continue
            mentions_in_doc: dict[str, int] = collections.Counter()
            for p_n, el in enumerate(self._segment_elements(containers[0]), start=1):
                buf, spans = _Buffer(), []
                self._walk(el, buf, spans, skip, mspec)
                text = buf.s.rstrip()
                if not text.strip():
                    continue
                seg = Segment(f"{source_id}#s{seg_index}", source_id, "paragraph", div, p_n, seg_index, text)
                corpus.segments.append(seg)
                seg_index += 1
                for s in sorted(spans, key=lambda x: (x["start"], -x["end"])):
                    el_m = s["el"]
                    prov, tokens = self.provenance(el_m)
                    prov_counter[prov] += 1
                    stats["menzioni"] += 1
                    stats["menzioni_collegate_dal_curatore"] += bool(self.curated_wikidata(el_m))
                    stats["menzioni_con_ana"] += bool(el_m.get("ana"))
                    if not el_m.get(self.cfg["provenance"]["attribute"]):
                        undeclared.append(doc_id)
                    stats["menzioni_con_resp"] += bool(el_m.get("resp"))
                    stats["menzioni_con_cert"] += attribuzione.certezza(el_m.get("cert")) is not None
                    if attribuzione.fuori_vocabolario(el_m.get("cert")):
                        cert_estranei.append(el_m.get("cert"))
                    resp_rotti += attribuzione.responsabile(el_m.get("resp") or "", resp_names)[1]
                    key = el_m.get("key")
                    if s["kind"] == "person":
                        stats["menzioni_persone"] += 1
                        w = self.cfg["persons"].get("identification", {}).get("window", 60)
                        contesto = text[max(0, s["start"] - w):s["end"] + w]
                        eid = self._person_entity(corpus, el_m, s["surface"], key, doc_id, div, identity, source_id,
                                                  persons_auth, mentions_in_doc, m_index, unknown_people_refs,
                                                  (contesto, dinfo, persons_idx, persons_auth, esiti_ident))
                        pid = place_forms.get(form_key(s["surface"]))
                        if pid and eid not in flagged and not (
                                self.person_ref.match(el_m.get("ref") or "") or self.curated_wikidata(el_m)):
                            flagged.add(eid)
                            corpus.issues.append({
                                "level": "edizione", "rule": "marcatura_tipo_sospetto", "target": eid,
                                "message": f"«{s['surface']}» è marcato come persona ma corrisponde al luogo "
                                           f"«{places[pid]['label']}» del gazetteer ({doc_id})",
                                "evidence": {"superficie": s["surface"], "chiave": key, "luogo": pid,
                                             "documento": doc_id}})
                    else:
                        stats["menzioni_luoghi"] += 1
                        eid = self._place_entity(corpus, el_m, doc_id, div, places, source_id,
                                                 local_refs, unresolved_refs, mention=True, surface=s["surface"])
                    corpus.mentions.append(Mention(
                        id=f"{source_id}#m{m_index}", entity_id=eid, segment_id=seg.id,
                        start=s["start"], end=s["end"], surface=s["surface"], provenance=prov,
                        resp=self.responsible(el_m, resp_names), cert=self.certainty(el_m, prov),
                        key=key, same_as=el_m.get("ref") if eid else None))
                    m_index += 1

        # segnalazioni aggregate per edizione
        if local_refs:
            corpus.issues.append({
                "level": "edizione", "rule": "riferimento_luogo_locale", "target": source_id,
                "message": f"{len(local_refs)} toponimi con @ref=\"#pl_…\" senza il file: risolti sul gazetteer {self.cfg['places']['authority']}",
                "evidence": {"menzioni": len(local_refs), "documenti": sorted(set(local_refs))[:50]}})
        if undeclared:
            corpus.issues.append({
                "level": "edizione", "rule": "provenienza_non_dichiarata", "target": source_id,
                "message": f"{len(undeclared)} menzioni senza @ana propria: provenienza ereditata dagli elementi che le contengono",
                "evidence": {"menzioni": len(undeclared), "documenti": sorted(set(undeclared))[:50]}})
        corpus.issues += attribuzione.anomalie(source_id, cert_estranei, resp_rotti)
        if places_info.get("uri_segnaposto"):
            corpus.issues.append({
                "level": "edizione", "rule": "uri_segnaposto", "target": self.cfg["places"]["authority"],
                "message": f"{places_info['uri_segnaposto']} identificativi del gazetteer su un dominio segnaposto (.example): non importati",
                "evidence": {"identificativi": places_info["uri_segnaposto"]}})
        if regno_senza_numero:
            corpus.issues.append({
                "level": "edizione", "rule": "anno_di_regno_senza_numero", "target": source_id,
                "message": f"{len(regno_senza_numero)} clausole citano l'anno di regno («R. n. a.») senza il numero: "
                           "il numero manca nella trascrizione e l'anno di regno non si può controllare",
                "evidence": {"documenti": regno_senza_numero[:50]}})
        if unknown_people_refs:
            corpus.issues.append({
                "level": "edizione", "rule": "riferimento_persona_sconosciuto", "target": source_id,
                "message": f"{len(unknown_people_refs)} persone con @ref verso voci assenti da {self.cfg['persons']['authority']}",
                "evidence": {"riferimenti": sorted(set(unknown_people_refs))[:50]}})

        last_change = max(changes) if changes else None
        sha = self.fingerprint(path, members)
        corpus.meta = {
            **edition_meta,
            "portal": "Mezzogiorno medievale",
            "version": f"conversione {last_change}" if last_change else None,
            "data_edizione": last_change,           # anche solo anno o mese
            "generated_on": last_change[:10] if last_change and len(last_change) >= 10 else None,
            "file": path.name, "sha256": sha, "imported_on": date.today().isoformat(),
            "connector": self.name, "documenti": len(members),
            "authority": {"luoghi": places_info, "persone": persons_info},
            "identita_persone": identity,
            "opzioni_connettore": self.opzioni,
            "statistiche": {
                **stats, "provenienza": dict(prov_counter), "tipologie": dict(typologies),
                "identificazione_persone": dict(esiti_ident),
                "anni_di_regno": dict(regno), "anni_di_regno_senza_numero": regno_senza_numero[:200],
                "precisione_date": dict(precision), "date_dedotte": len(dedotte),
                "date_dedotte_dettaglio": dedotte[:200], "riferimenti_locali": len(local_refs),
                "riferimenti_irrisolti": len(unresolved_refs),
                "chiavi_persone": len({e.attrs.get("chiave") for e in corpus.entities.values() if e.kind == "person"}),
            },
        }
        self._relazioni(corpus, path, marcate)
        # periodo coperto (REQ-ARR-30): ogni file è un documento, e le date nelle intestazioni sono le sue; per la
        # fonte valgono gli anni del volume dichiarati dall'edizione a stampa, poi le date dei documenti
        corpus.meta["datazione"] = dz_fonte.inferisci(
            documenti=corpus.documents, anni_edizione=edition_meta.get("arco_cronologico"),
            nota_edizione=f"anni del volume nell'edizione a stampa dichiarata nell'intestazione TEI "
                          f"(«{edition_meta.get('volume') or edition_meta.get('title') or ''}»)")
        return corpus

    def _indiction_style(self, edition_meta: dict) -> str:
        """Stile dell'indizione dichiarato dall'edizione (editorialDecl), altrimenti quello della mappatura."""
        text = " ".join(edition_meta.get("dating_style") or []).lower()
        for stile, words in self.cfg["date"]["indiction_styles"].items():
            if stile in STILI_INDIZIONE and any(w in text for w in words):
                return stile
        return self.cfg["date"]["indiction_default"]

    def _edition_meta(self, root) -> dict:
        e = self.cfg["edition"]
        title = self._xp(root, e["title"]).strip()
        volume = self._xp(root, e["volume"]).strip()
        bibl = WS.sub(" ", self._xp(root, e["edition_bibl"])).strip()
        m = self.year_range.search(volume) or self.year_range.search(bibl)
        style = [self._text(p) for p in self._xp(root, e["dating_style"])]
        if not title:                     # senza titolo della monografia: la citazione fino alla pagina del documento
            title = re.split(e["title_cut"], bibl)[0].strip()
        return {
            "title": (f"{title}, {volume}" if title and volume else title)[:300],
            "volume": volume[:300],
            "edition": bibl[:1000],
            "editor": self._xp(root, e["editor"]).strip(),
            "project_editor": self._xp(root, e["project_editor"]).strip(),
            "series": self._xp(root, e["series_title"]).strip(),
            "licence": self._xp(root, e["licence"]).strip() or None,
            "doi": self._xp(root, e["doi"]).strip() or None,
            "edition_statement": self._xp(root, e["edition_statement"]).strip(),
            "schemas": [re.search(r'href="([^"]+)"', pi.text or "").group(1)
                        for pi in root.getroottree().xpath(e["schemas"]) if 'href="' in (pi.text or "")],
            "dating_style": style,
            "arco_cronologico": [int(m.group(1)), int(m.group(2))] if m else None,
        }

    # -------------------------------------------------------------- entità
    def _person_entity(self, corpus, el, surface, key, doc_id, div, identity, source_id, persons_auth,
                       counter, m_index, unknown, identificazione=None) -> str:
        ref = el.get("ref") or ""
        m = self.person_ref.match(ref)
        pid = m.group(1) if m else None
        if pid and pid not in persons_auth:
            unknown.append(pid)
            pid = None
        uri = self.curated_wikidata(el)
        if uri:                                     # identificata a mano dal curatore: nessuna regola del portale
            pid = self._voce_con_id(persons_auth, uri)
            if pid is None:
                return self._curated_entity(corpus, el, "person", uri, surface, source_id)
        inferita = False
        if pid is None and identificazione:
            pid = self._identifica(surface, *identificazione)
            inferita = pid is not None
        if pid:
            eid = f"mm-persone#{pid}"
            if eid not in corpus.entities:
                a = persons_auth[pid]
                corpus.entities[eid] = Entity(eid, "person", a["label"], source_id, list(a["ids"]),
                                              {"authority": self.cfg["persons"]["authority"], "forme": []},
                                              dict(a["ids_cert"]))
            ent = corpus.entities[eid]
            if inferita:
                ic = self.cfg["persons"]["identification"]
                info = ent.attrs.setdefault("identificazione", {
                    "modulo": f"{ic['module']} v{ic['version']}", "cert": ic["cert"], "metodo": ic["method"],
                    "regola": ic["context_rules"].get(pid, {}).get("note", ""), "menzioni": 0, "documenti": []})
                info["menzioni"] += 1
                if doc_id not in info["documenti"]:
                    info["documenti"].append(doc_id)
            self._add_form(ent, surface)
            return eid
        if identity == "qualified_name":
            # nome pieno (cognome, origine, ordinale, o almeno un titolo): la stessa persona in tutta l'edizione;
            # nome nudo: come dice l'opzione, mai oltre il documento (Winchester 1970; Keats-Rohan 1999)
            n = abbinamento.analizza(surface)
            if n.nome and not n.generico and (n.aggiunte or n.titoli):
                chiave = "|".join([n.nome, *sorted(n.aggiunte)] if n.aggiunte else [n.nome, "titolo", *sorted(n.titoli)])
                eid = f"{source_id}#nome/{chiave}"
                if eid not in corpus.entities:
                    corpus.entities[eid] = Entity(eid, "person", surface, source_id, [], {
                        "chiave": key or "", "identita": "nome pieno", "nome_pieno": chiave, "documento": "", "forme": []})
                self._add_form(corpus.entities[eid], surface)
                return eid
            identity = self.cfg["persons"].get("bare_names", "document_key")
        slug = re.sub(r"\s+", "_", key.strip()) if key else None
        if identity == "corpus_key" and slug:
            eid = f"{source_id}#chiave/{slug}"
        elif identity == "document_key" and slug:
            eid = f"{source_id}#{doc_id}/{slug}"
        else:
            counter["persona"] += 1
            eid = f"{source_id}#{doc_id}/m{m_index}"
        if eid not in corpus.entities:
            corpus.entities[eid] = Entity(eid, "person", surface, source_id, [], {
                "chiave": key or "", "identita": identity if slug else "mention",
                "documento": doc_id if identity != "corpus_key" else "", "forme": []})
        self._add_form(corpus.entities[eid], surface)
        return eid

    def _indice_persone(self, persons_auth: dict) -> dict[str, set[str]]:
        """Forme di confronto → persone di persone.xml (nomi e forme attestate, con le desinenze latine)."""
        ic = self.cfg["persons"].get("identification")
        idx: dict[str, set[str]] = collections.defaultdict(set)
        if not ic:
            return idx
        for pid, a in persons_auth.items():
            for nome in a.get("nomi", []):
                f = _ortho(nome)
                idx[f].add(pid)
                if " " not in f:
                    for fine, desinenze in ic["inflections"].items():
                        if f.endswith(fine):
                            for d in desinenze:
                                idx[f[: -len(fine)] + d].add(pid)
        return idx

    def _identifica(self, surface, contesto, dinfo, idx, persons_auth, esiti) -> str | None:
        """La persona di persone.xml indicata da un nome non collegato, se le regole la individuano da sola."""
        ic = self.cfg["persons"].get("identification")
        f = _ortho(surface)
        pids = idx.get(f) if ic else None
        if not pids:
            return None
        if len(pids) > 1:
            esiti["ambigue"] += 1
            return None
        pid = next(iter(pids))
        regola = ic["context_rules"].get(pid)
        if " " not in f and (not regola or not ic.get("single_names", True)):
            esiti["nome_singolo_senza_regola"] += 1      # un nome di una parola vale solo con una regola di contesto
            return None
        if regola and (not re.search(regola["require"], contesto, re.I) or re.search(regola["exclude"], contesto, re.I)):
            esiti["escluse_dal_contesto"] += 1
            return None
        anni = persons_auth[pid].get("anni")
        if anni and (dinfo.get("not_before") or dinfo.get("not_after")):
            da = int((dinfo.get("not_before") or dinfo["not_after"])[:4])
            a = int((dinfo.get("not_after") or dinfo["not_before"])[:4])
            if (anni[0] and a < anni[0]) or (anni[1] and da > anni[1]):
                esiti["escluse_dalla_data"] += 1
                return None
        esiti["identificate"] += 1
        return pid

    @staticmethod
    def _add_form(entity, surface: str) -> None:
        forms = entity.attrs.setdefault("forme", [])
        if surface not in forms:
            forms.append(surface)

    def _place_entity(self, corpus, el, doc_id, div, places, source_id, local_refs, unresolved, mention=True,
                      surface: str | None = None) -> str | None:
        ref = (el.get("ref") or "").strip()
        surface = surface if surface is not None else self._text(el)
        if ref:
            uri = self.curated_wikidata(el)
            if uri:
                pid = self._voce_con_id(places, uri)
                if pid is None:
                    return self._curated_entity(corpus, el, "place", uri, surface, source_id)
            else:
                m = self.place_ref.match(ref)
                if not m or m.group(1) not in places:
                    unresolved.append(ref)
                    return None
                if ref.startswith("#"):
                    local_refs.append(doc_id)
                pid = m.group(1)
            eid = f"mm-luoghi#{pid}"
            if eid not in corpus.entities:
                p = places[pid]
                attrs = {"authority": self.cfg["places"]["authority"], "voce": pid, "forme": list(p["forms"])}
                if p["coords"]:
                    attrs["lat"], attrs["lon"] = p["coords"]
                elif p["geo_text"]:
                    corpus.issues.append({"level": "edizione", "rule": "coordinate_non_valide", "target": eid,
                                          "message": f"Coordinate non valide per «{p['label']}»: «{p['geo_text']}»",
                                          "evidence": {"geo": p["geo_text"]}})
                corpus.entities[eid] = Entity(eid, "place", p["label"], source_id, list(p["ids"]), attrs, dict(p["ids_cert"]))
            return eid
        if not mention:
            return None
        eid = f"{source_id}#{doc_id}/luogo/{_norm(surface).replace(' ', '_') or 'senza-nome'}"
        if eid not in corpus.entities:
            corpus.entities[eid] = Entity(eid, "place", surface, source_id, [],
                                          {"non_identificato": True, "documento": doc_id, "forme": [surface]})
            corpus.issues.append({"level": "edizione", "rule": "luogo_senza_riferimento", "target": eid,
                                  "message": f"Toponimo «{surface}» marcato senza @ref ({doc_id})",
                                  "evidence": {"superficie": surface, "documento": doc_id}})
        return eid

    # ------------------------------------------------------------- diagnosi
    def _relazioni(self, corpus: Corpus, path: Path, marcate: list) -> None:
        """Relazioni marcate nei documenti e in persone.xml (REQ-ARR-17), tra le voci degli indici e di Wikidata."""
        def scheda(ref: str) -> str | None:
            if m := self.wikidata_ref.match(ref):
                uri = self.cfg["places"]["wikidata_canonical"].format(qid=m.group(1))
                return next((e.id for e in corpus.entities.values() if uri in e.external_ids), None)
            voce = ref.rsplit("#", 1)[-1]
            return next((e for e in (f"mm-persone#{voce}", f"mm-luoghi#{voce}") if e in corpus.entities), None)

        spec = {"resp": self.cfg["resp"]["default"], "vocabolario": relazioni_fonte.Vocabolario()}
        relazioni_fonte.riporta(corpus, marcate, scheda, **spec)
        indice = self.find_authority(path, self.cfg["persons"]["authority"])
        if indice:
            root = etree.parse(str(indice), PARSER).getroot()
            relazioni_fonte.riporta(corpus, relazioni_fonte.leggi(root, attribuzione.responsabili(root)), scheda,
                                    indice=indice.name, **spec)

    def diagnose(self, corpus, path=None) -> list[dict]:
        """Profilo di copertura dell'edizione (REQ-CON-05) dai dati letti e dalle statistiche del connettore."""
        from rfm.diagnosis import ASSENTE, AUTOMATICO, PARZIALE, PRESENTE

        meta, st = corpus.meta, corpus.meta.get("statistiche", {})
        docs = list(corpus.documents.values())
        n = len(docs) or 1
        dated = sum(1 for d in docs if d["not_before"] or d["not_after"])
        clauses = sum(1 for d in docs if d["attrs"].get("clausola"))
        trad = sum(1 for d in docs if any(d["attrs"]["tradizione"].get(k) for k in ("testimoni", "manoscritti", "note")))
        persons = [e for e in corpus.entities.values() if e.kind == "person"]
        places = [e for e in corpus.entities.values() if e.kind == "place"]
        linked = [e for e in places if not e.attrs.get("non_identificato")]
        with_coords = sum(1 for e in linked if "lat" in e.attrs)
        with_wd = sum(1 for e in linked if any("wikidata.org" in x for x in e.external_ids))
        p_ext = sum(1 for e in persons if e.external_ids)
        men = st.get("menzioni", 0) or 1
        prov = st.get("provenienza", {})
        auth = meta.get("authority", {})

        def row(elemento, stato, dettaglio):
            return {"elemento": elemento, "stato": stato, "dettaglio": dettaglio}

        def pct(a, b):
            return f"{round(a * 100 / b) if b else 0}%"

        return [
            row("Segmentazione", PRESENTE,
                f"{len(docs)} documenti (un file TEI ciascuno), {len(corpus.segments)} paragrafi"),
            row("Data dei documenti", PRESENTE if dated == len(docs) else PARZIALE if dated else ASSENTE,
                f"{dated} documenti datati su {len(docs)} ({pct(dated, n)}); precisione: "
                + ", ".join(f"{k} {v}" for k, v in sorted(st.get("precisione_date", {}).items()))),
            row("Clausola di datazione", PARZIALE if clauses else ASSENTE,
                f"{clauses} documenti con clausola o nota sulla datazione"),
            row("Persone", AUTOMATICO if persons else ASSENTE,
                f"{st.get('menzioni_persone', 0)} menzioni, {len(persons)} persone ({meta.get('identita_persone')}), "
                f"{st.get('chiavi_persone', 0)} chiavi @key distinte; {p_ext} con identificativo esterno; "
                f"{st.get('menzioni_collegate_dal_curatore', 0)} menzioni di persone e luoghi collegate a Wikidata dal curatore; "
                f"{auth.get('persone', {}).get('voci', 0)} voci in persone.xml"),
            row("Luoghi", PRESENTE if linked and len(linked) == len(places) else PARZIALE if places else ASSENTE,
                f"{st.get('menzioni_luoghi', 0)} menzioni, {len(linked)} luoghi identificati "
                f"({with_wd} con Wikidata, {with_coords} con coordinate), {len(places) - len(linked)} senza @ref; "
                f"{st.get('riferimenti_irrisolti', 0)} @ref irrisolti"),
            row("Tipologia", PRESENTE, ", ".join(f"{k} {v}" for k, v in sorted(st.get("tipologie", {}).items()))),
            row("Tradizione", PRESENTE if trad == len(docs) else PARZIALE if trad else ASSENTE,
                f"{trad} documenti con testimoni, manoscritti o note sulla tradizione"),
            row("Provenienza", PRESENTE if st.get("menzioni_con_ana") == st.get("menzioni") else PARZIALE,
                f"@ana su {pct(st.get('menzioni_con_ana', 0), men)} delle menzioni, @resp su "
                f"{pct(st.get('menzioni_con_resp', 0), men)}, @cert su {pct(st.get('menzioni_con_cert', 0), men)}; "
                + ", ".join(f"{k} {v}" for k, v in sorted(prov.items()))),
            row("Istituzioni e gruppi", ASSENTE, "nessuna orgName marcata"),
            row("Ruoli e relazioni", PARZIALE if corpus.relations else ASSENTE,
                f"nessun ruolo marcato nelle menzioni; {st.get('relazioni_marcate', 0)} relazioni marcate, "
                f"{st.get('relazioni_importate', 0)} importate"),
            row("Versione", PARZIALE,
                f"{meta.get('version') or 'nessuna data di revisione'}; DOI "
                f"{'presente' if meta.get('doi') else 'assente'} (dell'opera complessiva), licenza "
                f"{'presente' if meta.get('licence') else 'assente'}; gazetteer "
                f"{(auth.get('luoghi', {}).get('sha256') or 'assente')[:12]}"),
        ]
