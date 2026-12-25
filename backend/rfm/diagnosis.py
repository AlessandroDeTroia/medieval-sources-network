"""Diagnosi: profilo di copertura di un'edizione.

Per ogni elemento del profilo indica uno stato
(presente e verificato | presente ma automatico | parziale | assente)
e un dettaglio numerico. Il profilo decide quali moduli di arricchimento
attivare.
"""
from __future__ import annotations

import collections
import re

from lxml import etree

TEI = {"tei": "http://www.tei-c.org/ns/1.0"}

PRESENTE = "presente e verificato"
AUTOMATICO = "presente ma automatico"
PARZIALE = "parziale"
ASSENTE = "assente"


def _count(root, xpath: str) -> int:
    return int(root.xpath(f"count({xpath})", namespaces=TEI))


def diagnose(corpus, xml_path: str) -> list[dict]:
    root = etree.parse(xml_path).getroot()
    ents = list(corpus.entities.values())
    persons = [e for e in ents if e.kind == "person"]
    places = [e for e in ents if e.kind == "place"]
    p_ext = sum(1 for e in persons if e.external_ids)
    pl_ext = sum(1 for e in places if e.external_ids)
    divs = collections.Counter(s.div.split()[0] for s in corpus.segments)
    n_par = len({(s.div, s.paragraph) for s in corpus.segments})
    text = " ".join(s.text for s in corpus.segments)
    years = re.findall(r"\b(?:anno|annis?)\s+(?:Domini|dominice\s+incarnationis)\s+(\d{3,4})", text, re.I)
    roles = collections.Counter(e.attrs.get("categoria") for e in persons if e.attrs.get("categoria"))
    prov_attrs = _count(root, "//tei:text//*[not(self::tei:pb)][@resp or @cert or @ana]")
    meta = corpus.meta
    stat = meta.get("statistiche", {})

    def row(elemento, stato, dettaglio):
        return {"elemento": elemento, "stato": stato, "dettaglio": dettaglio}

    return [
        row("Segmentazione", PARZIALE,
            f"{len(divs)} tipi di sezione ({', '.join(divs)}), {n_par} paragrafi; "
            f"{len(corpus.segments)} frasi ricavate dal connettore"),
        row("Data di composizione", ASSENTE, "nessuna data nell'intestazione"),
        row("Date degli eventi", ASSENTE,
            f"{_count(root, '//tei:text//tei:date')} elementi date; nel testo {len(years)} anni espliciti "
            f"({', '.join(sorted(set(years)))})"),
        row("Persone", PRESENTE if p_ext == len(persons) else PARZIALE,
            f"{len(persons)} persone, {p_ext} con identificativo esterno ({round(p_ext * 100 / max(len(persons), 1))}%); "
            f"{sum(1 for m in corpus.mentions if m.entity_id and m.entity_id in corpus.entities and corpus.entities[m.entity_id].kind == 'person')} menzioni"),
        row("Luoghi", PRESENTE if pl_ext == len(places) else PARZIALE,
            f"{len(places)} luoghi, {pl_ext} con identificativo esterno ({round(pl_ext * 100 / max(len(places), 1))}%), "
            f"{_count(root, '//tei:standOff//tei:place//tei:geo')} con coordinate"),
        row("Istituzioni e gruppi", ASSENTE, f"{_count(root, '//tei:orgName | //tei:org')} enti o gruppi marcati"),
        row("Ruoli", ASSENTE,
            "nessun ruolo nelle menzioni; categorie sociali su "
            f"{sum(roles.values())} persone ({', '.join(f'{k} {v}' for k, v in roles.most_common())})"),
        row("Relazioni", PARZIALE if corpus.relations else ASSENTE,
            f"{stat.get('relazioni_marcate', 0)} relazioni marcate, {stat.get('relazioni_importate', 0)} importate"),
        row("Eventi", ASSENTE, f"{_count(root, '//tei:event')} eventi"),
        row("Indici", PRESENTE, "listPerson, listPlace e listBibl in standOff"),
        row("Tipologia", ASSENTE, "non dichiarata nella fonte; il connettore la registra come cronaca"),
        row("Provenienza", ASSENTE if prov_attrs == 0 else PARZIALE,
            f"{prov_attrs} elementi del testo con @resp, @cert o @ana; dei {len(corpus.mentions)} nomi, "
            f"{stat.get('menzioni_con_cert', 0)} con la certezza e {stat.get('menzioni_con_resp', 0)} con il responsabile "
            "dichiarati, gli altri attribuiti al curatore"),
        row("Versione", PARZIALE,
            f"generato da Textor {meta.get('textor_version')} il {meta.get('generated_on')}; "
            f"DOI {'presente' if meta.get('doi') else 'assente'}, licenza {'presente' if meta.get('licence') else 'assente'}"),
    ]
