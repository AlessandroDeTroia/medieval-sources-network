"""API pubblica: rete attorno a una persona, passi comuni a due schede e ricerca per parola nei testi (REQ-NF-16).

Rete e passi comuni danno gli stessi numeri di Esplora con le scelte di partenza (co-presenza nella stessa frase, senza
menzioni inferite, atti concordanti contati una volta), ma leggono solo le schede che servono invece dell'intera base.
Dei testi escono estratti di ESTRATTO caratteri al più, con fonte, documento e riferimento all'edizione.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import re
import unicodedata

from django.contrib.postgres.search import SearchQuery, SearchVector
from django.db import OperationalError, connection, transaction
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response

from apps.factoids.models import Mention, Provenance
from apps.networks.cache import memorizza
from apps.networks.livelli import passi_insieme
from apps.networks.services import collect_units, ego_filter, graph_from_units, riduci
from apps.prosopography import schede
from apps.prosopography.models import Entity
from apps.prosopography.vista import Vista
from apps.sources.models import Segment, SourceVersion

from .pubblica import NOME_TIPO, _busta, _documento, _numero, _pagina, _scheda, pubblica

ESTRATTO = 300
CONTESTO = 100                      # caratteri dell'estratto prima di ciò che si cerca
MASSIMO_NODI = 500
MASSIMO_PASSI = 1000                # passi trovati da una ricerca: oltre, va ristretta
MASSIMO_PAROLE = 8
MINIMO_INIZIO = 3                   # lettere prima dell'asterisco
TEMPO_RICERCA_MS = 5000
_PAROLA = re.compile(r"[^\W_]+")


class TroppoLunga(APIException):
    status_code = 503
    default_detail = "La ricerca richiede troppo tempo: aggiungere una parola, una fonte o un periodo."


def _periodo(q) -> dict:
    dal, al = _numero(q, "dal", None, 9999), _numero(q, "al", None, 9999)
    if dal and al and dal > al:
        raise ValidationError({"dal": "Viene dopo «al»."})
    return {k: v for k, v in (("dal", dal), ("al", al)) if v}


def _versioni(q) -> list[int]:
    """Le versioni in uso, o solo quella della fonte scelta."""
    versioni = schede.id_versioni_in_uso()
    if fonte := _numero(q, "fonte", None):
        versioni = list(SourceVersion.objects.filter(pk__in=versioni, source_id=fonte).values_list("pk", flat=True))
    return versioni


def _estratto(testo: str, da: int = 0) -> str:
    """Al più ESTRATTO caratteri intorno a ``da``, tagliati tra una parola e l'altra."""
    if len(testo) <= ESTRATTO:
        return testo
    i = max(0, min(da - CONTESTO, len(testo) - ESTRATTO + 2))
    j = i + ESTRATTO - 2                                       # due caratteri per i puntini
    if i and (spazio := testo.find(" ", i, max(i, da))) >= 0:
        i = spazio + 1
    if j < len(testo) and (spazio := testo.rfind(" ", da + 1, j)) > i:
        j = spazio
    return ("…" if i else "") + testo[i:j] + ("…" if j < len(testo) else "")


def _passo(s: Segment, da: int) -> dict:
    rif = s.riferimento or {}
    return {"estratto": _estratto(s.text, da), "fonte": s.document.version.source_id, "documento": _documento(s.document),
            # dove sta il passo nell'edizione d'origine: per Textor la chiave del testo e il riferimento DTS dell'unità
            "riferimento": {"testo": rif["testo"], "unita": rif.get("ref", "")} if rif.get("testo") else None}


def _segmenti(ids: list[int]) -> dict[int, Segment]:
    return Segment.objects.select_related("document__version").in_bulk(ids)


# ------------------------------------------------------------------ rete e passi comuni
@pubblica
def rete(request, pk: int):
    """Le persone citate nella stessa frase con questa, e i legami tra tutte loro: ``fonte``, ``dal``, ``al``."""
    e = _scheda(Vista.comune().canonico(pk), schede.id_versioni_in_uso())
    if e.kind != Entity.Kind.PERSON:
        raise ValidationError({"detail": "La rete si calcola attorno a una persona."})
    versioni, periodo = _versioni(request.query_params), _periodo(request.query_params)
    dati = memorizza("rete-ego", {"persona": e.pk, "versioni": versioni, **periodo},
                     lambda: _rete(e.pk, versioni, periodo))[0]
    return Response({"persona": {"id": e.pk, "nome": e.label}, **dati})


def _rete(pk: int, versioni: list[int], periodo: dict) -> dict:
    vista = Vista.comune()
    dal_testo = (Mention.objects.filter(segment__document__version_id__in=versioni).nelle_reti()
                 .exclude(provenance=Provenance.INFERENCE))
    vicini = dal_testo.filter(segment_id__in=dal_testo.filter(entity_id__in=vista.alias({pk})).values("segment_id"),
                              entity__kind=Entity.Kind.PERSON).values_list("entity_id", flat=True).distinct()
    entita = vista.alias({vista.canonico(v) for v in vicini})
    g = graph_from_units(collect_units(versioni, [Entity.Kind.PERSON], "sentence", False, periodo, entita))
    # fuori dalle reti, o mai citata nel periodo: non c'è una rete attorno a lei
    g, ridotta = riduci(ego_filter(g, pk) if pk in g else g.subgraph([]), MASSIMO_NODI, [pk])
    nodi = sorted(g.nodes(data=True), key=lambda x: (x[0] != pk, -x[1]["menzioni"], x[1]["label"], x[0]))
    legami = sorted((min(a, b), max(a, b), d["weight"]) for a, b, d in g.edges(data=True))
    return {"nodi": [{"id": n, "nome": d["label"], "tipo": NOME_TIPO[d["tipo"]], "menzioni": d["menzioni"]}
                     for n, d in nodi],
            "legami": [{"a": a, "b": b, "peso": w} for a, b, w in sorted(legami, key=lambda x: (-x[2], x[0], x[1]))],
            "nodi_totali": ridotta["nodi_totali"] if ridotta else len(nodi),
            "legami_totali": ridotta["archi_totali"] if ridotta else len(legami)}


@pubblica
def insieme(request, pk: int, altra: int):
    """Le frasi in cui due schede sono citate insieme (le prime venti): ``fonte``, ``dal``, ``al``."""
    in_uso, vista = schede.id_versioni_in_uso(), Vista.comune()
    a, b = (_scheda(vista.canonico(x), in_uso) for x in (pk, altra))
    if a.pk == b.pk:
        raise ValidationError({"detail": "Servono due schede diverse."})
    versioni, periodo = _versioni(request.query_params), _periodo(request.query_params)
    filtri = {"a": a.pk, "b": b.pk, **periodo}
    if fonte := _numero(request.query_params, "fonte", None):
        filtri["fonti"] = str(fonte)
    r = memorizza("passi-insieme", {**filtri, "versioni": versioni}, lambda: passi_insieme(filtri))[0]
    ids = [p["segmento"] for p in r["passi"]]
    segmenti = _segmenti(ids)
    inizio: dict[int, int] = {}
    for s, da in (Mention.objects.filter(segment_id__in=ids, entity_id__in=vista.alias({a.pk, b.pk})).nelle_reti()
                  .exclude(provenance=Provenance.INFERENCE).values_list("segment_id", "start")):
        inizio[s] = min(da, inizio.get(s, da))
    return Response({"a": {"id": a.pk, "nome": a.label}, "b": {"id": b.pk, "nome": b.label}, "totale": r["totale"],
                     "passi": [_passo(segmenti[i], inizio.get(i, 0)) for i in ids if i in segmenti]})


# ------------------------------------------------------------------ ricerca nei testi
def leggi_ricerca(testo: str) -> tuple[str, re.Pattern]:
    """La ricerca scritta da una persona come ``tsquery`` di PostgreSQL, e l'espressione che ne ritrova la prima
    parola nel testo. Tutte le parole devono esserci; «parola*» vale per ogni parola che comincia così; tra
    virgolette le parole stanno di seguito. Nella ``tsquery`` entrano solo lettere e cifre: nessun operatore."""
    testo = unicodedata.normalize("NFC", testo)
    gruppi, prima, quante, lunga = [], None, 0, False
    for frase, sciolta in re.findall(r'"([^"]*)"|([^\s"]+)', testo):
        parole = _PAROLA.findall(frase or sciolta)
        if not parole:
            continue
        inizio = not frase and sciolta.endswith("*")
        if inizio and len(parole[-1]) < MINIMO_INIZIO:
            raise ValidationError({"q": f"Prima dell'asterisco servono almeno {MINIMO_INIZIO} lettere."})
        gruppi.append(" <-> ".join(parole) + (":*" if inizio else ""))
        quante += len(parole)
        lunga = lunga or any(len(p) >= 3 for p in parole)
        if prima is None:
            prima = r"(?<!\w)" + r"\W+".join(map(re.escape, parole)) + ("" if inizio else r"(?!\w)")
    if not lunga:
        raise ValidationError({"q": "Serve almeno una parola di tre lettere."})
    if quante > MASSIMO_PAROLE:
        raise ValidationError({"q": f"Al più {MASSIMO_PAROLE} parole."})
    return " & ".join(f"({g})" for g in gruppi), re.compile(prima, re.IGNORECASE)


def _trova(ricerca: str, versioni: list[int], periodo: dict) -> list[int]:
    """I passi trovati, al più MASSIMO_PASSI + 1, in ordine di documento; TroppoLunga oltre TEMPO_RICERCA_MS."""
    qs = (Segment.objects.annotate(parole=SearchVector("text", config="simple"))
          .filter(parole=SearchQuery(ricerca, config="simple", search_type="raw"), document__version_id__in=versioni))
    if "al" in periodo:
        qs = qs.filter(document__date_not_before__lte=f"{periodo['al']:04}-12-31")
    if "dal" in periodo:
        qs = qs.filter(document__date_not_after__gte=f"{periodo['dal']:04}-01-01")
    try:
        with transaction.atomic(), connection.cursor() as c:
            c.execute("SET LOCAL statement_timeout = %s", [TEMPO_RICERCA_MS])
            trovati = list(qs.order_by("document_id", "index", "pk").values_list("pk", flat=True)[:MASSIMO_PASSI + 1])
            c.execute("SET LOCAL statement_timeout = DEFAULT")
            return trovati
    except OperationalError as err:
        if getattr(err.__cause__, "sqlstate", "") == "57014":         # query_canceled
            raise TroppoLunga from err
        raise


@pubblica
def ricerca(request):
    """I passi che contengono le parole di ``q``: anche ``fonte``, ``dal``, ``al``, ``pagina``, ``per_pagina``."""
    q = request.query_params
    testo = " ".join((q.get("q") or "").split())
    if not 3 <= len(testo) <= 100:
        raise ValidationError({"q": "Da 3 a 100 caratteri."})
    query, prima = leggi_ricerca(testo)
    versioni, periodo = _versioni(q), _periodo(q)
    pagina, per_pagina = _pagina(q)
    trovati = memorizza("schede-passi", {"q": query.lower(), "versioni": versioni, **periodo},
                        lambda: _trova(query, versioni, periodo))[0]
    altri, trovati = len(trovati) > MASSIMO_PASSI, trovati[:MASSIMO_PASSI]
    ids = trovati[(pagina - 1) * per_pagina:pagina * per_pagina]
    segmenti = _segmenti(ids)
    passi = [_passo(s, m.start() if (m := prima.search(s.text)) else 0) for i in ids if (s := segmenti.get(i))]
    return Response({**_busta(len(trovati), pagina, per_pagina, passi), "altri": altri})
