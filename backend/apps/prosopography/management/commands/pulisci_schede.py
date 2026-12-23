"""Pulizia delle schede senza menzioni dal terminale (REQ-AGG-11): prova, esecuzione, ripristino.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from django.core.management.base import BaseCommand, CommandError

from apps.prosopography import pulizia
from apps.prosopography.models import Entity


class Command(BaseCommand):
    help = "Elimina le schede che nessuna fonte cita e su cui nessuno ha lavorato, come ogni notte"

    def add_arguments(self, parser):
        parser.add_argument("--prova", action="store_true", help="Dice che cosa eliminerebbe, senza toccare nulla")
        parser.add_argument("--ripristina", nargs="+", type=int, metavar="NUMERO", help="Rimette queste schede eliminate")

    def handle(self, *args, **o):
        if o["ripristina"]:
            for n in o["ripristina"]:
                try:
                    self.stdout.write(f"{n}: «{pulizia.ripristina(n).label}» ripristinata")
                except ValueError as exc:
                    raise CommandError(str(exc)) from exc
            return
        if o["prova"]:
            via, conservate = pulizia.inutili()
            for pk, kind, label in Entity.objects.filter(pk__in=via).order_by("kind", "label").values_list("pk", "kind", "label"):
                self.stdout.write(f"{pk}\t{kind}\t{label}")
            self.stdout.write(f"Da eliminare: {len(via)}; senza menzioni ma conservate: {conservate}. Nulla è cambiato.")
            return
        esito = pulizia.pulisci()
        if esito.get("saltata"):
            raise CommandError(f"non fatta: {esito['saltata']}")
        self.stdout.write(f"Eliminate: {esito['eliminate']}; senza menzioni ma conservate: {esito['conservate']}")
