"""Riempie i riferimenti DTS dei passi Textor nelle versioni importate prima (REQ-CON-10).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from django.core.management.base import BaseCommand

from apps.sources.riferimenti import riempi


class Command(BaseCommand):
    help = "Riferimenti DTS (testo, sezione.unità) dei passi Textor già importati, dall'originale conservato"

    def add_arguments(self, parser):
        parser.add_argument("--fonte", help="Solo questa fonte (slug)")
        parser.add_argument("--rifai", action="store_true", help="Ricalcola anche i riferimenti già presenti")

    def handle(self, fonte=None, rifai=False, **_):
        e = riempi(fonte, rifai)
        self.stdout.write(f"Versioni lette: {e.get('versioni_lette', 0)}; già complete: {e.get('versioni_complete', 0)}; "
                          f"passi aggiornati: {e.get('passi_aggiornati', 0)}; passi con testo diverso (da rielaborare): "
                          f"{e.get('passi_diversi', 0)}; originali illeggibili: {e.get('versioni_illeggibili', 0)}.")
        for err in e["errori"]:
            self.stderr.write(err)
