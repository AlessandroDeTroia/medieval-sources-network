"""Connettore per openMGH, i testi delle edizioni dei Monumenta Germaniae Historica in TEI P5 (REQ-CON-06).

Ogni volume è un archivio zip con un solo file XML, in una di due forme:

- ``TEI`` per le opere (cronache, vite, trattati): divisioni annidate ``volume/work/part/section``;
- ``teiCorpus`` per i diplomi: un ``TEI`` per atto, con numero, luogo e data dell'editore nell'intestazione.

I file contengono solo il testo critico, con righe e pagine della stampa: niente apparato e nessun nome marcato.
Il connettore legge quindi testi, documenti e date, e non crea né schede né menzioni. Ogni frase conserva pagina e
riga dell'edizione a stampa, con cui si cita. La mappatura è in ``config/openmgh.json``.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import hashlib
import json
import re
import zipfile
from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from lxml import etree

from rfm import datazione_fonte as dz_fonte
from rfm.date_tedesche import data_tedesca
from rfm.errori import ErrorePubblico
from rfm.model import Corpus, Segment

XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
_DATA_DEL_FILE = re.compile(rb"<date when=\"\d{4}-\d{2}-\d{2}T[^\"]*\">[^<]*</date>")
_DIVISIONE_MAX = 90                      # Segment.division ne ammette 100: resta il posto per «(2)»


class ErroreOpenMGH(ErrorePubblico):
    pass


def _local(el) -> str:
    return etree.QName(el).localname


def _pulito(s: str | None) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


@dataclass
class _Flusso:
    """Il testo di una sezione (o di una sua colonna), con la pagina e la riga da cui comincia ogni tratto."""
    testo: str = ""
    segni: list[tuple[int, dict]] = field(default_factory=list)
    unisci: bool = False                 # la parola prosegue alla riga dopo

    def aggiungi(self, s: str | None) -> None:
        s = re.sub(r"\s+", " ", s or "")
        if self.unisci or not self.testo or self.testo.endswith(" "):
            s = s.lstrip()
        if s:
            self.testo += s
            self.unisci = False

    def a_capo(self, luogo: dict) -> None:
        self.aggiungi(" ")
        self.segni.append((len(self.testo), dict(luogo)))

    def dove(self, posizione: int) -> dict:
        i = bisect_right(self.segni, posizione, key=lambda s: s[0])
        return self.segni[i - 1][1] if i else {}


@dataclass
class _Unita:
    """Una sezione di un'opera o un diploma: un flusso per colonna (1 è il testo corrente)."""
    etichetta: str
    colonne: dict[int, _Flusso] = field(default_factory=dict)
    documento: dict | None = None


class OpenMGHConnector:
    name = "openmgh"

    def __init__(self, config_path: str | Path):
        self.cfg = json.loads(Path(config_path).read_text(encoding="utf-8"))
        self.ns = self.cfg["namespaces"]
        self._frase = re.compile(self.cfg["sentence_split"])

    # ------------------------------------------------------------------ file
    def _xml(self, path: Path) -> tuple[str, bytes]:
        """Nome e contenuto dell'unico file XML del volume (archivio zip o file già estratto)."""
        limite = self.cfg["max_xml_bytes"]
        if not zipfile.is_zipfile(path):
            return path.name, path.read_bytes()
        with zipfile.ZipFile(path) as z:
            voci = [i for i in z.infolist() if i.filename.lower().endswith(".xml") and not i.filename.startswith("__MACOSX/")]
            if len(voci) != 1:
                raise ErroreOpenMGH(f"{path.name}: atteso un file XML nell'archivio, trovati {len(voci)}")
            with z.open(voci[0]) as f:
                dati = f.read(limite + 1)
            if len(dati) > limite:
                raise ErroreOpenMGH(f"{path.name}: il file XML supera {limite // 2**20} MB")
            return Path(voci[0].filename).name, dati

    def content_fingerprint(self, path: str | Path) -> str:
        """Impronta del testo XML senza la data di generazione: lo stesso volume ricompresso o rigenerato non è nuovo."""
        return hashlib.sha256(_DATA_DEL_FILE.sub(b"", self._xml(Path(path))[1])).hexdigest()

    def _radice(self, path: Path):
        nome, dati = self._xml(path)
        # niente entità esterne né rete: il file viene da fuori
        radice = etree.fromstring(dati, etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=True))
        if _local(radice) not in ("TEI", "teiCorpus"):
            raise ErroreOpenMGH(f"{nome}: non è un file TEI")
        return nome, radice

    # ------------------------------------------------------------------ meta
    def _meta(self, root, path: Path, nome: str) -> dict:
        h = root.find("tei:teiHeader", self.ns)

        def x(q):
            return _pulito(h.xpath(f"string({q})", namespaces=self.ns)) if h is not None else ""

        codice = x("tei:fileDesc/tei:publicationStmt/tei:idno[@type='BSB']") or Path(nome).stem
        licenza = x("tei:fileDesc/tei:publicationStmt//tei:licence/@target")
        if not licenza:                                    # qualche volume la dichiara solo a parole
            testo = x("tei:fileDesc/tei:publicationStmt//tei:licence")
            licenza = next((u for k, u in self.cfg["licences"].items() if k in testo), "")
        generato = x("tei:fileDesc/tei:publicationStmt/tei:date/@when")[:10]
        stampa = "tei:fileDesc/tei:sourceDesc/tei:biblFull"
        return {
            "title": x("tei:fileDesc/tei:titleStmt/tei:title") or codice,
            "editor": "; ".join(_pulito("".join(e.itertext())) for e in
                                root.xpath("tei:teiHeader/tei:fileDesc/tei:titleStmt/tei:editor", namespaces=self.ns)),
            "sigla": x("tei:fileDesc/tei:publicationStmt/tei:idno[@type='MGH']"),
            "bsb": codice,
            "stampa": {k: v for k, v in {
                "titolo": x(f"{stampa}/tei:titleStmt/tei:title"), "luogo": x(f"{stampa}/tei:publicationStmt/tei:pubPlace"),
                "anno": x(f"{stampa}/tei:publicationStmt/tei:date"), "collana": x(f"{stampa}/tei:seriesStmt/tei:title"),
                "volume": x(f"{stampa}/tei:seriesStmt/tei:biblScope")}.items() if v},
            "licence": licenza or None,
            "attribuzione": "Monumenta Germaniae Historica (MGH) e Bayerische Staatsbibliothek (BSB), openMGH",
            "doi": None,
            "file": path.name,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "sha256_contenuto": self.content_fingerprint(path),
            # il giorno in cui i MGH hanno generato il file; non è «generated_on», che misura il ritardo del portale
            # su una fonte viva: questi file sono pubblicati una volta e non cambiano
            "version": f"file del {generato}" if generato else None,
            "data_edizione": generato or None,
            "imported_on": date.today().isoformat(),
            "connector": self.name,
        }

    # ----------------------------------------------------------------- testo
    def _cammina(self, el, unita: _Unita, stato: dict) -> None:
        """Il testo di un ``ab``, nella colonna aperta; righe, pagine e colonne aggiornano ``stato``."""
        def flusso() -> _Flusso:
            return unita.colonne.setdefault(stato["colonna"], _Flusso())

        flusso().aggiungi(el.text)
        for child in el:
            if not isinstance(child.tag, str):
                pass
            elif (nome := _local(child)) in self.cfg["breaks"]:
                if nome == "pb":
                    stato["luogo"] = {"pagina": child.get("n") or ""}
                elif nome == "lb":
                    stato["luogo"] = {"pagina": stato["luogo"].get("pagina", ""), "riga": child.get("n") or "",
                                      "id": child.get(XML_ID) or ""}
                elif child.get("type") == "parallel":
                    n = child.get("n") or "1"
                    stato["colonna"], stato["fine"] = int(n) if n.isdigit() else 1, (child.get("spanTo") or "").lstrip("#")
                flusso().a_capo(stato["luogo"])
            elif nome == "anchor":
                if stato["fine"] and child.get(XML_ID) == stato["fine"]:
                    stato["colonna"], stato["fine"] = 1, ""
            elif nome == "w" and self._continua(child):
                parola = _pulito("".join(child.itertext()))
                flusso().aggiungi(parola[:-1])
                flusso().unisci = True
                stato["parole_riunite"] += 1
                if child.tail and child.tail.strip():
                    flusso().aggiungi(child.tail)
                continue
            elif nome not in self.cfg["skip_elements"]:
                self._cammina(child, unita, stato)
            flusso().aggiungi(child.tail)

    @staticmethod
    def _continua(w) -> bool:
        """La parola è divisa e questa non è la sua ultima parte."""
        parti = [p.lstrip("#") for p in (w.get("corresp") or "").split()]
        return len(parti) > 1 and w.get(XML_ID) != parti[-1] and "".join(w.itertext()).rstrip().endswith("-")

    @staticmethod
    def _unica(etichetta: str, viste: Counter) -> str:
        etichetta = etichetta[:_DIVISIONE_MAX].rstrip()
        viste[etichetta] += 1
        return etichetta if viste[etichetta] == 1 else f"{etichetta} ({viste[etichetta]})"

    def _opere(self, corpo, stato: dict, viste: Counter) -> list[_Unita]:
        """Una sezione per ogni divisione che ha testo proprio: «opera Pauli hist. Lang., parte 2, sezione 1»."""
        out: list[_Unita] = []

        def scendi(el, nomi: list[str]) -> None:
            corrente, conta = None, Counter()
            for child in el:
                if not isinstance(child.tag, str):
                    continue
                nome = _local(child)
                if nome == "div":
                    tipo = child.get("type") or "div"
                    conta[tipo] += 1
                    if tipo == "volume":
                        scendi(child, nomi)
                    elif tipo == "work":
                        scendi(child, [_pulito(child.get("n")) or str(conta[tipo])])
                    else:
                        parola = self.cfg["divisions"].get(tipo, tipo)
                        scendi(child, nomi + [f"{parola} {_pulito(child.get('n')) or conta[tipo]}"])
                elif nome == "ab":
                    if corrente is None:
                        corrente = _Unita(self._unica("opera " + (", ".join(nomi) or "testo"), viste))
                        out.append(corrente)
                    self._cammina(child, corrente, stato)

        scendi(corpo, [])
        return out

    def _diploma(self, tei, stato: dict, viste: Counter) -> _Unita:
        """Un atto con il numero, il luogo e la data che l'editore gli ha dato."""
        def x(q):
            return _pulito(tei.xpath(f"string(tei:teiHeader/tei:fileDesc/{q})", namespaces=self.ns))

        numero = x("tei:sourceDesc/tei:bibl/tei:idno[@type='charternum']")
        titolo = re.sub(r"^MGH\s+", "", x("tei:titleStmt/tei:title")) or numero
        if not titolo.startswith("D"):                      # qualche volume dà solo il numero
            titolo = f"D {titolo}".strip()
        rinvio = x("tei:sourceDesc/tei:bibl/tei:ref/@corresp")
        scritta = x("tei:sourceDesc/tei:bibl/tei:date")
        d = data_tedesca(scritta)
        attrs = {k: v for k, v in {"numero": numero, "rinvio": rinvio, "datazione_editore": scritta,
                                   "luogo_editore": d["luogo"] if d else ""}.items() if v}
        doc = {"xml_id": rinvio.rsplit("/", 1)[-1] or titolo.replace(" ", "_"), "title": titolo,
               "doc_type": self.cfg["doc_type"], "not_before": None, "not_after": None, "date_cert": "", "attrs": attrs}
        if d:
            doc.update(not_before=d["not_before"], not_after=d["not_after"], date_cert=d["certezza"])
            attrs["data"] = {"precisione": d["precisione"], "testo": scritta, "provenienza": "prov-editorial"}
        unita = _Unita(self._unica(titolo, viste), documento=doc)
        for ab in tei.iterfind("tei:text//tei:ab", self.ns):
            self._cammina(ab, unita, stato)
        return unita

    def _frasi(self, testo: str) -> list[tuple[int, int]]:
        """Le frasi del testo; il punto di un'abbreviazione («Dat.», «S.») non ne chiude una."""
        tagli = [0]
        for m in self._frase.finditer(testo):
            parola = re.search(r"([^\W\d_]*)\.$", testo[max(0, m.start() - 20):m.start()])
            if parola and (len(parola.group(1)) == 1 or parola.group(1).lower() in self.cfg["abbreviations"]):
                continue
            tagli.append(m.end())
        tagli.append(len(testo))
        return [(a, b) for a, b in zip(tagli, tagli[1:]) if testo[a:b].strip()]

    # ------------------------------------------------------------------ load
    def load(self, path: str | Path, source_id: str) -> Corpus:
        path = Path(path)
        nome, root = self._radice(path)
        corpus = Corpus(source_id, self._meta(root, path, nome))
        stato = {"colonna": 1, "fine": "", "luogo": {}, "parole_riunite": 0}
        viste: Counter = Counter()
        atti = root.findall("tei:TEI", self.ns) if _local(root) == "teiCorpus" else []
        if atti:
            unita = [self._diploma(t, stato, viste) for t in atti]
        else:
            unita = [u for b in root.iterfind("tei:text/tei:body", self.ns) for u in self._opere(b, stato, viste)]

        senza_testo, redazioni, indice = [], 0, 0
        for u in unita:
            colonne = {n: f for n, f in sorted(u.colonne.items()) if f.testo.strip()}
            if u.documento:
                if not colonne:                              # deperditi: l'edizione ne dà notizia, non il testo
                    senza_testo.append(u.documento["title"])
                    continue
                corpus.documents[u.etichetta] = u.documento
                if u.documento["attrs"].get("datazione_editore") and "data" not in u.documento["attrs"]:
                    corpus.issues.append({
                        "level": "edizione", "rule": "data_non_normalizzabile", "target": u.etichetta,
                        "message": f"Data dell'editore non letta: «{u.documento['attrs']['datazione_editore']}»",
                        "evidence": {"testo": u.documento["attrs"]["datazione_editore"]}})
            for n, flusso in colonne.items():
                etichetta = u.etichetta if n == 1 else self._unica(f"{u.etichetta[:_DIVISIONE_MAX - 11]}, colonna {n}", viste)
                redazioni += n > 1
                for a, b in self._frasi(flusso.testo):
                    grezzo = flusso.testo[a:b]
                    luogo = flusso.dove(a + len(grezzo) - len(grezzo.lstrip()))
                    ref = ", ".join(t for t in (luogo.get("pagina") and f"p. {luogo['pagina']}",
                                                luogo.get("riga") and f"r. {luogo['riga']}") if t)
                    corpus.segments.append(Segment(
                        f"{source_id}#s{indice}", source_id, "sentence", etichetta, 1, indice, grezzo.strip(),
                        rif={"testo": corpus.meta["bsb"], "ref": ref, **luogo}))
                    indice += 1
        if not corpus.segments:
            raise ErroreOpenMGH(f"{nome}: nessun testo riconosciuto")
        docs = corpus.documents.values()
        corpus.meta["statistiche"] = {
            "sezioni": len({s.div for s in corpus.segments}), "documenti": len(corpus.documents),
            "documenti_datati": sum(1 for d in docs if d["not_before"] or d["not_after"]),
            "senza_testo": len(senza_testo), "titoli_senza_testo": senza_testo,
            "colonne_parallele": redazioni, "parole_riunite": stato["parole_riunite"], "menzioni": 0}
        corpus.meta["datazione"] = dz_fonte.inferisci(root.findall("tei:teiHeader", self.ns), corpus.documents, ns=self.ns)
        return corpus

    # -------------------------------------------------------------- diagnosi
    def diagnose(self, corpus, path=None) -> list[dict]:
        """Profilo di copertura (REQ-CON-05): che cosa danno i file openMGH e che cosa manca."""
        from rfm.diagnosis import ASSENTE, PARZIALE, PRESENTE

        st, meta = corpus.meta["statistiche"], corpus.meta
        n, datati = st["documenti"], st["documenti_datati"]

        def row(elemento, stato, dettaglio):
            return {"elemento": elemento, "stato": stato, "dettaglio": dettaglio}

        nomi = "nessun nome marcato nei file openMGH: le menzioni vengono solo dai moduli di arricchimento"
        return [
            row("Segmentazione", PARZIALE, f"{st['sezioni']} sezioni o documenti; {len(corpus.segments)} frasi ricavate dal "
                                           f"connettore, con pagina e riga della stampa; {st['parole_riunite']} parole riunite a fine riga"),
            row("Redazioni parallele", PRESENTE if st["colonne_parallele"] else ASSENTE,
                f"{st['colonne_parallele']} sezioni lette dalla seconda colonna in poi"),
            row("Data dei documenti", ASSENTE if not datati else PRESENTE if datati == n else PARZIALE,
                f"{datati} documenti datati dall'editore su {n}"),
            row("Documenti senza testo", PARZIALE if st["senza_testo"] else ASSENTE,
                f"{st['senza_testo']} atti perduti, noti all'edizione ma senza testo: non importati"),
            row("Persone", ASSENTE, nomi), row("Luoghi", ASSENTE, nomi), row("Istituzioni e gruppi", ASSENTE, nomi),
            row("Ruoli e relazioni", ASSENTE, "non marcati"),
            row("Apparato", ASSENTE, "i file contengono solo il testo dell'edizione, senza varianti né note"),
            row("Versione", PARZIALE, f"{meta.get('version') or 'nessuna data'}; DOI assente, licenza "
                                      f"{'presente' if meta.get('licence') else 'assente'}"),
        ]
