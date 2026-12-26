"""Applica il modulo delle relazioni a una versione importata.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from django.core.management.base import BaseCommand

from apps.sources.models import SourceVersion
from rfm import plugins


class Command(BaseCommand):
    help = ("Relazioni dalle formule del testo (parentela, fedeltà, gruppi, uffici e signorie, origine, possesso, presenza) e atti con luogo di "
            "emissione e partecipanti per ruolo. Riapplicabile: conserva ciò che è già stato rivisto.")

    def add_arguments(self, parser):
        parser.add_argument("versione", type=int)

    def handle(self, versione, **opts):
        applica = plugins.get("enricher", "relazioni-formule").factory()
        esito = applica(SourceVersion.objects.get(pk=versione))
        dettagli = ", ".join(f"{k} {v}" for k, v in esito.items() if k != "modulo")
        self.stdout.write(f"Versione {versione} ({esito['modulo']}): {dettagli or 'nessuna relazione trovata'}")
