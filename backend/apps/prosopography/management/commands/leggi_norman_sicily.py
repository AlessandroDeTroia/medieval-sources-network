"""Legge dal Norman Sicily Project date, titoli e parentele delle persone identificate (REQ-ARR-34).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from django.core.management.base import BaseCommand

from rfm import plugins


class Command(BaseCommand):
    help = ("Date, titoli e parentele dal Norman Sicily Project (CC BY 4.0) per le persone con lo stesso "
            "identificativo Wikidata. Le parentele nuove diventano proposte; i dati già decisi restano.")

    def handle(self, **opts):
        esito = plugins.get("enricher", "norman-sicily").factory()()
        self.stdout.write("Norman Sicily Project: " + ", ".join(f"{k} {v}" for k, v in sorted(esito.items())))
