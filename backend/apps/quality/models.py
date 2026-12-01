"""Anomalie, decisioni, soglie e loro storico."""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.sources.models import Corpus, SourceVersion


class Anomaly(models.Model):
    class Decision(models.TextChoices):
        ACCEPT = "accettare"
        KEEP_BOTH = "tenere entrambi"
        ADAPT = "adattare"
        REJECT = "rifiutare"
        DEFER = "rinviare"

    class DecisionStatus(models.TextChoices):
        AUTO = "automatica, non rivista"
        REVIEWED = "rivista"

    version = models.ForeignKey(SourceVersion, on_delete=models.CASCADE, related_name="anomalies")
    code = models.CharField(max_length=20)
    level = models.CharField(max_length=30)
    rule = models.CharField(max_length=100)
    severity = models.CharField(max_length=10)
    target = models.TextField()
    message = models.TextField()
    evidence = models.JSONField(default=dict, blank=True)
    decision = models.CharField(max_length=20, choices=Decision.choices)
    decision_status = models.CharField(max_length=30, choices=DecisionStatus.choices, default=DecisionStatus.AUTO)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    decided_at = models.DateTimeField(null=True, blank=True)
    reason = models.TextField(blank=True)

    class Meta:
        verbose_name_plural = "anomalies"
        indexes = [models.Index(fields=["severity", "decision_status"])]


class ThresholdProfile(models.Model):
    """Profilo d'uso delle soglie: esplorazione, pubblicazione."""
    name = models.CharField(max_length=50, unique=True)
    is_default = models.BooleanField(default=False)
    version = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f"{self.name} v{self.version}"


class Threshold(models.Model):
    """Soglia di un indicatore; con corpus valorizzato è una deroga motivata."""
    profile = models.ForeignKey(ThresholdProfile, on_delete=models.CASCADE, related_name="thresholds")
    indicator = models.CharField(max_length=50)
    direction = models.CharField(max_length=3, choices=[("min", "minimo"), ("max", "massimo")], blank=True)
    attention = models.FloatField(null=True, blank=True)
    critical = models.FloatField(null=True, blank=True)
    informative = models.BooleanField(default=False)
    publication_only = models.BooleanField(default=False)
    corpus = models.ForeignKey(Corpus, null=True, blank=True, on_delete=models.CASCADE,
                               help_text="Vuoto = soglia di sistema; valorizzato = deroga per il corpus")
    reason = models.TextField(blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["profile", "indicator", "corpus"], name="soglia_unica")]

    def clean(self):
        # una deroga per corpus richiede sempre una motivazione
        if self.corpus_id and not (self.reason or "").strip():
            raise ValidationError({"reason": "Una deroga per corpus richiede una motivazione"})


class ThresholdChange(models.Model):
    """Storico delle modifiche alle soglie: chi, quando, perché, valore precedente."""
    threshold = models.ForeignKey(Threshold, on_delete=models.CASCADE, related_name="history")
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    changed_at = models.DateTimeField(auto_now_add=True)
    previous = models.JSONField()
    reason = models.TextField()


class MappingRule(models.Model):
    """Decisione diventata regola: una chiave di un connettore corrisponde sempre a un'entità."""
    connector = models.CharField(max_length=100)
    source_key = models.CharField(max_length=300)
    entity = models.ForeignKey("prosopography.Entity", on_delete=models.CASCADE)
    created_from = models.ForeignKey(Anomaly, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["connector", "source_key"], name="regola_unica")]
