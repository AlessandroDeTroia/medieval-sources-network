"""API delle appartenenze ai gruppi, degli eventi con più partecipanti (REQ-MOD-04) e degli atti (REQ-ARR-14).

Le legge chi ha accesso al portale; le scrive un amministratore. Un visitatore le trova nel profilo delle schede.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections.abc import Callable

from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.factoids import appartenenze, atti, eventi
from apps.prosopography.models import Membership
from config.accesso import visitatore
from rfm import appartenenze as regole
from rfm.errori import DatiNonValidi


class ScriveChiAmministra(permissions.BasePermission):
    message = "solo gli amministratori registrano appartenenze, eventi e cerchie dei testimoni"

    def has_permission(self, request, view):
        return request.method in permissions.SAFE_METHODS or bool(request.user and request.user.is_staff)


def _esito(fai: Callable[[], dict | None], status: int = 200) -> Response:
    try:
        return Response(fai(), status=status)
    except DatiNonValidi as exc:
        return Response({"errore": exc.messaggio}, status=400)


def _corpo(request) -> dict:
    return dict(request.data.items()) if hasattr(request.data, "items") else {}


def _ids(request) -> list[int]:
    """La scheda chiesta con le schede ricondotte a lei."""
    return appartenenze.con_varianti(appartenenze.scheda_principale(request.query_params.get("scheda"), "scheda").pk)


class AppartenenzaViewSet(viewsets.GenericViewSet):
    """``?scheda=`` dà le appartenenze di una persona o i membri di un gruppo; ``possibili/?scheda=`` le relazioni lette nei
    passi che potrebbero sostenerne una; ``vocabolario/`` ruoli, tipi di indizio e di evento."""
    queryset = Membership.objects.select_related("person", "group", "creata_da")
    permission_classes = [ScriveChiAmministra]

    def list(self, request):
        return _esito(lambda: appartenenze.della_scheda(_ids(request)))

    def create(self, request):
        return _esito(lambda: appartenenze.voce(appartenenze.crea(request.user, _corpo(request))), 201)

    def partial_update(self, request, pk=None):
        m = self.get_object()
        return _esito(lambda: appartenenze.voce(appartenenze.modifica(m, request.user, _corpo(request))))

    @action(detail=False)
    def vocabolario(self, request):
        return Response(regole.carica())

    @action(detail=False)
    def possibili(self, request):
        return _esito(lambda: appartenenze.possibili(_ids(request)))

    @action(detail=True, methods=["post"])
    def indizi(self, request, pk=None):
        m = self.get_object()
        return _esito(lambda: appartenenze.voce(appartenenze.aggiungi_indizio(m, request.user, _corpo(request))))

    @action(detail=True, methods=["post"], url_path="togli-indizio")
    def togli_indizio(self, request, pk=None):
        m = self.get_object()
        return _esito(lambda: appartenenze.voce(appartenenze.togli_indizio(m, request.user, request.data.get("indizio"))))

    @action(detail=True, methods=["post"])
    def ritira(self, request, pk=None):
        m = self.get_object()
        return _esito(lambda: appartenenze.voce(appartenenze.ritira(m, request.user, request.data.get("motivo"))))

    @action(detail=True, methods=["post"])
    def ripristina(self, request, pk=None):
        m = self.get_object()
        return _esito(lambda: appartenenze.voce(appartenenze.ripristina(m, request.user)))


class EventoViewSet(viewsets.GenericViewSet):
    """Eventi che non sono atti: ``?scheda=`` quelli di una scheda, ``?q=`` quelli già registrati con quel nome."""
    permission_classes = [ScriveChiAmministra]

    def get_queryset(self):
        return eventi.registrati()

    def list(self, request):
        if request.query_params.get("scheda"):
            return _esito(lambda: eventi.della_scheda(_ids(request)))
        return Response(eventi.cerca(request.query_params.get("q") or ""))

    def create(self, request):
        return _esito(lambda: eventi.voce(eventi.crea(request.user, _corpo(request))), 201)

    def partial_update(self, request, pk=None):
        e = self.get_object()
        return _esito(lambda: eventi.voce(eventi.modifica(e, _corpo(request))))

    @action(detail=True, methods=["post"])
    def partecipanti(self, request, pk=None):
        e = self.get_object()
        return _esito(lambda: eventi.voce(eventi.aggiungi(e, request.user, _corpo(request))))

    @action(detail=True, methods=["post"], url_path="togli-partecipante")
    def togli_partecipante(self, request, pk=None):
        """La risposta è vuota se con l'ultimo partecipante se n'è andato anche l'evento."""
        e = self.get_object()

        def fai():
            resta = eventi.togli(e, request.data.get("partecipazione"))
            return {"evento": eventi.voce(resta) if resta else None}
        return _esito(fai)


class AttoViewSet(viewsets.ViewSet):
    """Gli atti con luogo e partecipanti per ruolo: ``?versione=``, ``?scheda=``, ``?ruolo=``, ``?q=`` (titolo), ``?pagina=``."""
    permission_classes = [ScriveChiAmministra]

    def list(self, request):
        return _esito(lambda: atti.cerca(request.query_params, visitatore(request)))

    @action(detail=False, methods=["post"], url_path=r"partecipazioni/(?P<partecipazione>[0-9]{1,12})/cerchia")
    def cerchia(self, request, partecipazione=None):
        """Di chi è la cerchia di un testimone (``cerchia``: autore, beneficiario o vuota); risponde con l'atto."""
        return _esito(lambda: atti.scrivi_cerchia(int(partecipazione), request.user, _corpo(request).get("cerchia")))
