"""Importa le presenze dei sovrani dai Regesta Imperii (REQ-CON-06, REQ-ARR-23).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from django.core.management.base import BaseCommand, CommandError

from apps.prosopography import regesta
from rfm import regesta as ri


class Command(BaseCommand):
    help = ("Importa i regesti datati e localizzati (regesta_raw.rds dei dati di replica di Müller-Crepon et al. "
            "2025, doi:10.7910/DVN/PZ2VKQ, o un CSV con le stesse colonne) come presenze nelle schede dei sovrani")

    def add_arguments(self, parser):
        parser.add_argument("file")
        parser.add_argument("--da", type=int, help="Primo anno (compreso)")
        parser.add_argument("--a", type=int, help="Ultimo anno (compreso)")
        parser.add_argument("--geonames", action="store_true",
                            help="Prima legge da Wikidata gli identificativi GeoNames dei luoghi con QID")

    def handle(self, file, da, a, geonames, **_):
        if geonames:
            self.stdout.write(f"GeoNames dei luoghi: {regesta.collega_geonames()}")
        letti: dict = {}
        try:
            righe = list(ri.leggi_righe(ri.righe_da_file(file), letti))
        except FileNotFoundError as e:
            raise CommandError(str(e)) from e
        esito = regesta.importa(righe, da=da, a=a)
        self.stdout.write(f"Righe lette: {letti}")
        self.stdout.write(f"Presenze: {esito}")
