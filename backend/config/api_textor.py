"""API della chiave di Textor (REQ-CON-12): solo per gli amministratori.

``GET`` dice se la chiave c'è, con l'indizio, chi l'ha salvata e l'ultima verifica; ``POST`` la salva cifrata (o la
sostituisce); ``DELETE`` la toglie; ``POST …/verifica/`` la prova su Textor. Nessuna risposta contiene la chiave,
nemmeno per gli amministratori: si tratta come una password.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from rest_framework import permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.sources import chiavi, textor_proposte

SERVIZIO = textor_proposte.SERVIZIO


@sensitive_post_parameters("chiave")
@sensitive_variables("chiave")
@api_view(["GET", "POST", "DELETE"])
@permission_classes([permissions.IsAdminUser])
def textor_chiave(request):
    if request.method == "GET":
        return Response(chiavi.stato(SERVIZIO))
    if request.method == "DELETE":
        chiavi.rimuovi(SERVIZIO)
        return Response(chiavi.stato(SERVIZIO))
    chiave = request.data.get("chiave") if hasattr(request.data, "get") else None
    if not isinstance(chiave, str):
        return Response({"detail": "Manca la chiave."}, status=400)
    try:
        _, avvisi = chiavi.salva(SERVIZIO, chiave, request.user)
    except chiavi.ChiaveNonValida as e:
        return Response({"detail": str(e)}, status=400)
    return Response({**chiavi.stato(SERVIZIO), "avvisi": avvisi})


@api_view(["POST"])
@permission_classes([permissions.IsAdminUser])
def textor_verifica(request):
    try:
        return Response(textor_proposte.verifica())
    except textor_proposte.SenzaChiave as e:
        return Response({"detail": str(e)}, status=404)
