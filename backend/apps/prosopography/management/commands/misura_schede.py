"""Quanto ci mette la sezione Schede su questo server, e perché (REQ-NF-20).

    python manage.py misura_schede

Legge soltanto: la base è aperta in sola lettura e i calcoli «da capo» usano una cache a parte, dentro il comando, così
quella del portale non cambia. Dice quanto è grande la base, com'è impostata, quanto costa ogni passo dell'elenco e se
qualcosa sta facendo rifare i conti mentre si misura.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
import time

from django.core.cache import cache, caches
from django.core.cache.backends.locmem import LocMemCache
from django.core.management.base import BaseCommand
from django.db import connection, transaction

from apps.networks.cache import CHIAVE_MENZIONI, CHIAVE_SCHEDE
from apps.notifications.models import Attivita
from apps.prosopography import schede
from apps.prosopography.models import Entity

IMPOSTAZIONI = ("shared_buffers", "work_mem", "effective_cache_size")
TABELLE = ("factoids_mention", "sources_segment", "sources_document", "prosopography_entity", "sources_sourceversion")
APERTURA = {"menzioni": "con"}


class Command(BaseCommand):
    help = "Misura i tempi della sezione Schede e lo stato della base. Legge soltanto."

    def add_arguments(self, parser):
        parser.add_argument("--attesa", type=float, default=10,
                            help="secondi in cui guardare se i conti vengono rifatti (predefinito: 10)")

    def handle(self, *args, **o):
        with transaction.atomic():
            with connection.cursor() as c:
                c.execute("SAVEPOINT misura")                  # nei collaudi la transazione è già aperta: si torna indietro
                c.execute("SET LOCAL transaction_read_only = on")
            try:
                self._base()
                self._tempi()
            finally:
                with connection.cursor() as c:
                    c.execute("ROLLBACK TO SAVEPOINT misura")
        self._movimento(o["attesa"])

    def _base(self):
        with connection.cursor() as c:
            self.stdout.write("Base")
            for t in TABELLE:
                c.execute("SELECT reltuples::bigint, pg_size_pretty(pg_total_relation_size(oid)) FROM pg_class "
                          "WHERE oid = to_regclass(%s)", [t])
                righe, peso = c.fetchone()
                self.stdout.write(f"  {t}: circa {righe} righe, {peso}")
            for i in IMPOSTAZIONI:
                c.execute("SELECT current_setting(%s)", [i])
                self.stdout.write(f"  {i} = {c.fetchone()[0]}")
            c.execute("SELECT round(100.0 * blks_hit / nullif(blks_hit + blks_read, 0), 1) FROM pg_stat_database "
                      "WHERE datname = current_database()")
            self.stdout.write(f"  letture trovate in memoria: {c.fetchone()[0]}%")
        lavori = Attivita.objects.filter(stato=Attivita.Stato.IN_CORSO).values_list("compito", flat=True)
        self.stdout.write(f"  lavori in corso: {', '.join(lavori) or 'nessuno'}")

    def _tempi(self):
        versioni = self._passo("versioni in uso", schede.id_versioni_in_uso)
        self.stdout.write(f"  versioni in uso: {len(versioni)}")
        self.stdout.write("Con la cache del portale com'è adesso")
        self._passi(versioni, scrive=False)
        portale = caches["default"]
        caches["default"] = LocMemCache("misura-schede", {})
        try:
            self.stdout.write("Da capo, a cache vuota")
            self._passo("contare le menzioni di ogni versione", lambda: schede.conti(versioni))
            self._passi(versioni)
            self.stdout.write("Di nuovo, tutto pronto")
            self._passi(versioni)
        finally:
            cache.clear()
            caches["default"] = portale

    def _passi(self, versioni, scrive=True):
        if not scrive:                                         # la cache del portale si legge e basta
            for nome, k in (("indice", "schede-indice"), ("riepiloghi", "schede-riepiloghi")):
                pronto = self._passo(f"leggere: {nome}", lambda k=k: cache.get(schede.chiave(k, {"versioni": versioni})))
                self.stdout.write(f"    {'pronto' if pronto is not None else 'NON pronto: lo calcola chi apre la pagina'}")
            return
        self._passo("indice", lambda: schede.indice(versioni))
        ids = self._passo("elenco di apertura", lambda: schede.elenco(APERTURA, versioni))
        self._passo("riassunti della prima pagina", lambda: schede.riassunti(ids[:schede.PER_PAGINA], versioni))
        self._passo("righe della prima pagina", lambda: list(
            Entity.objects.filter(pk__in=ids[:schede.PER_PAGINA]).prefetch_related("external_ids")))
        self._passo("conteggi dei filtri", lambda: schede.faccette(APERTURA))
        self._passo("filtro persone", lambda: schede.elenco({**APERTURA, "kind": "person"}, versioni))
        self._passo("ricerca «mar»", lambda: schede.elenco({**APERTURA, "q": "mar"}, versioni))

    def _passo(self, nome, fai):
        t = time.perf_counter()
        esito = fai()
        self.stdout.write(f"  {nome}: {(time.perf_counter() - t) * 1000:.0f} ms")
        return esito

    def _movimento(self, attesa: float):
        def leggi():
            return {k: cache.get(k) or 0 for k in (CHIAVE_SCHEDE, CHIAVE_MENZIONI)}
        prima = leggi()
        time.sleep(attesa)
        dopo = leggi()
        self.stdout.write(f"In {attesa:g} secondi: elenco rifatto {dopo[CHIAVE_SCHEDE] - prima[CHIAVE_SCHEDE]} volte, "
                          f"menzioni di tutte le versioni {dopo[CHIAVE_MENZIONI] - prima[CHIAVE_MENZIONI]} volte")
