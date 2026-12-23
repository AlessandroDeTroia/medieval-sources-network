"""Localizza i luoghi interrogando GeoNames (modulo geo-geonames, REQ-ARR-16).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from django.core.management.base import BaseCommand, CommandError

from rfm import plugins
from rfm.geonames import UtenteNonValido


class Command(BaseCommand):
    help = ("Coordinate da GeoNames per i luoghi che ne hanno l'identificativo; per gli altri cerca il nome vicino ai "
            "luoghi citati accanto e ne fa proposte. Serve MSN_GEONAMES_UTENTE.")

    def add_arguments(self, parser):
        parser.add_argument("--senza-nomi", action="store_true", help="solo i luoghi con identificativo GeoNames")
        parser.add_argument("--rileggi", action="store_true", help="anche i luoghi già letti o già cercati")

    def handle(self, **opts):
        try:
            esito = plugins.get("enricher", "geo-geonames").factory()(
                cerca_nomi=not opts["senza_nomi"], rileggi=opts["rileggi"])
        except UtenteNonValido as e:
            raise CommandError(e.messaggio) from None
        self.stdout.write("GeoNames: " + ", ".join(f"{k} {v}" for k, v in esito.items()))
