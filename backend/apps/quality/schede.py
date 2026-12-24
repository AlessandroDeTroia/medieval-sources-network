"""Schede di qualità di corpus e reti, sui dati di adesso (REQ-QUA-09). Le regole sono in ``rfm.schede_qualita``.

Un corpus è il portale, una raccolta, un gruppo o una scelta di fonti; una rete è quella che Esplora mostra o una rete
salvata. La scheda di una rete porta con sé quella delle edizioni da cui viene: la qualità di una rete non è migliore
di quella delle sue fonti (docs/qualita.md).

A chi legge senza account (portale riservato) la scheda arriva senza lo stato della revisione, come le fonti
(config.pubblico): né esiti, né anomalie, né indicatori che le contano, né livelli rispetto alle soglie.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import re

import networkx as nx
from django.core.cache import cache
from django.db.models import Count
from django.utils import timezone

from apps.networks import explore as ex
from apps.networks.models import NetworkRun
from apps.prosopography.models import Entity, ExternalId
from apps.prosopography.schede import SCHEMI_DELLA_FONTE
from apps.quality.insiemi import Insieme, insiemi, riassumi, testi
from apps.sources.models import Document, SourceVersion
from apps.sources.versioni import versioni_in_uso
from rfm import schede_qualita as regole

#: gli indicatori che non dicono nulla della revisione
INDICATORI_PUBBLICI = ("tracciabilita", "integrita", "persone_identificate", "luoghi_identificati", "copertura_profilo",
                       "conformita_schema", "metadati_fair")
#: ciò che di un indicatore dice com'è rispetto alle soglie
DELLE_SOGLIE = ("livello", "livelli", "attenzione", "critico", "solo_pubblicazione")
TIPI_DOCUMENTO = 12
DURATA_STRUTTURA = 7 * 24 * 3600


# ---------------------------------------------------------------- le edizioni
def _doi(v: SourceVersion) -> str:
    return re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", (v.doi or str((v.meta or {}).get("doi") or "")).strip(), flags=re.I)


def _edizioni(versioni: list[SourceVersion], per_versione: dict[int, dict], identificate: dict[int, int]) -> list[dict]:
    from config.pubblico import licenza, testo_aperto
    conti = testi([v.pk for v in versioni])
    righe = []
    for v in versioni:
        meta, c, s = v.meta or {}, conti[v.pk], per_versione[v.pk]
        righe.append({
            "id": v.pk, "fonte": v.source_id, "titolo": v.source.title, "portale": v.source.portal,
            "indirizzo": v.source.portal_url, "curatori": v.source.editor, "tipo": v.source.kind,
            "licenza": licenza(v), "licenza_aperta": testo_aperto(v), "doi": _doi(v),
            "versione": str(v.label or meta.get("version") or meta.get("textor_version") or ""),
            "data_edizione": str(meta.get("data_edizione") or meta.get("generated_on") or ""),
            "importata": v.retrieved_at.date().isoformat(), "sha256": v.sha256,
            "conforme": (v.indicators or {}).get("conformita_schema"),
            "dal": c["dal"], "al": c["al"], "documenti": c["documenti"], "menzioni": c["menzioni"],
            "persone": s.get("persone", 0), "luoghi": s.get("luoghi", 0), "identificate": identificate.get(v.pk, 0),
        })
    return righe


def _corpo(insieme: Insieme) -> dict:
    """Le parti comuni alle due schede: contenuto, edizioni, indicatori, FAIR, revisione."""
    r = riassumi([insieme])[0]
    versioni = list(SourceVersion.objects.filter(pk__in=insieme.versioni).select_related("source")
                    .defer("diagnosis", "confronto", "schema", "evaluation").order_by("source__title", "pk"))
    edizioni = _edizioni(versioni, r["per_versione"], r["identificate_per_versione"])
    return {
        "insieme": r["insieme"], "indicatori": r["indicatori"], "edizioni": edizioni, "fair": regole.fair(edizioni),
        "revisione": {"esiti": r["esiti"], "trattenute": r["trattenute"], "anomalie": r["anomalie"]},
    }


def _chiudi(scheda: dict, visitatore: bool) -> dict:
    """L'impronta sui contenuti che vedono tutti, poi, per un visitatore, via ciò che riguarda la revisione."""
    pubblica = _pubblica(scheda)
    scheda["impronta"] = regole.impronta({k: v for k, v in pubblica.items() if k not in ("creata", "indirizzo")})
    return {**pubblica, "impronta": scheda["impronta"]} if visitatore else scheda


def _pubblica(scheda: dict) -> dict:
    insieme = {k: v for k, v in scheda["insieme"].items() if k != "riviste"}
    for t in ("persone", "luoghi", "gruppi"):
        insieme[t] = {k: v for k, v in insieme[t].items() if k != "provvisorie"}
    indicatori = []
    for r in scheda["indicatori"]:
        if r["code"] in INDICATORI_PUBBLICI:
            r = {k: v for k, v in r.items() if k not in DELLE_SOGLIE}
            if r["peggiore"]:
                r["peggiore"] = {k: v for k, v in r["peggiore"].items() if k != "livello"}
            indicatori.append(r)
    return {**{k: v for k, v in scheda.items() if k != "revisione"}, "insieme": insieme, "indicatori": indicatori}


# ---------------------------------------------------------------- corpus
def _ambito(query, tutti: list[Insieme]) -> Insieme:
    """L'insieme chiesto: ``fonti`` (id separati da virgole), ``raccolta`` (slug), ``gruppo`` (id); niente, il portale."""
    if fonti := str(query.get("fonti") or "").strip():
        try:
            ids = sorted({int(x) for x in fonti.split(",") if x.strip()})
        except ValueError as exc:
            raise ex.ScopeError("«fonti» vuole numeri separati da virgole") from exc
        versioni = versioni_in_uso(ids)
        if not versioni:
            raise ex.ScopeError("nessuna edizione importata nell'ambito scelto")
        nome = versioni[0].source.title if len(versioni) == 1 else ""
        return Insieme("fonti", nome, versioni=sorted(v.pk for v in versioni))
    raccolta, gruppo = str(query.get("raccolta") or "").strip(), str(query.get("gruppo") or "").strip()
    for i in tutti:
        if (i.tipo, i.slug) == ("raccolta", raccolta) or (i.tipo, str(i.id)) == ("gruppo", gruppo):
            return i
        if i.tipo == "portale" and not raccolta and not gruppo and i.versioni:
            return i
    raise ex.ScopeError("nessuna edizione importata nell'ambito scelto")


def scheda_corpus(query, visitatore: bool = False) -> dict:
    """La scheda di un insieme di edizioni (Gebru et al. 2021; Alkemade et al. 2023)."""
    tutti = insiemi()
    i = _ambito(query, tutti)
    corpo = _corpo(i)
    tipi = list(Document.objects.filter(version__in=i.versioni).exclude(doc_type="").order_by().values_list("doc_type")
                .annotate(n=Count("pk")).order_by("-n", "doc_type"))
    chiave = {"raccolta": f"?raccolta={i.slug}", "gruppo": f"?gruppo={i.id}",
              "fonti": "?fonti=" + ",".join(str(e["fonte"]) for e in sorted(corpo["edizioni"], key=lambda e: e["fonte"]))}
    scheda = _chiudi({
        "genere": "corpus", "creata": timezone.localdate().isoformat(), "indirizzo": "/qualita" + chiave.get(i.tipo, ""),
        "ambito": {"tipo": i.tipo, "id": i.id, "slug": i.slug, "nome": i.nome, "descrizione": i.descrizione},
        "tipi_documento": [{"tipo": t, "n": n} for t, n in tipi[:TIPI_DOCUMENTO]], "altri_tipi": len(tipi[TIPI_DOCUMENTO:]),
        **corpo}, visitatore)
    # le altre schede tra cui scegliere: non fanno parte di questa, e la sua impronta non ne dipende
    return {**scheda, "insiemi": [{"tipo": x.tipo, "id": x.id, "slug": x.slug, "nome": x.nome, "edizioni": len(x.versioni)}
                                  for x in tutti]}


# ---------------------------------------------------------------- reti
def _grafo(nodi: list, archi: list) -> nx.Graph:
    g = nx.Graph()
    g.add_nodes_from(n[0] for n in nodi)
    g.add_edges_from((a, b) for a, b, *_ in archi)
    return g


def _struttura(sha256: str, nodi: list, archi: list) -> dict:
    """In cache per impronta della rete: a parità di impronta e di nodi la struttura è la stessa."""
    chiave = f"scheda-rete:{sha256}:{len(nodi)}"
    if not sha256 or (s := cache.get(chiave)) is None:
        s = regole.struttura(_grafo(nodi, archi))
        if sha256:
            cache.set(chiave, s, DURATA_STRUTTURA)
    return s


def _nodi(nodi: list) -> dict:
    """Chi sono i nodi: quanti per tipo, quanti identificati, quanto le loro menzioni sono dedotte da un modulo."""
    ids = [n[0] for n in nodi]
    identificati = set(ExternalId.objects.filter(entity_id__in=ids, ignored=False).exclude(scheme__in=SCHEMI_DELLA_FONTE)
                       .values_list("entity_id", flat=True))
    identificati |= set(Entity.objects.filter(merged_into_id__in=ids, external_ids__ignored=False)
                        .exclude(external_ids__scheme__in=SCHEMI_DELLA_FONTE).values_list("merged_into_id", flat=True))
    per_tipo: dict[str, int] = {}
    for n in nodi:
        per_tipo[n[3] if len(n) > 3 and n[3] else ""] = per_tipo.get(n[3] if len(n) > 3 and n[3] else "", 0) + 1
    return {"per_tipo": per_tipo, "identificati": len(identificati & set(ids)), "menzioni": sum(n[2] or 0 for n in nodi),
            "inferite": sum((n[4] if len(n) > 4 else 0) or 0 for n in nodi)}


def _rete(nome: str, dati: dict, versioni: list[int], indirizzo: str, visitatore: bool, **altro) -> dict:
    params = dati["params"]
    filtri = {k: v for k, v in (params.get("filtri") or {}).items() if k != "decisioni"}
    return _chiudi({
        "genere": "rete", "creata": timezone.localdate().isoformat(), "indirizzo": indirizzo,
        "ambito": {"tipo": "rete", "id": altro.get("rete"), "slug": "", "nome": nome, "descrizione": ""},
        "costruzione": {"metodo": params["metodo"], "unita": params["unita"], "tipi": params["tipi"],
                        "inferenze": params["include_inferenze"], "filtri": filtri,
                        "vista_personale": bool((params.get("filtri") or {}).get("decisioni")), "sha256": dati["sha256"]},
        "struttura": _struttura(dati["sha256"], dati["nodes"], dati["edges"]), "nodi": _nodi(dati["nodes"]),
        **altro, **_corpo(Insieme("fonti", versioni=versioni))}, visitatore)


def scheda_esplorazione(query, utente=None, visitatore: bool = False) -> dict:
    """La scheda della rete che Esplora mostra con gli stessi parametri (Bagrow, Ahn 2022)."""
    from urllib.parse import urlencode
    r = ex.explore(query, utente)
    parametri = {k: v for k, v in sorted(query.items()) if k not in ("tipo", "formato") and v not in ("", None)}
    return _rete("", r, sorted(int(v) for v in r["params"]["versioni"]), "/qualita?" + urlencode({"tipo": "rete", **parametri}),
                 visitatore, rete=None, calcolata=None, ridotta=r["ridotta"],
                 esclusi=r["esclusi"], persone=[p["label"] for p in r["persone"]])


def scheda_rete(run: NetworkRun, visitatore: bool = False) -> dict:
    """La scheda di una rete salvata: sempre intera, sulle versioni con cui fu calcolata, anche se oggi se ne usano altre."""
    dati = {"params": run.params, "sha256": run.sha256, "nodes": run.nodes, "edges": run.edges}
    return _rete(run.spec.name, dati, sorted(run.versions.values_list("pk", flat=True)), f"/qualita?rete={run.pk}", visitatore,
                 rete=run.pk, calcolata=run.created_at.date().isoformat(), ridotta=None, esclusi=None, persone=[])
