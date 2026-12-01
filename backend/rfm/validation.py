"""Validazione di un'edizione importata.

Applica regole dichiarative e produce anomalie con una decisione
predefinita presa dalla politica (config/policy.json). Le decisioni sono
marcate 'automatica, non rivista': uno studioso puo' cambiarle in seguito.

Restituisce anche la "risoluzione" che le reti useranno:
- canonical: entita' ricondotte a un'altra (decisione 'adattare')
- excluded: entita' escluse dalle reti finche' non riviste ('rinviare')
- ignored_ids: identificativi esterni da non usare ('rinviare')
"""
from __future__ import annotations

import collections
import json
import re
from pathlib import Path

from rfm.model import Anomaly


class Validator:
    def __init__(self, policy_path: str | Path):
        self.policy = json.loads(Path(policy_path).read_text(encoding="utf-8"))
        self.anomalies: list[Anomaly] = []
        self.canonical: dict[str, str] = {}
        self.excluded: set[str] = set()
        self.ignored_ids: dict[str, set[str]] = collections.defaultdict(set)

    # regola non prevista dalla politica: l'importazione non si blocca, il dato resta fuori finché qualcuno decide
    FALLBACK = {"severity": "media", "decision": "rinviare"}

    def _add(self, level, rule, target, message, **evidence):
        p = self.policy["rules"].get(rule, self.FALLBACK)
        self.anomalies.append(Anomaly(
            id=f"A{len(self.anomalies) + 1:04d}", level=level, rule=rule, severity=p["severity"],
            target=target, message=message, evidence=evidence, decision=p["decision"],
        ))
        return p["decision"]

    def run(self, corpus) -> "Validator":
        ents = corpus.entities
        by_label = {e.label: e.id for e in ents.values()}

        # 1. voci di rinvio ("X vd. Y")
        for e in ents.values():
            m = re.search(r"\bvd\.\s+(.+)$", e.label)
            if m and m.group(1).strip() in by_label:
                target = by_label[m.group(1).strip()]
                if self._add("edizione", "voce_di_rinvio", e.id,
                             f"«{e.label}» rinvia a «{ents[target].label}»", rinvio=target) == "adattare":
                    self.canonical[e.id] = target

        # 2. identificativi esterni condivisi da piu' voci
        shared = collections.defaultdict(list)
        for e in ents.values():
            for x in e.external_ids:
                shared[(e.kind, x)].append(e.id)
        for (kind, x), ids in shared.items():
            ids = [i for i in ids if i not in self.canonical]   # gia' risolte come rinvio
            if len(ids) < 2:
                continue
            labels = [ents[i].label for i in ids]
            if kind == "person":
                d = self._add("edizione", "identificativo_condiviso_persone", ", ".join(ids),
                              f"Lo stesso identificativo per persone diverse: {' / '.join(labels)}",
                              identificativo=x, voci=labels)
                if d == "rinviare":
                    for i in ids:
                        self.ignored_ids[i].add(x)
            else:
                variant = any("oggi" in l for l in labels)
                rule = "identificativo_condiviso_luoghi_variante" if variant else "identificativo_condiviso_luoghi"
                d = self._add("edizione", rule, ", ".join(ids),
                              f"Lo stesso identificativo per luoghi: {' / '.join(labels)}",
                              identificativo=x, voci=labels)
                if d == "adattare":
                    keep = next(i for i in ids if "oggi" not in ents[i].label)
                    for i in ids:
                        if i != keep:
                            self.canonical[i] = keep
                elif d == "rinviare":
                    for i in ids:
                        self.ignored_ids[i].add(x)

        # 3. figure non storiche
        nh = set(self.policy["non_historical"]["external_ids"])
        for e in ents.values():
            if e.kind == "person" and nh.intersection(e.external_ids):
                if self._add("dati estratti", "figura_non_storica", e.id,
                             f"«{e.label}» non è un attore storico del racconto",
                             categoria=e.attrs.get("categoria")) == "rinviare":
                    self.excluded.add(e.id)

        # 4. menzioni: riferimenti rotti e sameAs mancanti
        missing = collections.Counter()
        for m in corpus.mentions:
            if not m.entity_id or m.entity_id not in ents:
                self._add("edizione", "riferimento_rotto", m.id, f"La menzione «{m.surface}» non punta a una voce dell'indice")
            elif ents[m.entity_id].external_ids and not m.same_as:
                missing[m.entity_id] += 1
        for eid, n in missing.items():
            self._add("edizione", "menzione_senza_sameAs", eid,
                      f"{n} {'menzione' if n == 1 else 'menzioni'} di «{ents[eid].label}» senza @sameAs, benché la voce abbia un identificativo",
                      menzioni=n)

        # 5. voci dell'indice mai menzionate nel testo
        used = {m.entity_id for m in corpus.mentions}
        for e in ents.values():
            if e.id not in used:
                self._add("dati estratti", "entita_senza_menzioni", e.id, f"«{e.label}» non compare nel testo")

        # 6. struttura e metadati
        types = sorted({s.div.split()[0] for s in corpus.segments})
        if len(types) > 1:
            self._add("edizione", "tipi_sezione_incoerenti", corpus.source_id,
                      f"Le sezioni usano tipi diversi: {', '.join(types)}", tipi=types)
        missing_meta = [k for k in ("doi", "licence") if not corpus.meta.get(k)]
        if missing_meta:
            self._add("edizione", "metadati_mancanti", corpus.source_id,
                      f"Metadati assenti nel file: {', '.join(missing_meta)}", mancanti=missing_meta)
        return self

    def canonical_id(self, eid: str) -> str:
        seen = set()
        while eid in self.canonical and eid not in seen:
            seen.add(eid)
            eid = self.canonical[eid]
        return eid
