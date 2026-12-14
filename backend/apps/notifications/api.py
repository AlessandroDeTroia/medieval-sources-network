"""API delle notifiche: ognuno vede solo le proprie (REQ-UI-18).

- ``GET notifiche/`` le ultime 50, con ``non_lette``; ``?solo=non-lette`` per le sole non lette;
- ``GET notifiche/conteggio/`` il numero di non lette, per la campanella (chiamata leggera, ogni minuto);
- ``POST notifiche/segna-lette/`` con ``ids`` (o niente: tutte);
- ``GET/POST notifiche/preferenze/`` i tipi spenti (anche PUT).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from django.utils import timezone
from rest_framework import permissions, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.notifications.models import Notifica, PreferenzeNotifiche

QUANTE = 50


class NotificaSerializer(serializers.ModelSerializer):
    letta = serializers.SerializerMethodField()

    class Meta:
        model = Notifica
        fields = ["id", "tipo", "esito", "titolo", "testo", "collegamento", "creata_il", "letta"]

    def get_letta(self, n):
        return n.letta_il is not None


class NotificaViewSet(viewsets.GenericViewSet):
    serializer_class = NotificaSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        return Notifica.objects.filter(destinatario=self.request.user)

    def _non_lette(self):
        return self.get_queryset().filter(letta_il__isnull=True).count()

    def list(self, request):
        qs = self.get_queryset()
        if request.query_params.get("solo") == "non-lette":
            qs = qs.filter(letta_il__isnull=True)
        return Response({"non_lette": self._non_lette(), "notifiche": NotificaSerializer(qs[:QUANTE], many=True).data})

    @action(detail=False)
    def conteggio(self, request):
        return Response({"non_lette": self._non_lette()})

    @action(detail=False, methods=["post"], url_path="segna-lette")
    def segna_lette(self, request):
        qs = self.get_queryset().filter(letta_il__isnull=True)
        ids = request.data.get("ids")
        if ids is not None:
            if not isinstance(ids, list) or not all(isinstance(i, int) for i in ids):
                return Response({"errore": "ids deve essere un elenco di numeri"}, status=400)
            qs = qs.filter(pk__in=ids)
        segnate = qs.update(letta_il=timezone.now())
        return Response({"segnate": segnate, "non_lette": self._non_lette()})

    @action(detail=False, methods=["get", "put", "post"])
    def preferenze(self, request):
        p, _ = PreferenzeNotifiche.objects.get_or_create(utente=request.user)
        if request.method in ("PUT", "POST"):
            spenti = request.data.get("spenti", [])
            validi = set(Notifica.Tipo.values)
            if not isinstance(spenti, list) or not set(spenti) <= validi:
                return Response({"errore": f"tipi ammessi: {', '.join(sorted(validi))}"}, status=400)
            p.spenti = sorted(set(spenti))
            p.save(update_fields=["spenti"])
        return Response({"spenti": p.spenti,
                         "tipi": [{"tipo": v, "etichetta": str(l)} for v, l in Notifica.Tipo.choices]})
