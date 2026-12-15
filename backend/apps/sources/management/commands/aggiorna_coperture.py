"""Periodo coperto e redazione delle fonti: dai connettori (REQ-ARR-30), poi dal catalogo dei portali (REQ-ARR-26).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from django.core.management.base import BaseCommand

from apps.sources.datazione import coperture_dal_catalogo, dalle_versioni_in_uso


class Command(BaseCommand):
    help = ("Periodo coperto e redazione delle fonti: prima quanto inferiscono i connettori dalla versione in uso "
            "(intestazione TEI, date dei documenti, date nel testo), poi il periodo del catalogo dei portali. Non "
            "tocca mai una data scritta a mano (pannello Django: Fonti → Datazione dell'opera)")

    def add_arguments(self, parser):
        parser.add_argument("--rileggi", action="store_true",
                            help="rilegge i file anche delle versioni che hanno già la datazione nei metadati")

    def handle(self, *args, **opts):
        self.stdout.write(f"Dai connettori: {dalle_versioni_in_uso(opts['rileggi'])}")
        self.stdout.write(f"Dal catalogo: {coperture_dal_catalogo()}")
