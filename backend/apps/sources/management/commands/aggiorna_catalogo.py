"""Legge i cataloghi dei portali e aggiorna l'elenco delle edizioni: python manage.py aggiorna_catalogo [--portale …]
[--anche-se-ridotto].

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from django.core.management.base import BaseCommand

from apps.sources.catalogo import aggiorna_catalogo
from rfm.portali import PORTALI


class Command(BaseCommand):
    help = "Aggiorna il catalogo delle edizioni di Textor, Mezzogiorno medievale e openMGH"

    def add_arguments(self, parser):
        parser.add_argument("--portale", action="append", choices=sorted(PORTALI),
                            help="Solo questo portale (ripetibile); senza, tutti")
        parser.add_argument("--anche-se-ridotto", action="store_true",
                            help="Accetta un elenco senza più di metà delle edizioni note: solo se il portale le ha tolte davvero")

    def handle(self, *args, **o):
        for nome, r in aggiorna_catalogo(o["portale"], anche_se_ridotto=o["anche_se_ridotto"]).items():
            if "errore" in r:
                self.stderr.write(f"{nome}: catalogo non aggiornato, {r['errore']}")
                continue
            self.stdout.write(f"{nome}: {r['edizioni']} edizioni, {r['nuove']} nuove, {r['cambiate']} cambiate, "
                              f"{r['non_piu_elencate']} non più elencate")
