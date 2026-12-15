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

from apps.notifications.attivita import senza_notizie
from apps.notifications.avanzamento import leggi
from apps.notifications.models import Attivita, Notifica, PreferenzeNotifiche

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


class AttivitaSerializer(serializers.ModelSerializer):
    avviata_da = serializers.SlugRelatedField(slug_field="username", read_only=True)
    senza_notizie = serializers.SerializerMethodField()
    avanzamento = serializers.SerializerMethodField()
    interrompibile = serializers.SerializerMethodField()

    class Meta:
        model = Attivita
        fields = ["id", "tipo", "titolo", "oggetto", "collegamento", "stato", "esito", "avviata_da", "task_id",
                  "creata_il", "iniziata_il", "finita_il", "senza_notizie", "avanzamento", "interrompibile"]

    def get_senza_notizie(self, a):
        return senza_notizie(a)

    def get_avanzamento(self, a):
        return leggi(a.task_id) if a.stato == Attivita.Stato.IN_CORSO else None

    def get_interrompibile(self, a):
        """Per ora si fermano gli arricchimenti, che girano in una sola transazione (REQ-ARR-29)."""
        return a.tipo == "arricchimento" and a.stato in (Attivita.Stato.IN_CODA, Attivita.Stato.IN_CORSO)


class AttivitaViewSet(viewsets.GenericViewSet):
    """Attività in corso e recenti (REQ-UI-29), per gli amministratori.

    - ``GET attivita/``: quelle in coda o in corso (le più vecchie di qualche ora sono «senza notizie»), poi le
      ultime finite, al massimo ``QUANTE``; con ``in_corso``, il loro numero;
    - ``GET attivita/?task=<id>``: una sola, per seguire un lavoro appena messo in coda;
    - ``POST attivita/<id>/interrompi/``: ferma un arricchimento e ne annulla le modifiche (REQ-ARR-29).

    Le attività in corso portano l'avanzamento (quota, fase, tempo trascorso e stima di quello che resta) se il
    lavoro lo segnala.
    """
    serializer_class = AttivitaSerializer
    permission_classes = [permissions.IsAdminUser]
    pagination_class = None

    def list(self, request):
        tid = request.query_params.get("task")
        if tid:
            a = Attivita.objects.filter(task_id=tid).first()
            return Response({"attivita": [AttivitaSerializer(a).data] if a else []})
        attive = [a for a in Attivita.objects.filter(stato__in=[Attivita.Stato.IN_CODA, Attivita.Stato.IN_CORSO])
                  .select_related("avviata_da")]
        vive = [a for a in attive if not senza_notizie(a)]
        finite = list(Attivita.objects.filter(stato__in=[Attivita.Stato.FINITA, Attivita.Stato.ERRORE,
                                                         Attivita.Stato.INTERROTTA])
                      .select_related("avviata_da")[:max(QUANTE - len(attive), 10)])
        return Response({"in_corso": len(vive), "attivita": AttivitaSerializer(vive + [a for a in attive if a not in vive] + finite,
                                                                                 many=True).data})

    @action(detail=True, methods=["post"])
    def interrompi(self, request, pk=None):
        """Ferma un lavoro interrompibile (un arricchimento) e ne annulla le modifiche (REQ-ARR-29)."""
        from apps.prosopography.arricchimenti import interrompi
        from apps.prosopography.models import Arricchimento
        a = Attivita.objects.filter(pk=pk).first()
        if a is None:
            return Response({"errore": "attività inesistente"}, status=404)
        if not AttivitaSerializer().get_interrompibile(a):
            return Response({"errore": "questa attività non si può interrompere"}, status=409)
        lavoro = Arricchimento.objects.filter(pk=a.oggetto.partition(":")[2] or 0).first()
        if lavoro is None:
            return Response({"errore": "arricchimento inesistente"}, status=404)
        if not lavoro.task_id and a.task_id:
            lavoro.task_id = a.task_id
        interrompi(lavoro)
        a.refresh_from_db()
        return Response(AttivitaSerializer(a).data, status=202)
