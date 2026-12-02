"""Fonti, corpora, versioni importate, documenti e segmenti di testo."""
from pathlib import Path

from django.conf import settings
from django.db import models


class Corpus(models.Model):
    """Raccolta di fonti di un'area (Mezzogiorno, Comuni, Impero...)."""
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=200)
    area = models.CharField(max_length=100, blank=True)
    description = models.TextField(blank=True)

    class Meta:
        verbose_name_plural = "corpora"

    def __str__(self):
        return self.name


class Source(models.Model):
    """Un'edizione o una collezione di un portale (es. Pseudo-Iamsilla in Textor)."""
    class Kind(models.TextChoices):
        NARRATIVA = "narrativa"
        DOCUMENTARIA = "documentaria"
        EPISTOLARE = "epistolare"

    slug = models.SlugField(unique=True)
    title = models.CharField(max_length=300)
    portal = models.CharField(max_length=100, help_text="Portale di provenienza, es. Textor")
    portal_url = models.URLField(blank=True)
    connector = models.CharField(max_length=100, help_text="Nome del plugin connettore")
    kind = models.CharField(max_length=20, choices=Kind.choices)
    editor = models.CharField(max_length=300, blank=True)
    licence = models.CharField(max_length=100, blank=True)
    corpora = models.ManyToManyField(Corpus, related_name="sources", blank=True)

    def __str__(self):
        return self.title


class SourceVersion(models.Model):
    """Una versione scaricata di una fonte, con diagnosi, indicatori ed esito."""
    class Outcome(models.TextChoices):
        IN_ATTESA = "in attesa"
        ACCETTATO = "accettato"
        RISERVA = "accettato con riserva"
        QUARANTENA = "in quarantena"
        RIFIUTATO = "rifiutato"

    source = models.ForeignKey(Source, on_delete=models.CASCADE, related_name="versions")
    label = models.CharField(max_length=100, blank=True, help_text="Versione dichiarata dalla fonte")
    doi = models.CharField(max_length=200, blank=True)
    sha256 = models.CharField(max_length=64)
    file_path = models.CharField(max_length=500, help_text="Originale conservato, relativo all'archivio delle fonti (MSN_SOURCE_STORE)")
    retrieved_at = models.DateTimeField(auto_now_add=True)
    meta = models.JSONField(default=dict, blank=True)
    diagnosis = models.JSONField(default=list, blank=True)
    indicators = models.JSONField(default=dict, blank=True)
    evaluation = models.JSONField(default=dict, blank=True)
    outcome = models.CharField(max_length=30, choices=Outcome.choices, default=Outcome.IN_ATTESA)
    outcome_reason = models.TextField(blank=True, help_text="Motivazione obbligatoria per riammissione o rifiuto")

    @property
    def stored_path(self) -> Path:
        """Percorso dell'originale: relativo all'archivio delle fonti, così la base di dati si sposta tra installazioni."""
        p = Path(self.file_path)
        return p if p.is_absolute() else Path(settings.SOURCE_STORE) / p

    class Meta:
        ordering = ["-retrieved_at"]
        constraints = [models.UniqueConstraint(fields=["source", "sha256"], name="versione_unica_per_impronta")]

    def __str__(self):
        return f"{self.source} ({self.label or self.sha256[:8]})"


class Document(models.Model):
    """Unità documentaria: una carta, una lettera, una sezione di cronaca."""
    version = models.ForeignKey(SourceVersion, on_delete=models.CASCADE, related_name="documents")
    xml_id = models.CharField(max_length=200)
    title = models.CharField(max_length=500, blank=True)
    doc_type = models.CharField(max_length=50, blank=True, help_text="charta, notitia, cronaca...")
    date_not_before = models.DateField(null=True, blank=True)
    date_not_after = models.DateField(null=True, blank=True)
    date_cert = models.CharField(max_length=10, blank=True)
    attrs = models.JSONField(default=dict, blank=True,
                             help_text="Clausola di datazione, tradizione, luogo di redazione, tipologia della fonte")

    def clean(self):
        from apps.factoids.models import check_interval
        check_interval(self.date_not_before, self.date_not_after, prefix="date_")

    def __str__(self):
        return self.title or self.xml_id


class Segment(models.Model):
    """Segmento di testo (frase o paragrafo) a cui puntano menzioni e factoid."""
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="segments")
    level = models.CharField(max_length=20, default="sentence")
    division = models.CharField(max_length=100, blank=True)
    paragraph = models.PositiveIntegerField(default=0)
    index = models.PositiveIntegerField()
    text = models.TextField()

    class Meta:
        ordering = ["document", "index"]
        indexes = [models.Index(fields=["document", "index"])]
