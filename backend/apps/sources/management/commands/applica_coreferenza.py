"""Applica una regola di coreferenza a una versione importata.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from django.conf import settings
from django.core.management.base import BaseCommand

from apps.sources.models import SourceVersion
from rfm import plugins


class Command(BaseCommand):
    help = "Aggiunge menzioni inferite secondo una regola di coreferenza (file JSON in rfm/config)."

    def add_arguments(self, parser):
        parser.add_argument("versione", type=int)
        parser.add_argument("regola", help="Nome del file di regola, es. coref_princeps.json")

    def handle(self, versione, regola, **opts):
        apply = plugins.get("enricher", "coreferenza-regole").factory()
        n = apply(SourceVersion.objects.get(pk=versione), settings.RFM_CONFIG_DIR / regola)
        self.stdout.write(f"Versione {versione}: {n} menzioni inferite con la regola {regola}")
