"""Specifiche di rete e risultati di calcolo, sempre riproducibili."""
from django.db import models

from apps.quality.models import ThresholdProfile
from apps.sources.models import SourceVersion


class NetworkSpec(models.Model):
    class Method(models.TextChoices):
        COOCCURRENCE = "co-occorrenza"
        RELATIONS = "relazioni"

    name = models.CharField(max_length=200)
    method = models.CharField(max_length=20, choices=Method.choices, default=Method.COOCCURRENCE)
    unit = models.CharField(max_length=20, default="sentence")
    kinds = models.JSONField(default=list, help_text="Tipi di nodo, es. ['person']")
    layers = models.JSONField(default=list, blank=True, help_text="Tipi di relazione come strati")
    filters = models.JSONField(default=dict, blank=True)
    include_inferred = models.BooleanField(default=False)
    profile = models.ForeignKey(ThresholdProfile, null=True, blank=True, on_delete=models.SET_NULL)

    def __str__(self):
        return self.name


class NetworkRun(models.Model):
    spec = models.ForeignKey(NetworkSpec, on_delete=models.CASCADE, related_name="runs")
    versions = models.ManyToManyField(SourceVersion, related_name="network_runs")
    created_at = models.DateTimeField(auto_now_add=True)
    params = models.JSONField(default=dict)
    stats = models.JSONField(default=dict)
    measures = models.JSONField(default=dict)
    nodes = models.JSONField(default=list, help_text="[[id, etichetta, menzioni, tipo, menzioni inferite], ...]")
    edges = models.JSONField(default=list, help_text="[[id_a, id_b, peso], ...]")
    sha256 = models.CharField(max_length=64, blank=True, help_text="Impronta dei risultati, per la riproducibilità")


class NetworkCheck(models.Model):
    """Verifica di una rete calcolata: robustezza delle misure o confronto con un modello nullo."""
    class Kind(models.TextChoices):
        ROBUSTNESS = "robustezza"
        NULL_MODEL = "modello nullo"

    run = models.ForeignKey(NetworkRun, on_delete=models.CASCADE, related_name="checks")
    kind = models.CharField(max_length=20, choices=Kind.choices)
    params = models.JSONField(default=dict)
    result = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["run", "kind", "-created_at"]

    def __str__(self):
        return f"{self.kind} – rete {self.run_id}"
