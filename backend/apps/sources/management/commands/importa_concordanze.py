"""Importa una tavola di concordanza tra documenti di edizioni diverse (REQ-VAL-32).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from django.core.management.base import BaseCommand, CommandError

from apps.sources.concordanze import TavolaNonValida, importa_tavola
from apps.sources.models import Concordanza


class Command(BaseCommand):
    help = "Importa una tavola di concordanza (CSV: fonte_a, documento_a, fonte_b, documento_b[, relazione, nota])"

    def add_arguments(self, parser):
        parser.add_argument("file")
        parser.add_argument("--nome", required=True, help="Come citare la tavola, per esempio autore, opera e pagine")
        parser.add_argument("--relazione", default=Concordanza.Relazione.STESSO_ATTO, choices=Concordanza.Relazione.values)

    def handle(self, file, nome, relazione, **_):
        try:
            esito = importa_tavola(file, nome, relazione)
        except (TavolaNonValida, FileNotFoundError) as e:
            raise CommandError(str(e)) from e
        righe = f" (righe non trovate: {', '.join(map(str, esito['non_trovate']))})" if esito["non_trovate"] else ""
        self.stdout.write(f"Concordanze importate: {esito['importate']}, già presenti: {esito['gia_presenti']}{righe}.")
