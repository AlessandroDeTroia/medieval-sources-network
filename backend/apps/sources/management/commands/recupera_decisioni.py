"""Recupera le decisioni rimaste indietro prima che seguissero il testo (REQ-ARR-05, ``apps.sources.recupero``).

    python manage.py recupera_decisioni              # prova: dice che cosa farebbe e non scrive nulla
    python manage.py recupera_decisioni --scrivi

La prova fa le stesse operazioni dentro una transazione e poi la annulla: ciò che elenca è ciò che accadrebbe. Si può
ripetere: ciò che c'è già non si raddoppia.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from collections import Counter

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.networks.cache import invalida
from apps.sources import recupero


class Command(BaseCommand):
    help = "Riporta sulla versione in uso le decisioni prese su versioni vecchie e ricostruisce le date già inviate a Textor"

    def add_arguments(self, parser):
        parser.add_argument("--scrivi", action="store_true", help="Scrive davvero; senza, è una prova")

    def handle(self, *args, **o):
        with transaction.atomic():
            # prima le versioni vecchie: una data che sta ancora lì torna intera, con chi l'ha decisa
            versioni, date = recupero.dalle_versioni_vecchie(), recupero.date_inviate()
            if not o["scrivi"]:
                transaction.set_rollback(True)
        invalida()                               # nessuna cache resti con ciò che la prova ha annullato
        self._rapporto(versioni, date)
        self.stdout.write("\nFatto." if o["scrivi"] else "\nProva: non è stato scritto nulla. Per farlo davvero: --scrivi")

    def _rapporto(self, versioni, date) -> None:
        self.stdout.write("== Decisioni prese su versioni più vecchie di quella in uso")
        for r in versioni:
            self.stdout.write(f"  {r.a.source.title}: dalla versione {r.da.pk} alla {r.a.pk}, {len(r.aggiunte)} riportate, "
                              f"{len(r.non_ritrovate)} non ritrovate")
            for x in r.aggiunte:
                self.stdout.write(f"    + {x}")
            for x in r.non_ritrovate:
                self.stdout.write(f"    ! non ritrovata: {x}")
        if not versioni:
            self.stdout.write("  nessuna da riportare")
        self.stdout.write("\n== Date già inviate a Textor che nella base non ci sono più")
        for d in date:
            self.stdout.write(f"  {'!' if d.motivo else '+'} {d.voce.edizione}, {d.voce.descrizione}: {d.esito} ({d.motivo or d.dove})")
        self.stdout.write("  " + (", ".join(f"{k}: {n}" for k, n in Counter(d.esito for d in date).items()) or "nessuna"))
