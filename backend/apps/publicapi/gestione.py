"""Chiavi dell'API pubblica: rilascio, elenco, revoca e cancellazione, solo per gli amministratori (REQ-NF-15).

La chiave intera sta soltanto nella risposta del rilascio: dopo non la rilegge nessuno.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from . import chiavi
from .models import ChiaveApi


class ChiaveApiSerializer(serializers.ModelSerializer):
    creata_da = serializers.CharField(source="creata_da.username", default=None, read_only=True)
    revocata_da = serializers.CharField(source="revocata_da.username", default=None, read_only=True)
    oggi = serializers.SerializerMethodField()
    limiti = serializers.SerializerMethodField()

    class Meta:
        model = ChiaveApi
        fields = ["id", "indizio", "responsabile", "indirizzo", "uso", "limite_minuto", "limite_giorno", "scade_il",
                  "stato", "creata_da", "creata_il", "revocata_da", "revocata_il", "ultimo_uso", "oggi", "limiti"]
        read_only_fields = ["stato", "creata_il", "revocata_il", "ultimo_uso"]
        extra_kwargs = {"limite_minuto": {"min_value": 1, "max_value": 600},
                        "limite_giorno": {"min_value": 1, "max_value": 200_000}}

    def get_oggi(self, obj) -> int:
        """Richieste di oggi, comprese quelle oltre il limite del giorno."""
        return chiavi.richieste_di_oggi(obj)

    def get_limiti(self, obj) -> dict:
        al_minuto, al_giorno = chiavi.limiti(obj)
        return {"al_minuto": al_minuto, "al_giorno": al_giorno}

    def validate_scade_il(self, valore):
        if valore and valore < timezone.localdate():
            raise serializers.ValidationError("La scadenza è già passata.")
        return valore


def _errore(errori: dict) -> str:
    return " ".join(f"{campo}: {' '.join(str(x) for x in messaggi)}" for campo, messaggi in errori.items())


@api_view(["GET", "POST"])
@permission_classes([permissions.IsAdminUser])
def elenco_chiavi(request):
    if request.method == "GET":
        righe = ChiaveApi.objects.select_related("creata_da", "revocata_da")
        return Response({"predefiniti": {"al_minuto": settings.API_LIMITE_MINUTO, "al_giorno": settings.API_LIMITE_GIORNO},
                         "chiavi": ChiaveApiSerializer(righe, many=True).data})
    s = ChiaveApiSerializer(data=request.data)
    if not s.is_valid():
        return Response({"errore": _errore(s.errors), "campi": s.errors}, status=400)
    riga, chiave = chiavi.rilascia(request.user, **s.validated_data)
    risposta = Response({**ChiaveApiSerializer(riga).data, "chiave": chiave}, status=201)
    risposta["Cache-Control"] = "no-store"
    return risposta


@api_view(["POST"])
@permission_classes([permissions.IsAdminUser])
def revoca(request, pk: int):
    """La chiave smette di valere dalla richiesta successiva; la riga resta, per sapere a chi era stata data."""
    with transaction.atomic():
        riga = get_object_or_404(ChiaveApi.objects.select_for_update(), pk=pk)
        if riga.revocata_il is None:
            riga.revocata_il, riga.revocata_da = timezone.now(), request.user
            riga.save(update_fields=["revocata_il", "revocata_da"])
    return Response(ChiaveApiSerializer(riga).data)


@api_view(["DELETE"])
@permission_classes([permissions.IsAdminUser])
def cancella(request, pk: int):
    """Toglie una chiave che non vale più, con nome e indirizzo del responsabile (dati personali)."""
    riga = get_object_or_404(ChiaveApi, pk=pk)
    if riga.stato == "attiva":
        return Response({"detail": "La chiave è attiva: prima va revocata."}, status=409)
    riga.delete()
    return Response(status=204)
