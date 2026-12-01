"""Verifica una rete calcolata: robustezza delle misure e modello nullo.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from django.core.management.base import BaseCommand

from apps.networks.checks import verify
from apps.networks.models import NetworkRun


class Command(BaseCommand):
    help = "Robustezza delle classifiche e confronto con un modello nullo per una rete calcolata"

    def add_arguments(self, parser):
        parser.add_argument("rete", type=int, help="Identificativo della rete calcolata")
        parser.add_argument("--campioni", type=int, default=100, help="Reti casuali del modello nullo")
        parser.add_argument("--seme", type=int, default=42)

    def handle(self, *args, **o):
        robust, null = verify(NetworkRun.objects.get(pk=o["rete"]), o["campioni"], o["seme"])
        mod = null.result["globali"]["modularita"]
        self.stdout.write(self.style.SUCCESS(
            f"Rete {o['rete']}: {len(robust.result['varianti'])} varianti e "
            f"{len(robust.result['senza_una_sezione'])} sezioni confrontate; "
            f"modularità {mod['osservato']:.3f} contro {mod['media']:.3f} ± {mod['dev']:.3f} nel modello nullo (p = {mod['p']})"))
