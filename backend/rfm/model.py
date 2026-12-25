"""Modello dei dati comune del portale (versione prototipo).

Ogni fonte, narrativa o documentaria, viene ridotta a queste strutture:
entità (persone, luoghi, gruppi), segmenti di testo, menzioni e anomalie.
Le menzioni portano sempre provenienza, responsabile e certezza.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Optional


@dataclass
class Entity:
    id: str                      # identificativo interno del portale, es. "textor:pseudo-iamsilla#persona-42"
    kind: str                    # person | place | group
    label: str                   # forma preferita del nome
    source_id: str               # fonte che ha fornito la voce
    external_ids: list[str] = field(default_factory=list)   # Wikidata, VIAF, GeoNames...
    attrs: dict = field(default_factory=dict)               # es. categoria sociale
    # certezza che la fonte dichiara su un identificativo (REQ-CON-03): solo dove la dichiara, {identificativo: livello}
    ids_cert: dict[str, str] = field(default_factory=dict)


@dataclass
class Segment:
    id: str
    source_id: str
    level: str                   # sentence | paragraph | div
    div: str                     # sezione dell'edizione
    paragraph: int
    index: int                   # posizione progressiva nella fonte
    text: str
    # dove sta il passo nell'edizione d'origine, per citarlo e per proporre (REQ-CON-10): per Textor la chiave del
    # testo, il riferimento DTS «sezione.unità», il paragrafo dentro l'unità e la posizione nel suo testo
    rif: dict = field(default_factory=dict)


@dataclass
class Mention:
    id: str
    entity_id: str
    segment_id: str
    start: int                   # posizione nel testo del segmento
    end: int
    surface: str                 # forma che compare nel testo
    provenance: str              # prov-edition | prov-editorial | prov-inference | ...
    resp: str                    # chi ha prodotto la menzione (curatore, modulo)
    cert: str = "high"           # high | medium | low
    status: str = "non verificato"
    key: Optional[str] = None     # chiave normalizzata data dalla fonte
    same_as: Optional[str] = None # identificativo esterno indicato sulla menzione


@dataclass
class Relation:
    """Relazione tra due entità già marcata dalla fonte (REQ-ARR-17), agganciata a un passo."""
    type: str                    # codice del vocabolario del portale (config/relazioni.json)
    subject_id: str
    object_id: str
    segment_id: str
    provenance: str
    resp: str
    cert: str = "high"
    name: str = ""               # come la chiama la fonte


@dataclass
class Anomaly:
    id: str
    level: str                   # edizione | dati estratti | confronto | base dati
    rule: str
    severity: str                # alta | media | bassa | info
    target: str                  # entità, menzione o fonte coinvolta
    message: str
    evidence: dict = field(default_factory=dict)
    decision: str = ""           # accettare | tenere entrambi | adattare | rifiutare | rinviare
    decision_status: str = "automatica, non rivista"
    tiene_fuori: bool = False    # la decisione predefinita ha messo il dato fuori dalle reti o dalle analisi nel tempo


@dataclass
class Corpus:
    source_id: str
    meta: dict
    entities: dict[str, Entity] = field(default_factory=dict)
    segments: list[Segment] = field(default_factory=list)
    mentions: list[Mention] = field(default_factory=list)
    relations: list[Relation] = field(default_factory=list)
    # unità documentarie (fonti documentarie): chiave = Segment.div, valori con titolo, tipologia,
    # date come intervallo ISO (not_before/not_after), certezza e attributi (clausola, tradizione, luogo)
    documents: dict[str, dict] = field(default_factory=dict)
    # problemi di marcatura rilevati dal connettore: {level, rule, target, message, evidence};
    # la validazione li trasforma in anomalie con la decisione predefinita della politica
    issues: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "source_id": self.source_id,
            "meta": self.meta,
            "entities": [asdict(e) for e in self.entities.values()],
            "segments": [asdict(s) for s in self.segments],
            "mentions": [asdict(m) for m in self.mentions],
            "relations": [asdict(r) for r in self.relations],
            "documents": self.documents,
            "issues": self.issues,
        }
