"""Accesso al portale: sessione dall'interfaccia e, per le installazioni di prova, accesso riservato.

Con MSN_ACCESSO_RISERVATO=True ogni richiesta all'API da chi non ha fatto l'accesso riceve 401, tranne
le poche che servono per entrare (sessione, accesso) e per i controlli tecnici (salute, attribuzione).
L'interfaccia mostra allora la pagina di accesso. L'amministrazione Django ha la sua pagina di accesso e
resta com'è. Senza la variabile il portale si legge liberamente e serve l'accesso solo per scrivere
(REQ-NF-04).

Con l'accesso riservato si possono aprire a tutti alcune sezioni, in sola lettura, con MSN_SEZIONI_PUBBLICHE: «esplora»
(REQ-NF-14), «schede» e «fonti» (con il lettore, REQ-NF-23). Chi non ha fatto l'accesso può allora chiedere con GET i
soli indirizzi esatti che quelle sezioni usano: nessuna scrittura (salvare una rete, decisioni, proposte), nessun altro
indirizzo (versioni, reti salvate, revisione, amministrazione). Gli indirizzi sono confrontati per intero, non per
prefisso: /api/esplora/ non apre /api/esplora/salva/. Le letture senza accesso sono limitate per indirizzo
(MSN_LETTURE_PUBBLICHE, 300 al minuto se non indicato): i calcoli di Esplora costano.

Schede e fonti hanno gli stessi indirizzi per tutti, ma a un ``visitatore`` rispondono senza i dati di lavoro (note,
nomi dei revisori, proposte non decise, stato della revisione): vedi config.pubblico.

La pagina «Il progetto» (REQ-UI-49) si apre insieme alle sezioni pubbliche e le pagine del piè di pagina (privacy, note
legali, come citare: REQ-UI-51, REQ-UI-52) si leggono sempre, ma non leggono nulla dall'API: qui non compaiono.
La pagina «Suggerimenti» (REQ-UI-67) si apre sempre e usa due soli indirizzi, che sono tra i LIBERI.

Gli account dei tester si creano con `manage.py crea_tester` o dall'amministrazione. I tentativi di
accesso sono limitati per indirizzo (MSN_TENTATIVI_ACCESSO, 10 al minuto se non indicato).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
import re

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.core.checks import Warning, register
from django.http import JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import permissions
from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle

# percorsi dell'API raggiungibili senza accesso anche quando l'accesso è riservato
# (la testata per i motori di ricerca, REQ-NF-13, con accesso riservato non mostra dati e chiede di non indicizzare)
# (i suggerimenti, REQ-UI-67, si inviano sempre; per leggerli serve un amministratore, apps/feedback)
# (l'API pubblica, REQ-NF-15, non passa dall'accesso: ogni suo indirizzo chiede una chiave, apps/publicapi)
LIBERI = ("/api/salute/", "/api/progetto/", "/api/sessione/", "/api/seo/testa/", "/api/pubblica/",
          "/api/suggerimenti/prova/", "/api/suggerimenti/invia/")

# sezioni che si possono aprire a chi non ha fatto l'accesso: indirizzi esatti dell'API, solo in lettura (<id>: un numero)
PUBBLICABILI = {
    "esplora": frozenset({
        "/api/esplora/", "/api/esplora/ambito/", "/api/esplora/persone/", "/api/esplora/legame/",
        "/api/esplora/relazioni/", "/api/esplora/documentazione/", "/api/esplora/ufficio/", "/api/esplora/scheda/",
        "/api/multilivello/", "/api/livelli/",
    }),
    "schede": frozenset({
        "/api/entita/", "/api/entita/faccette/", "/api/entita/<id>/", "/api/entita/<id>/profilo/",
        "/api/entita/<id>/menzioni/", "/api/entita/<id>/esterni/", "/api/entita/<id>/presenze/",
        "/api/entita/<id>/linea/", "/api/atti/",
    }),
    "fonti": frozenset({"/api/fonti/panoramica/", "/api/versioni/<id>/testo/", "/api/versioni/<id>/indice/",
                        "/api/qualita/scheda/"}),
}
_FORME = {s: re.compile("|".join(re.escape(p).replace("<id>", "[0-9]{1,12}") for p in sorted(percorsi)))
          for s, percorsi in PUBBLICABILI.items()}
LETTURA = ("GET",)


def _voci() -> list[str]:
    """Le voci di MSN_SEZIONI_PUBBLICHE come le si scrive a mano: senza spazi, virgolette e maiuscole."""
    voci = []
    for v in getattr(settings, "SEZIONI_PUBBLICHE", []) or []:
        v = str(v).strip().strip("\"'").strip().lower()
        if v and v not in voci:
            voci.append(v)
    return voci


def sezioni_pubbliche() -> list[str]:
    """Le sezioni aperte a tutti, tra quelle che si possono aprire (le altre voci della variabile si ignorano)."""
    return [s for s in _voci() if s in PUBBLICABILI]


@register()
def controlla_sezioni_pubbliche(app_configs=None, **kwargs):
    """Avvisa all'avvio (``manage.py check``, registri di ``web``) se la variabile non apre ciò che sembra."""
    avvisi = []
    ignote = [v for v in _voci() if v not in PUBBLICABILI]
    if ignote:
        avvisi.append(Warning(f"MSN_SEZIONI_PUBBLICHE: {', '.join(ignote)} non si può aprire (si può: "
                              f"{', '.join(PUBBLICABILI)})", id="msn.W001"))
    if sezioni_pubbliche() and not getattr(settings, "ACCESSO_RISERVATO", False):
        avvisi.append(Warning("MSN_SEZIONI_PUBBLICHE non conta: senza MSN_ACCESSO_RISERVATO=True il portale è già "
                              "aperto in lettura", id="msn.W002"))
    return avvisi


def lettura_pubblica(request) -> bool:
    """La richiesta legge un indirizzo di una sezione aperta a tutti."""
    return request.method in LETTURA and any(_FORME[s].fullmatch(request.path) for s in sezioni_pubbliche())


def visitatore(request) -> bool:
    """Chi legge non ha fatto l'accesso e il portale è riservato: vede solo ciò che è aperto a tutti, senza i dati di lavoro."""
    return bool(getattr(settings, "ACCESSO_RISERVATO", False)) and not request.user.is_authenticated


class AccessoRiservatoMiddleware:
    """Blocca l'API per chi non ha fatto l'accesso, quando MSN_ACCESSO_RISERVATO è attivo."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (getattr(settings, "ACCESSO_RISERVATO", False) and request.path.startswith("/api/")
                and not request.path.startswith(LIBERI) and not request.user.is_authenticated):
            if not lettura_pubblica(request):
                return JsonResponse({"errore": "accesso riservato: entrare con le proprie credenziali",
                                     "accesso_riservato": True}, status=401)
            limite = LetturePubbliche()
            if not limite.allow_request(request, None):
                attesa = limite.wait()
                r = JsonResponse({"errore": "troppe richieste senza accesso: riprovare tra poco"}, status=429)
                if attesa:
                    r["Retry-After"] = str(int(attesa) + 1)
                return r
        return self.get_response(request)


def _stato(request):
    u = request.user
    return {
        "autenticato": u.is_authenticated,
        "utente": u.get_username() if u.is_authenticated else None,
        "amministratore": bool(u.is_authenticated and u.is_staff),
        "accesso_riservato": bool(getattr(settings, "ACCESSO_RISERVATO", False)),
        # sezioni aperte a chi non ha fatto l'accesso quando il portale è riservato
        "sezioni_pubbliche": sezioni_pubbliche() if getattr(settings, "ACCESSO_RISERVATO", False) else [],
    }


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
@ensure_csrf_cookie
def sessione(request):
    """Chi è collegato e se il portale è riservato; imposta il cookie CSRF per il modulo di accesso."""
    return Response(_stato(request))


class PuoEsportareReti(permissions.IsAuthenticated):
    """Chi può scaricare una rete (REQ-ESP-01): per ora chi ha un account. Per aprire a tutti basta cambiare qui
    e in ``ESPORTARE_RETI`` di ``frontend/src/permessi.ts``; dove il portale è riservato serve anche ``PUBBLICABILI``."""


class TentativiDiAccesso(SimpleRateThrottle):
    """Tentativi di accesso per indirizzo (X-Forwarded-For interpretato secondo NUM_PROXIES)."""
    scope = "accesso"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class LetturePubbliche(TentativiDiAccesso):
    """Letture delle sezioni pubbliche senza accesso, per indirizzo."""
    scope = "pubblica"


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
