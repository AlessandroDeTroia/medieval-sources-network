"""Accesso al portale: sessione dall'interfaccia e, per le installazioni di prova, accesso riservato.

Con MSN_ACCESSO_RISERVATO=True ogni richiesta all'API da chi non ha fatto l'accesso riceve 401, tranne
le poche che servono per entrare (sessione, accesso) e per i controlli tecnici (salute, attribuzione).
L'interfaccia mostra allora la pagina di accesso. L'amministrazione Django ha la sua pagina di accesso e
resta com'è. Senza la variabile il portale si legge liberamente e serve l'accesso solo per scrivere
(REQ-NF-04).

Gli account dei tester si creano con `manage.py crea_tester` o dall'amministrazione. I tentativi di
accesso sono limitati per indirizzo (MSN_TENTATIVI_ACCESSO, 10 al minuto se non indicato).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import permissions
from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle

# percorsi dell'API raggiungibili senza accesso anche quando l'accesso è riservato
# (la testata per i motori di ricerca, REQ-NF-13, con accesso riservato non mostra dati e chiede di non indicizzare)
LIBERI = ("/api/salute/", "/api/progetto/", "/api/sessione/", "/api/seo/testa/")


class AccessoRiservatoMiddleware:
    """Blocca l'API per chi non ha fatto l'accesso, quando MSN_ACCESSO_RISERVATO è attivo."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (getattr(settings, "ACCESSO_RISERVATO", False) and request.path.startswith("/api/")
                and not request.path.startswith(LIBERI) and not request.user.is_authenticated):
            return JsonResponse({"errore": "accesso riservato: entrare con le proprie credenziali",
                                 "accesso_riservato": True}, status=401)
        return self.get_response(request)


def _stato(request):
    u = request.user
    return {
        "autenticato": u.is_authenticated,
        "utente": u.get_username() if u.is_authenticated else None,
        "amministratore": bool(u.is_authenticated and u.is_staff),
        "accesso_riservato": bool(getattr(settings, "ACCESSO_RISERVATO", False)),
    }


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
@ensure_csrf_cookie
def sessione(request):
    """Chi è collegato e se il portale è riservato; imposta il cookie CSRF per il modulo di accesso."""
    return Response(_stato(request))


class TentativiDiAccesso(SimpleRateThrottle):
    """Tentativi di accesso per indirizzo (X-Forwarded-For interpretato secondo NUM_PROXIES)."""
    scope = "accesso"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
@throttle_classes([TentativiDiAccesso])
def accedi(request):
    """Accesso con nome utente e password; risponde con lo stato della sessione."""
    # DRF controlla il token CSRF solo per chi è già autenticato: qui lo si esige anche prima
    # dell'accesso, contro il «login CSRF» (un sito terzo che fa entrare il visitatore con un altro account)
    SessionAuthentication().enforce_csrf(request)
    nome = str(request.data.get("utente", "")).strip()
    password = str(request.data.get("password", ""))
    user = authenticate(request, username=nome, password=password) if nome and password else None
    if user is None or not user.is_active:
        return Response({"errore": "nome utente o password non corretti"}, status=400)
    login(request, user)
    return Response(_stato(request))


@api_view(["POST"])
@permission_classes([permissions.AllowAny])
def esci(request):
    logout(request)
    return Response(_stato(request))
