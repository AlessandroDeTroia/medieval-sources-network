"""Coordinate dei luoghi da Wikidata (modulo geo-wikidata, REQ-ARR-16).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from django.core.management.base import BaseCommand

from rfm import plugins


class Command(BaseCommand):
    help = "Aggiunge le coordinate da Wikidata (P625) ai luoghi con QID che non ne hanno; non tocca quelle della fonte."

    def handle(self, *args, **opts):
        stats = plugins.get("enricher", "geo-wikidata").factory()()
        self.stdout.write(f"Luoghi candidati: {stats['candidati']}; con coordinate: {stats['con_coordinate']}; "
                          f"senza P625 su Wikidata: {stats['senza_P625']}")
