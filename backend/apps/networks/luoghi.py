"""Legami persona–luogo per tipo, per la mappa di Esplora (REQ-ARR-23, REQ-UI-15, REQ-ANA-04, REQ-ANA-22).

La co-presenza nel testo («citati insieme») si legge dalla rete a due tipi di nodi; qui ci sono gli altri tipi,
ciascuno con il suo significato scritto (docs/persone-e-luoghi.md):

- le **relazioni dei passi** verso un luogo (vocabolario comune, tipi con ``oggetto: luogo``: ufficio o
  giurisdizione, signoria, origine, possesso, presenza), nello stesso ambito, periodo, vista e scelta sulle inferenze di Esplora;
- le **presenze dei sovrani** dai Regesta Imperii (dati esterni, non da un passo): solo quelle che la scheda già
  mostra, cioè non rifiutate e collegate a un luogo del portale, e solo per le schede citate nelle fonti scelte con gli
  stessi filtri della rete (periodo e menzioni inferite, REQ-ANA-33).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date

from apps.factoids.models import Mention, Provenance
from apps.networks.durata import prolunga
from apps.networks.vita import filtro as filtro_vita
from apps.prosopography.models import DatoEsterno, Entity
from apps.prosopography.vista import Vista
from rfm.durata import allarga

#: tipo dei dati esterni di presenza
PRESENZA = "presenza"
SIGNIFICATO_PRESENZA = ("secondo i Regesta Imperii il sovrano era nel luogo il giorno di un atto (luogo di emissione): "
                        "è un dato esterno, non un passo delle fonti scelte")
#: legami restituiti uno per uno; oltre, solo i conteggi
ELENCO = 20000
PROVE = 5


def _data(s) -> date | None:
    try:
        return date.fromisoformat(str(s)[:10]) if s else None
    except ValueError:
        return None


def _nel_periodo(da: date | None, a: date | None, periodo) -> bool:
    if not periodo:
        return True
    if da is None and a is None:
        return False                     # senza data non si mette in un periodo scelto
    da, a = da or a, a or da
    return not (a < periodo[0] or da > periodo[1])


def _documenti_nel_periodo(versions, periodo, ereditate: bool) -> set[int]:
    """I documenti che la rete conta nel periodo: con data propria, o ereditata se lo si è chiesto (REQ-ARR-26)."""
    from apps.sources.models import Document
    docs = Document.objects.filter(version__in=versions)
    dentro = {pk for pk, da, a in docs.values_list("pk", "date_not_before", "date_not_after") if _nel_periodo(da, a, periodo)}
    if ereditate:
        from apps.sources.datazione import per_documento
        dentro |= {pk for pk, d in per_documento(docs).items() if d is not None and d.ereditata and _nel_periodo(d.da, d.a, periodo)}
    return dentro


def raccogli(versions, p: dict) -> dict:
    """Tipi (con significato e numero di coppie), legami aggregati per persona, luogo e tipo, luoghi con coordinate.

    Ogni legame è ``[persona, luogo, tipo, attestazioni, validate, prove]``: le prove sono fattoidi (``f…``) o dati
    esterni (``e…``), al massimo ``PROVE``.
    """
    from apps.factoids.multilivello import dichiarate, vocabolario
    from apps.networks.explore import spec_for
    from apps.networks.services import period_bounds

    spec = spec_for(p)
    periodo = period_bounds(spec.filters)
    vista = Vista.da_filtri(spec.filters)                        # con le presenze d'ufficio tolte, se chiesto (REQ-RET-13)
    _, vocab = vocabolario()
    tipi_luogo = {c: t for c, t in vocab.items() if t.get("oggetto") == "luogo" and not t.get("generale")}
    soggetti = [k for k in p["tipi"] if k != "place"] or ["person"]

    conta: dict[tuple, list] = {}

    def aggiungi(a: int, b: int, tipo: str, validato: bool, prova: str):
        x = conta.setdefault((a, b, tipo), [0, 0, []])
        x[0] += 1
        x[1] += int(validato)
        if len(x[2]) < PROVE:
            x[2].append(prova)

    vivi = filtro_vita(spec.filters, vista, periodo)             # «solo persone in vita» (REQ-ANA-35)
    fuori: Counter = Counter()
    da_rivedere: Counter = Counter()
    legami, tipo_scheda = dichiarate(versions, [*soggetti, "place"], p["inferenze"], periodo, vista, esterni="no",
                                     vivi=vivi, durate=p["durate"], da_rivedere=da_rivedere)
    quante = p["durate"]["interazioni"] if periodo else 1          # una presenza dura quanto le altre interazioni (REQ-RET-10)
    largo = allarga(periodo, quante)
    if not p["inferenze"]:
        # i legami trovati dal modulo delle relazioni e non ancora rivisti: si dice quanti sono, per includerli;
        # solo quelli che entrerebbero davvero, cioè del periodo scelto e tra i tipi di scheda della rete
        fuori["inferenze_non_riviste"] = sum(n for t, n in da_rivedere.items() if t in tipi_luogo)
    for x in legami:
        if x.tipo not in tipi_luogo:
            continue
        a, b = x.a, x.b
        if tipo_scheda.get(a) == "place" and tipo_scheda.get(b) != "place":
            a, b = b, a
        if tipo_scheda.get(b) != "place" or tipo_scheda.get(a) == "place":
            continue
        aggiungi(a, b, x.tipo, x.validato, x.prova[0])

    # presenze dei Regesta Imperii, come nella scheda: non rifiutate e con il luogo del portale
    esclusi = vista.esclusi_comuni()
    presenze = list(DatoEsterno.objects.filter(tipo=DatoEsterno.Tipo.PRESENZA, oggetto__isnull=False,
                                               entita__kind__in=soggetti)
                    .exclude(stato=DatoEsterno.Stato.RIFIUTATO)
                    .values_list("pk", "entita_id", "oggetto_id", "stato", "tempo", "anno_da", "anno_a"))
    if presenze:
        canon = {e: vista.canonico(e) for e in {r[1] for r in presenze} | {r[2] for r in presenze}}
        menzioni = Mention.objects.filter(segment__document__version__in=versions,
                                          entity_id__in=vista.alias(set(canon.values()))).nelle_reti()
        if not p["inferenze"]:
            menzioni = menzioni.exclude(provenance=Provenance.INFERENCE)
        coppie_menzioni = menzioni.values_list("entity_id", "segment__document_id").distinct()
        nel_periodo = _documenti_nel_periodo(versions, largo, p["date"] == "ereditate") if periodo else None
        citati = {vista.canonico(e) for e, doc in coppie_menzioni if nel_periodo is None or doc in nel_periodo}
        for pk, e, o, stato, tempo, anno_da, anno_a in presenze:
            a, b = canon[e], canon[o]
            if a not in citati or vista.esclusa_id(e, a, esclusi) or vista.esclusa_id(o, b, esclusi):
                continue
            da = _data((tempo or {}).get("da")) or (date(anno_da, 1, 1) if anno_da else None)
            al = _data((tempo or {}).get("a")) or (date(anno_a, 12, 31) if anno_a else None)
            if not _nel_periodo(da, al, largo):
                fuori["presenze_fuori_periodo"] += 1
                continue
            if vivi and not vivi.ammette(a, da, prolunga(al or da, quante)):
                fuori["non_in_vita"] += 1
                continue
            aggiungi(a, b, PRESENZA, stato == DatoEsterno.Stato.ACCETTATO, f"e{pk}")

    coppie: dict[str, int] = defaultdict(int)
    for (_, _, tipo) in conta:
        coppie[tipo] += 1
    tipi = [{"codice": c, "etichetta": t["label"], "significato": t.get("significato", ""), "origine": "fonte",
             "coppie": coppie.get(c, 0)} for c, t in tipi_luogo.items()]
    tipi.append({"codice": PRESENZA, "etichetta": "presenza (Regesta Imperii)", "significato": SIGNIFICATO_PRESENZA,
                 "origine": "esterno", "coppie": coppie.get(PRESENZA, 0)})

    ordinati = sorted(conta.items(), key=lambda kv: (-kv[1][0], kv[0]))
    elenco = [[a, b, tipo, n, v, prove] for (a, b, tipo), (n, v, prove) in ordinati[:ELENCO]]
    luoghi_usati = {r[1] for r in elenco}
    luoghi = [{"id": e.pk, "label": e.label, "lat": e.latitude, "lon": e.longitude}
              for e in Entity.objects.filter(pk__in=luoghi_usati, latitude__isnull=False, longitude__isnull=False)
              .order_by("label")]
    nomi = dict(Entity.objects.filter(pk__in={r[0] for r in elenco}).values_list("pk", "label"))
    return {"tipi": tipi, "legami": elenco, "totale": len(conta), "luoghi": luoghi,
            "persone": {str(k): v for k, v in sorted(nomi.items())},
            "senza_coordinate": len(luoghi_usati) - len(luoghi), "fuori": {k: v for k, v in fuori.items() if v}}


def legami_luoghi(versions, p: dict) -> dict:
    """:func:`raccogli` dalla cache: non dipende da persone scelte, raggio e limite."""
    from apps.networks.cache import memorizza
    from apps.networks.explore import spec_for
    chiave = {"versioni": sorted((v.pk, v.sha256) for v in versions), "tipi": p["tipi"], "inferenze": p["inferenze"],
              "dal": p["dal"], "al": p["al"], "date": p["date"], "vita": p["vita"], "durate": p["durate"], "regola": 3,       # 3: con la durata dei legami
              "ufficio": spec_for(p).filters.get("ufficio"),
              "vista": None if p["vista"].vuota else p["vista"].impronta()}
    return memorizza("legami-luoghi", chiave, lambda: raccogli(versions, p))[0]
