"""Anomalie, decisioni, soglie e loro storico."""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.sources.models import Corpus, SourceVersion


class ValidationRun(models.Model):
    """Un'esecuzione dei controlli: su una versione di una fonte o sull'intera base di dati e le reti."""
    class Scope(models.TextChoices):
        VERSION = "versione"
        PORTAL = "portale"

    class Trigger(models.TextChoices):
        IMPORT = "importazione"
        REQUEST = "richiesta"
        SCHEDULED = "pianificata"
        REPROCESS = "rielaborazione"

    scope = models.CharField(max_length=10, choices=Scope.choices)
    version = models.ForeignKey(SourceVersion, null=True, blank=True, on_delete=models.CASCADE, related_name="runs")
    trigger = models.CharField(max_length=15, choices=Trigger.choices)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    policy_sha256 = models.CharField(max_length=64, help_text="Impronta della politica e dei parametri usati")
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    stats = models.JSONField(default=dict, help_text="nuove, ancora presenti, non più rilevate, per regola")
    error = models.TextField(blank=True)

    class Meta:
        ordering = ["-started_at", "-pk"]

    def __str__(self):
        target = f"versione {self.version_id}" if self.version_id else "portale"
        return f"controlli {self.trigger} – {target}"


class Anomaly(models.Model):
    class Decision(models.TextChoices):
        ACCEPT = "accettare"
        KEEP_BOTH = "tenere entrambi"
        ADAPT = "adattare"
        REJECT = "rifiutare"
        DEFER = "rinviare"
        MERGE = "unire"              # solo per i duplicati candidati: le due schede si uniscono (REQ-ARR-28)
        SPLIT = "dividere"           # solo per una scheda che riunisce più persone (REQ-VAL-22)

    class DecisionStatus(models.TextChoices):
        AUTO = "automatica, non rivista"
        REVIEWED = "rivista"

    version = models.ForeignKey(SourceVersion, null=True, blank=True, on_delete=models.CASCADE, related_name="anomalies",
                                help_text="Vuoto = anomalia dell'intera base di dati o delle reti")
    code = models.CharField(max_length=20)
    key = models.CharField(max_length=500, blank=True, help_text="Regola e oggetto: identifica l'anomalia tra un controllo e l'altro")
    active = models.BooleanField(default=True, help_text="Falso quando l'ultimo controllo non la rileva più")
    first_run = models.ForeignKey(ValidationRun, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    last_run = models.ForeignKey(ValidationRun, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    resolved_at = models.DateTimeField(null=True, blank=True, help_text="Quando un controllo non l'ha più rilevata")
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
    tiene_fuori = models.BooleanField(
        default=False, help_text="Il controllo all'importazione o la decisione ha messo il dato fuori dalle reti (REQ-VAL-D7)")

    class Meta:
        verbose_name_plural = "anomalies"
        indexes = [models.Index(fields=["severity", "decision_status"]), models.Index(fields=["version", "key"]),
                   models.Index(fields=["active"])]

    @staticmethod
    def make_key(rule: str, target: str) -> str:
        return f"{rule}|{target}"[:500]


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


class Segnalazione(models.Model):
    """Che cosa uno studioso suggerisce di fare per un'anomalia (REQ-VAL-G5). La revisione è aperta a tutti in
    lettura; chi ha l'accesso segnala la decisione con una motivazione; la decisione finale resta all'amministratore,
    che vede le segnalazioni accanto all'anomalia. Una segnalazione per persona e anomalia: una nuova la sostituisce."""
    anomaly = models.ForeignKey(Anomaly, on_delete=models.CASCADE, related_name="segnalazioni")
    autore = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="segnalazioni")
    decision = models.CharField(max_length=20, choices=Anomaly.Decision.choices)
    reason = models.TextField()
    creata_il = models.DateTimeField(auto_now_add=True)
    aggiornata_il = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "segnalazioni"
        ordering = ["creata_il"]
        constraints = [models.UniqueConstraint(fields=["anomaly", "autore"], name="una_segnalazione_per_persona")]

    def __str__(self):
        return f"{self.autore} → {self.decision} ({self.anomaly_id})"
