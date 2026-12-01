"""Importa un file di una fonte: python manage.py importa_fonte <slug> <file> [--titolo ...]."""
from django.core.management.base import BaseCommand

from apps.quality.controls import validate_portal
from apps.quality.models import ValidationRun
from apps.sources.models import Corpus, Source
from apps.sources.services import import_version


class Command(BaseCommand):
    help = "Importa una versione di una fonte con il suo connettore e ne calcola diagnosi, anomalie ed esito"

    def add_arguments(self, parser):
        parser.add_argument("slug")
        parser.add_argument("file")
        parser.add_argument("--titolo", default="")
        parser.add_argument("--portale", default="Textor")
        parser.add_argument("--connettore", default="textor")
        parser.add_argument("--tipo", default=Source.Kind.NARRATIVA, choices=Source.Kind.values)
        parser.add_argument("--corpus", default="mezzogiorno")

    def handle(self, *args, **o):
        corpus, _ = Corpus.objects.get_or_create(slug=o["corpus"], defaults={"name": o["corpus"].capitalize()})
        source, _ = Source.objects.get_or_create(slug=o["slug"], defaults={
            "title": o["titolo"] or o["slug"], "portal": o["portale"], "connector": o["connettore"], "kind": o["tipo"]})
        source.corpora.add(corpus)
        v = import_version(source, o["file"])
        portal = validate_portal(ValidationRun.Trigger.IMPORT)       # controlli sull'intera base dopo l'importazione
        self.stdout.write(self.style.SUCCESS(f"Versione {v.pk}: esito «{v.outcome}», {v.anomalies.count()} anomalie"))
        self.stdout.write(f"Controlli sull'intera base: {portal.stats.get('totale', 0)} anomalie, "
                          f"{portal.stats.get('nuove', 0)} nuove")
