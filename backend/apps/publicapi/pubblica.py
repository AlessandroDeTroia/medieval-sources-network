"""API pubblica delle schede, versione 1: sola lettura, solo con una chiave (REQ-NF-15, docs/api-pubblica.md).

È separata dall'API dell'interfaccia: ha indirizzi, nomi dei campi e filtri suoi, che restano fermi anche quando
l'interfaccia cambia. Espone solo ciò che descrive la scheda. Non escono i campi di lavoro del portale (storia delle
correzioni con i nomi degli amministratori, note, decisioni, proposte), le relazioni rifiutate, le fonti disattivate
e il testo intero dei passi, che appartiene alle edizioni: di ogni menzione si danno la forma e il rimando. Rete, passi
comuni e ricerca nei testi, con brevi estratti, stanno in passi.py.

Elenco, conteggi e riassunti vengono dagli stessi indici in cache delle Schede (apps/prosopography/schede.py).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import functools

from django.conf import settings
from django.db.models import Q
from django.http import Http404
from rest_framework.decorators import (api_view, authentication_classes, permission_classes, renderer_classes,
                                       throttle_classes)
from rest_framework.exceptions import ValidationError
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response

from apps.factoids.date_dei_fatti import tre_date
from apps.factoids.models import Factoid, Mention
from apps.prosopography import schede
from apps.prosopography.models import Entity, ExternalId
from apps.sources.models import Document, Source

from .chiavi import ConChiave, LimitiDellaChiave, SoloConChiave, limiti

RADICE = "/api/pubblica/v1/"
PER_PAGINA, MASSIMO_PER_PAGINA = 50, 100
MASSIMO_RELAZIONI = 200
TIPI = {"persona": "person", "luogo": "place", "gruppo": "group", "istituzione": "institution"}
NOME_TIPO = {v: k for k, v in TIPI.items()}


def pubblica(vista):
    """Una vista dell'API pubblica: GET, JSON, chiave obbligatoria, limiti della chiave, risposta tenibile in cache
    da chi la chiede (non dai proxy condivisi) per cinque minuti."""
    @functools.wraps(vista)
    def con_intestazioni(request, *args, **kwargs):
        risposta = vista(request, *args, **kwargs)
        for nome, valore in request._request.limiti_api.items():
            risposta[nome] = str(valore)
        risposta["Cache-Control"] = "private, max-age=300"
        return risposta
    for decoratore in (throttle_classes([LimitiDellaChiave]), permission_classes([SoloConChiave]),
                       authentication_classes([ConChiave]), renderer_classes([JSONRenderer]), api_view(["GET"])):
        con_intestazioni = decoratore(con_intestazioni)
    return con_intestazioni


# ------------------------------------------------------------------ parametri
def _scelta(q, nome: str, ammesse) -> str:
    valore = (q.get(nome) or "").strip()
    if valore and valore not in ammesse:
        raise ValidationError({nome: f"Valori ammessi: {', '.join(ammesse)}."})
    return valore


def _numero(q, nome: str, predefinito: int | None, massimo: int = 2**31 - 1) -> int | None:
    valore = (q.get(nome) or "").strip()
    if not valore:
        return predefinito
    if not (valore.isascii() and valore.isdecimal() and len(valore) <= 10 and 1 <= int(valore) <= massimo):
        raise ValidationError({nome: f"Serve un numero intero da 1 a {massimo}."})
    return int(valore)


def _pagina(q) -> tuple[int, int]:
    return _numero(q, "pagina", 1), _numero(q, "per_pagina", PER_PAGINA, MASSIMO_PER_PAGINA)


def _busta(totale: int, pagina: int, per_pagina: int, risultati: list) -> dict:
    return {"totale": totale, "pagina": pagina, "per_pagina": per_pagina,
            "pagine": -(-totale // per_pagina), "risultati": risultati}


# ------------------------------------------------------------------ forma dei dati
def _identificativi(ids: list[int]) -> dict[int, list[dict]]:
    out: dict[int, list[dict]] = {}
    for pk, schema, valore, certezza in (
            ExternalId.objects.filter(entity_id__in=ids, ignored=False).exclude(scheme__in=schede.SCHEMI_DELLA_FONTE)
            .order_by("scheme", "value").values_list("entity_id", "scheme", "value", "cert")):
        out.setdefault(pk, []).append({"archivio": schema, "valore": valore, "certezza": certezza})
    return out


def _base(e: Entity, menzioni: int, identificativi: list[dict]) -> dict:
    return {"id": e.pk, "tipo": NOME_TIPO.get(e.kind, e.kind), "nome": e.label,
            "coordinate": ({"lat": e.latitude, "lon": e.longitude}
                           if e.latitude is not None and e.longitude is not None else None),
            "rivista": not e.provisional, "identificativi": identificativi, "menzioni": menzioni,
            "url": f"{RADICE}schede/{e.pk}/"}


def _fonte(s: Source) -> dict:
    return {"id": s.pk, "titolo": s.title, "tipo": s.kind, "portale": s.portal, "indirizzo": s.portal_url,
            "curatore": s.editor, "licenza": s.licence}


def _documento(d: Document) -> dict:
    return {"codice": d.xml_id, "titolo": d.title, "non_prima": d.date_not_before, "non_dopo": d.date_not_after}


def _scheda(pk: int, versioni: list[int]) -> Entity:
    """La scheda, se si può mostrare: quelle citate solo in fonti disattivate non esistono per chi legge."""
    e = Entity.objects.filter(pk=pk).first() if pk < 2**63 else None
    if e is None or pk in schede.solo_in_fonti_spente(versioni):
        raise Http404
    return e


# ------------------------------------------------------------------ viste
@pubblica
def indice(request):
    """Che cosa offre l'API, con i limiti della chiave e l'attribuzione."""
    al_minuto, al_giorno = limiti(request.auth)
    return Response({
        "versione": "1", "indirizzi": {"schede": f"{RADICE}schede/", "scheda": f"{RADICE}schede/<id>/",
                                       "menzioni": f"{RADICE}schede/<id>/menzioni/",
                                       "rete": f"{RADICE}schede/<id>/rete/",
                                       "insieme": f"{RADICE}schede/<id>/insieme/<id>/",
                                       "passi": f"{RADICE}passi/", "fonti": f"{RADICE}fonti/"},
        "limiti": {"al_minuto": al_minuto, "al_giorno": al_giorno, "per_pagina": MASSIMO_PER_PAGINA},
        "crediti": settings.MSN_PROJECT["crediti"],
        "licenza_dei_dati": "I dati derivati da una fonte seguono la licenza della fonte (campo «licenza» in fonti/)."})


@pubblica
def fonti(request):
    """Le fonti in uso, con curatore e licenza da rispettare e citare."""
    versioni = schede.id_versioni_in_uso()
    return Response({"risultati": [_fonte(s) for s in
                                   Source.objects.filter(versions__in=versioni).distinct().order_by("title", "pk")]})


@pubblica
def elenco(request):
    """Le schede citate nelle fonti in uso: ``q``, ``tipo``, ``fonte``, ``identificata``, ``ordine``."""
    q = request.query_params
    testo = " ".join((q.get("q") or "").split())
    if testo and not 2 <= len(testo) <= 100:
        raise ValidationError({"q": "Da 2 a 100 caratteri."})
    fonte = _numero(q, "fonte", None)
    pagina, per_pagina = _pagina(q)
    filtri = {"q": testo, "kind": TIPI.get(_scelta(q, "tipo", TIPI), ""), "fonte": str(fonte or ""),
              "identificata": _scelta(q, "identificata", ("si", "no")),
              "ordine": _scelta(q, "ordine", ("menzioni", "nome")), "menzioni": "con"}
    versioni = schede.id_versioni_in_uso()
    ids = schede.elenco(filtri, versioni)
    scelte = ids[(pagina - 1) * per_pagina:pagina * per_pagina]
    trovate = Entity.objects.in_bulk(scelte)
    scelte = [pk for pk in scelte if pk in trovate]
    conteggi, riassunti = schede.menzioni_per_scheda(versioni), schede.riassunti(scelte, versioni)
    esterni = _identificativi(scelte)
    return Response(_busta(len(ids), pagina, per_pagina, [
        {**_base(trovate[pk], conteggi.get(pk, 0), esterni.get(pk, [])), "anni": riassunti[pk]["anni"],
         "fonti": [{"id": f["id"], "titolo": f["titolo"], "menzioni": f["n"]} for f in riassunti[pk]["fonti"]]}
        for pk in scelte]))


@pubblica
def scheda(request, pk: int):
    """Una scheda con forme, anni, fonti, schede citate negli stessi passi e relazioni non rifiutate."""
    versioni = schede.id_versioni_in_uso()
    e = _scheda(pk, versioni)
    varianti = list(Entity.objects.filter(merged_into=e).order_by("label", "pk").values_list("pk", "label"))
    ids = [e.pk, *(v for v, _ in varianti)]
    p = schede.dalle_menzioni(ids, versioni)
    per_id = Source.objects.in_bulk([f["id"] for f in p["fonti"]])
    return Response({
        **_base(e, p["menzioni"]["totale"], _identificativi([e.pk]).get(e.pk, [])),
        "ricondotta_a": e.merged_into_id, "varianti": [{"id": v, "nome": nome} for v, nome in varianti],
        "menzioni_inferite": p["menzioni"]["inferite"],
        "forme": [{"forma": f["forma"], "menzioni": f["n"]} for f in p["forme"]],
        "anni": {"da": p["anni"]["da"], "a": p["anni"]["a"], "menzioni_senza_data": p["anni"]["senza_data"]},
        "fonti": [{**_fonte(per_id[f["id"]]), "menzioni": f["n"]} for f in p["fonti"] if f["id"] in per_id],
        "citata_con": {k: [{"id": v["id"], "nome": v["label"], "passi": v["n"]} for v in p[k]]
                       for k in ("persone", "luoghi", "gruppi")},
        **_relazioni(ids, versioni)})


def _relazioni(ids: list[int], versioni: list[int]) -> dict:
    qs = (Factoid.objects.filter(Q(subject_id__in=ids) | Q(obj_id__in=ids), kind=Factoid.Kind.RELATION,
                                 segment__document__version_id__in=versioni).nelle_reti())
    righe = []
    for f in (qs.select_related("relation_type", "subject", "obj", "segment__document__version__source")
              .order_by("relation_type__label", "pk")[:MASSIMO_RELAZIONI]):
        soggetto, t = f.subject_id in ids, f.relation_type
        altro = f.obj if soggetto else f.subject
        righe.append({"tipo": t.label if t else f.value, "categoria": t.core_category if t else "",
                      "lettura": (t.label if soggetto else (t.inverse_label or t.label)) if t else f.value,
                      "con": {"id": altro.pk, "nome": altro.label} if altro else None,
                      "fonte": f.segment.document.version.source_id, "documento": f.segment.document.title,
                      "provenienza": f.provenance, "stato": f.status,
                      "date": {k: v for k, v in tre_date(f).items() if k != "avvisi"}})
    return {"relazioni": righe, "relazioni_totale": len(righe) if len(righe) < MASSIMO_RELAZIONI else qs.count()}


@pubblica
def menzioni(request, pk: int):
    """Dove la scheda è citata: forma, fonte, documento e data. Il testo del passo si legge nell'edizione."""
    versioni = schede.id_versioni_in_uso()
    e = _scheda(pk, versioni)
    pagina, per_pagina = _pagina(request.query_params)
    qs = Mention.objects.filter(Q(entity=e) | Q(entity__merged_into=e), segment__document__version_id__in=versioni)
    if fonte := _numero(request.query_params, "fonte", None):
        qs = qs.filter(segment__document__version__source_id=fonte)
    inizio = (pagina - 1) * per_pagina
    totale = qs.count()
    righe = (qs.select_related("segment__document__version").defer("segment__text")
             .order_by("segment__document", "segment__index", "start", "pk")[inizio:inizio + per_pagina]
             if inizio < totale else [])
    return Response(_busta(totale, pagina, per_pagina, [
        {"forma": m.surface, "fonte": m.segment.document.version.source_id,
         "documento": _documento(m.segment.document),
         "provenienza": m.provenance, "certezza": m.cert} for m in righe]))
