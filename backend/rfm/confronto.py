"""Confronto tra due versioni della stessa fonte e regressioni (REQ-VAL-16, REQ-AGG-02).

Una nuova versione di un'edizione digitale può correggere errori ma anche introdurne: testo che sparisce,
menzioni perse, identificativi esterni tolti, voci che cambiano tipo. Il confronto rende visibili questi
cambiamenti invece di sostituire in silenzio la versione precedente; un cambiamento non è per forza un
errore, quindi ogni gruppo diventa un'anomalia che un amministratore decide.

Il metodo segue due indicazioni della letteratura sui dati versionati: distinguere che cosa è cambiato
(struttura, contenuto, identità degli oggetti) e non solo che il file è diverso (Klump et al. 2021,
doi:10.5334/dsj-2021-012), e trattare il peggioramento di una misura di qualità tra una consegna e la
successiva come un controllo esplicito, con una tolleranza dichiarata (Schelter et al. 2018,
doi:10.14778/3229863.3229867).

Come si appaiano gli oggetti:

- documenti per chiave della sezione o dell'unità (``Segment.div``);
- segmenti per identificativo; un segmento con identificativo nuovo ma testo identico (spazi normalizzati)
  a uno scomparso è «spostato», non rimosso;
- menzioni per segmento appaiato, posizione e forma; se il testo del segmento è cambiato, per segmento,
  forma e ordine di comparsa;
- entità per identificativo; quando un'entità scompare e tutte le sue menzioni passano a un'altra, le due
  si considerano la stessa voce rinominata per il controllo degli identificativi esterni.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import Counter, defaultdict

ESEMPI = 5


def _norm(t: str) -> str:
    return " ".join((t or "").split())


def _breve(t: str, n: int = 160) -> str:
    t = _norm(t)
    return t if len(t) <= n else t[:n - 1] + "…"


def appaia_segmenti(vecchi, nuovi) -> tuple[dict[str, str], dict]:
    """Mappa id vecchio → id nuovo e i conti: uguali, testo cambiato, spostati, rimossi, aggiunti."""
    per_id = {s.id: s for s in nuovi}
    mappa, conti = {}, Counter()
    cambiati, rimasti = [], []
    for s in vecchi:
        n = per_id.get(s.id)
        if n is None:
            rimasti.append(s)
            continue
        mappa[s.id] = n.id
        if _norm(n.text) == _norm(s.text):
            conti["uguali"] += 1
        else:
            conti["testo_cambiato"] += 1
            cambiati.append((s, n))
    usati = set(mappa.values())
    per_testo = defaultdict(list)
    for n in nuovi:
        if n.id not in usati:
            per_testo[_norm(n.text)].append(n)
    rimossi = []
    for s in rimasti:
        lista = per_testo.get(_norm(s.text))
        if lista:
            n = lista.pop(0)
            mappa[s.id] = n.id
            usati.add(n.id)
            conti["spostati"] += 1
        else:
            rimossi.append(s)
    aggiunti = [n for n in nuovi if n.id not in usati]
    conti["rimossi"], conti["aggiunti"] = len(rimossi), len(aggiunti)
    return mappa, {"conti": dict(conti), "cambiati": cambiati, "rimossi": rimossi, "aggiunti": aggiunti}


def _chiavi_occorrenza(menzioni, seg_di) -> dict:
    """(segmento, forma, n-esima occorrenza) → menzione."""
    out, visti = {}, Counter()
    for m in sorted(menzioni, key=lambda m: (seg_di(m), m.start, m.end)):
        k = (seg_di(m), _norm(m.surface))
        out[(*k, visti[k])] = m
        visti[k] += 1
    return out


def confronta(vecchio, nuovo, esempi: int = ESEMPI) -> dict:
    """Che cosa cambia da ``vecchio`` a ``nuovo`` (due ``rfm.model.Corpus`` della stessa fonte)."""
    mappa, seg = appaia_segmenti(vecchio.segments, nuovo.segments)
    div_seg_nuovo = {s.id: s.div for s in nuovo.segments}

    # documenti
    dv, dn = set(vecchio.documents), set(nuovo.documents)
    if not dv and not dn:                         # cronache senza unità documentarie: le sezioni dei segmenti
        dv = {s.div for s in vecchio.segments}
        dn = {s.div for s in nuovo.segments}
    documenti = {"prima": len(dv), "dopo": len(dn), "rimossi": sorted(dv - dn), "aggiunti": sorted(dn - dv)}

    # segmenti, raggruppati per documento della versione precedente
    per_doc = defaultdict(lambda: {"testo_cambiato": [], "rimossi": []})
    for s, n in seg["cambiati"]:
        per_doc[s.div]["testo_cambiato"].append({"segmento": s.id, "prima": _breve(s.text), "dopo": _breve(n.text)})
    for s in seg["rimossi"]:
        per_doc[s.div]["rimossi"].append({"segmento": s.id, "testo": _breve(s.text)})
    segmenti = {"prima": len(vecchio.segments), "dopo": len(nuovo.segments),
                **{k: seg["conti"].get(k, 0) for k in ("uguali", "testo_cambiato", "spostati", "rimossi", "aggiunti")},
                "per_documento": {d: {k: {"n": len(v), "esempi": v[:esempi]} for k, v in x.items() if v}
                                  for d, x in sorted(per_doc.items())}}

    # menzioni
    ev, en = vecchio.entities, nuovo.entities
    seg_v = lambda m: mappa.get(m.segment_id, f"rimosso:{m.segment_id}")   # noqa: E731
    seg_n = lambda m: m.segment_id                                          # noqa: E731
    pos_n = {(m.segment_id, m.start, m.end, _norm(m.surface)): m for m in nuovo.mentions}
    occ_n = _chiavi_occorrenza(nuovo.mentions, seg_n)
    occ_v = _chiavi_occorrenza(vecchio.mentions, seg_v)
    occ_di = {id(m): k for k, m in occ_v.items()}
    usate: set[int] = set()
    coppie, rimosse = [], []
    for m in vecchio.mentions:
        n = pos_n.get((seg_v(m), m.start, m.end, _norm(m.surface)))
        if n is None or id(n) in usate:
            n = occ_n.get(occ_di[id(m)])
        if n is None or id(n) in usate:
            rimosse.append(m)
            continue
        usate.add(id(n))
        coppie.append((m, n))
    aggiunte = [n for n in nuovo.mentions if id(n) not in usate]

    def kind(ents, eid):
        e = ents.get(eid)
        return e.kind if e else "assente"

    def voce(ents, eid):
        e = ents.get(eid)
        return {"id": eid, "etichetta": e.label if e else "", "tipo": e.kind if e else "assente"}

    gruppi = defaultdict(list)
    uguali = 0
    for m, n in coppie:
        if m.entity_id == n.entity_id and kind(ev, m.entity_id) == kind(en, n.entity_id):
            uguali += 1
        else:
            gruppi[(m.entity_id, n.entity_id)].append(n.surface)
    cambi_tipo, cambi_entita, passaggi = [], [], Counter()
    for (a, b), forme in sorted(gruppi.items(), key=lambda x: (-len(x[1]), x[0])):
        g = {"da": voce(ev, a), "a": voce(en, b), "n": len(forme), "forme": sorted(set(forme))[:esempi]}
        if g["da"]["tipo"] != g["a"]["tipo"]:
            cambi_tipo.append(g)
            passaggi[f"{g['da']['tipo']}→{g['a']['tipo']}"] += len(forme)
        else:
            cambi_entita.append(g)
    rim_doc = defaultdict(list)
    seg_div_v = {s.id: s.div for s in vecchio.segments}
    for m in rimosse:
        rim_doc[seg_div_v.get(m.segment_id, "")].append({"forma": m.surface, "entita": voce(ev, m.entity_id)})
    menzioni = {"prima": len(vecchio.mentions), "dopo": len(nuovo.mentions), "uguali": uguali,
                "cambio_tipo": sum(g["n"] for g in cambi_tipo), "cambio_entita": sum(g["n"] for g in cambi_entita),
                "rimosse": len(rimosse), "aggiunte": len(aggiunte), "passaggi_di_tipo": dict(passaggi),
                "gruppi_cambio_tipo": cambi_tipo, "gruppi_cambio_entita": cambi_entita,
                "rimosse_per_documento": {d: {"n": len(v), "esempi": v[:esempi]} for d, v in sorted(rim_doc.items())},
                "aggiunte_per_documento": dict(Counter(div_seg_nuovo.get(n.segment_id, "") for n in aggiunte))}

    # entità e identificativi esterni; una voce scomparsa le cui menzioni vanno tutte a un'altra è la stessa voce
    destinazioni = defaultdict(set)
    for m, n in coppie:
        destinazioni[m.entity_id].add(n.entity_id)
    persi = []
    for eid, e in ev.items():
        if eid in en:
            altra = en[eid]
        elif len(destinazioni.get(eid, ())) == 1:
            altra = en.get(next(iter(destinazioni[eid])))
        else:
            altra = None
        if altra is None:
            continue
        via = sorted(set(e.external_ids) - set(altra.external_ids))
        if via:
            persi.append({"entita": voce(ev, eid), "ora": voce(en, altra.id), "persi": via,
                          "restano": sorted(altra.external_ids)})
    entita = {"prima": len(ev), "dopo": len(en),
              "rimosse": len(set(ev) - set(en)), "aggiunte": len(set(en) - set(ev)),
              "per_tipo_prima": dict(Counter(e.kind for e in ev.values())),
              "per_tipo_dopo": dict(Counter(e.kind for e in en.values())),
              "identificativi_persi": persi}

    stesso_testo = not (segmenti["testo_cambiato"] or segmenti["rimossi"] or segmenti["aggiunti"])
    return {"stesso_testo": stesso_testo, "documenti": documenti, "segmenti": segmenti,
            "menzioni": menzioni, "entita": entita}


def regressioni_indicatori(prima: dict, dopo: dict, soglie: list[dict], parametri: dict | None = None) -> list[dict]:
    """Indicatori peggiorati oltre la tolleranza (rapporti: differenza assoluta; numeri: relativa)."""
    p = parametri or {}
    tol_rapporto = p.get("tolleranza_rapporti", 0.01)
    tol_numero = p.get("tolleranza_numeri", 0.1)
    esclusi = set(p.get("indicatori_esclusi", ["ritardo_giorni"]))
    out = []
    for t in soglie:
        c = t["code"]
        a, b = (prima or {}).get(c), (dopo or {}).get(c)
        if c in esclusi or t.get("informative") or t.get("publication_only") or "direction" not in t:
            continue
        if a is None or b is None:
            continue
        diff = (a - b) if t["direction"] == "min" else (b - a)
        soglia = tol_rapporto if t.get("unit") == "ratio" else max(abs(a) * tol_numero, 1.0)
        if diff > soglia:
            out.append({"codice": c, "etichetta": t.get("label", c), "prima": a, "dopo": b,
                        "direzione": t["direction"], "tolleranza": round(soglia, 4)})
    return out


def segnalazioni(confronto: dict, precedente: str) -> list[dict]:
    """Le segnalazioni per la validazione: un'anomalia per gruppo di cambiamenti, con le prove."""
    if not confronto or "documenti" not in confronto:
        return []
    out = []
    base = {"versione_precedente": precedente}
    for d in confronto["documenti"]["rimossi"]:
        out.append({"level": "confronto", "rule": "regressione_documento_rimosso", "target": f"documento:{d}",
                    "message": f"Il documento «{d}» c'era nella versione precedente e manca in questa", "evidence": base})
    for d, x in confronto["segmenti"]["per_documento"].items():
        if "testo_cambiato" in x:
            out.append({"level": "confronto", "rule": "regressione_testo_cambiato", "target": f"testo:{d}",
                        "message": f"In «{d}» cambia il testo di {x['testo_cambiato']['n']} segmenti",
                        "evidence": {**base, **x["testo_cambiato"]}})
        if "rimossi" in x and d not in confronto["documenti"]["rimossi"]:
            out.append({"level": "confronto", "rule": "regressione_segmenti_rimossi", "target": f"segmenti:{d}",
                        "message": f"In «{d}» mancano {x['rimossi']['n']} segmenti della versione precedente",
                        "evidence": {**base, **x["rimossi"]}})
    m = confronto["menzioni"]
    for d, x in m["rimosse_per_documento"].items():
        if d in confronto["documenti"]["rimossi"]:
            continue
        out.append({"level": "confronto", "rule": "regressione_menzioni_rimosse", "target": f"menzioni:{d}",
                    "message": f"In «{d}» mancano {x['n']} menzioni della versione precedente",
                    "evidence": {**base, **x}})
    for g in m["gruppi_cambio_tipo"]:
        out.append({"level": "confronto", "rule": "cambio_tipo_menzioni", "target": f"voce:{g['da']['id']}->{g['a']['id']}",
                    "message": f"{g['n']} menzioni passano da «{g['da']['etichetta']}» ({g['da']['tipo']}) "
                               f"a «{g['a']['etichetta']}» ({g['a']['tipo']})", "evidence": {**base, **g}})
    for g in m["gruppi_cambio_entita"]:
        out.append({"level": "confronto", "rule": "cambio_voce_menzioni", "target": f"voce:{g['da']['id']}->{g['a']['id']}",
                    "message": f"{g['n']} menzioni passano da «{g['da']['etichetta']}» a «{g['a']['etichetta']}»",
                    "evidence": {**base, **g}})
    for x in confronto["entita"]["identificativi_persi"]:
        out.append({"level": "confronto", "rule": "regressione_identificativi", "target": f"identificativi:{x['entita']['id']}",
                    "message": f"«{x['entita']['etichetta']}» perde {', '.join(x['persi'])}", "evidence": {**base, **x}})
    return out + segnalazioni_indicatori(confronto.get("indicatori", []), precedente)


def segnalazioni_indicatori(righe: list[dict], precedente: str) -> list[dict]:
    return [{"level": "confronto", "rule": "regressione_indicatore", "target": f"indicatore:{x['codice']}",
             "message": f"{x['etichetta']}: da {x['prima']} a {x['dopo']} (tolleranza {x['tolleranza']})",
             "evidence": {"versione_precedente": precedente, **x}} for x in righe]
