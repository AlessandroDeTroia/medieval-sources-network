"""Rilascio, riconoscimento e limiti d'uso delle chiavi dell'API pubblica (REQ-NF-15).

I limiti si contano nella cache condivisa tra i processi, a finestre fisse (minuto e giorno), con incrementi atomici:
nessuna scrittura nel database a ogni richiesta. Il tetto alle richieste contemporanee sta prima, nell'nginx
dell'interfaccia (frontend/nginx.conf): lì una richiesta di troppo non occupa nemmeno un processo di Django.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import hashlib
import math
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.core.cache import cache
from django.db.models import Q
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import BasePermission
from rest_framework.throttling import BaseThrottle

from .models import ChiaveApi

PREFISSO = "msn_"
OGNI_QUANTO_L_USO = timedelta(hours=1)


def _impronta(chiave: str) -> str:
    return hashlib.sha256(chiave.encode()).hexdigest()


@sensitive_variables("chiave")
def rilascia(utente, **dati) -> tuple[ChiaveApi, str]:
    """Crea una chiave; quella in chiaro esce solo da qui, una volta."""
    chiave = PREFISSO + secrets.token_urlsafe(32)
    riga = ChiaveApi.objects.create(impronta=_impronta(chiave), indizio=f"{PREFISSO}…{chiave[-4:]}", creata_da=utente,
                                    **dati)
    return riga, chiave


def limiti(chiave: ChiaveApi) -> tuple[int, int]:
    """Richieste ammesse al minuto e al giorno."""
    return (chiave.limite_minuto or settings.API_LIMITE_MINUTO, chiave.limite_giorno or settings.API_LIMITE_GIORNO)


def _contatore_del_giorno(chiave: ChiaveApi) -> str:
    return f"api-pubblica:{chiave.pk}:g:{timezone.localdate().isoformat()}"


def richieste_di_oggi(chiave: ChiaveApi) -> int:
    return cache.get(_contatore_del_giorno(chiave)) or 0


def _conta(nome: str, durata: int) -> int:
    cache.add(nome, 0, durata)
    try:
        return cache.incr(nome)
    except ValueError:                                  # scaduto tra le due istruzioni: si ricomincia
        cache.set(nome, 1, durata)
        return 1


class ConChiave(BaseAuthentication):
    """``Authorization: Bearer msn_…``. La chiave nell'indirizzo non è ammessa: finirebbe nei registri dei server."""

    @sensitive_variables("parti", "chiave")
    def authenticate(self, request):
        parti = get_authorization_header(request).split()
        if not parti:
            return None                                 # senza chiave risponde il permesso, con 401
        if len(parti) != 2 or parti[0].lower() != b"bearer":
            raise AuthenticationFailed("La chiave va nell'intestazione «Authorization: Bearer msn_…».")
        chiave = parti[1].decode("latin-1")
        riga = ChiaveApi.objects.filter(impronta=_impronta(chiave)).first()
        if riga is None:
            raise AuthenticationFailed("Chiave non valida.")
        if riga.stato != "attiva":
            raise AuthenticationFailed(f"Chiave {riga.stato}: per una nuova scrivere agli amministratori del portale.")
        adesso = timezone.now()
        if riga.ultimo_uso is None or adesso - riga.ultimo_uso > OGNI_QUANTO_L_USO:
            ChiaveApi.objects.filter(Q(ultimo_uso=None) | Q(ultimo_uso__lt=adesso - OGNI_QUANTO_L_USO),
                                     pk=riga.pk).update(ultimo_uso=adesso)
        return AnonymousUser(), riga

    def authenticate_header(self, request):
        return 'Bearer realm="API pubblica"'


class SoloConChiave(BasePermission):
    message = "Serve una chiave, rilasciata dagli amministratori del portale."

    def has_permission(self, request, view):
        return isinstance(request.auth, ChiaveApi)


class LimitiDellaChiave(BaseThrottle):
    """Richieste al minuto e al giorno di ogni chiave. Quelle rifiutate per il minuto non consumano il giorno."""
    attesa = 60

    def allow_request(self, request, view):
        chiave = request.auth
        al_minuto, al_giorno = limiti(chiave)
        adesso = timezone.localtime()
        minuto = int(adesso.timestamp() // 60)
        n = _conta(f"api-pubblica:{chiave.pk}:m:{minuto}", 120)
        if n > al_minuto:
            self.attesa = 60 - adesso.timestamp() % 60
            return False
        oggi = _conta(_contatore_del_giorno(chiave), 2 * 86400)
        if oggi > al_giorno:
            domani = (adesso + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
            self.attesa = (domani - adesso).total_seconds()
            return False
        request._request.limiti_api = {"X-RateLimit-Limit": al_minuto, "X-RateLimit-Remaining": al_minuto - n,
                                       "X-RateLimit-Limit-Day": al_giorno,
                                       "X-RateLimit-Remaining-Day": al_giorno - oggi}
        return True

    def wait(self):
        return math.ceil(self.attesa)
