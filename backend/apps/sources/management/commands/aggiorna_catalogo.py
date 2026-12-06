"""Legge i cataloghi dei portali e aggiorna l'elenco delle edizioni: python manage.py aggiorna_catalogo [--portale …].

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from django.core.management.base import BaseCommand

from apps.sources.catalogo import aggiorna_catalogo
from rfm.portali import PORTALI


class Command(BaseCommand):
    help = "Aggiorna il catalogo delle edizioni di Textor e di Mezzogiorno medievale"

    def add_arguments(self, parser):
        parser.add_argument("--portale", action="append", choices=sorted(PORTALI),
                            help="Solo questo portale (ripetibile); senza, tutti")

    def handle(self, *args, **o):
        for nome, r in aggiorna_catalogo(o["portale"]).items():
            self.stdout.write(f"{nome}: {r['edizioni']} edizioni, {r['nuove']} nuove, {r['cambiate']} cambiate, "
                              f"{r['non_piu_elencate']} non più elencate")
