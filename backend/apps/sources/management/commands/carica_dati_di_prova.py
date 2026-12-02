"""Carica i dati di prova in un'installazione nuova: python manage.py carica_dati_di_prova [--senza-reti].

Sono le edizioni sintetiche dei test (testo inventato, identificativi fittizi), una per connettore: servono a
provare un'installazione appena avviata senza scaricare fonti reali. Il comando si può ripetere: le versioni
già importate si riconoscono dall'impronta del contenuto e non si duplicano. Le fonti hanno lo slug «prova-…»
e il titolo che comincia con «[prova]», così si riconoscono e si possono cancellare dall'amministrazione.

Medieval Sources Network – opera di Alessandro De Troia (alessandrodetroia@gmail.com, ORCID 0009-0004-0661-6516).
"""
import os
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.core.management.base import BaseCommand

from apps.networks.models import NetworkSpec
from apps.networks.services import compute
from apps.sources.models import Corpus, Source
from apps.sources.services import import_version
from rfm.connectors.mezzogiorno import ENV_AUTHORITY

FIXTURES = Path(settings.BASE_DIR) / "tests" / "fixtures"

# slug, titolo, portale, connettore, tipo, file (relativo a FIXTURES)
PROVE = [
    ("prova-textor", "[prova] Cronaca sintetica (Textor)", "Textor", "textor", Source.Kind.NARRATIVA,
     "textor_minimo.xml"),
    ("prova-mezzogiorno", "[prova] Documenti sintetici (Mezzogiorno medievale)", "Mezzogiorno medievale",
     "mezzogiorno-medievale", Source.Kind.DOCUMENTARIA, "mezzogiorno/ed01"),
]


class Command(BaseCommand):
    help = "Importa le edizioni sintetiche di prova (una per connettore) e ne calcola una rete di persone"

    def add_arguments(self, parser):
        parser.add_argument("--senza-reti", action="store_true", help="Solo importazione, senza calcolare reti")

    def handle(self, *args, **o):
        corpus, _ = Corpus.objects.get_or_create(slug="prova", defaults={"name": "[prova] Dati di prova"})
        versions = []
        for slug, title, portal, connector, kind, rel in PROVE:
            source, _ = Source.objects.get_or_create(slug=slug, defaults={
                "title": title, "portal": portal, "connector": connector, "kind": kind})
            source.corpora.add(corpus)
            # gli authority file sono quelli sintetici delle prove, non quelli di un portale scaricato
            with mock.patch.dict(os.environ, {ENV_AUTHORITY: str(FIXTURES / "mezzogiorno")}):
                v = import_version(source, FIXTURES / rel)
            versions.append(v)
            self.stdout.write(f"{title}: versione {v.pk}, {v.documents.count()} documenti, esito «{v.outcome}»")
        if not o["senza_reti"]:
            spec, _ = NetworkSpec.objects.get_or_create(name="[prova] Persone", defaults={"kinds": ["person"]})
            run = compute(spec, [v.pk for v in versions])
            self.stdout.write(f"Rete {run.pk}: {run.stats.get('nodi', 0)} nodi, {run.stats.get('archi', 0)} archi")
        self.stdout.write(self.style.SUCCESS("Dati di prova caricati."))
