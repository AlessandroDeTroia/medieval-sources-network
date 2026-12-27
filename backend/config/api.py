"""API REST del portale (Django REST Framework)."""
from django.conf import settings
from django.db import transaction
from django.db.models import Q as models_q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, permissions, routers, serializers, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from config import coda, pubblico, seo
from config.accesso import PuoEsportareReti, visitatore
from config.gruppi_ed_eventi import AppartenenzaViewSet, AttoViewSet, EventoViewSet

from apps.networks.models import NetworkCheck, NetworkRun, NetworkSpec
from apps.notifications.api import AttivitaViewSet, NotificaViewSet
from apps.networks import explore as exploration
from apps.networks.esporta import VistaCambiata, esporta_vista
from apps.networks.services import export_run
from apps.networks.tasks import compute_network, verify_network
from apps.factoids import atti, attributi, citazioni, multilivello
from apps.factoids.date_dei_fatti import certezze_dei_passi, data_a_mano, della_redazione, tre_date
from apps.factoids.models import Factoid, Mention, PropostaMenzione
from apps.prosopography import normansicily, schede
from apps.prosopography.gerarchia import riepilogo, scelte
from apps.prosopography.linea import linea_del_tempo
from apps.prosopography.models import (Arricchimento, DatoEsterno, DecisionePersonale, Entity, ExternalId,
                                         Proposta)
from apps.prosopography.regesta import tappe_da_presenze
from apps.sources.datazione import per_documento
from apps.prosopography.wikidata import avvisi as avvisi_dato
from apps.prosopography.wikidata import decidi as decidi_dato
from apps.prosopography.decisioni import togli_superate
from apps.prosopography.tipo import cambia_tipo
from apps.prosopography.vista import Vista, applica_proposta, inverti_unione, separa_comune, verifica
from apps.quality.models import Anomaly, Segnalazione, ValidationRun
from apps.quality.tasks import run_checks
from apps.notifications.attivita import avviata_da
from apps.sources.conservazione import segue_la_versione_in_uso
from apps.sources.concordanze import decidi as decidi_concordanza
from apps.sources.non_marcate import avvisi_data, decidi_data
from apps.sources.models import Concordanza, Corpus, DataNelTesto, Edizione, GruppoFonti, Segment, Source, SourceVersion
from rfm import azioni, plugins
from rfm.errori import DatiNonValidi, messaggio


# ----------------------------------------------------------------- serializers
class CorpusSerializer(serializers.ModelSerializer):
    class Meta:
        model = Corpus
        fields = ["id", "slug", "name", "area", "description"]


class SourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Source
        fields = ["id", "slug", "title", "portal", "portal_url", "connector", "kind", "editor", "licence", "corpora",
                  "attiva", "disattivata_motivo", "disattivata_il", "gruppo", "ordine_nel_gruppo", "titolo_portale", "nome_scelto"]


class SourceVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = SourceVersion
        fields = ["id", "source", "label", "doi", "sha256", "retrieved_at", "meta", "diagnosis",
                  "indicators", "evaluation", "schema", "confronto", "outcome", "outcome_reason", "outcome_decided_at"]


class ExternalIdSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExternalId
        fields = ["scheme", "value", "cert", "ignored"]


class EntitySerializer(serializers.ModelSerializer):
    external_ids = serializers.SerializerMethodField()
    mention_count = serializers.SerializerMethodField()
    fonti = serializers.SerializerMethodField()
    anni = serializers.SerializerMethodField()

    class Meta:
        model = Entity
        fields = ["id", "kind", "label", "attrs", "latitude", "longitude", "provisional", "merged_into",
                  "external_ids", "mention_count", "fonti", "anni"]

    def get_external_ids(self, obj):
        """Gli identificativi della scheda e quelli che si ricavano dai dati esterni già letti (REQ-UI-47)."""
        if not hasattr(self, "_letti"):                            # in un elenco, una lettura sola per tutte le righe
            righe = self.parent.instance if isinstance(self.parent, serializers.ListSerializer) else [obj]
            self._letti = normansicily.identificativi([e.pk for e in righe])
        return [*ExternalIdSerializer(obj.external_ids.all(), many=True).data, *self._letti.get(obj.pk, [])]

    def get_mention_count(self, obj):
        """Menzioni nelle versioni in uso, con quelle delle varianti ricondotte (l'elenco le ha già dall'indice)."""
        if hasattr(obj, "n_menzioni"):
            return obj.n_menzioni
        return Mention.objects.filter(models_q(entity=obj) | models_q(entity__merged_into=obj),
                                      segment__document__version_id__in=schede.id_versioni_in_uso()).count()

    def _riassunto(self, obj):
        return (self.context.get("riassunti") or {}).get(obj.pk)

    def get_fonti(self, obj):
        r = self._riassunto(obj)
        return r["fonti"] if r else None

    def get_anni(self, obj):
        r = self._riassunto(obj)
        return r["anni"] if r else None


class SegnalazioneSerializer(serializers.ModelSerializer):
    autore = serializers.CharField(source="autore.username", read_only=True)

    class Meta:
        model = Segnalazione
        fields = ["id", "autore", "decision", "reason", "aggiornata_il"]


class AnomalySerializer(serializers.ModelSerializer):
    ambito = serializers.SerializerMethodField()
    attiva = serializers.BooleanField(source="active", read_only=True)
    segnalazioni = SegnalazioneSerializer(many=True, read_only=True)
    decisa_da = serializers.CharField(source="decided_by.username", default=None, read_only=True)
    oggetto = serializers.SerializerMethodField()
    scelte = serializers.SerializerMethodField()

    class Meta:
        model = Anomaly
        fields = ["id", "version", "ambito", "code", "level", "rule", "severity", "target", "message", "evidence",
                  "decision", "decision_status", "decided_by", "decisa_da", "decided_at", "reason",
                  "attiva", "first_run", "last_run", "resolved_at", "segnalazioni", "oggetto", "scelte"]
        read_only_fields = [f for f in fields if f not in ("decision", "reason")]

    def get_ambito(self, obj) -> str:
        return "versione" if obj.version_id else "portale"

    def _oggetto(self, obj) -> dict:
        from apps.quality.effetti import oggetto
        cache = self.context.setdefault("_oggetti", {})
        if obj.pk not in cache:
            cache[obj.pk] = oggetto(obj)
        return cache[obj.pk]

    def get_oggetto(self, obj) -> dict:
        """Che cosa indica l'anomalia: una scheda, una coppia, un documento, un'affermazione o nulla (REQ-VAL-G9)."""
        return self._oggetto(obj)

    def get_scelte(self, obj) -> list[dict]:
        """Le decisioni possibili, ciascuna con il suo effetto sui dati (REQ-VAL-G9)."""
        from apps.quality.effetti import ETICHETTE, scelte, spiega
        o = self._oggetto(obj)
        return [{"decisione": d, "etichetta": ETICHETTE[d], "effetto": spiega(o["tipo"], d, obj)} for d in scelte(obj, o)]


class ValidationRunSerializer(serializers.ModelSerializer):
    class Meta:
        model = ValidationRun
        fields = ["id", "scope", "version", "trigger", "requested_by", "policy_sha256", "started_at", "finished_at",
                  "stats", "error"]


class NetworkSpecSerializer(serializers.ModelSerializer):
    class Meta:
        model = NetworkSpec
        fields = ["id", "name", "method", "unit", "kinds", "layers", "filters", "include_inferred", "profile"]


class NetworkCheckSerializer(serializers.ModelSerializer):
    class Meta:
        model = NetworkCheck
        fields = ["id", "kind", "params", "result", "created_at"]


class NetworkRunSerializer(serializers.ModelSerializer):
    class Meta:
        model = NetworkRun
        fields = ["id", "spec", "spec_name", "versions", "created_at", "params", "stats", "measures", "nodes", "edges",
                  "sha256", "checks"]

    checks = NetworkCheckSerializer(many=True, read_only=True)

    spec_name = serializers.CharField(source="spec.name", read_only=True)


class NetworkRunListSerializer(serializers.ModelSerializer):
    spec_name = serializers.CharField(source="spec.name", read_only=True)

    class Meta:
        model = NetworkRun
        fields = ["id", "spec", "spec_name", "versions", "created_at", "params", "stats", "sha256"]


# ----------------------------------------------------------------- viewsets
class CorpusViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Corpus.objects.order_by("name")
    serializer_class = CorpusSerializer


def _del_gruppo(version: SourceVersion) -> list[SourceVersion]:
    """Le versioni in uso delle fonti attive del gruppo dell'edizione (lei sola se non è in un gruppo)."""
    from apps.sources.versioni import in_uso
    s = version.source
    if not s.gruppo_id:
        return [version]
    tutte = [in_uso(f) for f in Source.objects.filter(gruppo_id=s.gruppo_id, attiva=True)]
    return [v for v in tutte if v is not None] or [version]


def _elimina_in_coda(request, fonti: list, nome: str, gruppo: int | None = None):
    """Elimina in coda dopo la conferma scritta (REQ-AGG-10); comune a una fonte e a un gruppo."""
    from apps.notifications.attivita import avviata_da
    from apps.sources.rimozione import ConfermaMancante, conferma
    from apps.sources.tasks import elimina_fonti
    try:
        conferma(nome, request.data.get("conferma") or "")
    except ConfermaMancante as exc:
        return Response({"errore": messaggio(exc)}, status=400)
    r = elimina_fonti.delay([s.pk for s in fonti], request.user.pk, gruppo)
    avviata_da(r.id, request.user)
    payload = {"task": r.id}
    if r.ready():                                  # esecuzione immediata (collaudo)
        if r.failed():
            return Response({"task": r.id, "errore": str(r.result)}, status=502)
        payload["esito"] = r.get()
    return Response(payload, status=202)


class SourceViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Source.objects.order_by("title")
    serializer_class = SourceSerializer

    @action(detail=True, permission_classes=[permissions.IsAdminUser])
    def rimozione(self, request, pk=None):
        """Che cosa cambierebbe scollegando o eliminando la fonte, con i numeri (REQ-AGG-10). Solo amministratori."""
        from apps.sources.rimozione import riepilogo
        return Response(riepilogo([self.get_object()]))

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAdminUser])
    def elimina(self, request, pk=None):
        """Elimina la fonte con versioni, documenti, menzioni e schede rimaste senza menzioni; ``conferma`` deve
        essere il nome della fonte. Lavoro in coda (REQ-AGG-10). Solo amministratori."""
        s = self.get_object()
        return _elimina_in_coda(request, [s], s.title)

    @action(detail=False, url_path="versioni-in-uso")
    def versioni_in_uso(self, request):
        """Per ogni fonte: le versioni, quella in uso (l'ultima o la fissata) e il motivo (REQ-AGG-08)."""
        from apps.sources import versioni
        return Response([versioni.stato(s) for s in
                         Source.objects.select_related("versione_in_uso", "versione_scelta_da").order_by("title")])

    @action(detail=True, methods=["post"], url_path="versione-in-uso", permission_classes=[permissions.IsAdminUser])
    def versione_in_uso(self, request, pk=None):
        """Fissa una versione (``versione``, con ``motivo``) o torna all'ultima (``versione`` vuota). Solo amministratori."""
        from apps.sources import versioni
        source = self.get_object()
        vid = request.data.get("versione")
        v = SourceVersion.objects.filter(pk=vid, source=source).first() if vid else None
        if vid and v is None:
            return Response({"errore": "versione non trovata per questa fonte"}, status=400)
        try:
            versioni.fissa(source, v, request.data.get("motivo", ""), request.user)
        except ValueError as exc:
            return Response({"errore": messaggio(exc)}, status=400)
        return Response(versioni.stato(source))


    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAdminUser])
    def attiva(self, request, pk=None):
        """Disattiva (``attiva: false``, con ``motivo``) o riattiva una fonte (REQ-AGG-09). Solo amministratori."""
        from apps.sources import versioni
        accesa = request.data.get("attiva")
        if not isinstance(accesa, bool):
            return Response({"errore": "attiva deve essere true o false"}, status=400)
        source = self.get_object()
        try:
            versioni.attiva(source, accesa, request.data.get("motivo") or "", request.user)
        except ValueError as exc:
            return Response({"errore": messaggio(exc)}, status=400)
        return Response(versioni.stato(source))


    @action(detail=True, permission_classes=[permissions.IsAdminUser])
    def correzioni(self, request, pk=None):
        """Le correzioni decise nel portale per i curatori dell'edizione (REQ-ARR-06): quante e di che tipo o, con
        ``formato`` (csv, html), il file. Solo amministratori."""
        from apps.sources import correzioni
        try:
            if formato := request.query_params.get("formato"):
                return _allegato(*correzioni.esporta(self.get_object(), formato))
            return Response(correzioni.riepilogo(self.get_object()))
        except ValueError as exc:
            return Response({"errore": messaggio(exc)}, status=400)

    @action(detail=False)
    def panoramica(self, request):
        """Elenco per tutti: informazioni generali e stato della revisione della versione in uso, con i gruppi (REQ-UI-27)."""
        from apps.sources.gruppi import panoramica
        return Response(pubblico.panoramica() if visitatore(request) else panoramica())

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAdminUser])
    def nome(self, request, pk=None):
        """Sceglie il nome mostrato (``nome``) o torna a quello del portale (``nome`` vuoto). Solo amministratori."""
        from apps.sources.gruppi import rinomina
        try:
            s = rinomina(self.get_object(), request.data.get("nome") or "", request.user)
        except ValueError as exc:
            return Response({"errore": messaggio(exc)}, status=400)
        return Response({"id": s.pk, "nome": s.title, "titolo_portale": s.titolo_portale, "nome_scelto": s.nome_scelto})


    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAdminUser])
    def gruppo(self, request, pk=None):
        """Mette la fonte in un gruppo (``gruppo``: id) o la toglie dal suo (``gruppo`` vuoto). Solo amministratori."""
        from apps.sources.gruppi import sposta
        gid = request.data.get("gruppo")
        g = GruppoFonti.objects.filter(pk=gid).first() if gid else None
        if gid and g is None:
            return Response({"errore": "gruppo non trovato"}, status=400)
        s = sposta(self.get_object(), g)
        return Response({"id": s.pk, "gruppo": s.gruppo_id, "ordine": s.ordine_nel_gruppo})


class GruppoSerializer(serializers.ModelSerializer):
    fonti = serializers.SerializerMethodField()

    class Meta:
        model = GruppoFonti
        fields = ["id", "slug", "nome", "descrizione", "fonti"]

    def get_fonti(self, g):
        return list(g.fonti.order_by("ordine_nel_gruppo", "title").values_list("pk", flat=True))


class GruppoViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    """Gruppi di fonti (REQ-UI-27): li vedono tutti, li creano, cambiano e sciolgono gli amministratori.
    ``fonti`` è l'elenco ordinato delle fonti del gruppo (es. i volumi in ordine)."""
    queryset = GruppoFonti.objects.order_by("nome")
    serializer_class = GruppoSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [permissions.AllowAny()]
        return [permissions.IsAdminUser()]

    def _salva(self, request, gruppo=None):
        from apps.sources.gruppi import salva_gruppo
        d = request.data
        fonti = d.get("fonti")
        if fonti is not None and not isinstance(fonti, list):
            return Response({"errore": "fonti deve essere un elenco"}, status=400)
        nome = d.get("nome") if "nome" in d or gruppo is None else gruppo.nome
        descrizione = d.get("descrizione") if "descrizione" in d or gruppo is None else gruppo.descrizione
        try:
            g = salva_gruppo(nome or "", descrizione or "", fonti, gruppo, request.user)
        except (ValueError, TypeError) as exc:
            return Response({"errore": messaggio(exc)}, status=400)
        return Response(GruppoSerializer(g).data, status=200 if gruppo else 201)

    def create(self, request):
        return self._salva(request)

    def partial_update(self, request, pk=None):
        return self._salva(request, self.get_object())

    def perform_destroy(self, instance):
        from apps.sources.gruppi import sciogli_gruppo
        sciogli_gruppo(instance)

    @action(detail=False)
    def proposte(self, request):
        """Gruppi suggeriti dal catalogo del portale, da creare a mano."""
        from apps.sources.gruppi import proposte_di_gruppo
        return Response(proposte_di_gruppo())

    @action(detail=True)
    def rimozione(self, request, pk=None):
        """Che cosa cambierebbe scollegando o eliminando tutte le fonti del gruppo (REQ-AGG-10)."""
        from apps.sources.rimozione import riepilogo
        g = self.get_object()
        return Response({"gruppo": {"id": g.pk, "nome": g.nome},
                         **riepilogo(list(g.fonti.order_by("ordine_nel_gruppo", "title")))})

    @action(detail=True, methods=["post"])
    def attiva(self, request, pk=None):
        """Scollega (``attiva: false``, con ``motivo``) o ricollega tutte le fonti del gruppo, una volta sola."""
        from apps.sources.rimozione import attiva_gruppo
        accesa = request.data.get("attiva")
        if not isinstance(accesa, bool):
            return Response({"errore": "attiva deve essere true o false"}, status=400)
        g = self.get_object()
        try:
            cambiate = attiva_gruppo(g, accesa, request.data.get("motivo") or "", request.user)
        except ValueError as exc:
            return Response({"errore": messaggio(exc)}, status=400)
        return Response({"cambiate": len(cambiate), "fonti": g.fonti.count()})

    @action(detail=True, methods=["post"])
    def elimina(self, request, pk=None):
        """Elimina il gruppo e tutte le sue fonti; ``conferma`` deve essere il nome del gruppo. Lavoro in coda."""
        g = self.get_object()
        fonti = list(g.fonti.all())
        if not fonti:
            return Response({"errore": "il gruppo non ha fonti: per toglierlo, scioglilo"}, status=400)
        return _elimina_in_coda(request, fonti, g.nome, g.pk)


def menzioni_del_passo(s: Segment) -> list[dict]:
    """Le menzioni di un passo come le legge il Lettore (con ``mentions__entity`` già caricate), in ordine."""
    return [{"id": m.pk, "start": m.start, "end": m.end, "surface": m.surface, "entity": m.entity_id,
             "kind": m.entity.kind, "label": m.entity.label, "provenance": m.provenance, "cert": m.cert,
             "resp": m.resp}
            for m in sorted(s.mentions.all(), key=lambda m: m.start)]


class SegmentoViewSet(viewsets.ViewSet):
    """Un passo con il testo intero e le sue menzioni, come nel Lettore: serve a proporre una marcatura dalla
    scheda senza caricare tutto il documento (REQ-MOD-13)."""

    def retrieve(self, request, pk=None):
        s = get_object_or_404(Segment.objects.select_related("document").prefetch_related("mentions__entity"), pk=pk)
        return Response({"id": s.pk, "index": s.index, "paragraph": s.paragraph, "text": s.text,
                         "documento": s.document_id, "versione": s.document.version_id,
                         "mentions": menzioni_del_passo(s)})


class SourceVersionViewSet(viewsets.ReadOnlyModelViewSet):
    """Versioni importate; /testo/ restituisce il testo segmentato con le menzioni (lettore)."""
    queryset = SourceVersion.objects.select_related("source")
    serializer_class = SourceVersionSerializer

    TEXT_PAGE = 50

    def _da_leggere(self, request) -> SourceVersion | None:
        """La versione per il lettore; niente se chi legge non ha un account e il testo non è aperto a tutti (REQ-NF-23)."""
        v = self.get_object()
        return v if not visitatore(request) or pubblico.leggibile(v) else None

    @staticmethod
    def _chiusa() -> Response:
        return Response({"errore": "Il testo di questa edizione non è aperto a tutti."}, status=404)

    @action(detail=True, url_path="rete-cambiata")
    def rete_cambiata(self, request, pk=None):
        """Che cosa cambia nella rete della fonte rispetto alla versione precedente (REQ-AGG-07); ``null`` per la prima."""
        from apps.networks.aggiornamenti import rete_cambiata
        return Response({"cambi": rete_cambiata(self.get_object())})

    # ------------------------------------------------------------- revisione per edizione (REQ-VAL-G4)
    @staticmethod
    def _revisione(v: SourceVersion, per_gruppo: dict | None = None) -> dict:
        from django.db.models import Count, Q
        a = Anomaly.objects.filter(version=v)
        aperte = a.filter(active=True)
        conti = aperte.aggregate(
            alta=Count("pk", filter=Q(severity="alta")), media=Count("pk", filter=Q(severity="media")),
            bassa=Count("pk", filter=Q(severity="bassa")),
            da_rivedere=Count("pk", filter=Q(decision_status=Anomaly.DecisionStatus.AUTO)),
            alta_da_rivedere=Count("pk", filter=Q(severity="alta", decision_status=Anomaly.DecisionStatus.AUTO)),
            media_da_rivedere=Count("pk", filter=Q(severity="media", decision_status=Anomaly.DecisionStatus.AUTO)),
            segnalate=Count("pk", distinct=True, filter=Q(decision_status=Anomaly.DecisionStatus.AUTO, segnalazioni__isnull=False)))
        ultimo = v.runs.order_by("-started_at").first()
        return {
            "id": v.pk, "fonte": v.source.title, "slug": v.source.slug, "portale": v.source.portal,
            "versione": v.label, "importata": v.retrieved_at, "esito": v.outcome,
            "esito_proposto": (v.evaluation or {}).get("esito"), "motivazione": v.outcome_reason,
            "esito_deciso_da": v.outcome_decided_by.get_username() if v.outcome_decided_by else None,
            "esito_deciso_il": v.outcome_decided_at,
            "anomalie": {**conti, "aperte": aperte.count(), "riviste": a.exclude(decision_status=Anomaly.DecisionStatus.AUTO).count(),
                         "non_piu_rilevate": a.filter(active=False).count()},
            "documenti": v.documents.count(),
            "ultimo_controllo": ultimo.started_at if ultimo else None,
            "rielaborata_il": (v.meta or {}).get("rielaborata_il"),
            "indicatori": (v.evaluation or {}).get("indicatori", []),
            # il gruppo della fonte, per decidere una volta sola su tutte le sue edizioni (REQ-AGG-10)
            "gruppo": ({"id": v.source.gruppo_id, "nome": v.source.gruppo.nome,
                        "edizioni": (per_gruppo or {}).get(v.source.gruppo_id) or v.source.gruppo.fonti.count()}
                       if v.source.gruppo_id else None),
        }

    REVISIONE_PAGINA = 10
    STATI_REVISIONE = ("attive", "trattenute", "da_rivedere", "segnalate", "tutte")

    @action(detail=False)
    def revisione(self, request):
        """Le edizioni con lo stato della revisione, dieci per pagina, prima quelle con più anomalie da rivedere (REQ-UI-34).

        Ogni versione ha uno ``stato`` rispetto al portale: «in uso», «trattenuta» (più recente di quella in uso e
        ferma al cancello dell'esito, REQ-VAL-G8), «precedente», «rifiutata», «scollegata» (fonte disattivata).
        Filtri: ``stato`` (attive = in uso e trattenute, predefinito; trattenute; da_rivedere; segnalate; tutte),
        ``q`` (nome della fonte o del portale), ``gruppo`` (id), ``pagina`` (``per_pagina=tutte``: una pagina sola).
        Ordine: le attive, poi le altre (solo con ``tutte``); dentro, per anomalie da rivedere, segnalazioni e nome.
        Oltre l'ultima pagina risponde l'ultima: decidendo le anomalie l'elenco si accorcia.
        Risponde con ``riepilogo`` (quante per stato, per i filtri) e ``gruppi`` (totali per gruppo di fonti)."""
        from django.db.models import Count, Q
        from apps.sources import versioni as vv
        q = request.query_params
        stato_filtro = q.get("stato") or "attive"
        if stato_filtro not in self.STATI_REVISIONE:
            return Response({"errore": f"stato non previsto: {stato_filtro}"}, status=400)
        tutte = list(SourceVersion.objects.select_related("source__gruppo", "outcome_decided_by")
                     .order_by("source_id", "retrieved_at", "pk"))
        conti = {r["version"]: r for r in Anomaly.objects.filter(version__isnull=False, active=True).values("version")
                 .annotate(da_rivedere=Count("pk", filter=Q(decision_status=Anomaly.DecisionStatus.AUTO)),
                           segnalate=Count("pk", distinct=True, filter=Q(decision_status=Anomaly.DecisionStatus.AUTO,
                                                                         segnalazioni__isnull=False)))}
        per_fonte: dict[int, list[SourceVersion]] = {}
        for v in tutte:
            per_fonte.setdefault(v.source_id, []).append(v)
        stato: dict[int, str] = {}
        for elenco in per_fonte.values():
            fonte = elenco[0].source
            fissata = fonte.versione_in_uso_id
            uso = next((v for v in elenco if v.pk == fissata), None) or vv._scegli(elenco)
            for v in elenco:
                if not fonte.attiva:
                    stato[v.pk] = "scollegata"
                elif uso is not None and v.pk == uso.pk:
                    stato[v.pk] = "in uso"
                elif v.outcome in vv.DA_DECIDERE and (uso is None or (v.retrieved_at, v.pk) > (uso.retrieved_at, uso.pk)):
                    stato[v.pk] = "trattenuta"
                elif v.outcome == SourceVersion.Outcome.RIFIUTATO:
                    stato[v.pk] = "rifiutata"
                else:
                    stato[v.pk] = "precedente"
        attiva = lambda v: stato[v.pk] in ("in uso", "trattenuta")
        da_riv = lambda v: conti.get(v.pk, {}).get("da_rivedere", 0)
        segn = lambda v: conti.get(v.pk, {}).get("segnalate", 0)
        riepilogo = {"attive": sum(map(attiva, tutte)),
                     "trattenute": sum(stato[v.pk] == "trattenuta" for v in tutte),
                     "da_rivedere": sum(attiva(v) and da_riv(v) > 0 for v in tutte),
                     "segnalate": sum(attiva(v) and segn(v) > 0 for v in tutte),
                     "tutte": len(tutte)}
        gruppi: dict[int, dict] = {}
        for v in tutte:
            g = v.source.gruppo
            if g is None or not attiva(v):
                continue
            x = gruppi.setdefault(g.pk, {"id": g.pk, "nome": g.nome, "edizioni": 0, "da_rivedere": 0, "segnalate": 0,
                                         "trattenute": 0})
            x["edizioni"] += stato[v.pk] == "in uso"
            x["trattenute"] += stato[v.pk] == "trattenuta"
            x["da_rivedere"] += da_riv(v)
            x["segnalate"] += segn(v)
        scelte = {"attive": attiva, "trattenute": lambda v: stato[v.pk] == "trattenuta",
                  "da_rivedere": lambda v: attiva(v) and da_riv(v) > 0,
                  "segnalate": lambda v: attiva(v) and segn(v) > 0, "tutte": lambda v: True}[stato_filtro]
        risultati = [v for v in tutte if scelte(v)]
        if testo := (q.get("q") or "").strip().casefold():
            risultati = [v for v in risultati if testo in v.source.title.casefold()
                         or testo in (v.source.portal or "").casefold() or testo in (v.label or "").casefold()]
        if (gruppo := q.get("gruppo")) and gruppo.isdigit():
            risultati = [v for v in risultati if v.source.gruppo_id == int(gruppo)]
        risultati.sort(key=lambda v: (not attiva(v), -da_riv(v), -segn(v), v.source.title.casefold(),
                                      -v.retrieved_at.timestamp() if v.retrieved_at else 0))
        try:
            pagina = max(1, int(q.get("pagina") or 1))
        except ValueError:
            pagina = 1
        n = (len(risultati) or 1) if q.get("per_pagina") == "tutte" else self.REVISIONE_PAGINA   # tutte: versione dimostrativa
        pagine = max(1, -(-len(risultati) // n))
        pagina = min(pagina, pagine)
        per_gruppo = dict(GruppoFonti.objects.annotate(n=Count("fonti", filter=Q(fonti__attiva=True)))
                          .values_list("pk", "n"))
        usi = {sid: next((x for x in elenco if stato[x.pk] == "in uso"), None) for sid, elenco in per_fonte.items()}
        pezzo = []
        for v in risultati[(pagina - 1) * n:pagina * n]:
            d = self._revisione(v, per_gruppo)
            d["stato"] = stato[v.pk]
            uso = usi.get(v.source_id)
            d["in_uso"] = ({"id": uso.pk, "versione": uso.label, "importata": uso.retrieved_at}
                           if uso is not None and uso.pk != v.pk else None)
            d["fissata"] = v.source.versione_in_uso_id == v.pk
            pezzo.append(d)
        return Response({"count": len(risultati), "pagina": pagina, "pagine": pagine,
                         "riepilogo": riepilogo, "gruppi": sorted(gruppi.values(), key=lambda g: g["nome"].casefold()),
                         "results": pezzo})

    @action(detail=True, url_path="revisione")
    def revisione_edizione(self, request, pk=None):
        """Lo stato della revisione di una sola edizione (per aprirla dall'indirizzo, anche fuori dalla pagina)."""
        v = self.get_object()
        d = self._revisione(v)
        from apps.sources import versioni as vv
        uso = vv.in_uso(v.source) if v.source.attiva else None
        d["stato"] = ("scollegata" if not v.source.attiva else "in uso" if uso and uso.pk == v.pk
                      else "trattenuta" if v in vv.trattenute(v.source, uso)
                      else "rifiutata" if v.outcome == SourceVersion.Outcome.RIFIUTATO else "precedente")
        d["in_uso"] = ({"id": uso.pk, "versione": uso.label, "importata": uso.retrieved_at}
                       if uso is not None and uso.pk != v.pk else None)
        d["fissata"] = v.source.versione_in_uso_id == v.pk
        return Response(d)

    @action(detail=True)
    def statistiche(self, request, pk=None):
        """Che cosa contiene l'edizione e quanto è affidabile: documenti, menzioni, persone, luoghi, relazioni (REQ-VAL-G6)."""
        from apps.sources.statistiche import statistiche
        return Response(statistiche(self.get_object()))

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAdminUser])
    def ricontrolla(self, request, pk=None):
        """Riesegue i controlli solo su questa edizione; le decisioni restano. Solo amministratori (REQ-VAL-G5)."""
        from apps.quality.controls import revalidate_version
        version = self.get_object()
        run = revalidate_version(version, ValidationRun.Trigger.REQUEST, request.user)
        if run.error:
            return Response({"errore": run.error}, status=502)
        return Response({"controllo": run.pk, "stats": run.stats, "edizione": self._revisione(version)})

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAdminUser])
    def esito(self, request, pk=None):
        """Esito dell'edizione deciso da un amministratore, con motivazione obbligatoria."""
        version = self.get_object()
        esito = request.data.get("esito")
        motivazione = (request.data.get("motivazione") or "").strip()
        if esito not in SourceVersion.Outcome.values:
            return Response({"errore": f"esito non valido: {esito}"}, status=400)
        if not motivazione:
            return Response({"errore": "la motivazione è obbligatoria"}, status=400)
        tutte = _del_gruppo(version) if request.data.get("gruppo") else [version]
        adesso = timezone.now()
        with segue_la_versione_in_uso([v.source_id for v in tutte]):
            SourceVersion.objects.filter(pk__in=[v.pk for v in tutte]).update(
                outcome=esito, outcome_reason=motivazione, outcome_decided_by=request.user, outcome_decided_at=adesso)
        version.refresh_from_db()
        return Response({**self._revisione(version), "edizioni_decise": len(tutte)})

    @action(detail=False, methods=["post"], url_path="esito-in-blocco", permission_classes=[permissions.IsAdminUser])
    def esito_in_blocco(self, request):
        """Lo stesso esito, con la stessa motivazione, per più versioni scelte nella revisione (REQ-UI-35):
        per esempio ammettere insieme le versioni nuove trattenute (REQ-VAL-G8)."""
        ids = [int(x) for x in (request.data.get("ids") or []) if str(x).isdigit()]
        esito = request.data.get("esito")
        motivazione = (request.data.get("motivazione") or "").strip()
        if esito not in SourceVersion.Outcome.values:
            return Response({"errore": f"esito non valido: {esito}"}, status=400)
        if not motivazione:
            return Response({"errore": "la motivazione è obbligatoria"}, status=400)
        if not ids:
            return Response({"errore": "nessuna versione scelta"}, status=400)
        scelte = SourceVersion.objects.filter(pk__in=ids)
        with segue_la_versione_in_uso(scelte.values_list("source_id", flat=True)):
            n = scelte.update(outcome=esito, outcome_reason=motivazione, outcome_decided_by=request.user,
                              outcome_decided_at=timezone.now())
        return Response({"edizioni_decise": n, "esito": esito})

    @action(detail=True)
    def testo(self, request, pk=None):
        """Testo per pagine di 50 documenti: ``pagina`` (da 1) oppure ``documento``, che apre la sua pagina.

        Ogni documento porta le sue concordanze (REQ-VAL-32) con i documenti delle altre fonti in uso: le accettate
        per tutti, le proposte in attesa solo per chi amministra; e l'atto, con luogo e partecipanti per ruolo (REQ-ARR-14)."""
        version = self._da_leggere(request)
        if version is None:
            return self._chiusa()
        docs = version.documents.order_by("pk")
        total = docs.count()
        pages = max(1, -(-total // self.TEXT_PAGE))
        try:
            page = int(request.query_params.get("pagina") or 1)
        except ValueError:
            return Response({"errore": "«pagina» vuole un numero"}, status=400)
        if doc := request.query_params.get("documento"):
            if not (doc.isascii() and doc.isdecimal() and len(doc) <= 12) or not docs.filter(pk=doc).exists():
                return Response({"errore": f"documento {doc} non presente nella versione"}, status=404)
            page = docs.filter(pk__lt=doc).count() // self.TEXT_PAGE + 1
        page = min(max(page, 1), pages)
        start = (page - 1) * self.TEXT_PAGE
        out = []
        pagina = list(docs.prefetch_related("segments__mentions__entity")[start:start + self.TEXT_PAGE])
        datazioni = per_documento(ids=[d.pk for d in pagina])          # data propria o ereditata (REQ-ARR-26)
        certezze = certezze_dei_passi([s.pk for d in pagina for s in d.segments.all() if s.date_not_before or s.date_not_after])
        gemelli = concordanze_dei_documenti([d.pk for d in pagina], bool(request.user.is_staff))
        degli_atti = atti.dei_documenti([d.pk for d in pagina], visitatore(request))      # chi vi partecipa (REQ-ARR-14)
        for d in pagina:
            dz_ = datazioni.get(d.pk)
            out.append({"id": d.pk, "xml_id": d.xml_id, "title": d.title, "doc_type": d.doc_type,
                        "date_not_before": d.date_not_before, "date_not_after": d.date_not_after,
                        "date_cert": d.date_cert, "attrs": d.attrs,
                        "datazione": dz_.come_dict() if dz_ else None, "concordanze": gemelli.get(d.pk, []),
                        "atto": degli_atti.get(d.pk), "segments": [
                {"id": s.pk, "index": s.index, "paragraph": s.paragraph, "text": s.text, "mentions": menzioni_del_passo(s),
                 # la data dei fatti detti nel passo, quando ne ha una propria (REQ-MOD-06)
                 **({"data": {"da": s.date_not_before, "a": s.date_not_after, "certezza": certezze.get(s.pk, "")}}
                    if s.date_not_before or s.date_not_after else {})}
                for s in d.segments.all()]})
        if visitatore(request):
            out = pubblico.documenti(out)
        s = version.source
        return Response({"version": version.pk, "documents": out, "totale_documenti": total,
                         "pagina": page, "pagine": pages,
                         # chi riusa o legge un'edizione ne vede sempre titolo, curatori, licenza e provenienza
                         "fonte": {"titolo": s.title, "curatori": s.editor, "portale": s.portal, "indirizzo": s.portal_url,
                                   "licenza": pubblico.licenza(version), "versione": version.label,
                                   "redazione": della_redazione(s)}})

    @action(detail=True)
    def indice(self, request, pk=None):
        """Tutti i documenti della versione, con data e pagina del lettore: per cercare e saltare."""
        version = self._da_leggere(request)
        if version is None:
            return self._chiusa()
        rows = version.documents.order_by("pk").values_list("pk", "xml_id", "title", "date_not_before", "date_not_after")
        return Response({"version": version.pk, "documents": [
            {"id": pk_, "xml_id": x, "title": t, "date_not_before": a, "date_not_after": b, "pagina": i // self.TEXT_PAGE + 1}
            for i, (pk_, x, t, a, b) in enumerate(rows)]})


class EntityViewSet(viewsets.ReadOnlyModelViewSet):
    """Schede di persone, luoghi e gruppi (REQ-UI-03, REQ-UI-24, REQ-UI-25).

    Elenco: `q` (nome o forma), `kind`, `stato` (rivista, non-rivista, ricondotta, esclusa; senza, le ricondotte
    restano nella scheda principale), `identificata` (si/no), `menzioni` (con/senza menzioni nelle versioni in uso;
    se manca, tutte), `fonte`, `ordine` (menzioni o nome). Ogni riga dice in quali fonti compare la scheda e in che
    anni. `faccette/` dà i conteggi, `<id>/profilo/` il riassunto.
    """
    serializer_class = EntitySerializer

    def list(self, request, *args, **kwargs):
        # l'ordine delle schede viene dalla cache (schede.elenco); dal database si leggono solo quelle della pagina
        versioni = schede.id_versioni_in_uso()
        ids = schede.elenco(pubblico.filtri(request.query_params) if visitatore(request) else request.query_params, versioni)
        pagina = self.paginate_queryset(ids)
        scelte = pagina if pagina is not None else ids
        trovate = Entity.objects.filter(pk__in=scelte).prefetch_related("external_ids").in_bulk()
        righe = [trovate[pk] for pk in scelte if pk in trovate]
        conteggi = schede.menzioni_per_scheda(versioni)
        for e in righe:
            e.n_menzioni = conteggi.get(e.pk, 0)
        context = {**self.get_serializer_context(), "riassunti": schede.riassunti([e.pk for e in righe], versioni)}
        data = EntitySerializer(righe, many=True, context=context).data
        if visitatore(request):
            data = [pubblico.scheda(d) for d in data]
        return self.get_paginated_response(data) if pagina is not None else Response(data)

    def get_object(self):
        e = super().get_object()
        if visitatore(self.request):                 # solo schede citate nelle fonti in uso (REQ-NF-23)
            pubblico.controlla(e)
        return e

    def retrieve(self, request, *args, **kwargs):
        e = self.get_object()
        dati = EntitySerializer(e, context=self.get_serializer_context()).data
        if visitatore(request):
            dati = pubblico.scheda(dati)
        return Response({**dati, "da_indicizzare": seo.scheda_da_indicizzare(e)})

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAdminUser])
    def separa(self, request, pk=None):
        """Annulla l'unione nella base comune (REQ-MOD-11): la scheda torna a sé. Serve il motivo."""
        try:
            e = separa_comune(self.get_object(), request.user, request.data.get("motivo") or "")
        except ValueError as err:
            return Response({"errore": messaggio(err)}, status=400)
        togli_superate()
        return Response(EntitySerializer(e).data)

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAdminUser])
    def inverti(self, request, pk=None):
        """Rovescia l'unione (REQ-MOD-11): questa variante diventa la scheda principale, la principale una sua variante."""
        try:
            e = inverti_unione(self.get_object(), request.user, request.data.get("motivo") or "")
        except ValueError as err:
            return Response({"errore": messaggio(err)}, status=400)
        return Response(EntitySerializer(e).data)

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAdminUser])
    def tipo(self, request, pk=None):
        """Cambia il tipo della scheda (persona, luogo, gruppo) e delle sue varianti (REQ-MOD-12). Serve il motivo;
        la risposta porta gli avvisi su ciò che conviene guardare dopo (decisioni, proposte, coordinate)."""
        try:
            e, avvisi = cambia_tipo(self.get_object(), request.data.get("tipo") or "", request.user,
                                    request.data.get("motivo") or "")
        except ValueError as err:
            return Response({"errore": messaggio(err)}, status=400)
        togli_superate()
        return Response({**EntitySerializer(e).data, "avvisi": avvisi})

    @action(detail=False)
    def faccette(self, request):
        if visitatore(request):
            return Response(pubblico.faccette(schede.faccette(pubblico.filtri(request.query_params))))
        return Response(schede.faccette(request.query_params))

    @action(detail=True)
    def profilo(self, request, pk=None):
        return Response(schede.profilo(self.get_object(), senza_rifiutate=visitatore(request)))

    @action(detail=True)
    def linea(self, request, pk=None):
        """La linea del tempo (REQ-UI-11): date, cariche ed eventi degli archivi esterni accanto alle menzioni datate,
        con le incoerenze. Un visitatore non vede le proposte da decidere (REQ-NF-23)."""
        return Response(linea_del_tempo(self.get_object(), pubblico.STATI_ESTERNI if visitatore(request) else None))

    @action(detail=True)
    def menzioni(self, request, pk=None):
        """Le menzioni della scheda nelle versioni in uso (`versioni=tutte` per tutte), filtrabili per fonte e forma."""
        entity = self.get_object()
        ospite = visitatore(request)
        if request.query_params.get("vista") == "personale" and not ospite:       # le schede ricondotte nella vista personale
            ids = list(Vista.di_utente(request.user).alias({entity.pk}))
        else:
            ids = [entity.pk, *Entity.objects.filter(merged_into=entity).values_list("pk", flat=True)]
        qs = Mention.objects.filter(entity_id__in=ids)
        if ospite or request.query_params.get("versioni") != "tutte":
            qs = qs.filter(segment__document__version_id__in=schede.id_versioni_in_uso())
        if fonte := request.query_params.get("fonte"):
            if not (fonte.isascii() and fonte.isdecimal() and len(fonte) <= 12):
                return Response({"errore": "«fonte» vuole il numero di una fonte"}, status=400)
            qs = qs.filter(segment__document__version__source_id=fonte)
        if forma := request.query_params.get("forma"):
            qs = qs.filter(surface=forma)
        qs = qs.select_related("segment__document__version__source").order_by("segment__document", "segment__index")
        page = self.paginate_queryset(qs)
        data = [{"id": m.pk, "segmento": m.segment_id, "start": m.start, "end": m.end,
                 "surface": m.surface, "provenance": m.provenance, "cert": m.cert,
                 "fonte": m.segment.document.version.source.title, "fonte_id": m.segment.document.version.source_id,
                 "versione": m.segment.document.version_id, "documento": m.segment.document_id,
                 "titolo": m.segment.document.title,
                 "data": m.segment.document.date_not_before.isoformat() if m.segment.document.date_not_before else None,
                 "testo": m.segment.text[:400]} for m in page]
        return self.get_paginated_response(data)

    @action(detail=True)
    def esterni(self, request, pk=None):
        """Dati letti da Wikidata, dal Norman Sicily Project e da GeoNames per la scheda e per quelle ricondotte a lei
        (REQ-ARR-16, REQ-ARR-20, REQ-ARR-34, REQ-UI-11)."""
        entity = self.get_object()
        ids = [entity.pk, *Entity.objects.filter(merged_into=entity).values_list("pk", flat=True)]
        qs = DatoEsterno.objects.filter(entita_id__in=ids).exclude(tipo=DatoEsterno.Tipo.PRESENZA)
        dati = list(qs.order_by("tipo", "anno_da", "pk"))
        valgono = scelte(dati)                    # quale data si usa, dove la danno più archivi (REQ-ARR-35)
        righe = [{**x, "prevale": valgono.get(x["id"])} for x in DatoEsternoSerializer(dati, many=True).data]
        return Response(pubblico.esterni(righe) if visitatore(request) else righe)

    @action(detail=True)
    def presenze(self, request, pk=None):
        """Presenze datate della scheda dai Regesta Imperii, in ordine di data, con le tappe (REQ-ARR-23, REQ-ANA-24).

        Senza le presenze rifiutate. Ogni presenza dice luogo, giorni, precisione, regesto e collegamento al
        luogo del portale; le tappe uniscono le presenze consecutive nello stesso luogo.
        """
        entity = self.get_object()
        ids = [entity.pk, *Entity.objects.filter(merged_into=entity).values_list("pk", flat=True)]
        qs = (DatoEsterno.objects.filter(entita_id__in=ids, tipo=DatoEsterno.Tipo.PRESENZA)
              .exclude(stato=DatoEsterno.Stato.RIFIUTATO).select_related("oggetto"))
        voci = sorted(({"id": d.pk, "regesto": d.elemento, "luogo": d.etichetta, "scheda_luogo": d.oggetto_id,
                        "scheda_luogo_nome": d.oggetto.label if d.oggetto_id else "", "stato": d.stato,
                        **{k: d.tempo.get(k) for k in ("da", "a", "precisione", "lat", "lon", "geonames", "url",
                                                        "collegamento", "incompatibile_con")}} for d in qs),
                      key=lambda v: (v["da"] or "", v["a"] or "", v["regesto"]))
        if visitatore(request):
            voci = pubblico.presenze(voci)
        return Response({"archivio": "regesta-imperii", "presenze": voci, "tappe": tappe_da_presenze(voci)})

    def get_queryset(self):
        # l'elenco non passa di qui: filtri e ordine stanno in schede.elenco
        return Entity.objects.prefetch_related("external_ids").order_by("label")


class AnomalyViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Coda di revisione: elenco filtrabile e decisione dello studioso."""
    serializer_class = AnomalySerializer

    def get_queryset(self):
        qs = Anomaly.objects.select_related("decided_by").prefetch_related("segnalazioni__autore").order_by("version", "code")
        return self.filtra(qs, self.request.query_params)

    MASSIMO_SELEZIONE = 20_000

    @staticmethod
    def filtra(qs, q):
        """I filtri dell'elenco, usati anche per scegliere «tutte quelle che rispondono ai filtri» (REQ-UI-35)."""
        if q.get("segnalate") == "true":                  # coda dell'amministratore: segnalate e non ancora decise
            qs = qs.filter(segnalazioni__isnull=False, decision_status=Anomaly.DecisionStatus.AUTO).distinct()
        for param in ("severity", "decision", "decision_status", "rule", "version", "level"):
            if value := q.get(param):
                qs = qs.filter(**{param: value})
        if ambito := q.get("ambito"):
            qs = qs.filter(version__isnull=ambito == "portale")
        if (attiva := q.get("attiva")) in ("true", "false"):
            qs = qs.filter(active=attiva == "true")
        if q.get("in_uso") == "true":       # solo le edizioni in uso e la base comune: il resto è storia (REQ-UI-34)
            from apps.sources.versioni import id_in_uso
            qs = qs.filter(models_q(version__isnull=True) | models_q(version__in=id_in_uso()))
        if testo := (q.get("q") or "").strip():
            qs = qs.filter(models_q(message__icontains=testo) | models_q(target__icontains=testo)
                           | models_q(rule__icontains=testo))
        if (gruppo := str(q.get("gruppo") or "")).isdigit():   # le edizioni di un gruppo di fonti (REQ-AGG-10)
            qs = qs.filter(version__source__gruppo_id=int(gruppo))
        if regole := q.get("regole"):
            elenco = regole if isinstance(regole, list) else str(regole).split(",")
            qs = qs.filter(rule__in=[r for r in elenco if r])
        return qs

    @action(detail=False)
    def gruppi(self, request):
        """Le anomalie che rispondono ai filtri raggruppate per regola e gravità, le più numerose prima (REQ-UI-35):
        per rivedere insieme le cose dello stesso tipo. Per ogni gruppo un messaggio d'esempio e quante edizioni."""
        from django.db.models import Count, Min
        qs = self.filtra(Anomaly.objects.all(), request.query_params).order_by()
        righe = (qs.values("rule", "severity")
                 .annotate(n=Count("pk", distinct=True), edizioni=Count("version", distinct=True), esempio=Min("message"),
                           da_rivedere=Count("pk", distinct=True, filter=models_q(decision_status=Anomaly.DecisionStatus.AUTO)))
                 .order_by("-n", "rule"))
        return Response({"count": qs.values("pk").distinct().count(), "results": list(righe[:500])})

    def _selezione(self, data):
        """Le anomalie scelte: ``ids`` (scelte una per una) più quelle che rispondono a ``filtri`` (gli stessi
        parametri dell'elenco, con ``regole`` per i gruppi interi). Al più MASSIMO_SELEZIONE."""
        ids = [int(x) for x in (data.get("ids") or []) if str(x).isdigit()]
        cond = models_q(pk__in=ids)
        if isinstance(data.get("filtri"), dict):
            cond |= models_q(pk__in=self.filtra(Anomaly.objects.all(), data["filtri"]).values("pk"))
        elif not ids:
            return None
        return Anomaly.objects.filter(cond).order_by("pk")

    SINCRONE = 1000          # oltre, la decisione va in coda come attività interrompibile (REQ-UI-31)
    CAMPIONE_PROVA = 2000    # oltre, l'anteprima guarda un campione e stima il resto

    @action(detail=False, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def selezione(self, request):
        """Una decisione (amministratori) o una segnalazione (chi ha un account) su molte anomalie insieme (REQ-UI-35).

        ``{ids?, filtri?, decision, reason, prova?}``. Ogni anomalia riceve la decisione solo se è tra le sue scelte
        (REQ-VAL-G9): le altre si saltano e si contano. Con ``prova: true`` non cambia nulla e dice che cosa succederebbe,
        per tipo di oggetto, con l'effetto di ciascun tipo: è l'anteprima che si vede prima di confermare. Oltre
        SINCRONE anomalie la decisione va in coda (risposta 202 con ``task``) e si segue nelle Attività."""
        from apps.quality.effetti import decidi_molte
        decision = request.data.get("decision")
        reason = (request.data.get("reason") or "").strip()
        prova = bool(request.data.get("prova"))
        if decision not in Anomaly.Decision.values:
            return Response({"errore": "decisione: «accettare» (va bene), «rinviare», «rifiutare» (escludi), «adattare», "
                                       "«tenere entrambi» o «unire»"}, status=400)
        if not prova and not reason:
            return Response({"errore": "la motivazione è obbligatoria"}, status=400)
        qs = self._selezione(request.data)
        if qs is None:
            return Response({"errore": "nessuna anomalia scelta (ids o filtri)"}, status=400)
        ids = list(qs.values_list("pk", flat=True)[:self.MASSIMO_SELEZIONE + 1])
        if len(ids) > self.MASSIMO_SELEZIONE:
            return Response({"errore": f"troppe anomalie in una volta: al più {self.MASSIMO_SELEZIONE}; "
                                       "restringere i filtri"}, status=400)
        if prova:
            return Response(decidi_molte(ids, decision, reason, request.user, prova=True, campione=self.CAMPIONE_PROVA))
        if len(ids) <= self.SINCRONE:
            with transaction.atomic():
                return Response(decidi_molte(ids, decision, reason, request.user))
        from apps.notifications.attivita import avviata_da
        from apps.quality.tasks import decidi_selezione
        r = decidi_selezione.delay(ids, decision, reason, request.user.pk)
        avviata_da(r.id, request.user)
        payload = {"task": r.id, "totale": len(ids), "in_coda": True}
        if r.ready():                                   # esecuzione immediata (collaudo)
            payload.update(r.get())
        return Response(payload, status=202)

    @action(detail=False, methods=["post"], url_path="decidi-in-blocco", permission_classes=[permissions.IsAdminUser])
    def decidi_in_blocco(self, request):
        """Decisione su tutte le anomalie aperte e non ancora riviste di un'edizione che rispondono ai filtri
        (gravità, regola). «conferma» tiene la decisione predefinita di ciascuna; serve la motivazione."""
        version = request.data.get("version")
        decision = request.data.get("decision")
        reason = (request.data.get("reason") or "").strip()
        if not version:
            return Response({"errore": "indicare l'edizione (version)"}, status=400)
        if decision not in ("conferma", Anomaly.Decision.ACCEPT, Anomaly.Decision.DEFER, Anomaly.Decision.REJECT):
            return Response({"errore": "in blocco: «accettare» (va bene), «rinviare» o «rifiutare» (escludi); «unire» "
                                       "una coppia alla volta"}, status=400)
        if not reason:
            return Response({"errore": "la motivazione è obbligatoria"}, status=400)
        versioni = [version]
        if request.data.get("gruppo"):            # tutte le edizioni del gruppo, una volta sola (REQ-AGG-10)
            v = SourceVersion.objects.select_related("source").filter(pk=version).first()
            if v is None or not v.source.gruppo_id:
                return Response({"errore": "l'edizione non è in un gruppo"}, status=400)
            versioni = [x.pk for x in _del_gruppo(v)]
        qs = Anomaly.objects.filter(version__in=versioni, active=True, decision_status=Anomaly.DecisionStatus.AUTO)
        for param in ("severity", "rule"):
            if value := request.data.get(param):
                qs = qs.filter(**{param: value})
        if decision == "conferma":                 # la decisione predefinita resta, l'anomalia è rivista
            from apps.quality.effetti import conferma
            return Response({"decise": conferma(qs, reason, request.user), "saltate": 0, "edizioni": len(versioni)})
        # una per una, con il loro effetto sui dati; «rinvia» ed «escludi» saltano le anomalie che non indicano nulla da escludere
        from apps.quality.effetti import decidi, scelte
        decise = saltate = 0
        for a in qs:
            if decision not in scelte(a):
                saltate += 1
                continue
            decidi(a, decision, reason, request.user)
            decise += 1
        togli_superate()
        return Response({"decise": decise, "saltate": saltate, "edizioni": len(versioni)})

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def segnala(self, request, pk=None):
        """Segnala che cosa fare di un'anomalia (decisione e motivazione); ``ritira: true`` toglie la propria
        segnalazione. Decide sempre un amministratore (REQ-VAL-G5)."""
        anomaly = self.get_object()
        if request.data.get("ritira"):
            Segnalazione.objects.filter(anomaly=anomaly, autore=request.user).delete()
        else:
            decision = request.data.get("decision")
            reason = (request.data.get("reason") or "").strip()
            from apps.quality.effetti import scelte
            if decision not in scelte(anomaly):
                return Response({"errore": f"decisione non valida qui: {decision}"}, status=400)
            if not reason:
                return Response({"errore": "la motivazione è obbligatoria"}, status=400)
            Segnalazione.objects.update_or_create(anomaly=anomaly, autore=request.user,
                                                  defaults={"decision": decision, "reason": reason})
        return Response(AnomalySerializer(Anomaly.objects.get(pk=anomaly.pk)).data)

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAdminUser])
    def decide(self, request, pk=None):
        """La decisione finale, solo amministratori, con il suo effetto sui dati (REQ-VAL-G9): «accettare» (va bene),
        «rinviare» (fuori finché non si decide), «rifiutare» (escludi), «unire» per una coppia di schede,
        «tenere entrambi» (schede distinte, separate se erano unite), «adattare» (la correzione proposta dal controllo:
        REQ-VAL-D1), «dividere» per una scheda che riunisce più persone. Le segnalazioni restano come storia."""
        from apps.quality.effetti import decidi, scelte
        anomaly = self.get_object()
        decision = request.data.get("decision")
        reason = (request.data.get("reason") or "").strip()
        if decision not in scelte(anomaly):
            return Response({"errore": f"decisione non valida qui: {decision}"}, status=400)
        if not reason:
            return Response({"errore": "la motivazione è obbligatoria"}, status=400)
        try:
            esito = decidi(anomaly, decision, reason, request.user)
        except ValueError as exc:
            return Response({"errore": messaggio(exc)}, status=400)
        togli_superate()
        return Response({**AnomalySerializer(anomaly).data, "effetto": esito})

    @action(detail=True, url_path="effetto-rete")
    def effetto_rete(self, request, pk=None):
        """Dopo «unire» o «dividere»: quanto cambiano centralità e comunità con la correzione (REQ-VAL-22)."""
        from apps.networks.correzioni import effetto
        try:
            return Response(effetto(self.get_object()))
        except ValueError as exc:
            return Response({"errore": messaggio(exc)}, status=400)


class ValidationRunViewSet(viewsets.ReadOnlyModelViewSet):
    """Registro dei controlli; POST avvia una nuova esecuzione (ambito: tutto, versioni, portale)."""
    queryset = ValidationRun.objects.all()
    serializer_class = ValidationRunSerializer

    def create(self, request):
        if not request.user.is_staff:                 # i controlli cambiano lo stato delle anomalie (REQ-VAL-G5)
            return Response({"errore": "serve l'accesso come amministratore"}, status=403)
        ambito = request.data.get("ambito", "tutto")
        if ambito not in ("tutto", "versioni", "portale"):
            return Response({"errore": f"ambito non previsto: {ambito}"}, status=400)
        result = run_checks.delay(ValidationRun.Trigger.REQUEST, request.user.pk,
                                  versions=ambito != "portale", portal=ambito != "versioni")
        avviata_da(result.id, request.user)
        payload = {"task": result.id}
        if result.ready():
            payload["controlli"] = result.get()
        return Response(payload, status=202)


class NetworkSpecViewSet(viewsets.ModelViewSet):
    """Costruttore di reti: le specifiche si creano da autenticati, si leggono da tutti."""
    queryset = NetworkSpec.objects.order_by("name")
    serializer_class = NetworkSpecSerializer

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def calcola(self, request, pk=None):
        spec = self.get_object()
        ids = [int(i) for i in request.data.get("versions", [])]
        if not ids or SourceVersion.objects.filter(pk__in=ids).count() != len(set(ids)):
            return Response({"errore": "indicare versioni esistenti delle fonti"}, status=400)
        result = compute_network.delay(spec.pk, ids)
        avviata_da(result.id, request.user)
        payload = {"task": result.id}
        if result.ready():                       # in modalità sincrona (test, sviluppo)
            payload["run"] = result.get()
        return Response(payload, status=202)


class NetworkRunViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = NetworkRun.objects.order_by("-created_at")

    def get_serializer_class(self):
        return NetworkRunListSerializer if self.action == "list" else NetworkRunSerializer

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def verifica(self, request, pk=None):
        """Robustezza e modello nullo, in coda (?campioni=100)."""
        samples = int(request.data.get("campioni", 100))
        if not 10 <= samples <= 1000:
            return Response({"errore": "i campioni del modello nullo vanno da 10 a 1000"}, status=400)
        result = verify_network.delay(self.get_object().pk, samples)
        avviata_da(result.id, request.user)
        payload = {"task": result.id}
        if result.ready():
            payload["verifiche"] = result.get()
        return Response(payload, status=202)

    @action(detail=True, permission_classes=[PuoEsportareReti])
    def esporta(self, request, pk=None):
        """Rete in GraphML, GEXF o CSV (?formato=graphml|gexf|csv-nodi|csv-archi), per chi ha un account."""
        try:
            return _allegato(*export_run(self.get_object(), request.query_params.get("formato", "graphml")))
        except ValueError as exc:
            return Response({"errore": messaggio(exc)}, status=400)


def _allegato(data: bytes, content_type: str, filename: str) -> HttpResponse:
    response = HttpResponse(data, content_type=content_type)
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def project(request):
    """Attribuzione del portale e plugin disponibili."""
    return Response({**settings.MSN_PROJECT, "plugins": [
        {"tipo": p.kind, "nome": p.name, "versione": p.version, "descrizione": p.description,
         "riferimenti": p.references} for p in plugins.available()]})


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def health(request):
    """Verifica di salute per Docker e per chi pubblica il portale: il processo risponde e la base di dati è raggiungibile."""
    from django.db import connection
    try:
        connection.ensure_connection()
        with connection.cursor() as c:
            c.execute("SELECT 1")
        db_ok = True
    except Exception:  # pragma: no cover - dipende dallo stato del server
        db_ok = False
    return Response({"stato": "ok" if db_ok else "errore", "database": db_ok},
                    status=200 if db_ok else 503)


# ----------------------------------------------------------------- esplorazione (REQ-ANA-09, 10, 11)
@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def explore_scope(request):
    """Portali, tipi di fonte, edizioni e raccolte tra cui scegliere l'ambito dell'analisi."""
    return Response(exploration.scope_options())


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def explore(request):
    """Rete, misure, filtri disponibili, linea del tempo e luoghi per ambito e filtri, calcolati al volo.

    Ambito: ``fonti`` (id separati da virgole), ``portale``, ``tipo_fonte``, ``raccolta``.
    Filtri: ``tipi``, ``unita``, ``inferenze``, ``dal``, ``al`` (peso aoristico), ``persona`` (uno o più id separati
    da virgole: unione delle reti ego) e ``raggio``.
    """
    try:
        return Response(exploration.explore(request.query_params, request.user))
    except exploration.ScopeError as exc:
        return Response({"errore": messaggio(exc)}, status=400)


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def explore_documentation(request):
    """La documentazione accanto alla rete (REQ-CMP-13, REQ-QUA-10): atti, tipi, persone per atto e fondi per periodo,
    confronto tra periodi e dipendenza dal fondo principale. Parametri di ``explore`` più ``confini`` (primi anni dei
    periodi, separati da virgole); la rete è quella di sola co-presenza."""
    from apps.networks.documentazione import documentazione
    try:
        return Response(documentazione(request.query_params, request.user))
    except exploration.ScopeError as exc:
        return Response({"errore": messaggio(exc)}, status=400)


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def explore_office(request):
    """Le presenze d'ufficio (REQ-RET-13): chi compare negli atti per la sua funzione, da quale ruolo o frequenza lo si
    riconosce, e la rete con e senza di loro. Parametri di ``explore``."""
    from apps.networks.ufficio import confronto
    try:
        return Response(confronto(request.query_params, request.user))
    except exploration.ScopeError as exc:
        return Response({"errore": messaggio(exc)}, status=400)


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def explore_pair(request):
    """Le prove di un legame di co-presenza (REQ-ANA-17): i passi in cui le schede ``a`` e ``b`` sono citate nella
    stessa unità, con l'ambito, il periodo e la vista di Esplora."""
    from apps.networks import livelli
    try:
        return Response(livelli.passi_insieme(request.query_params, request.user))
    except exploration.ScopeError as exc:
        return Response({"errore": messaggio(exc)}, status=400)


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def explore_persons(request):
    """Persone dell'ambito che contengono ``q`` nel nome (anche nelle varianti ricondotte), le più citate prima."""
    try:
        return Response(exploration.search_persons(request.query_params, request.user))
    except exploration.ScopeError as exc:
        return Response({"errore": messaggio(exc)}, status=400)


@api_view(["POST"])
@permission_classes([PuoEsportareReti])
def explore_export(request):
    """La rete disegnata in Esplora, in un file (REQ-ESP-01), per chi ha un account.

    ``formato`` (graphml, gexf, csv-nodi, csv-archi e, con livelli accesi, graphml-livelli, csv-livelli, muxviz,
    multinet), ``parametri`` di ``explore`` oppure ``rete`` (numero di una rete salvata), ``impronta`` della rete che si
    vede, ``nodi`` disegnati (senza: tutti), ``peso_minimo`` dei legami, ``ponte`` (valori calcolati dal browser).
    È un POST perché l'elenco dei nodi non sta in un indirizzo; non cambia nulla."""
    try:
        return _allegato(*esporta_vista(request.data, request.user))
    except VistaCambiata as exc:
        return Response({"errore": messaggio(exc)}, status=409)
    except ValueError as exc:
        return Response({"errore": messaggio(exc)}, status=400)


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def explore_save(request):
    """Salva la combinazione come rete riproducibile e la calcola in coda."""
    try:
        spec, ids = exploration.save(request.data, str(request.data.get("nome", "")), request.user)
    except exploration.ScopeError as exc:
        return Response({"errore": messaggio(exc)}, status=400)
    result = compute_network.delay(spec.pk, ids)
    avviata_da(result.id, request.user)
    payload = {"task": result.id, "specifica": spec.pk}
    if result.ready():
        payload["run"] = result.get()
    return Response(payload, status=202)


# ----------------------------------------------------------------- decisioni personali sulle schede (REQ-MOD-08…10)
class SchedaBreve(serializers.ModelSerializer):
    class Meta:
        model = Entity
        fields = ["id", "label", "kind"]


class DecisioneSerializer(serializers.ModelSerializer):
    entita_scheda = SchedaBreve(source="entita", read_only=True)
    bersaglio_scheda = SchedaBreve(source="bersaglio", read_only=True)
    proposta = serializers.SerializerMethodField()

    class Meta:
        model = DecisionePersonale
        fields = ["id", "entita", "entita_scheda", "tipo", "bersaglio", "bersaglio_scheda", "nota", "avvisi",
                  "creata_il", "aggiornata_il", "proposta"]
        read_only_fields = ["avvisi", "creata_il", "aggiornata_il"]

    def get_proposta(self, d):
        p = Proposta.objects.filter(autore=d.utente, entita=d.entita, tipo=d.tipo, bersaglio=d.bersaglio).first()
        return {"id": p.pk, "stato": p.stato, "motivazione": p.motivazione} if p else None


class PropostaSerializer(serializers.ModelSerializer):
    entita_scheda = SchedaBreve(source="entita", read_only=True)
    bersaglio_scheda = SchedaBreve(source="bersaglio", read_only=True)
    autore_nome = serializers.CharField(source="autore.username", read_only=True)
    decisa_da_nome = serializers.CharField(source="decisa_da.username", default=None, read_only=True)

    class Meta:
        model = Proposta
        fields = ["id", "autore_nome", "entita", "entita_scheda", "tipo", "bersaglio", "bersaglio_scheda", "nota",
                  "avvisi", "stato", "motivazione", "decisa_da_nome", "decisa_il", "creata_il"]
        read_only_fields = fields


class DecisioneViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    """Le decisioni personali di chi ha fatto l'accesso: valgono solo nella sua vista, la base comune non cambia.

    Creare una decisione la sostituisce a quella dello stesso ambito sulla stessa scheda. Se la verifica trova
    problemi (stessa frase, tempi lontani, identificativi diversi) risponde 409 con gli avvisi, e si conferma
    rimandando la richiesta con ``conferma: true``.
    """
    serializer_class = DecisioneSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        qs = (DecisionePersonale.objects.filter(utente=self.request.user)
              .select_related("entita", "bersaglio", "utente").order_by("-aggiornata_il"))
        if e := self.request.query_params.get("entita"):
            qs = qs.filter(entita_id=e)
        return qs

    def create(self, request, *args, **kwargs):
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        entita, tipo, bersaglio = ser.validated_data["entita"], ser.validated_data["tipo"], ser.validated_data.get("bersaglio")
        errori, avvisi = verifica(request.user, entita, tipo, bersaglio)
        if errori:
            return Response({"errore": "; ".join(errori)}, status=400)
        if any(a["livello"] != "info" for a in avvisi) and not request.data.get("conferma"):
            return Response({"avvisi": avvisi, "conferma": "rimandare con conferma: true per decidere lo stesso"}, status=409)
        d, _ = DecisionePersonale.objects.update_or_create(
            utente=request.user, entita=entita, ambito=DecisionePersonale.AMBITO[tipo],
            defaults={"tipo": tipo, "bersaglio": bersaglio if tipo == "unisci" else None,
                      "nota": ser.validated_data.get("nota", ""), "avvisi": avvisi})
        return Response(self.get_serializer(d).data, status=201)

    @action(detail=True, methods=["post"])
    def proponi(self, request, pk=None):
        """Propone la decisione per la base comune; la decide un amministratore."""
        try:
            p = self._proponi(self.get_object(), str(request.data.get("nota") or ""))
        except DatiNonValidi as exc:
            return Response({"errore": messaggio(exc)}, status=400)
        return Response(PropostaSerializer(p).data, status=201)

    @action(detail=False, methods=["post"], url_path="proponi")
    def proponi_insieme(self, request):
        """Propone più decisioni insieme (``ids``, REQ-MOD-15). Ciascuna tiene la sua nota; ``nota`` vale per quelle che
        non ne hanno. Una che non si può proporre (già in attesa) non ferma le altre: si dice quali e perché."""
        ids = request.data.get("ids")
        if not isinstance(ids, list) or not ids or not all(type(i) is int for i in ids):
            return Response({"errore": "servono gli identificativi delle decisioni (ids)"}, status=400)
        nota = str(request.data.get("nota") or "").strip()
        mie = {d.pk: d for d in self.get_queryset().filter(pk__in=ids)}
        proposte, errori = [], []
        for i in dict.fromkeys(ids):
            if (d := mie.get(i)) is None:
                errori.append({"id": i, "errore": "decisione inesistente"})
                continue
            try:
                proposte.append(PropostaSerializer(self._proponi(d, d.nota or nota)).data)
            except DatiNonValidi as exc:
                errori.append({"id": i, "errore": messaggio(exc)})
        return Response({"proposte": proposte, "errori": errori})

    @staticmethod
    def _proponi(d: DecisionePersonale, nota: str) -> Proposta:
        if Proposta.objects.filter(autore=d.utente, entita=d.entita, tipo=d.tipo, bersaglio=d.bersaglio,
                                   stato=Proposta.Stato.IN_ATTESA).exists():
            raise DatiNonValidi("c'è già una proposta in attesa per questa decisione")
        return Proposta.objects.create(autore=d.utente, entita=d.entita, tipo=d.tipo, bersaglio=d.bersaglio,
                                       nota=nota or d.nota, avvisi=d.avvisi)


class PropostaViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """Proposte per la base comune: ognuno vede le sue, gli amministratori tutte e ne decidono l'esito, una per una o
    più insieme (``esiti``).

    Filtri: ``stato``, ``tipo``, ``scheda`` (con le schede ricondotte a essa) e ``ruolo``: ``proposta`` (la scheda
    di cui si propone qualcosa), ``bersaglio`` (la scheda verso cui la si unisce) o, se manca, tutte e due."""
    serializer_class = PropostaSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        qs = Proposta.objects.select_related("entita", "bersaglio", "autore", "decisa_da")
        if not self.request.user.is_staff:
            qs = qs.filter(autore=self.request.user)
        q = self.request.query_params
        if stato := q.get("stato"):
            qs = qs.filter(stato=stato)
        if tipo := q.get("tipo"):
            qs = qs.filter(tipo=tipo)
        if scheda := q.get("scheda"):
            try:
                ids = {int(scheda), *Entity.objects.filter(merged_into_id=int(scheda)).values_list("pk", flat=True)}
            except ValueError:
                return qs.none()
            ruolo = q.get("ruolo") or "entrambe"
            qs = qs.filter(entita_id__in=ids) if ruolo == "proposta" else qs.filter(bersaglio_id__in=ids) \
                if ruolo == "bersaglio" else qs.filter(models_q(entita_id__in=ids) | models_q(bersaglio_id__in=ids))
        return qs

    @action(detail=False, methods=["post"])
    def esiti(self, request):
        """Lo stesso esito per più proposte in attesa (``ids``), nell'ordine dato: ognuna si decide da sé, e una che
        non si può decidere (già decisa, unione circolare) non ferma le altre; si dice quali e perché."""
        if not request.user.is_staff:
            return Response({"errore": "serve l'accesso come amministratore"}, status=403)
        esito = request.data.get("esito")
        motivazione = str(request.data.get("motivazione") or "").strip()
        ids = request.data.get("ids")
        if esito not in ("accettata", "rifiutata"):
            return Response({"errore": "esito: accettata o rifiutata"}, status=400)
        if esito == "rifiutata" and not motivazione:
            return Response({"errore": "per rifiutare serve una motivazione"}, status=400)
        if not isinstance(ids, list) or not ids or not all(isinstance(i, int) for i in ids):
            return Response({"errore": "servono gli identificativi delle proposte (ids)"}, status=400)
        trovate = {p.pk: p for p in self.get_queryset().filter(pk__in=ids)}
        decise, errori = [], []
        for i in dict.fromkeys(ids):
            p = trovate.get(i)
            if p is None:
                errori.append({"id": i, "errore": "proposta inesistente"})
                continue
            if p.stato != Proposta.Stato.IN_ATTESA:
                errori.append({"id": i, "errore": f"la proposta è già {p.stato}"})
                continue
            try:
                with transaction.atomic():
                    decise.append(PropostaSerializer(applica_proposta(p, request.user, esito == "accettata", motivazione)).data)
            except ValueError as exc:
                errori.append({"id": i, "errore": messaggio(exc)})
        togli_superate()                       # alla fine: le altre scelte insieme si decidono tutte
        return Response({"decise": decise, "errori": errori})

    @action(detail=True, methods=["post"])
    def esito(self, request, pk=None):
        if not request.user.is_staff:
            return Response({"errore": "serve l'accesso come amministratore"}, status=403)
        p = self.get_object()
        if p.stato != Proposta.Stato.IN_ATTESA:
            return Response({"errore": f"la proposta è già {p.stato}"}, status=400)
        esito = request.data.get("esito")
        motivazione = str(request.data.get("motivazione") or "").strip()
        if esito not in ("accettata", "rifiutata"):
            return Response({"errore": "esito: accettata o rifiutata"}, status=400)
        if esito == "rifiutata" and not motivazione:
            return Response({"errore": "per rifiutare serve una motivazione"}, status=400)
        try:
            with transaction.atomic():
                p = applica_proposta(p, request.user, esito == "accettata", motivazione)
                togli_superate()
                return Response(PropostaSerializer(p).data)
        except ValueError as exc:
            return Response({"errore": messaggio(exc)}, status=400)

    @action(detail=False, url_path="coda")
    def coda_elenco(self, request):
        """La coda unica (REQ-UI-36): conflitti tra la fonte aggiornata e le decisioni (REQ-AGG-05), proposte sulle schede e sulle citazioni, date nel testo, dati da Wikidata e
        concordanze tra documenti e relazioni da rivedere, in un elenco solo. Filtri: ``tipi``
        (conflitto,scheda,citazione,data,wikidata,concordanza,relazione,partecipazione,titolo),
        ``stato`` (attesa, accettata, rifiutata, tutte), ``scheda``, ``fonte``, ``q``, e per le relazioni ``livello``,
        ``origine``, ``tipo_relazione``, per gli archivi esterni ``dato`` (parentela, carica, evento, identificativo,
        luogo); ``ordine`` vecchie o recenti; ``inizio`` e ``quante`` (al più 100). Chi non
        amministra vede solo le sue proposte."""
        f = coda.Filtri.da(request.query_params)
        if f.errori:
            return Response({"errore": "; ".join(f.errori)}, status=400)
        try:
            inizio = max(0, int(request.query_params.get("inizio") or 0))
            quante = min(100, max(1, int(request.query_params.get("quante") or 30)))
        except ValueError:
            return Response({"errore": "«inizio» e «quante» vogliono numeri"}, status=400)
        voci, totale = coda.pagina(f, request.user, inizio, quante)
        return Response({"totale": totale, "inizio": inizio, "quante": quante, "per_tipo": coda.conteggi(f, request.user),
                         "risultati": voci_coda(voci, request)})

    @action(detail=False, methods=["post"], url_path="coda/decidi")
    def coda_decidi(self, request):
        """Lo stesso esito per più voci della coda, anche di tipi diversi: ``voci`` (["relazione:12", "scheda:3"]) o
        ``filtri`` (tutte quelle in attesa che rispondono ai filtri), ``esito`` (accetta, rifiuta, correggi: le
        relazioni con ``tipo_relazione``, una data alla volta con ``data_corretta`` = {start, end, da, a}, che la
        accetta corretta; partecipazioni e titoli con ``valore_corretto``, il ruolo o il titolo giusto), ``motivazione``; per le concordanze accettate ``relazione_concordanza`` cambia
        la relazione proposta. Con ``anteprima: true`` dice che cosa succederebbe, per
        tipo, senza decidere. Di un conflitto ``accetta`` tiene la decisione e ``rifiuta`` segue la fonte. Rifiutare e
        correggere chiedono una motivazione; conflitti, date, dati da Wikidata e concordanze sempre."""
        if not request.user.is_staff:
            return Response({"errore": "serve l'accesso come amministratore"}, status=403)
        d = request.data
        try:
            dec = coda.Decisione(request.user, str(d.get("esito") or ""), str(d.get("motivazione") or ""),
                                 d.get("tipo_relazione"), d.get("relazione_concordanza"), d.get("data_corretta"),
                                 d.get("valore_corretto"))
            if d.get("filtri") is not None:
                if not isinstance(d["filtri"], dict):
                    raise DatiNonValidi("«filtri» vuole un oggetto, come i parametri della coda")
                f = coda.Filtri.da(d["filtri"])
                if f.errori:
                    raise DatiNonValidi("; ".join(f.errori))
                per = coda.scelte_dai_filtri(f, request.user)
            else:
                per = coda.leggi_chiavi(d.get("voci"))
                if sum(len(v) for v in per.values()) > coda.MASSIMO_IN_BLOCCO:
                    raise DatiNonValidi(f"al più {coda.MASSIMO_IN_BLOCCO} voci per volta")
        except ValueError as exc:
            return Response({"errore": messaggio(exc)}, status=400)
        esito = dec.applica(per, prova=bool(d.get("anteprima")))
        if not esito["prova"]:
            esito["errori"] = esito["errori"][:200]
        return Response(esito)

    @action(detail=False, url_path="da-decidere")
    def da_decidere(self, request):
        """Quante proposte aspettano una decisione, per tipo (schede, citazioni, date): il numero sulla voce del menu
        e sulla scheda Proposte (REQ-UI-32). Solo per gli amministratori, che le decidono."""
        if not request.user.is_staff:
            return Response({"errore": "serve l'accesso come amministratore"}, status=403)
        return Response(coda.da_decidere())


class PropostaMenzioneSerializer(serializers.ModelSerializer):
    entita_scheda = SchedaBreve(source="entita", read_only=True)
    autore_nome = serializers.CharField(source="autore.username", read_only=True)
    decisa_da_nome = serializers.CharField(source="decisa_da.username", default=None, read_only=True)
    fonte = serializers.CharField(source="versione.source.title", read_only=True)
    documento = serializers.SerializerMethodField()
    contesto = serializers.SerializerMethodField()
    mia = serializers.SerializerMethodField()

    class Meta:
        model = PropostaMenzione
        fields = ["id", "autore_nome", "mia", "versione", "fonte", "documento", "documento_xml_id", "segmento", "start", "end",
                  "testo", "contesto", "entita", "entita_scheda", "nuova_label", "nuova_kind", "prima", "avvisi", "nota",
                  "stato", "motivazione", "sostituite", "menzione_creata", "decisa_da_nome", "decisa_il", "creata_il"]
        read_only_fields = fields

    def get_documento(self, p):
        return p.segmento.document_id if p.segmento_id else None

    def get_mia(self, p):
        u = self.context.get("request").user if self.context.get("request") else None
        return bool(u and u.pk == p.autore_id)

    def get_contesto(self, p):
        """Il tratto nel suo passo, con un po' di testo prima e dopo."""
        if not p.segmento_id:
            return {"prima": "", "testo": p.testo, "dopo": ""}
        t = p.segmento.text
        a, b = max(0, p.start - 120), min(len(t), p.end + 120)
        return {"prima": ("…" if a else "") + t[a:p.start], "testo": t[p.start:p.end], "dopo": t[p.end:b] + ("…" if b < len(t) else "")}


class PropostaMenzioneViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    """Proposte di marcatura su un passo (REQ-MOD-13): chi ha un account sceglie un tratto del testo e la scheda a
    cui ricondurlo (esistente o nuova, di ogni tipo); un amministratore accetta o rifiuta.

    Creare: ``segmento``, ``start``, ``end``, ``entita`` oppure ``nuova`` ({label, kind}), ``menzione`` (facoltativa,
    quella da cui si parte), ``nota``; con ``anteprima: true`` risponde con il tratto ripulito e gli avvisi senza
    salvare. Elenco: ognuno le sue, gli amministratori tutte; ?stato=, ?versione=, ?segmento=. Chi ha proposto può
    ritirare una proposta ancora in attesa (DELETE)."""
    serializer_class = PropostaMenzioneSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = PropostaMenzione.objects.select_related("autore", "decisa_da", "entita", "segmento", "versione__source")
        if not self.request.user.is_staff:
            qs = qs.filter(autore=self.request.user)
        q = self.request.query_params
        for campo, chiave in (("stato", "stato"), ("versione_id", "versione"), ("segmento_id", "segmento")):
            if v := q.get(chiave):
                qs = qs.filter(**{campo: v})
        return qs.order_by("-creata_il")

    def create(self, request, *args, **kwargs):
        d = request.data
        try:
            segmento = Segment.objects.select_related("document").get(pk=int(d.get("segmento")))
            entita = Entity.objects.get(pk=int(d["entita"])) if d.get("entita") not in (None, "") else None
            menzione = Mention.objects.get(pk=int(d["menzione"])) if d.get("menzione") not in (None, "") else None
            start, end = int(d.get("start")), int(d.get("end"))
        except (TypeError, ValueError, KeyError):
            return Response({"errore": "servono segmento, start ed end come numeri, e una scheda"}, status=400)
        except (Segment.DoesNotExist, Entity.DoesNotExist, Mention.DoesNotExist):
            return Response({"errore": "passo, scheda o menzione inesistente"}, status=404)
        nuova = d.get("nuova") if isinstance(d.get("nuova"), dict) else None
        try:
            if d.get("anteprima"):
                v = citazioni.valuta(request.user, segmento, start, end, entita, nuova, menzione)
                return Response({"start": v["start"], "end": v["end"], "testo": v["testo"], "avvisi": v["avvisi"],
                                 "prima": v["prima"], "entita": SchedaBreve(v["entita"]).data if v["entita"] else None,
                                 "nuova": v["nuova"]})
            p = citazioni.proponi(request.user, segmento, start, end, entita, nuova, menzione, d.get("nota") or "")
        except citazioni.PropostaError as err:
            return Response({"errore": messaggio(err)}, status=400)
        return Response(self.get_serializer(p).data, status=201)

    def destroy(self, request, *args, **kwargs):
        p = self.get_object()
        if p.autore_id != request.user.pk or p.stato != PropostaMenzione.Stato.IN_ATTESA:
            return Response({"errore": "si ritira solo una propria proposta ancora in attesa"}, status=400)
        p.delete()
        return Response(status=204)

    @action(detail=True, methods=["post"])
    def esito(self, request, pk=None):
        if not request.user.is_staff:
            return Response({"errore": "serve l'accesso come amministratore"}, status=403)
        esito = request.data.get("esito")
        if esito not in ("accettata", "rifiutata"):
            return Response({"errore": "esito: accettata o rifiutata"}, status=400)
        try:
            p = citazioni.decidi(self.get_object(), request.user, esito == "accettata", request.data.get("motivazione") or "")
        except citazioni.PropostaError as err:
            return Response({"errore": messaggio(err)}, status=400)
        togli_superate()
        return Response(self.get_serializer(p).data)


NOMI_ARCHIVI = {"wikidata": "Wikidata", "norman-sicily": "Norman Sicily Project", "geonames": "GeoNames"}


class DatoEsternoSerializer(serializers.ModelSerializer):
    entita_scheda = SchedaBreve(source="entita", read_only=True)
    oggetto_scheda = SchedaBreve(source="oggetto", read_only=True)
    decisa_da = serializers.SlugRelatedField(slug_field="username", read_only=True)
    avvisi = serializers.SerializerMethodField()

    def get_avvisi(self, d) -> list[str]:
        return avvisi_dato(d)

    class Meta:
        model = DatoEsterno
        fields = ["id", "entita", "entita_scheda", "archivio", "elemento", "revisione", "letto_il", "proprieta",
                  "tipo", "rapporto", "oggetto_qid", "oggetto", "oggetto_scheda", "etichetta", "anno_da", "anno_a",
                  "tempo", "rango", "riferimenti", "stato", "motivazione", "decisa_da", "decisa_il", "avvisi"]


class DatoEsternoViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """Dati esterni; con ?stato=proposta la coda delle proposte da Wikidata (REQ-ARR-21), visibile a tutti."""
    serializer_class = DatoEsternoSerializer

    def get_queryset(self):
        qs = DatoEsterno.objects.select_related("entita", "oggetto", "decisa_da").order_by("entita__label", "pk")
        if stato := self.request.query_params.get("stato"):
            qs = qs.filter(stato=stato)
        return qs

    @action(detail=True, methods=["post"])
    def decidi(self, request, pk=None):
        """Un amministratore accetta o rifiuta una proposta, sempre con una motivazione."""
        if not request.user.is_staff:
            return Response({"errore": "serve l'accesso come amministratore"}, status=403)
        dato = self.get_object()
        presenza = dato.tipo == DatoEsterno.Tipo.PRESENZA and dato.stato == DatoEsterno.Stato.INFORMATIVO
        if dato.stato != DatoEsterno.Stato.PROPOSTA and not presenza:
            return Response({"errore": f"non è una proposta in attesa (stato: {dato.stato})"}, status=400)
        esito = request.data.get("esito")
        motivazione = str(request.data.get("motivazione") or "").strip()
        if esito not in ("accettato", "rifiutato"):
            return Response({"errore": "esito: accettato o rifiutato"}, status=400)
        if not motivazione:
            return Response({"errore": "serve una motivazione"}, status=400)
        try:
            dato = decidi_dato(dato, request.user, esito == "accettato", motivazione)
        except DatiNonValidi as exc:
            return Response({"errore": messaggio(exc)}, status=400)
        togli_superate()
        return Response(DatoEsternoSerializer(dato).data)


class DocumentoBreve(serializers.Serializer):
    id = serializers.IntegerField()
    xml_id = serializers.CharField()
    titolo = serializers.CharField(source="title")
    fonte = serializers.CharField(source="version.source.slug")
    versione = serializers.IntegerField(source="version_id")
    dal = serializers.DateField(source="date_not_before")
    al = serializers.DateField(source="date_not_after")


class ConcordanzaSerializer(serializers.ModelSerializer):
    documento_a = DocumentoBreve(read_only=True)
    documento_b = DocumentoBreve(read_only=True)
    decisa_da = serializers.SlugRelatedField(slug_field="username", read_only=True)

    class Meta:
        model = Concordanza
        fields = ["id", "documento_a", "documento_b", "relazione", "origine", "tavola", "evidenza", "stato",
                  "motivazione", "decisa_da", "decisa_il", "creata_il"]


class DataNelTestoSerializer(serializers.ModelSerializer):
    documento = DocumentoBreve(source="segmento.document", read_only=True)
    fonte_titolo = serializers.CharField(source="segmento.document.version.source.title", read_only=True)
    contesto = serializers.SerializerMethodField()
    intorno = serializers.SerializerMethodField()
    decisa_da = serializers.SlugRelatedField(slug_field="username", read_only=True)

    class Meta:
        model = DataNelTesto
        fields = ["id", "segmento", "documento", "fonte_titolo", "start", "end", "testo", "contesto", "not_before",
                  "not_after", "precisione", "certezza", "metodo", "evidenza", "resp", "stato", "del_passo",
                  "motivazione", "decisa_da", "decisa_il", "creata_il", "intorno"]

    def get_intorno(self, d):
        """Il testo intorno alla data senza puntini, per allungare o spostare il tratto; ``inizio`` è la sua posizione
        nel passo."""
        t = d.segmento.text
        a = max(0, d.start - 400)
        return {"inizio": a, "prima": t[a:d.start], "data": t[d.start:d.end], "dopo": t[d.end:d.end + 400]}

    def get_contesto(self, d):
        """Il passo intorno alla data, per decidere senza aprire il Lettore."""
        t = d.segmento.text
        a, b = max(0, d.start - 120), min(len(t), d.end + 120)
        return {"prima": ("…" if a else "") + t[a:d.start], "data": t[d.start:d.end], "dopo": t[d.end:b] + ("…" if b < len(t) else "")}


class DataNelTestoViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """Date scritte nei passi e non marcate, proposte dal modulo «non-marcati» (REQ-ARR-32).

    ?stato= (proposta, accettata, rifiutata), ?fonte= e ?versione= filtrano; un amministratore le decide."""
    serializer_class = DataNelTestoSerializer

    def get_queryset(self):
        qs = DataNelTesto.objects.select_related("segmento__document__version__source", "decisa_da")
        q = self.request.query_params
        if stato := q.get("stato"):
            qs = qs.filter(stato=stato)
        if fonte := q.get("fonte"):
            qs = qs.filter(segmento__document__version__source_id=fonte)
        if versione := q.get("versione"):
            qs = qs.filter(segmento__document__version_id=versione)
        return qs.order_by("segmento__document_id", "segmento__index", "start")

    @action(detail=True, methods=["post"])
    def decidi(self, request, pk=None):
        """Un amministratore accetta o rifiuta, sempre con una motivazione; accettata, è la data del passo."""
        if not request.user.is_staff:
            return Response({"errore": "serve l'accesso come amministratore"}, status=403)
        esito = request.data.get("esito")
        if esito not in ("accettata", "rifiutata"):
            return Response({"errore": "esito: accettata o rifiutata"}, status=400)
        try:
            d = decidi_data(self.get_object(), request.user, esito == "accettata", str(request.data.get("motivazione") or ""))
        except ValueError as err:
            return Response({"errore": messaggio(err)}, status=400)
        return Response(DataNelTestoSerializer(d).data)


class ConcordanzaViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """Concordanze tra documenti (REQ-VAL-32), visibili a tutti; ?stato= e ?documento= filtrano."""
    serializer_class = ConcordanzaSerializer

    def get_queryset(self):
        qs = Concordanza.objects.select_related("documento_a__version__source", "documento_b__version__source", "decisa_da")
        if stato := self.request.query_params.get("stato"):
            qs = qs.filter(stato=stato)
        if doc := self.request.query_params.get("documento"):
            qs = qs.filter(models_q(documento_a_id=doc) | models_q(documento_b_id=doc))
        return qs.order_by("pk")

    @action(detail=True, methods=["post"])
    def decidi(self, request, pk=None):
        """Un amministratore accetta o rifiuta una proposta, sempre con una motivazione."""
        if not request.user.is_staff:
            return Response({"errore": "serve l'accesso come amministratore"}, status=403)
        c = self.get_object()
        if c.stato != Concordanza.Stato.PROPOSTA:
            return Response({"errore": f"non è una proposta in attesa (stato: {c.stato})"}, status=400)
        esito = request.data.get("esito")
        motivazione = str(request.data.get("motivazione") or "").strip()
        relazione = request.data.get("relazione") or None
        if esito not in ("accettata", "rifiutata"):
            return Response({"errore": "esito: accettata o rifiutata"}, status=400)
        if not motivazione:
            return Response({"errore": "serve una motivazione"}, status=400)
        if relazione and relazione not in Concordanza.Relazione.values:
            return Response({"errore": f"relazione: {', '.join(Concordanza.Relazione.values)}"}, status=400)
        return Response(ConcordanzaSerializer(decidi_concordanza(c, request.user, esito == "accettata", motivazione, relazione)).data)


router = routers.DefaultRouter()
class EdizioneSerializer(serializers.ModelSerializer):
    fonte_slug = serializers.CharField(source="fonte.slug", default=None, read_only=True)
    fonte_attiva = serializers.BooleanField(source="fonte.attiva", default=None, read_only=True)
    versioni = serializers.SerializerMethodField()

    class Meta:
        model = Edizione
        fields = ["id", "portale", "codice", "titolo", "url", "gruppo", "curatori", "periodo", "consistenza", "doi",
                  "dimensione", "note", "tipo", "presente", "visto_il", "fonte", "fonte_slug", "fonte_attiva", "versioni", "segui",
                  "controllata_il", "esito"]

    def get_versioni(self, ed):
        return ed.fonte.versions.count() if ed.fonte_id else 0


class SoloAmministratori(permissions.BasePermission):
    message = "serve l'accesso come amministratore"

    def has_permission(self, request, view):
        return request.method in permissions.SAFE_METHODS or bool(request.user and request.user.is_staff)


class EdizioneViewSet(viewsets.ReadOnlyModelViewSet):
    """Catalogo delle edizioni dei portali (REQ-CON-07). Filtri: portale, gruppo, importata, q.
    Gli amministratori aggiornano il catalogo, importano un'edizione e scelgono quali seguire ogni notte."""
    serializer_class = EdizioneSerializer
    permission_classes = [SoloAmministratori]
    pagination_class = None

    def get_queryset(self):
        qs = Edizione.objects.select_related("fonte")
        p = self.request.query_params
        if p.get("portale"):
            qs = qs.filter(portale=p["portale"])
        if p.get("gruppo"):
            qs = qs.filter(gruppo=p["gruppo"])
        if p.get("importata") in ("si", "no"):
            qs = qs.filter(fonte__isnull=p["importata"] == "no")
        if p.get("q"):
            from django.db.models import Q
            qs = qs.filter(Q(titolo__icontains=p["q"]) | Q(codice__icontains=p["q"]) | Q(curatori__icontains=p["q"]))
        return qs

    @staticmethod
    def _in_coda(result, user=None):
        avviata_da(result.id, user)               # nelle attività in corso (REQ-UI-29)
        payload = {"task": result.id}
        if result.ready():                      # esecuzione immediata (collaudo, CELERY_TASK_ALWAYS_EAGER)
            if result.failed():
                return Response({"task": result.id, "errore": str(result.result)}, status=502)
            payload["esito"] = result.get()
        return Response(payload, status=202)

    @action(detail=False, methods=["post"])
    def aggiorna(self, request):
        from apps.sources.tasks import aggiorna_catalogo_dei_portali
        return self._in_coda(aggiorna_catalogo_dei_portali.delay(), request.user)

    @action(detail=True, methods=["post"])
    def importa(self, request, pk=None):
        from apps.sources.tasks import importa_edizione_dal_portale
        return self._in_coda(importa_edizione_dal_portale.delay(self.get_object().pk), request.user)

    @action(detail=True, methods=["post"])
    def segui(self, request, pk=None):
        ed = self.get_object()
        ed.segui = bool(request.data.get("segui", True))
        ed.save(update_fields=["segui"])
        return Response(EdizioneSerializer(ed).data)


class ArricchimentoSerializer(serializers.ModelSerializer):
    avviato_da = serializers.SlugRelatedField(slug_field="username", read_only=True)
    avanzamento = serializers.SerializerMethodField()

    class Meta:
        model = Arricchimento
        fields = ["id", "modulo", "parametri", "nome_file", "stato", "esito", "errore", "avviato_da", "creato_il",
                  "iniziato_il", "finito_il", "avanzamento"]

    def get_avanzamento(self, a):
        """Dove è arrivato il modulo in corso, con la stima del tempo che resta (REQ-ARR-29)."""
        from apps.notifications.avanzamento import leggi
        return leggi(a.task_id) if a.stato == Arricchimento.Stato.IN_CORSO else None


class SoloAmministratoriSempre(permissions.BasePermission):
    message = "serve l'accesso come amministratore"

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_staff)


class ArricchimentoViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Moduli di arricchimento avviati dal pannello e loro registro (REQ-ARR-25); solo amministratori.

    GET arricchimenti/ è il registro, con ``stato`` («attivi», «conclusi» o uno stato) e ``modulo`` (REQ-UI-45);
    GET arricchimenti/moduli/ elenca i moduli con parametri, file richiesto, avvisi e ultima esecuzione; POST arricchimenti/ con
    ``modulo``, i parametri e, se serve, ``file`` (multipart) mette il lavoro in coda; POST
    arricchimenti/<id>/interrompi/ lo ferma e ne annulla le modifiche (REQ-ARR-29).
    """
    serializer_class = ArricchimentoSerializer
    permission_classes = [SoloAmministratoriSempre]
    queryset = Arricchimento.objects.select_related("avviato_da")
    ATTIVI = (Arricchimento.Stato.IN_CODA, Arricchimento.Stato.IN_CORSO)

    def list(self, request, *args, **kwargs):
        stato, modulo = request.query_params.get("stato") or "", request.query_params.get("modulo") or ""
        if stato and stato not in ("attivi", "conclusi", *Arricchimento.Stato.values):
            return Response({"errore": "stato sconosciuto"}, status=400)
        qs = self.get_queryset()
        if stato == "attivi":
            qs = qs.filter(stato__in=self.ATTIVI)
        elif stato == "conclusi":
            qs = qs.exclude(stato__in=self.ATTIVI)
        elif stato:
            qs = qs.filter(stato=stato)
        if modulo:
            qs = qs.filter(modulo=modulo)
        return self.get_paginated_response(self.get_serializer(self.paginate_queryset(qs), many=True).data)

    @action(detail=False)
    def moduli(self, request):
        from apps.prosopography.arricchimenti import MODULI
        ultimi = {a.modulo: self.get_serializer(a).data
                  for a in self.get_queryset().order_by("modulo", "-creato_il", "-pk").distinct("modulo")}
        return Response([{**m.come_dict(), "ultimo": ultimi.get(m.nome)} for m in MODULI.values()])

    @action(detail=False)
    def gerarchia(self, request):
        """L'ordine degli archivi esterni per le date (REQ-ARR-35); si cambia con POST moduli/rule/gerarchia-archivi/."""
        return Response(riepilogo())

    def create(self, request):
        from apps.prosopography import arricchimenti as ar
        from apps.prosopography.tasks import esegui_arricchimento
        try:
            modulo, parametri = ar.valida(str(request.data.get("modulo", "")), request.data, request.FILES.get("file"))
        except ar.ParametriNonValidi as e:
            return Response({"errore": messaggio(e)}, status=400)
        file, nome = ar.conserva(modulo, request.FILES["file"]) if modulo.file else ("", "")
        lavoro = Arricchimento.objects.create(modulo=modulo.nome, parametri=parametri, file=file, nome_file=nome,
                                              avviato_da=request.user)
        tid = esegui_arricchimento.delay(lavoro.pk).id
        Arricchimento.objects.filter(pk=lavoro.pk, task_id="").update(task_id=tid or "")
        avviata_da(tid, request.user)
        lavoro.refresh_from_db()
        return Response(ArricchimentoSerializer(lavoro).data, status=202)

    @action(detail=True, methods=["post"])
    def interrompi(self, request, pk=None):
        from apps.prosopography.arricchimenti import interrompi
        lavoro = self.get_object()
        if lavoro.stato not in (Arricchimento.Stato.IN_CODA, Arricchimento.Stato.IN_CORSO):
            return Response({"errore": f"il lavoro è già {lavoro.stato}"}, status=409)
        lavoro = interrompi(lavoro)
        return Response(ArricchimentoSerializer(lavoro).data, status=202)


# ----------------------------------------------------------------- relazioni a più livelli (REQ-ARR-17, REQ-ANA-16)
@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def multilivello_view(request):
    """Relazioni dell'ambito raccolte per livello, con le misure per livello e tra livelli.

    Ambito e filtri come in Esplora; in più ``livelli`` (codici separati da virgole, «copresenza» compresa),
    ``esterni`` (no, accettati, tutti: parentele di Wikidata), ``deduzioni`` (regole di parentela brevi) e
    ``copresenza`` (0 per toglierla).
    """
    try:
        return Response(multilivello.valuta(request.query_params, request.user))
    except exploration.ScopeError as exc:
        return Response({"errore": messaggio(exc)}, status=400)


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def livelli_view(request):
    """Livelli semantici e tipi di relazione del vocabolario comune (REQ-ARR-18), con il tipo più generale di ognuno
    (``padre``) e se si può dare a una relazione o serve solo a raggruppare (``assegnabile``, REQ-MOD-05)."""
    etichette, tipi = multilivello.vocabolario()
    return Response({"livelli": [{"codice": k, "etichetta": v} for k, v in etichette.items()],
                     "tipi": [{"codice": t["code"], "etichetta": t["label"], "inverso": t["inverso"],
                               "livelli": t["livelli"], "oggetto": t["oggetto"], "simmetrico": t["simmetrico"],
                               "padre": t["padre"], "generale": t["generale"], "assegnabile": t["assegnabile"]}
                              for t in tipi.values()],
                     "regole": multilivello.mm.REGOLE})


class SchedaMinima(serializers.Serializer):
    id = serializers.IntegerField()
    label = serializers.CharField()
    kind = serializers.CharField()


class RelazioneSerializer(serializers.ModelSerializer):
    soggetto = SchedaMinima(source="subject", read_only=True)
    oggetto = SchedaMinima(source="obj", read_only=True)
    tipo = serializers.CharField(source="relation_type.code", read_only=True)
    tipo_etichetta = serializers.CharField(source="relation_type.label", read_only=True)
    azione = serializers.SerializerMethodField()             # nelle cronache: che cosa fa, con che segno (REQ-ARR-22)
    livelli = serializers.ListField(source="relation_type.livelli", read_only=True)
    fonte = serializers.CharField(source="segment.document.version.source.title", read_only=True)
    documento = serializers.CharField(source="segment.document.__str__", read_only=True)
    documento_id = serializers.IntegerField(source="segment.document_id", read_only=True)
    versione = serializers.IntegerField(source="segment.document.version_id", read_only=True)
    origine = serializers.SerializerMethodField()
    contesto = serializers.SerializerMethodField()
    decisa_da = serializers.SlugRelatedField(slug_field="username", read_only=True)
    date_da = serializers.SlugRelatedField(slug_field="username", read_only=True)
    # l'intervallo che vale per il fatto, suo o del documento, e le tre date insieme (REQ-MOD-06)
    not_before = serializers.SerializerMethodField()
    not_after = serializers.SerializerMethodField()
    date = serializers.SerializerMethodField()

    class Meta:
        model = Factoid
        fields = ["id", "segment", "soggetto", "oggetto", "tipo", "tipo_etichetta", "azione", "livelli", "fonte", "documento",
                  "documento_id", "versione", "origine", "provenance", "resp", "cert", "status", "nota", "decisa_da", "decisa_il", "contesto",
                  "not_before", "not_after", "date", "date_nota", "date_da", "date_il"]

    @staticmethod
    def _tre(f) -> dict:
        if not hasattr(f, "_tre_date"):
            f._tre_date = tre_date(f)
        return f._tre_date

    def get_azione(self, f) -> dict | None:
        return azioni.descrivi(f.relation_type.code, f.value)

    def get_date(self, f):
        return self._tre(f)

    def get_not_before(self, f):
        return self._tre(f)["fatto"]["da"]

    def get_not_after(self, f):
        return self._tre(f)["fatto"]["a"]

    def get_origine(self, f):
        return multilivello.ORIGINE.get(f.provenance, "fonte")

    def get_contesto(self, f):
        t = f.segment.text
        return t if len(t) <= 400 else t[:400] + "…"


class RelazioneViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """Relazioni dei passi da rivedere o già decise; un amministratore le decide o ne aggiunge di nuove.

    Filtri: ``stato``, ``livello``, ``tipo``, ``fonte``, ``entita`` (con le schede ricondotte a essa), ``con`` (con
    ``entita``: solo le relazioni tra le due schede), ``origine`` (fonte, modulo, studioso). Un ``tipo`` generale comprende
    i più specifici (REQ-MOD-05).
    """
    serializer_class = RelazioneSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        return multilivello.relazioni(self.request.query_params)

    def create(self, request):
        if not request.user.is_staff:
            return Response({"errore": "solo gli amministratori aggiungono relazioni"}, status=403)
        d = request.data
        try:
            f = multilivello.aggiungi(request.user, int(d.get("segmento") or 0), int(d.get("soggetto") or 0),
                                      int(d.get("oggetto") or 0), str(d.get("tipo") or ""),
                                      str(d.get("certezza") or "medium"), str(d.get("nota") or ""),
                                      d["data"] if isinstance(d.get("data"), dict) else None)
        except (TypeError, ValueError) as exc:
            return Response({"errore": messaggio(exc)}, status=400)
        return Response(RelazioneSerializer(f).data, status=201)

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAdminUser])
    def decidi(self, request, pk=None):
        f = self.get_object()
        try:
            multilivello.decidi(f, request.user, str(request.data.get("esito") or ""),
                                str(request.data.get("nota") or ""), request.data.get("tipo"))
        except ValueError as exc:
            return Response({"errore": messaggio(exc)}, status=400)
        return Response(RelazioneSerializer(f).data)

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAdminUser])
    def data(self, request, pk=None):
        """La data propria del fatto (``da``, ``a``, ``certezza``, ``nota``) o, con ``togli``, il ritorno a quella del
        passo o del documento (REQ-MOD-06)."""
        d = request.data
        try:
            f = data_a_mano(self.get_object(), request.user, str(d.get("da") or ""), str(d.get("a") or ""),
                            str(d.get("certezza") or "medium"), str(d.get("nota") or ""), d.get("togli") is True)
        except ValueError as exc:
            return Response({"errore": messaggio(exc)}, status=400)
        return Response(RelazioneSerializer(f).data)


class RelazioneEsploraSerializer(RelazioneSerializer):
    """Una relazione come la legge Esplora: senza chi l'ha decisa, le note di revisione e il responsabile."""
    class Meta(RelazioneSerializer.Meta):
        fields = ["id", "segment", "soggetto", "oggetto", "tipo", "tipo_etichetta", "azione", "livelli", "fonte", "documento",
                  "documento_id", "versione", "origine", "provenance", "cert", "status", "contesto",
                  "not_before", "not_after", "date"]


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def explore_relations(request):
    """Le relazioni di una scheda (``entita``), o tra due (``con``), per la lettura di Esplora (REQ-ANA-17): solo
    versioni in uso di fonti attive, senza le rifiutate e le rinviate. È l'indirizzo che Esplora apre a tutti quando è pubblica
    (REQ-NF-14): la coda della revisione (/api/relazioni/) resta riservata."""
    entita, con = request.query_params.get("entita"), request.query_params.get("con")
    if not str(entita or "").isdigit() or (con is not None and not str(con).isdigit()):
        return Response({"errore": "«entita» (e «con», se c'è) vogliono il numero di una scheda"}, status=400)
    qs = multilivello.relazioni({"entita": entita, **({"con": con} if con else {})}) \
        .nelle_reti()
    pagine = PageNumberPagination()
    pagina = pagine.paginate_queryset(qs, request)
    return pagine.get_paginated_response(RelazioneEsploraSerializer(pagina, many=True).data)



# ------------------------------------------------------------------ coda unica delle proposte (REQ-UI-36)
def _pezzi(testo: str, tratti: list[tuple[int, int, str]], margine: int = 140) -> list[dict]:
    """Il passo intorno ai tratti evidenziati, a pezzi: [{"t": "…", "ruolo": None|"soggetto"|…}]."""
    tratti = sorted((a, b, r) for a, b, r in tratti if 0 <= a < b <= len(testo))
    if not tratti:
        corto = testo if len(testo) <= 2 * margine else testo[:2 * margine] + "…"
        return [{"t": corto, "ruolo": None}]
    a0, b0 = max(0, tratti[0][0] - margine), min(len(testo), tratti[-1][1] + margine)
    out, i = [], a0
    if a0:
        out.append({"t": "…", "ruolo": None})
    for a, b, r in tratti:
        if a < i:
            continue                                   # tratti sovrapposti: vale il primo
        if a > i:
            out.append({"t": testo[i:a], "ruolo": None})
        out.append({"t": testo[a:b], "ruolo": r})
        i = b
    if i < b0:
        out.append({"t": testo[i:b0], "ruolo": None})
    if b0 < len(testo):
        out.append({"t": "…", "ruolo": None})
    return out


def _menzioni_relazioni(relazioni) -> dict[int, list[tuple[int, int, str]]]:
    """Per ogni relazione, dove sono soggetto e oggetto nel suo passo (anche come schede ricondotte a loro)."""
    if not relazioni:
        return {}
    segmenti = {r.segment_id for r in relazioni}
    schede = {r.subject_id for r in relazioni} | {r.obj_id for r in relazioni}
    righe = list(Mention.objects.filter(segment_id__in=segmenti).filter(
        models_q(entity_id__in=schede) | models_q(entity__merged_into_id__in=schede))
        .values_list("segment_id", "entity_id", "entity__merged_into_id", "start", "end"))
    out = {}
    for r in relazioni:
        tratti = []
        for seg, e, padre, a, b in righe:
            if seg != r.segment_id:
                continue
            if r.subject_id in (e, padre):
                tratti.append((a, b, "soggetto"))
            elif r.obj_id in (e, padre):
                tratti.append((a, b, "oggetto"))
        out[r.pk] = tratti
    return out


def voce_coda(tipo: str, o, request, tratti=None, tipi=None) -> dict:
    """Una voce della coda: i campi comuni per l'elenco e, in «dettaglio», quelli del suo tipo."""
    ctx = {"request": request}
    if tipo == "conflitto":
        return _voce_conflitto(o)
    if tipo == "scheda":
        d = PropostaSerializer(o, context=ctx).data
        return {"autore": d["autore_nome"], "quando": d["creata_il"], "fonte": None, "contesto": None,
                "schede": [x for x in (d["entita_scheda"], d["bersaglio_scheda"]) if x], "avvisi": [a["messaggio"] for a in d["avvisi"] if a.get("messaggio")],
                "nota": d["nota"], "motivazione": d["motivazione"], "decisa_da": d["decisa_da_nome"], "decisa_il": d["decisa_il"],
                "stato_proprio": d["stato"], "dettaglio": d}
    if tipo == "citazione":
        d = PropostaMenzioneSerializer(o, context=ctx).data
        c = d["contesto"]
        return {"autore": d["autore_nome"], "quando": d["creata_il"], "fonte": d["fonte"],
                "contesto": [{"t": c["prima"], "ruolo": None}, {"t": c["testo"], "ruolo": "proposta"}, {"t": c["dopo"], "ruolo": None}],
                "schede": [d["entita_scheda"]] if d["entita_scheda"] else [], "avvisi": [a["messaggio"] for a in d["avvisi"] if a.get("messaggio")],
                "nota": d["nota"], "motivazione": d["motivazione"], "decisa_da": d["decisa_da_nome"], "decisa_il": d["decisa_il"],
                "stato_proprio": d["stato"], "dettaglio": d}
    if tipo == "data":
        d = DataNelTestoSerializer(o, context=ctx).data
        c = d["contesto"]
        return {"autore": d["resp"], "quando": d["creata_il"], "fonte": d["fonte_titolo"],
                "contesto": [{"t": c["prima"], "ruolo": None}, {"t": c["data"], "ruolo": "data"}, {"t": c["dopo"], "ruolo": None}],
                "schede": [], "avvisi": avvisi_data(o), "nota": "", "motivazione": d["motivazione"], "decisa_da": d["decisa_da"],
                "decisa_il": d["decisa_il"], "stato_proprio": d["stato"], "dettaglio": d}
    if tipo == "wikidata":
        d = DatoEsternoSerializer(o, context=ctx).data
        return {"autore": NOMI_ARCHIVI.get(d["archivio"], d["archivio"]), "quando": d["letto_il"], "fonte": None, "contesto": None,
                "schede": [x for x in (d["entita_scheda"], d["oggetto_scheda"]) if x], "avvisi": d["avvisi"], "nota": "",
                "motivazione": d["motivazione"], "decisa_da": d["decisa_da"], "decisa_il": d["decisa_il"],
                "stato_proprio": d["stato"], "dettaglio": d}
    if tipo == "concordanza":
        d = ConcordanzaSerializer(o, context=ctx).data
        d["estratti"] = {"a": _estratto(o.documento_a), "b": _estratto(o.documento_b)}
        d["fonti"] = {"a": o.documento_a.version.source.title, "b": o.documento_b.version.source.title}
        d["relazioni_possibili"] = [{"codice": c, "etichetta": e} for c, e in Concordanza.Relazione.choices]
        return {"autore": o.tavola or o.get_origine_display(), "quando": d["creata_il"],
                "fonte": f"{d['fonti']['a']} ↔ {d['fonti']['b']}", "contesto": None, "schede": [], "avvisi": [],
                "nota": "", "motivazione": d["motivazione"], "decisa_da": d["decisa_da"], "decisa_il": d["decisa_il"],
                "stato_proprio": d["stato"], "dettaglio": d}
    if tipo in attributi.GENERI:
        return _voce_attributo(tipo, o, tratti)
    d = RelazioneSerializer(o, context=ctx).data
    d["tipi_possibili"] = [{"codice": rt.code, "etichetta": rt.label} for rt in (tipi if tipi is not None else _tipi_relazione())
                           if (rt.oggetto == "luogo") == (o.obj.kind == "place") and rt.code != d["tipo"]]
    return {"autore": d["resp"], "quando": None, "fonte": d["fonte"],
            "contesto": _pezzi(o.segment.text, tratti or []),
            "schede": [d["soggetto"], d["oggetto"]], "avvisi": [], "nota": "",
            "motivazione": d["nota"], "decisa_da": d["decisa_da"], "decisa_il": d["decisa_il"],
            "stato_proprio": d["status"], "dettaglio": d}


def _voce_attributo(tipo: str, f, tratti=None) -> dict:
    """Una partecipazione a un atto o un titolo (REQ-MOD-03), con le letture tra cui scegliere per correggere."""
    doc, ora = f.segment.document, getattr(f, attributi.campo(tipo))
    voci, fatto = attributi.vocabolario(tipo), tre_date(f)["fatto"]
    d = {"id": f.pk, "segment": f.segment_id, "soggetto": SchedaMinima(f.subject).data, "valore": ora, "valore_etichetta": attributi.etichetta(f),
         "valore_significato": attributi.significato(f),
         "valore_proposto": voci.get(f.valore_proposto, f.valore_proposto), "documento": str(doc), "documento_id": doc.pk, "versione": doc.version_id,
         "origine": multilivello.ORIGINE.get(f.provenance, "fonte"), "resp": f.resp, "cert": f.cert, "status": f.status,
         "not_before": fatto["da"], "not_after": fatto["a"], "date_origine": fatto["origine"],
         "luogo": f.event.place.label if f.event_id and f.event.place_id else "",
         "valori_possibili": [{"codice": k, "etichetta": v} for k, v in voci.items() if k != ora]}
    return {"autore": f.resp, "quando": None, "fonte": doc.version.source.title, "contesto": _pezzi(f.segment.text, tratti or []),
            "schede": [d["soggetto"]], "avvisi": [], "nota": "", "motivazione": f.nota,
            "decisa_da": f.decisa_da.get_username() if f.decisa_da else None, "decisa_il": f.decisa_il,
            "stato_proprio": f.status, "dettaglio": d}


def _voce_conflitto(c) -> dict:
    """Un conflitto tra la fonte aggiornata e una decisione (REQ-AGG-05): il passo di prima e quello di adesso, e a
    confronto che cosa diceva la fonte, che cosa si era deciso e che cosa dice ora."""
    ids = {*c.decisione.get("schede", []), *(f["entita"] for x in (c.fonte_prima or [], c.fonte_ora) for f in x if "entita" in f)}
    schede = {e.pk: SchedaBreve(e).data for e in Entity.objects.filter(pk__in=ids)}

    def letture(righe):
        return None if righe is None else [
            {"testo": f["testo"]} if "testo" in f else {"parole": f["surface"], "etichetta": f["label"], "scheda": schede.get(f["entita"])}
            for f in righe]
    seg, d = c.segmento, c.decisione
    tratti = [(c.start, c.end, "proposta")] if c.start is not None else [(c.data.start, c.data.end, "data")] if c.data_id else []
    if seg and c.fattoide_id:
        f = c.fattoide
        tratti = (_menzioni_relazioni if f.kind == Factoid.Kind.RELATION else attributi.tratti)([f])[f.pk]
    stesso = seg is not None and seg.text == c.passo_prima
    return {"autore": d.get("chi") or "", "quando": c.creato_il, "fonte": c.versione.source.title,
            "contesto": _pezzi(seg.text, tratti) if seg else None,
            "schede": [schede[x] for x in d.get("schede", []) if x in schede],
            "avvisi": [] if seg else ["Il passo non c'è più nella versione riletta."], "nota": "",
            "motivazione": c.motivazione, "decisa_da": c.decisa_da.get_username() if c.decisa_da else None, "decisa_il": c.decisa_il,
            "stato_proprio": c.stato,
            "dettaglio": {"id": c.pk, "genere": c.tipo, "caso": c.caso, "perche": c.get_caso_display(), "descrizione": c.descrizione,
                          "vale": c.vale, "decisione": {k: d.get(k) or "" for k in ("stato", "etichetta", "parole", "nota", "chi", "quando")},
                          "fonte_prima": letture(c.fonte_prima), "fonte_ora": letture(c.fonte_ora),
                          "passo_prima": None if stesso else c.passo_prima, "versione": c.versione_id,
                          "documento": seg.document_id if seg else None,
                          "documento_titolo": (seg.document.title or seg.document.xml_id) if seg else ""}}


def concordanze_dei_documenti(ids: list[int], anche_proposte: bool) -> dict[int, list[dict]]:
    """Per ogni documento, gli altri documenti a cui lo lega una concordanza (REQ-VAL-32), solo nelle versioni in uso."""
    from apps.sources.versioni import id_in_uso
    stati = [Concordanza.Stato.ACCETTATA] + ([Concordanza.Stato.PROPOSTA] if anche_proposte else [])
    in_uso = id_in_uso()
    qs = Concordanza.objects.filter(models_q(documento_a_id__in=ids) | models_q(documento_b_id__in=ids), stato__in=stati,
                                    documento_a__version_id__in=in_uso, documento_b__version_id__in=in_uso
                                    ).select_related("documento_a__version__source", "documento_b__version__source")
    out: dict[int, list[dict]] = {}
    for c in qs.order_by("pk"):
        for qui, li in ((c.documento_a, c.documento_b), (c.documento_b, c.documento_a)):
            if qui.pk in ids:
                out.setdefault(qui.pk, []).append({
                    "id": c.pk, "relazione": c.relazione, "relazione_etichetta": c.get_relazione_display(), "stato": c.stato,
                    "origine": c.origine, "tavola": c.tavola, "documento": li.pk, "versione": li.version_id,
                    "titolo": li.title or li.xml_id, "fonte": li.version.source.title})
    return out


def _estratto(doc, quanto: int = 400) -> str:
    """L'inizio del testo di un documento, per confrontare due documenti senza aprire il Lettore."""
    pezzi, n = [], 0
    for t in doc.segments.order_by("index").values_list("text", flat=True)[:40]:
        pezzi.append(t)
        n += len(t) + 1
        if n >= quanto:
            break
    testo = " ".join(pezzi)
    return testo[:quanto].rstrip() + ("…" if len(testo) > quanto else "")


def _tipi_relazione():
    from apps.factoids.models import RelationType
    solo_gruppi = [c for c, t in multilivello.vocabolario()[1].items() if not t["assegnabile"]]
    return list(RelationType.objects.exclude(code__in=solo_gruppi).order_by("label"))


def voci_coda(voci, request) -> list[dict]:
    tratti = _menzioni_relazioni([o for t, o in voci if t == "relazione"])
    tipi = _tipi_relazione() if tratti else None
    tratti |= attributi.tratti([o for t, o in voci if t in attributi.GENERI])
    out = []
    for tipo, o in voci:
        v = voce_coda(tipo, o, request, tratti.get(o.pk) if tipo in coda.FATTOIDI else None, tipi)
        out.append({"voce": coda.chiave(tipo, o.pk), "tipo": tipo, "id": o.pk,
                    "stato": coda.stato_di(tipo, v["stato_proprio"]), **v})
    return out


router.register("relazioni", RelazioneViewSet, basename="relazioni")
router.register("appartenenze", AppartenenzaViewSet, basename="appartenenze")
router.register("eventi", EventoViewSet, basename="eventi")
router.register("atti", AttoViewSet, basename="atti")
router.register("arricchimenti", ArricchimentoViewSet, basename="arricchimenti")
router.register("corpora", CorpusViewSet)
router.register("fonti", SourceViewSet)
router.register("gruppi", GruppoViewSet, basename="gruppi")
router.register("versioni", SourceVersionViewSet)
router.register("catalogo", EdizioneViewSet, basename="catalogo")
router.register("entita", EntityViewSet, basename="entita")
router.register("anomalie", AnomalyViewSet, basename="anomalie")
router.register("controlli", ValidationRunViewSet)
router.register("specifiche-rete", NetworkSpecViewSet)
router.register("reti", NetworkRunViewSet)
router.register("decisioni", DecisioneViewSet, basename="decisioni")
router.register("proposte", PropostaViewSet, basename="proposte")
router.register("proposte-citazioni", PropostaMenzioneViewSet, basename="proposte-citazioni")
router.register("segmenti", SegmentoViewSet, basename="segmenti")
router.register("dati-esterni", DatoEsternoViewSet, basename="dati-esterni")
router.register("concordanze", ConcordanzaViewSet, basename="concordanze")
router.register("date-nel-testo", DataNelTestoViewSet, basename="date-nel-testo")
router.register("notifiche", NotificaViewSet, basename="notifiche")
router.register("attivita", AttivitaViewSet, basename="attivita")


# ----------------------------------------------------------------- moduli e opzioni (REQ-UI-30)
TIPI_MODULO = ("connector", "enricher", "rule", "measure")


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def moduli(request):
    """Tutti i moduli (connettori, arricchimenti, regole, misure) con opzioni, bibliografia e documentazione."""
    from apps.sources.opzioni import scheda
    return Response([scheda(p) for p in plugins.available()])


@api_view(["GET", "POST", "DELETE"])
@permission_classes([permissions.AllowAny])
def modulo(request, tipo, nome):
    """``GET``: il modulo; ``POST`` con le opzioni da cambiare (solo amministratori); ``DELETE``: tutte le opzioni
    tornano ai valori predefiniti (con ``?chiave=`` solo quella)."""
    from apps.sources import opzioni
    if tipo not in TIPI_MODULO:
        return Response({"errore": f"tipo di modulo sconosciuto: {tipo}"}, status=404)
    try:
        info = plugins.get(tipo, nome)
    except KeyError:
        return Response({"errore": f"modulo sconosciuto: {tipo} «{nome}»"}, status=404)
    if request.method != "GET":
        if not (request.user.is_authenticated and request.user.is_staff):
            return Response({"errore": "solo un amministratore cambia le opzioni dei moduli"}, status=403)
        if request.method == "POST":
            if not isinstance(request.data, dict):
                return Response({"errore": "servono le opzioni come oggetto"}, status=400)
            try:
                opzioni.salva(tipo, nome, dict(request.data), request.user)
            except ValueError as exc:
                return Response({"errore": messaggio(exc)}, status=400)
        else:
            chiave = request.query_params.get("chiave")
            opzioni.ripristina(tipo, nome, [chiave] if chiave else None)
    return Response(opzioni.scheda(info))
