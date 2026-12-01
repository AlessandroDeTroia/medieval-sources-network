"""Calcola una rete di co-occorrenza: python manage.py calcola_rete <nome> <id versione> [...].

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from django.core.management.base import BaseCommand

from apps.networks.models import NetworkSpec
from apps.networks.services import compute


class Command(BaseCommand):
    help = "Calcola una rete di co-occorrenza sulle versioni indicate"

    def add_arguments(self, parser):
        parser.add_argument("nome")
        parser.add_argument("versioni", nargs="+", type=int)
        parser.add_argument("--inferenze", action="store_true", help="Includere le menzioni inferite")
        parser.add_argument("--unita", choices=["sentence", "paragraph", "document"], default="sentence",
                            help="Unità di co-occorrenza: frase, paragrafo o documento")
        parser.add_argument("--tipi", nargs="+", default=["person"], help="Tipi di nodo, es. person place")

    def handle(self, *args, **o):
        spec, created = NetworkSpec.objects.get_or_create(name=o["nome"], defaults={
            "kinds": o["tipi"], "include_inferred": o["inferenze"], "unit": o["unita"]})
        if not created and (spec.kinds, spec.include_inferred, spec.unit) != (o["tipi"], o["inferenze"], o["unita"]):
            self.stderr.write(f"La specifica «{spec.name}» esiste già con altri parametri: si usano quelli salvati.")
        run = compute(spec, o["versioni"])
        self.stdout.write(self.style.SUCCESS(
            f"Rete {run.pk}: {run.stats.get('nodi', 0)} nodi, {run.stats.get('archi', 0)} archi, impronta {run.sha256[:12]}"))
