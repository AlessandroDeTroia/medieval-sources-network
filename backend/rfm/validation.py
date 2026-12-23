"""Validazione di un'edizione importata.

Applica regole dichiarative e produce anomalie con una decisione
predefinita presa dalla politica (config/policy.json). Le decisioni sono
marcate 'automatica, non rivista': uno studioso puo' cambiarle in seguito.

Restituisce anche la "risoluzione" che le reti useranno:
- canonical: entita' ricondotte a un'altra (decisione 'adattare')
- excluded: entita' escluse dalle reti finche' non riviste ('rinviare')
- ignored_ids: identificativi esterni da non usare ('rinviare')
- dates_held: documenti la cui data resta fuori dalle analisi ('rifiutare' o 'rinviare')

Le segnalazioni dei connettori (``Corpus.issues``, es. marcature di tipo sbagliato) passano
dalla stessa politica: una decisione 'rinviare' su un'entità la esclude dalle reti.
Le date dei documenti si controllano come intervalli: inizio non successivo alla fine,
anni plausibili per il corpus (``date_bounds`` della politica) e arco dichiarato dall'edizione.
"""
from __future__ import annotations

import collections
import json
import re
from datetime import date
from pathlib import Path

from rfm.model import Anomaly

# metadati che ogni edizione dovrebbe dichiarare (REQ-VAL-15): codice nelle prove, nome nel messaggio, campi di
# ``Corpus.meta`` che lo contengono (ne basta uno). La data è quella dichiarata dal file, anche incompleta:
# «generated_on» vale solo per le fonti vive, dove misura il ritardo del portale
METADATI = (
    ("doi", "DOI", ("doi",)),
    ("licence", "licenza", ("licence",)),
    ("version", "versione", ("version", "textor_version")),
    ("date", "data", ("data_edizione", "generated_on")),
)


def metadati_mancanti(meta: dict) -> list[str]:
    """Codici dei metadati che l'edizione non dichiara."""
    return [codice for codice, _nome, campi in METADATI if not any(meta.get(c) for c in campi)]


class Validator:
    def __init__(self, policy_path: str | Path):
        self.policy = json.loads(Path(policy_path).read_text(encoding="utf-8"))
        self.anomalies: list[Anomaly] = []
        self.canonical: dict[str, str] = {}
        self.excluded: set[str] = set()
        self.ignored_ids: dict[str, set[str]] = collections.defaultdict(set)
        self.dates_held: set[str] = set()

    # regola non prevista dalla politica: l'importazione non si blocca, il dato resta fuori finché qualcuno decide
    FALLBACK = {"severity": "media", "decision": "rinviare"}
    # segnalazioni dei connettori che riguardano la data di un documento
    DATE_RULES = {"data_non_normalizzabile", "clausola_discordante", "indizione_discordante", "anno_di_regno_discordante"}

    def _add(self, level, rule, target, message, **evidence):
        p = self.policy["rules"].get(rule, self.FALLBACK)
        self.anomalies.append(Anomaly(
            id=f"A{len(self.anomalies) + 1:04d}", level=level, rule=rule, severity=p["severity"],
            target=target, message=message, evidence=evidence, decision=p["decision"],
        ))
        return p["decision"]

    def _fuori(self, insieme: set[str], target: str) -> None:
        """L'ultima anomalia tiene ``target`` fuori dalle reti (o la sua data fuori dalle analisi): lo si ricorda anche
        sull'anomalia, perché il dato rientri solo quando nessuna lo trattiene più (REQ-VAL-D7)."""
        insieme.add(target)
        self.anomalies[-1].tiene_fuori = True

    def run(self, corpus) -> "Validator":
        ents = corpus.entities
        by_label = {e.label: e.id for e in ents.values()}

        # 0. segnalazioni del connettore (marcatura), con la decisione della politica
        for issue in getattr(corpus, "issues", []):
            d = self._add(issue["level"], issue["rule"], issue["target"], issue["message"], **issue.get("evidence", {}))
            if d == "rinviare" and issue["target"] in ents:
                self._fuori(self.excluded, issue["target"])
            if d in ("rinviare", "rifiutare") and issue["rule"] in self.DATE_RULES:
                self._fuori(self.dates_held, issue["target"])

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
                    self._fuori(self.excluded, e.id)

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
        used |= {d.get("attrs", {}).get("luogo") for d in getattr(corpus, "documents", {}).values()}   # luogo di redazione
        for e in ents.values():
            if e.id not in used:
                self._add("dati estratti", "entita_senza_menzioni", e.id, f"«{e.label}» non compare nel testo")

        # 6. date dei documenti
        self._check_dates(corpus)

        # 7. struttura e metadati
        types = sorted({s.div.split()[0] for s in corpus.segments})
        if len(types) > 1:
            self._add("edizione", "tipi_sezione_incoerenti", corpus.source_id,
                      f"Le sezioni usano tipi diversi: {', '.join(types)}", tipi=types)
        missing_meta = metadati_mancanti(corpus.meta)
        if missing_meta:
            nomi = [nome for codice, nome, _campi in METADATI if codice in missing_meta]
            self._add("edizione", "metadati_mancanti", corpus.source_id,
                      f"Metadati assenti nel file: {', '.join(nomi)}", mancanti=missing_meta)
        return self

    def _check_dates(self, corpus) -> None:
        docs = getattr(corpus, "documents", {})
        if not docs:
            return
        bounds = self.policy.get("date_bounds", {})
        lo, hi = bounds.get("min_year"), bounds.get("max_year")
        arc = corpus.meta.get("arco_cronologico")
        undated, outside_arc = [], []
        for key, d in docs.items():
            nb = date.fromisoformat(d["not_before"]) if d.get("not_before") else None
            na = date.fromisoformat(d["not_after"]) if d.get("not_after") else None
            if not (nb or na):
                undated.append(d.get("xml_id", key))
                continue
            if nb and na and nb > na:
                if self._add("dati estratti", "intervallo_date_invertito", key,
                             f"La data iniziale {nb} segue quella finale {na}", inizio=str(nb), fine=str(na)) \
                        in ("rifiutare", "rinviare"):
                    self._fuori(self.dates_held, key)
                continue
            years = [x.year for x in (nb, na) if x]
            if (lo and min(years) < lo) or (hi and max(years) > hi):
                if self._add("dati estratti", "data_implausibile", key,
                             f"Anno {min(years)}–{max(years)} fuori dall'intervallo plausibile {lo}–{hi}",
                             anni=years, limiti=[lo, hi]) in ("rifiutare", "rinviare"):
                    self._fuori(self.dates_held, key)
                continue
            if arc and (min(years) < arc[0] or max(years) > arc[1]):
                outside_arc.append(d.get("xml_id", key))
                self._add("dati estratti", "data_fuori_arco_edizione", key,
                          f"Data {nb or ''}–{na or ''} fuori dall'arco dichiarato dall'edizione ({arc[0]}–{arc[1]})",
                          anni=years, arco=arc)
        if undated:
            self._add("dati estratti", "documenti_senza_data", corpus.source_id,
                      f"{len(undated)} documenti su {len(docs)} senza data normalizzata",
                      documenti=len(undated), esempi=undated[:50])

    def canonical_id(self, eid: str) -> str:
        seen = set()
        while eid in self.canonical and eid not in seen:
            seen.add(eid)
            eid = self.canonical[eid]
        return eid
