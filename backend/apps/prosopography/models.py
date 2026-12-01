"""Indice prosopografico unico: persone, luoghi, gruppi, istituzioni."""
from django.db import models


class Entity(models.Model):
    class Kind(models.TextChoices):
        PERSON = "person", "persona"
        PLACE = "place", "luogo"
        GROUP = "group", "gruppo"
        INSTITUTION = "institution", "istituzione"

    kind = models.CharField(max_length=20, choices=Kind.choices)
    label = models.CharField(max_length=300, help_text="Forma preferita del nome")
    attrs = models.JSONField(default=dict, blank=True)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    provisional = models.BooleanField(default=True, help_text="Creata da un'importazione e non ancora rivista")
    merged_into = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="merged", help_text="Ricondotta a un'altra entità")

    class Meta:
        verbose_name_plural = "entities"
        indexes = [models.Index(fields=["kind", "label"])]

    def __str__(self):
        return self.label


class ExternalId(models.Model):
    """Identificativo in un authority file (Wikidata, VIAF, GeoNames, GND...) o nella fonte."""
    entity = models.ForeignKey(Entity, on_delete=models.CASCADE, related_name="external_ids")
    scheme = models.CharField(max_length=30)
    value = models.CharField(max_length=300)
    cert = models.CharField(max_length=10, default="high")
    ignored = models.BooleanField(default=False, help_text="Messo da parte da una decisione di validazione")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["entity", "scheme", "value"], name="id_esterno_unico")]

    def __str__(self):
        return f"{self.scheme}:{self.value}"


class NameVariant(models.Model):
    entity = models.ForeignKey(Entity, on_delete=models.CASCADE, related_name="variants")
    form = models.CharField(max_length=300)
    lang = models.CharField(max_length=20, blank=True)

    def __str__(self):
        return self.form


class Membership(models.Model):
    """Appartenenza datata di una persona a un gruppo."""
    person = models.ForeignKey(Entity, on_delete=models.CASCADE, related_name="memberships")
    group = models.ForeignKey(Entity, on_delete=models.CASCADE, related_name="members")
    not_before = models.DateField(null=True, blank=True)
    not_after = models.DateField(null=True, blank=True)
