"""Propone concordanze tra documenti di edizioni diverse, da decidere da un amministratore (REQ-VAL-32).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from django.core.management.base import BaseCommand

from apps.sources.concordanze import proponi


class Command(BaseCommand):
    help = "Propone concordanze tra documenti (data, luogo, persone in comune, testo contenuto)"

    def add_arguments(self, parser):
        parser.add_argument("--giorni", type=int, default=31, help="Distanza massima tra le date, in giorni")
        parser.add_argument("--testo", type=float, default=.5, help="Contenimento minimo del testo")

    def handle(self, giorni, testo, **_):
        esito = proponi(giorni_massimi=giorni, testo_minimo=testo)
        self.stdout.write(f"Coppie che soddisfano la regola: {esito['coppie']}; nuove proposte: {esito['nuove']}.")
