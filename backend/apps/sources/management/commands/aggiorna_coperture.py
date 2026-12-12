"""Periodo coperto delle fonti dal catalogo dei portali, dove manca (REQ-ARR-26).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from django.core.management.base import BaseCommand

from apps.sources.datazione import coperture_dal_catalogo


class Command(BaseCommand):
    help = ("Riempie il periodo coperto delle fonti importate da un portale con il periodo del catalogo, solo dove "
            "la fonte non ne ha uno; il resto si scrive nel pannello Django (Fonti → Datazione dell'opera)")

    def handle(self, *args, **opts):
        self.stdout.write(f"Coperture: {coperture_dal_catalogo()}")
