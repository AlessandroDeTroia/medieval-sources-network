"""Rielabora versioni già importate con i connettori attuali, senza perdere le decisioni (REQ-ARR-05).

    python manage.py rielabora_versione 4 3          # per numero di versione
    python manage.py rielabora_versione --fonte mm-ra04
    python manage.py rielabora_versione --tutte
    python manage.py rielabora_versione 4 --completa  # rifà anche i documenti in cui la lettura non cambia

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from django.core.management.base import BaseCommand, CommandError

from apps.sources.models import SourceVersion
from apps.sources.services import rielabora_versione


class Command(BaseCommand):
    help = "Rilegge gli originali conservati con i connettori attuali e rifà i documenti in cui la lettura è cambiata"

    def add_arguments(self, parser):
        parser.add_argument("versioni", nargs="*", type=int)
        parser.add_argument("--fonte", help="Tutte le versioni di questa fonte (slug)")
        parser.add_argument("--tutte", action="store_true", help="Tutte le versioni")
        parser.add_argument("--completa", action="store_true",
                            help="Rifà tutti i documenti, non solo quelli in cui la lettura è cambiata")

    def handle(self, *args, **o):
        qs = SourceVersion.objects.select_related("source").order_by("pk")
        if o["tutte"]:
            pass
        elif o["fonte"]:
            qs = qs.filter(source__slug=o["fonte"])
        elif o["versioni"]:
            qs = qs.filter(pk__in=o["versioni"])
        else:
            raise CommandError("indicare i numeri di versione, --fonte oppure --tutte")
        if not qs.exists():
            raise CommandError("nessuna versione corrispondente")
        for pk in list(qs.values_list("pk", flat=True)):         # una alla volta: ognuna porta diagnosi e metadati pesanti
            v = SourceVersion.objects.select_related("source").get(pk=pk)
            r = rielabora_versione(v, completa=o["completa"])
            p, d = r["prima"], r["dopo"]
            extra = f"; coreferenza riapplicata: {r['coreferenza']}" if r["coreferenza"] else ""
            lavoro = r["lavoro"]
            if lavoro["conservati"]:
                extra += "; decisioni conservate: " + ", ".join(f"{k} {n}" for k, n in lavoro["conservati"].items())
            if lavoro["non_ritrovati"]:
                extra += ("; NON RITROVATE nel testo nuovo: " + ", ".join(f"{k} {n}" for k, n in lavoro["non_ritrovati"].items())
                          + " (elenco nel pannello Django, «Decisioni non ritrovate»)")
            self.stdout.write(f"{v.source.slug} v{v.pk} ({r['connettore']}): documenti {p['documenti']} → {d['documenti']} "
                              f"({r['documenti_rifatti']} rifatti, {r['documenti_uguali']} uguali), "
                              f"menzioni {p['menzioni']} → {d['menzioni']}, entità {p['entita']} → {d['entita']}, "
                              f"esito «{v.outcome}»{extra}")
