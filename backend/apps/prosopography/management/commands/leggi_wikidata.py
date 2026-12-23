"""Legge da Wikidata i dati biografici delle persone identificate (REQ-ARR-20, 21).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from django.core.management.base import BaseCommand

from rfm import plugins


class Command(BaseCommand):
    help = ("Date, cariche, eventi, parentele e identificativi da Wikidata per le persone con un identificativo Wikidata. "
            "Ciò che manca alla base, tranne le date, diventa una proposta; i dati già decisi restano. Poi esegui_controlli confronta.")

    def add_arguments(self, parser):
        parser.add_argument("--pausa", type=float, default=1.0, help="Secondi tra una richiesta e l'altra")

    def handle(self, pausa, **opts):
        aggiorna = plugins.get("enricher", "wikidata-biografie").factory()
        esito = aggiorna(pause=pausa)
        self.stdout.write("Wikidata: " + (", ".join(f"{k} {v}" for k, v in sorted(esito.items())) or "nessuna scheda identificata"))
