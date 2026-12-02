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

from rfm.model import Corpus, Entity, Mention, Segment

XML_ID = "{http://www.w3.org/XML/1998/namespace}id"


def _local(el) -> str:
    return etree.QName(el).localname


def _clean(s: str | None) -> str:
    return re.sub(r"\s+", " ", s or "")


GENERATOR = re.compile(r"Generato da Textor\s+[\d.]+\s+il\s+\d{4}-\d{2}-\d{2}")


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
        return hashlib.sha256(GENERATOR.sub("Generato da Textor", data.decode("utf-8")).encode("utf-8")).hexdigest()

    # ------------------------------------------------------------------ meta
    def _meta(self, root, path: Path) -> dict:
        x = lambda q: root.xpath(q, namespaces=self.ns)
        gen = x("string(/tei:teiCorpus/tei:teiHeader//tei:publicationStmt/tei:p)")
        m = re.search(r"Textor\s+([\d.]+)\s+il\s+(\d{4}-\d{2}-\d{2})", gen)
        return {
            "title": x("string(/tei:teiCorpus/tei:teiHeader//tei:titleStmt/tei:title)").strip(),
            "editor": x("string(/tei:teiCorpus/tei:teiHeader//tei:titleStmt/tei:editor)").strip(),
            "generator": gen.strip(),
            "textor_version": m.group(1) if m else None,
            "generated_on": m.group(2) if m else None,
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
                ext = [i.text.strip() for i in item.xpath(spec["external_ids"], namespaces=self.ns) if i.text]
                attrs = {}
                for name, q in spec["attrs"].items():
                    v = item.xpath(q, namespaces=self.ns)
                    if v:
                        attrs[name] = str(v[0])
                eid = f"{source_id}#{xid}"
                out[eid] = Entity(eid, kind, label, source_id, ext, attrs)
        return out

    # ------------------------------------------------------- text + mentions
    def _paragraph(self, p) -> tuple[str, list[dict]]:
        """Testo del paragrafo e posizioni delle menzioni marcate."""
        mspec = self.cfg["mentions"]
        skip = set(self.cfg["skip_elements"])
        buf = _clean(p.text)
        spans = []
        for child in p:
            name = _local(child)
            if name in mspec:
                surface = _clean("".join(child.itertext()))
                lead = len(surface) - len(surface.lstrip())
                surface = surface.strip()
                start = len(buf) + lead
                buf += " " * lead + surface
                spans.append({
                    "start": start, "end": start + len(surface), "surface": surface,
                    "kind": mspec[name]["kind"],
                    "ref": child.get("ref"), "key": child.get("key"), "same_as": child.get("sameAs"),
                })
            elif name not in skip:
                buf += _clean("".join(child.itertext()))
            buf += _clean(child.tail)
        return buf, spans

    def load(self, path: str | Path, source_id: str) -> Corpus:
        path = Path(path)
        root = etree.parse(str(path)).getroot()
        corpus = Corpus(source_id, self._meta(root, path))
        corpus.entities = self._entities(root, source_id)

        body = root.xpath(self.cfg["text"], namespaces=self.ns)[0]
        splitter = re.compile(self.cfg["sentence_split"])
        seg_index = 0
        m_index = 0
        for div in body.xpath(self.cfg["divisions"], namespaces=self.ns):
            div_label = f"{div.get('type')} {div.get('n')}"
            for p_n, p in enumerate(div.xpath(self.cfg["paragraphs"], namespaces=self.ns), start=1):
                text, spans = self._paragraph(p)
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
                                  div_label, p_n, seg_index, raw.strip())
                    corpus.segments.append(seg)
                    for s in spans:
                        if a <= s["start"] < b:
                            eid = f"{source_id}#{s['ref'].lstrip('#')}" if s["ref"] else None
                            corpus.mentions.append(Mention(
                                id=f"{source_id}#m{m_index}", entity_id=eid, segment_id=seg.id,
                                start=s["start"] - shift, end=s["end"] - shift, surface=s["surface"],
                                provenance=self.cfg["provenance"], resp=self.cfg["resp"], cert="high",
                                key=s["key"], same_as=s["same_as"],
                            ))
                            m_index += 1
                    seg_index += 1
        return corpus
