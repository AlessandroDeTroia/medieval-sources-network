"""Connettore per le edizioni TEI di Textor (CESURA).

Legge un file teiCorpus esportato da Textor e lo traduce nel modello comune
seguendo la mappatura dichiarativa in config/textor.json. Non modifica mai
la fonte: ogni menzione conserva il testo e la posizione nel segmento.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from pathlib import Path

from lxml import etree

from rfm import attribuzione, relazioni_fonte
from rfm import datazione_fonte as dz_fonte
from rfm.dates import data_italiana
from rfm.model import Corpus, Entity, Mention, Segment

XML_ID = "{http://www.w3.org/XML/1998/namespace}id"


def _local(el) -> str:
    return etree.QName(el).localname


def _clean(s: str | None) -> str:
    return re.sub(r"\s+", " ", s or "")


GENERATOR = re.compile(r"Generato da Textor\s+[\d.]+\s+il\s+\d{4}-\d{2}-\d{2}")
# da Textor 3 la nota sta in <date when="…">, che ripete il giorno: si toglie anche quello, e solo lì
GIORNO_DELLA_NOTA = re.compile(r'<date when="\d{4}-\d{2}-\d{2}">(?=Generato da Textor\b)')


class TextorConnector:
    def __init__(self, config_path: str | Path):
        self.cfg = json.loads(Path(config_path).read_text(encoding="utf-8"))
        self.ns = self.cfg["namespaces"]

    @staticmethod
    def content_fingerprint(path: str | Path) -> str:
        """Impronta del contenuto: SHA-256 del file senza la nota «Generato da Textor … il <data>».

        Textor rigenera l'esportazione a ogni richiesta e vi scrive la data del giorno: con l'impronta del
        file ogni scaricamento sembrerebbe una versione nuova anche a contenuto identico. Si toglie solo
        quella nota, nel testo grezzo, così ogni altro byte dell'edizione resta nel confronto.
        """
        data = Path(path).read_bytes()
        testo = GIORNO_DELLA_NOTA.sub("<date>", data.decode("utf-8"))
        return hashlib.sha256(GENERATOR.sub("Generato da Textor", testo).encode("utf-8")).hexdigest()

    # ------------------------------------------------------------------ meta
    def _meta(self, root, path: Path) -> dict:
        x = lambda q: root.xpath(q, namespaces=self.ns)
        # la nota di generazione: in un paragrafo fino a Textor 2, in <date> da Textor 3
        gen = x("string(/tei:teiCorpus/tei:teiHeader//tei:publicationStmt/*[self::tei:p or self::tei:date]"
                "[contains(., 'Generato da Textor')])")
        m = re.search(r"Textor\s+([\d.]+)\s+il\s+(\d{4}-\d{2}-\d{2})", gen)
        return {
            "title": x("string(/tei:teiCorpus/tei:teiHeader//tei:titleStmt/tei:title)").strip(),
            "editor": x("string(/tei:teiCorpus/tei:teiHeader//tei:titleStmt/tei:editor)").strip(),
            "generator": gen.strip(),
            "textor_version": m.group(1) if m else None,
            "generated_on": m.group(2) if m else None,
            "data_edizione": m.group(2) if m else None,
            "licence": x("string(//tei:teiHeader//tei:licence/@target)") or None,
            "doi": x("string(//tei:teiHeader//tei:idno[@type='DOI'])") or None,
            "schemas": [s.get("url") for s in x("//tei:schemaRef")],
            "file": path.name,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "sha256_contenuto": self.content_fingerprint(path),
            # Textor non dichiara una versione dell'edizione: la si data con il giorno di generazione
            "version": f"stato del {m.group(2)}" if m else None,
            "imported_on": date.today().isoformat(),
            "connector": "textor",
        }

    # -------------------------------------------------------------- entities
    def _entities(self, root, source_id: str) -> dict[str, Entity]:
        out: dict[str, Entity] = {}
        for kind, spec in self.cfg["entity_lists"].items():
            for item in root.xpath(spec["items"], namespaces=self.ns):
                xid = item.get(XML_ID)
                label = _clean("".join(item.xpath(spec["label"], namespaces=self.ns)[0].itertext())).strip()
                idno = [i for i in item.xpath(spec["external_ids"], namespaces=self.ns) if i.text]
                ext = [i.text.strip() for i in idno]
                ids_cert = {i.text.strip(): c for i in idno if (c := attribuzione.certezza(i.get("cert")))}
                attrs = {}
                for name, q in spec["attrs"].items():
                    v = item.xpath(q, namespaces=self.ns)
                    if v:
                        attrs[name] = str(v[0])
                eid = f"{source_id}#{xid}"
                out[eid] = Entity(eid, kind, label, source_id, ext, attrs, ids_cert)
        return out

    # ------------------------------------------------------- text + mentions
    def _walk(self, el, buf: list[str], spans: list[dict], skip: set[str], mspec: dict, depth: int = 0) -> None:
        """Testo di un elemento e posizioni delle menzioni, anche annidate (in seg, lem, quote, in un altro nome).

        Si salta ciò che non è testo della fonte: note dell'editore, varianti dell'apparato (rdg),
        numeri di pagina e i rilievi tipografici configurati. Della variante si tiene il lemma (lem).
        """
        name = _local(el)
        start = len("".join(buf))
        if el.text:
            buf.append(_clean(el.text))
        for child in el:
            if not isinstance(child.tag, str):          # commenti e istruzioni di elaborazione
                if child.tail:
                    buf.append(_clean(child.tail))
                continue
            if _local(child) not in skip:
                self._walk(child, buf, spans, skip, mspec, depth + 1)
            if child.tail:
                buf.append(_clean(child.tail))
        if depth and name in mspec:
            text = "".join(buf)
            raw = text[start:]
            lead, trail = len(raw) - len(raw.lstrip()), len(raw) - len(raw.rstrip())
            surface = raw.strip()
            if surface:
                spans.append({"start": start + lead, "end": len(text) - trail, "surface": re.sub(r"\s+", " ", surface),
                              "kind": mspec[name]["kind"], "ref": el.get("ref"), "key": el.get("key"),
                              "same_as": el.get("sameAs"), "cert": el.get("cert"), "resp": el.get("resp")})

    def _paragraph(self, p) -> tuple[str, list[dict]]:
        """Testo del paragrafo e posizioni delle menzioni marcate."""
        buf: list[str] = []
        spans: list[dict] = []
        self._walk(p, buf, spans, set(self.cfg["skip_elements"]), self.cfg["mentions"])
        return "".join(buf), spans

    def _texts(self, root) -> list:
        """I testi dell'edizione (TEI di tipo «testo»); le pagine di presentazione e di statistica restano fuori.
        Le esportazioni senza tipo usano la regola precedente: il primo corpo che contiene nomi."""
        return [(n, body) for n, body, _ in self.testi(root)]

    def testi(self, root) -> list:
        """Come ``_texts``, con la chiave del testo in Textor: l'``xml:id`` del suo TEI («liber01-testo»), che con
        il codice dell'edizione forma il «document» delle proposte («saba-malaspina-chronik/liber01-testo»)."""
        texts = root.xpath(self.cfg["texts"], namespaces=self.ns) if self.cfg.get("texts") else []
        if texts:
            return [(t.get("n") if len(texts) > 1 else None, t.xpath(".//tei:text/tei:body", namespaces=self.ns)[0],
                     t.get(XML_ID) or "")
                    for t in texts if t.xpath(".//tei:text/tei:body", namespaces=self.ns)]
        body = root.xpath(self.cfg["text"], namespaces=self.ns)[0]
        tei = next((a for a in body.iterancestors() if _local(a) == "TEI"), None)
        return [(None, body, tei.get(XML_ID) or "" if tei is not None else "")]

    @staticmethod
    def percorso(el, body) -> list[str]:
        """I numeri (@n) delle divisioni e dell'unità che contengono ``el``, dalla più esterna: [«I», «1»]."""
        out = []
        x = el
        while x is not None and x is not body:
            if _local(x) in ("div", "p", "l", "ab") and x.get("n"):
                out.append(x.get("n"))
            x = x.getparent()
        return out[::-1]

    @classmethod
    def riferimento(cls, el, body) -> str:
        """Il riferimento DTS del passo in Textor: sezione e unità, cioè i primi due numeri del percorso («1.2»,
        «I.1»). Verificato il 20 dicembre 2026 sulla navigazione DTS di cinque edizioni (Saba Malaspina, Pier della
        Vigna, Pietro da Eboli, Pseudo Iamsilla, Studium): tutti i paragrafi del primo testo hanno il loro
        riferimento tra quelli elencati. Nelle lettere di Pier della Vigna l'unità è la lettera («I.1»), che ha
        più paragrafi."""
        return ".".join(cls.percorso(el, body)[:2])

    def _units(self, body) -> list:
        units = [d for d in body.xpath(self.cfg["divisions"], namespaces=self.ns)
                 if d.xpath(self.cfg["paragraphs"], namespaces=self.ns)]
        return units or [body]

    @staticmethod
    def _label(text_n: str | None, unit, index: int, seen: set[str]) -> str:
        parts = [x for x in (unit.get("type"), unit.get("n")) if x] if _local(unit) == "div" else []
        label = " ".join([text_n] * bool(text_n) + parts) or text_n or f"div {index}"
        if not parts and not text_n:
            label = f"{unit.get('type')} {unit.get('n')}"          # forma storica delle etichette
        while label in seen:
            label = f"{label} ({index})"
        seen.add(label)
        return label

    def _document(self, unit, label: str, text_n: str | None) -> dict | None:
        """Titolo, regesto e datazione dell'editore per le unità che li hanno (lettere, documenti)."""
        heads = [_clean("".join(h.itertext())).strip() for h in unit.xpath(self.cfg["head"], namespaces=self.ns)]
        regesto = [re.sub(r"\s+", " ", "".join(a.itertext())).strip()
                   for a in unit.xpath(self.cfg["regesto"], namespaces=self.ns)]
        if not regesto:
            return None
        doc = {"xml_id": unit.get(XML_ID) or label, "title": " · ".join([h for h in heads if h] or [label]),
               "doc_type": unit.get("type") or "", "not_before": None, "not_after": None, "date_cert": "",
               "attrs": {"regesto": regesto, "testo": text_n or ""}}
        rx = re.compile(self.cfg["regesto_date"])
        for r in regesto:
            m = rx.match(r)
            if not m:
                continue
            d = data_italiana(m.group(1))
            doc["attrs"]["datazione_editore"] = m.group(1)
            if d:
                doc.update(not_before=d["not_before"], not_after=d["not_after"], date_cert=d["certezza"])
                doc["attrs"]["data"] = {k: v for k, v in d.items() if k not in ("not_before", "not_after")}
                doc["attrs"]["data"]["provenienza"] = "prov-editorial"
            break
        return doc

    def load(self, path: str | Path, source_id: str) -> Corpus:
        path = Path(path)
        root = etree.parse(str(path)).getroot()
        corpus = Corpus(source_id, self._meta(root, path))
        corpus.entities = self._entities(root, source_id)

        splitter = re.compile(self.cfg["sentence_split"])
        paragraphs = self.cfg["paragraphs"]
        seg_index = 0
        m_index = 0
        seen: set[str] = set()
        stats = {"testi": 0, "unita": 0, "menzioni_annidate": 0,
                 "menzioni_con_cert": 0, "menzioni_con_resp": 0}
        nomi_resp = attribuzione.responsabili(root)
        resp_rotti: list[str] = []
        cert_estranei: list[str] = []
        for text_n, body, chiave in self.testi(root):
            stats["testi"] += 1
            nel_rif: dict[str, int] = {}                  # quanti paragrafi ha già ogni riferimento
            for u_i, unit in enumerate(self._units(body), start=1):
                stats["unita"] += 1
                div_label = self._label(text_n, unit, u_i, seen)
                doc = self._document(unit, div_label, text_n)
                if doc:
                    corpus.documents[div_label] = doc
                for p_n, p in enumerate(unit.xpath(paragraphs, namespaces=self.ns), start=1):
                    text, spans = self._paragraph(p)
                    ref = self.riferimento(p, body)
                    p_nel_rif = nel_rif.get(ref, 0)
                    nel_rif[ref] = p_nel_rif + 1
                    # confini di frase, senza spezzare un nome marcato
                    cuts = [0]
                    for m in splitter.finditer(text):
                        if not any(s["start"] < m.start() < s["end"] for s in spans):
                            cuts.append(m.end())
                    cuts.append(len(text))
                    for a, b in zip(cuts, cuts[1:]):
                        raw = text[a:b]
                        if not raw.strip():
                            continue
                        shift = a + (len(raw) - len(raw.lstrip()))
                        seg = Segment(f"{source_id}#s{seg_index}", source_id, "sentence",
                                      div_label, p_n, seg_index, raw.strip(),
                                      rif={"testo": chiave, "ref": ref, "p": p_nel_rif, "inizio": shift})
                        corpus.segments.append(seg)
                        for s in sorted(spans, key=lambda x: (x["start"], -x["end"])):
                            if a <= s["start"] < b:
                                if any(o is not s and o["start"] <= s["start"] and s["end"] <= o["end"]
                                       for o in spans):
                                    stats["menzioni_annidate"] += 1
                                eid = f"{source_id}#{s['ref'].lstrip('#')}" if s["ref"] else None
                                cert = attribuzione.certezza(s["cert"])
                                stats["menzioni_con_cert"] += cert is not None
                                if attribuzione.fuori_vocabolario(s["cert"]):
                                    cert_estranei.append(s["cert"])
                                resp, rotti = attribuzione.responsabile(s["resp"] or "", nomi_resp)
                                stats["menzioni_con_resp"] += bool(resp)
                                resp_rotti += rotti
                                corpus.mentions.append(Mention(
                                    id=f"{source_id}#m{m_index}", entity_id=eid, segment_id=seg.id,
                                    start=s["start"] - shift, end=s["end"] - shift, surface=s["surface"],
                                    provenance=self.cfg["provenance"], resp=resp or self.cfg["resp"],
                                    cert=cert or self.cfg["cert"],
                                    key=s["key"], same_as=s["same_as"],
                                ))
                                m_index += 1
                        seg_index += 1
        corpus.issues += attribuzione.anomalie(source_id, cert_estranei, resp_rotti)
        corpus.meta["statistiche"] = {**stats, "documenti_con_regesto": len(corpus.documents),
                                      "date_editore": sum(1 for d in corpus.documents.values() if d["not_before"] or d["not_after"])}
        relazioni_fonte.riporta(corpus, relazioni_fonte.leggi(root, nomi_resp), lambda r: f"{source_id}#{r.lstrip('#')}",
                                resp=self.cfg["resp"], cert=self.cfg["cert"])
        corpus.meta["datazione"] = self.datazione(root, corpus.documents)
        return corpus

    def datazione(self, root, documenti: dict) -> dict:
        """Periodo coperto e redazione della fonte (REQ-ARR-30): intestazione del corpus e, se il testo è uno solo,
        anche la sua; con più testi (una raccolta) le loro date di creazione valgono come date di documenti."""
        testi = (root.xpath(self.cfg["texts"], namespaces=self.ns) if self.cfg.get("texts") else []) \
            or root.xpath("tei:TEI", namespaces=self.ns)
        intestazioni = root.xpath("/tei:teiCorpus/tei:teiHeader | /tei:TEI/tei:teiHeader", namespaces=self.ns)
        documenti = dict(documenti)
        if len(testi) == 1:
            intestazioni += testi[0].xpath("tei:teiHeader", namespaces=self.ns)
        else:
            for i, t in enumerate(testi):
                for el in t.xpath("tei:teiHeader/tei:profileDesc/tei:creation//tei:date", namespaces=self.ns):
                    da = el.get("from") or el.get("notBefore") or el.get("when")
                    a = el.get("to") or el.get("notAfter") or el.get("when")
                    if da or a:
                        documenti[f"testo {t.get('n') or i + 1}"] = {"not_before": da, "not_after": a}
        corpi = [b for _, b in self._texts(root)]
        return dz_fonte.inferisci(intestazioni, documenti, corpi, ns=self.ns)
