"""Riesegue i controlli: sulle versioni più recenti delle fonti e sull'intera base di dati e le reti.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from django.core.management.base import BaseCommand

from apps.quality.controls import esegui
from apps.quality.models import ValidationRun


class Command(BaseCommand):
    help = "Riesegue i controlli senza toccare le decisioni già prese"

    def add_arguments(self, parser):
        parser.add_argument("--solo-versioni", action="store_true", help="Solo le regole delle edizioni")
        parser.add_argument("--solo-portale", action="store_true", help="Solo l'intera base di dati e le reti")
        parser.add_argument("--pianificata", action="store_true", help="Registra l'esecuzione come pianificata")

    def handle(self, *args, **o):
        trigger = ValidationRun.Trigger.SCHEDULED if o["pianificata"] else ValidationRun.Trigger.REQUEST
        for run in esegui(trigger, versions=not o["solo_portale"], portal=not o["solo_versioni"]):
            target = f"versione {run.version_id}" if run.version_id else "portale"
            if run.error:
                self.stderr.write(f"{target}: errore – {run.error}")
                continue
            s = run.stats                              # ogni riga esce appena il suo controllo è finito
            self.stdout.write(f"{target}: {s['totale']} anomalie – {s['nuove']} nuove, "
                              f"{s['ancora_presenti']} ancora presenti, {s['non_piu_rilevate']} non più rilevate")
            self.stdout.flush()
