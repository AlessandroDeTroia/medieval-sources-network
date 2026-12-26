"""Che cosa può essersi perso nelle riletture fatte prima che le decisioni seguissero i passi (REQ-ARR-05).

    python manage.py controlla_riletture

Legge soltanto: la base è aperta in sola lettura. Fino al 23 dicembre 2026 ``rielabora_versione`` toglieva le relazioni
aggiunte dal Lettore, le correzioni di tipo, le note di revisione, le decisioni sulle date del testo, sulle concordanze e
sui nomi non marcati. Una riga cancellata non lascia il suo contenuto nella base: qui si elencano le tracce che restano e
il lavoro presente adesso, da confrontare con ciò che ci si ricorda o con una copia di sicurezza.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from collections import Counter

from django.core.management.base import BaseCommand
from django.db import connection, transaction
from django.db.models import Count, Max, Q
from django.utils import timezone

from apps.factoids.models import Factoid, Mention, Provenance, ReviewStatus
from apps.prosopography.models import Arricchimento
from apps.quality.models import Anomaly, ValidationRun
from apps.sources.models import Concordanza, DataNelTesto, SourceVersion, VoceTextor

ELENCO = 50


class Command(BaseCommand):
    help = "Tracce di decisioni perse nelle riletture passate, e lavoro presente adesso. Legge soltanto."

    def handle(self, *args, **o):
        with transaction.atomic():
            with connection.cursor() as c:
                c.execute("SAVEPOINT riletture")               # nei collaudi la transazione è già aperta: si torna indietro
                c.execute("SET LOCAL transaction_read_only = on")
            try:
                self._rapporto()
            finally:
                with connection.cursor() as c:
                    c.execute("ROLLBACK TO SAVEPOINT riletture")

    def _titolo(self, testo: str) -> None:
        self.stdout.write(f"\n== {testo}")

    def _elenco(self, righe: list[str], nessuna: str) -> None:
        for r in righe[:ELENCO]:
            self.stdout.write(f"  - {r}")
        if len(righe) > ELENCO:
            self.stdout.write(f"  … e altre {len(righe) - ELENCO}")
        if not righe:
            self.stdout.write(f"  {nessuna}")

    def _rapporto(self) -> None:
        riletture = dict(ValidationRun.objects.filter(trigger=ValidationRun.Trigger.REPROCESS, version__isnull=False)
                         .order_by().values_list("version").annotate(Max("started_at")))
        self._titolo("Versioni rilette")
        quando = [timezone.localtime(x) for x in riletture.values()]
        self.stdout.write(f"  {len(riletture)} su {SourceVersion.objects.count()}"
                          + (f", l'ultima il {max(quando):%d/%m/%Y alle %H:%M}" if quando else ""))
        self._tracce(riletture)
        self._presente()

    def _tracce(self, riletture: dict) -> None:
        self._titolo("Relazioni riviste che hanno perso nota e autore (lo stato c'è ancora)")
        senza = (Factoid.objects.exclude(status=ReviewStatus.UNREVIEWED).filter(decisa_da__isnull=True, decisa_il__isnull=True)
                 .select_related(None).values_list("pk", "status", "subject__label", "relation_type__label", "obj__label",
                                                   "segment__document__version__source__title", "segment__document__title"))
        self._elenco([f"{pk}: {s} – {t} – {o} ({st}), {fonte}, {doc}" for pk, st, s, t, o, fonte, doc in senza], "nessuna")

        self._titolo("Decisioni su anomalie di relazioni che non ci sono più")
        decise = {a.pk: a for a in Anomaly.objects.filter(target__startswith="fattoide-", decision_status=Anomaly.DecisionStatus.REVIEWED)}
        numeri = {a.pk: int(a.target.removeprefix("fattoide-")) for a in decise.values() if a.target.removeprefix("fattoide-").isdigit()}
        ci_sono = set(Factoid.objects.filter(pk__in=numeri.values()).values_list("pk", flat=True))
        self._elenco([f"{decise[a].code} «{decise[a].message}»: {decise[a].decision}, {decise[a].reason}"
                      for a, f in numeri.items() if f not in ci_sono], "nessuna")

        self._titolo("Cose già inviate a Textor che nella base non ci sono più")
        righe = []
        for origine, modello in (("menzione", Mention), ("marcatura", Mention), ("data", DataNelTesto)):
            voci = list(VoceTextor.objects.filter(origine=origine))
            vive = set(modello.objects.filter(pk__in=[v.origine_id for v in voci]).values_list("pk", flat=True))
            righe += [f"{origine} in {v.edizione}: {v.descrizione or v.voce}" for v in voci if v.origine_id not in vive]
        self._elenco(righe, "nessuna")

        self._titolo("Ricerche di nomi e date non marcati fatte prima dell'ultima rilettura")
        righe = []
        for a in Arricchimento.objects.filter(modulo="non-marcati", stato=Arricchimento.Stato.FINITO).order_by("pk"):
            e = a.esito or {}
            v = e.get("versione")
            if v not in riletture or a.finito_il is None or a.finito_il > riletture[v]:
                continue
            nomi = Mention.objects.filter(segment__document__version_id=v, resp__startswith="non-marcati ").count()
            date = DataNelTesto.objects.filter(segmento__document__version_id=v).count()
            trovati = (e.get("nomi") or {}).get("menzioni_inferite", 0), (e.get("date") or {}).get("date_proposte", 0)
            if nomi < trovati[0] or date < trovati[1]:
                righe.append(f"{e.get('fonte')} (versione {v}), {timezone.localtime(a.finito_il):%d/%m/%Y %H:%M}: trovati "
                             f"{trovati[0]} nomi e {trovati[1]} date, ora {nomi} e {date}; il modulo va rilanciato")
        self._elenco(righe, "nessuna da rifare")

        self._titolo("Menzioni riviste e proposte accettate che la rilettura non ha ritrovato")
        righe = []
        for v in SourceVersion.objects.filter(pk__in=riletture).select_related("source").only("meta", "source__title"):
            for r in (v.meta or {}).get("rielaborazioni", []):
                n, p = r.get("stati_non_ritrovati", 0), (r.get("proposte_citazioni") or {}).get("non_ritrovate") or []
                if n or p:
                    righe.append(f"{v.source.title} (versione {v.pk}), {r.get('quando')}: {n} menzioni, proposte {p or 'nessuna'}")
        self._elenco(righe, "nessuna")

        self._titolo("Righe cancellate e corrette da quando PostgreSQL tiene il conto")
        nomi = {m._meta.db_table: e for m, e in ((Factoid, "relazioni e partecipazioni"), (DataNelTesto, "date nel testo"),
                                                 (Concordanza, "concordanze"))}
        with connection.cursor() as c:
            c.execute("SELECT relname, n_tup_del, n_live_tup FROM pg_stat_user_tables WHERE relname = ANY(%s) ORDER BY relname",
                      [list(nomi)])
            for tabella, tolte, vive in c.fetchall():
                self.stdout.write(f"  - {nomi[tabella]}: {tolte} cancellate, circa {vive} presenti")
        self.stdout.write("  Il conto comprende le righe che i moduli rifanno da sé e le fonti eliminate: non è il numero di decisioni perse.")

    def _presente(self) -> None:
        self._titolo("Decisioni presenti adesso, per fonte")
        conti: dict[str, Counter] = {}
        S = ReviewStatus
        for nome, qs, campo in (
                ("relazioni aggiunte dal Lettore", Factoid.objects.filter(provenance=Provenance.INTERPRETATION), "segment__document"),
                ("relazioni corrette", Factoid.objects.filter(status=S.CORRECTED), "segment__document"),
                ("relazioni convalidate", Factoid.objects.filter(~Q(provenance=Provenance.INTERPRETATION), status=S.VALIDATED), "segment__document"),
                ("relazioni rifiutate", Factoid.objects.filter(status=S.REJECTED), "segment__document"),
                ("menzioni riviste", Mention.objects.exclude(status=S.UNREVIEWED), "segment__document"),
                ("date decise", DataNelTesto.objects.exclude(stato=DataNelTesto.Stato.PROPOSTA), "segmento__document"),
                ("concordanze decise", Concordanza.objects.exclude(stato=Concordanza.Stato.PROPOSTA), "documento_a")):
            for fonte, versione, n in qs.order_by().values_list(f"{campo}__version__source__title", f"{campo}__version").annotate(Count("pk")):
                conti.setdefault(f"{fonte} (versione {versione})", Counter())[nome] += n
        self._elenco([f"{f}: " + ", ".join(f"{k} {n}" for k, n in c.items()) for f, c in sorted(conti.items())], "nessuna")
