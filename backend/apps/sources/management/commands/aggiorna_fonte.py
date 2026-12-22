"""Scarica dal portale e importa un'edizione del catalogo, solo se è cambiata.

    python manage.py aggiorna_fonte ra04 --portale mezzogiorno-medievale [--segui]
    python manage.py aggiorna_fonte pseudo-iamsilla-historia
    python manage.py aggiorna_fonte --seguite        # tutte le edizioni seguite (come di notte)
    python manage.py aggiorna_fonte --importate --portale mezzogiorno-medievale   # tutte quelle già importate

Prima serve il catalogo (aggiorna_catalogo). Medieval Sources Network – opera di Alessandro De Troia
(ORCID 0009-0004-0661-6516).
"""
from django.core.management.base import BaseCommand, CommandError

from apps.sources.catalogo import aggiorna_importate, aggiorna_seguite, importa_edizione
from apps.sources.models import Edizione
from rfm.portali import PORTALI


class Command(BaseCommand):
    help = "Scarica e importa un'edizione dal suo portale (nuova versione solo se il contenuto è cambiato)"

    def add_arguments(self, parser):
        parser.add_argument("codice", nargs="?", help="Codice dell'edizione nel portale (es. ra04)")
        parser.add_argument("--portale", choices=sorted(PORTALI))
        parser.add_argument("--segui", action="store_true", help="Da ora controllarla ogni notte")
        parser.add_argument("--seguite", action="store_true", help="Aggiorna tutte le edizioni seguite")
        parser.add_argument("--importate", action="store_true",
                            help="Aggiorna tutte le edizioni già importate, anche non seguite (con --portale, solo di quello)")

    def handle(self, *args, **o):
        if o["seguite"] or o["importate"]:
            for e in aggiorna_importate(o["portale"]) if o["importate"] else aggiorna_seguite():
                ed = Edizione.objects.get(pk=e["edizione"])
                self.stdout.write(f"{ed.codice}: {ed.esito}")
            return
        if not o["codice"]:
            raise CommandError("indicare il codice dell'edizione oppure --seguite")
        edizioni = Edizione.objects.filter(codice=o["codice"])
        if o["portale"]:
            edizioni = edizioni.filter(portale=o["portale"])
        if edizioni.count() != 1:
            raise CommandError(f"edizione «{o['codice']}» non trovata in un solo portale: "
                               "aggiornare il catalogo (aggiorna_catalogo) o indicare --portale")
        ed = edizioni.get()
        if o["segui"] and not ed.segui:
            ed.segui = True
            ed.save(update_fields=["segui"])
        try:
            importa_edizione(ed)
        except Exception as exc:
            raise CommandError(f"{ed.codice}: {exc}") from exc
        ed.refresh_from_db()
        self.stdout.write(f"{ed.titolo} → fonte «{ed.fonte.slug}»: {ed.esito}")
