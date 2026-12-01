"""Calcola una rete di co-occorrenza: python manage.py calcola_rete <nome> <id versione> [...]."""
from django.core.management.base import BaseCommand

from apps.networks.models import NetworkSpec
from apps.networks.services import compute


class Command(BaseCommand):
    help = "Calcola una rete di co-occorrenza per frase sulle versioni indicate"

    def add_arguments(self, parser):
        parser.add_argument("nome")
        parser.add_argument("versioni", nargs="+", type=int)
        parser.add_argument("--inferenze", action="store_true")

    def handle(self, *args, **o):
        spec, _ = NetworkSpec.objects.get_or_create(name=o["nome"], defaults={
            "kinds": ["person"], "include_inferred": o["inferenze"]})
        run = compute(spec, o["versioni"])
        self.stdout.write(self.style.SUCCESS(
            f"Rete {run.pk}: {run.stats.get('nodi', 0)} nodi, {run.stats.get('archi', 0)} archi, impronta {run.sha256[:12]}"))
