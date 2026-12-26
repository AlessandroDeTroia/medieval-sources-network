"""Suggerimenti: l'invio aperto a tutti e la lettura, solo per gli amministratori (REQ-UI-67).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, serializers
from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from apps.notifications.models import Notifica
from apps.notifications.servizi import ad_amministratori
from config.accesso import LetturePubbliche, TentativiDiAccesso

from . import antispam
from .models import Suggerimento

CORPO_MAX = 64 * 1024
#: casella che le persone non vedono: la riempiono solo i programmi che compilano tutto ciò che trovano
TRAPPOLA = "lasciare_vuoto"


class InviiDiSuggerimenti(TentativiDiAccesso):
    """Invii per indirizzo, compresi quelli rifiutati."""
    scope = "suggerimenti"


class InvioSerializer(serializers.ModelSerializer):
    class Meta:
        model = Suggerimento
        fields = ["nome", "cognome", "email", "istituto", "testo"]


class SuggerimentoSerializer(serializers.ModelSerializer):
    letto_da = serializers.CharField(source="letto_da.username", default=None, read_only=True)

    class Meta:
        model = Suggerimento
        fields = ["id", "nome", "cognome", "email", "istituto", "testo", "creato_il", "letto_da", "letto_il"]


def collegamento(s: Suggerimento) -> str:
    return f"/amministrazione?scheda=suggerimenti&riga=suggerimento-{s.pk}"


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
@throttle_classes([LetturePubbliche])
def prova(request):
    risposta = Response(antispam.nuova())
    risposta["Cache-Control"] = "no-store"
    return risposta


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
@throttle_classes([InviiDiSuggerimenti])
def invia(request):
    # DRF controlla il token CSRF solo per chi è autenticato: qui lo si esige da tutti, come per l'accesso
    SessionAuthentication().enforce_csrf(request)
    if int(request.META.get("CONTENT_LENGTH") or 0) > CORPO_MAX:
        return Response({"errore": "messaggio troppo lungo", "codice": "dati"}, status=413)
    s = InvioSerializer(data=request.data)
    if not s.is_valid():
        return Response({"errore": "controllare i dati inseriti", "codice": "dati", "campi": s.errors}, status=400)
    # la prova si controlla per ultima: vale una volta sola, e un indirizzo scritto male non deve consumarla
    if request.data.get(TRAPPOLA) or not antispam.superata(request.data.get("gettone"), request.data.get("numero")):
        return Response({"errore": "controllo antispam non superato: riprovare", "codice": "prova"}, status=400)
    with transaction.atomic():
        riga = s.save()
        # senza nome né indirizzo di chi scrive: si leggono solo nel suggerimento, e se ne vanno con lui
        ad_amministratori(Notifica.Tipo.SUGGERIMENTO, "Nuovo suggerimento da chi consulta il portale",
                          collegamento=collegamento(riga), chiave=f"suggerimento:{riga.pk}")
    return Response({"inviato": True}, status=201)


@api_view(["GET"])
@permission_classes([permissions.IsAdminUser])
def ricevuti(request):
    """I suggerimenti dal più recente; ``?da_leggere=1`` solo quelli che nessuno ha ancora segnato come letti."""
    righe = Suggerimento.objects.select_related("letto_da")
    da_leggere = righe.filter(letto_il=None)
    pagine = PageNumberPagination()
    pagina = pagine.paginate_queryset(da_leggere if request.query_params.get("da_leggere") else righe, request)
    risposta = pagine.get_paginated_response(SuggerimentoSerializer(pagina, many=True).data)
    risposta.data["da_leggere"] = da_leggere.count()
    return risposta


@api_view(["PATCH", "DELETE"])
@permission_classes([permissions.IsAdminUser])
def ricevuto(request, pk: int):
    """Segna un suggerimento come letto o da leggere (``{"letto": true}``), o lo cancella con i dati di chi l'ha scritto."""
    riga = get_object_or_404(Suggerimento, pk=pk)
    if request.method == "DELETE":
        Notifica.objects.filter(chiave=f"suggerimento:{riga.pk}").delete()
        riga.delete()
        return Response(status=204)
    letto = request.data.get("letto") if isinstance(request.data, dict) else None
    if not isinstance(letto, bool):
        return Response({"errore": "serve «letto», vero o falso"}, status=400)
    riga.letto_il, riga.letto_da = (timezone.now(), request.user) if letto else (None, None)
    riga.save(update_fields=["letto_il", "letto_da"])
    return Response(SuggerimentoSerializer(riga).data)
