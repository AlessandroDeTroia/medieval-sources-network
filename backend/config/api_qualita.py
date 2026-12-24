"""API della qualità: indicatori di portale, raccolte e gruppi (REQ-QUA-08), schede di corpus e reti (REQ-QUA-09).

Solo letture. Con il portale riservato gli indicatori d'insieme, che dicono lo stato della revisione, restano a chi ha un
account; le schede si leggono con la sezione a cui appartengono («fonti», «esplora») e a un visitatore arrivano senza i
dati della revisione. ``?formato=jsonld`` dà la stessa scheda in JSON-LD (schema.org e DQV).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
import json

from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.networks.explore import ScopeError
from apps.networks.models import NetworkRun
from apps.quality import schede
from apps.quality.insiemi import insiemi, riassumi
from config.accesso import visitatore
from config.seo import LICENZA_DATI, base
from rfm.errori import messaggio
from rfm.schede_qualita import json_ld


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def qualita(request):
    """Gli indicatori dell'intero portale, di ogni raccolta e di ogni gruppo di fonti."""
    di_servizio = ("per_versione", "identificate_per_versione")
    return Response({"insiemi": [{k: v for k, v in r.items() if k not in di_servizio} for r in riassumi(insiemi())]})


def _risposta(request, scheda: dict):
    if request.query_params.get("formato") != "jsonld":
        return Response(scheda)
    p = settings.MSN_PROJECT
    dati = json_ld(base(request), scheda, {"@type": "Person", "name": p["author"], "sameAs": p["orcid"]}, LICENZA_DATI)
    r = HttpResponse(json.dumps(dati, ensure_ascii=False, indent=2), content_type="application/ld+json; charset=utf-8")
    r["Content-Disposition"] = f'attachment; filename="scheda-{scheda["genere"]}-{scheda["impronta"][:12]}.jsonld"'
    return r


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def scheda_corpus(request):
    """La scheda di un insieme di edizioni: ``raccolta`` (slug), ``gruppo`` (id), ``fonti`` (id), o tutto il portale."""
    try:
        return _risposta(request, schede.scheda_corpus(request.query_params, visitatore(request)))
    except ScopeError as exc:
        return Response({"errore": messaggio(exc)}, status=400)


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def scheda_esplorazione(request):
    """La scheda della rete mostrata da Esplora: gli stessi parametri di ``/api/esplora/``."""
    try:
        return _risposta(request, schede.scheda_esplorazione(request.query_params, request.user, visitatore(request)))
    except ScopeError as exc:
        return Response({"errore": messaggio(exc)}, status=400)


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def scheda_rete(request, pk: int):
    """La scheda di una rete salvata."""
    return _risposta(request, schede.scheda_rete(get_object_or_404(NetworkRun, pk=pk), visitatore(request)))
