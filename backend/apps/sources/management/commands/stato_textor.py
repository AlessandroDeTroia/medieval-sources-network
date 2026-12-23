"""Legge da Textor lo stato delle proposte inviate (REQ-CON-13), come fa ogni notte il lavoro pianificato.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from django.core.management.base import BaseCommand, CommandError

from apps.sources import chiavi, textor_mostra, textor_proposte, verso_textor


class Command(BaseCommand):
    help = "Stato delle proposte inviate a Textor: esito di ogni voce; dopo una voce applicata, l'edizione si reimporta"

    def add_arguments(self, parser):
        parser.add_argument("--mostra", action="store_true",
                            help="Stampa com'è fatta la risposta di Textor, senza chiave né testi, e non registra nulla")

    def handle(self, **opzioni):
        if opzioni["mostra"]:
            textor_mostra.mostra(self.stdout.write)
            return
        try:
            e = verso_textor.leggi_stato()
        except textor_proposte.SenzaChiave as exc:
            raise CommandError(str(exc)) from exc
        except (OSError, RuntimeError, chiavi.ChiaveIllegibile) as exc:
            raise CommandError(f"Textor: {exc}") from exc
        self.stdout.write(f"Proposte lette: {e['letti']}; voci con un esito nuovo: {e['cambiate']} (applicate: "
                          f"{e['applicate']}); edizioni da reimportare: {', '.join(e['reimportate']) or 'nessuna'}; "
                          f"non trovate nella risposta: {e['non_trovati']}.")
