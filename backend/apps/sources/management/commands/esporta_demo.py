"""Esporta l'archivio in file JSON per la versione dimostrativa in sola lettura.

La versione dimostrativa è l'interfaccia compilata in modalità statica: legge questi
file al posto dell'API, così può stare su un hosting statico (GitHub Pages, Zenodo).

Medieval Sources Network – opera di Alessandro De Troia
(alessandrodetroia@gmail.com, ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
import json
from collections import defaultdict
from pathlib import Path

from django.core.management.base import BaseCommand
from django.test import Client
from django.test.utils import override_settings

from apps.factoids.models import Mention
from apps.networks.models import NetworkRun
from apps.prosopography.models import Entity
from apps.sources.models import SourceVersion


class Command(BaseCommand):
    help = "Esporta i dati in JSON per la versione dimostrativa statica dell'interfaccia."

    def add_arguments(self, parser):
        parser.add_argument("cartella", help="Cartella di destinazione, es. ../frontend/public/demo")

    def handle(self, cartella, **opts):
        out = Path(cartella)
        out.mkdir(parents=True, exist_ok=True)
        with override_settings(ALLOWED_HOSTS=["*"]):
            client = Client()

            def fetch(url: str):
                resp = client.get(url)
                assert resp.status_code == 200, (url, resp.status_code)
                return resp.json()

            def dump(api_path: str, name: str):
                data = fetch(f"/api/{api_path}")
                if isinstance(data, dict) and "results" in data:      # elenco paginato: si uniscono le pagine
                    results, nxt = list(data["results"]), data["next"]
                    while nxt:
                        page = fetch(nxt.replace("http://testserver", ""))
                        results += page["results"]
                        nxt = page["next"]
                    data = results
                (out / name).write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
                return data

            for name in ("progetto", "corpora", "fonti", "versioni", "anomalie", "controlli", "specifiche-rete", "reti", "entita"):
                dump(f"{name}/", f"{name}.json")
            for pk in SourceVersion.objects.values_list("pk", flat=True):
                dump(f"versioni/{pk}/testo/", f"testo-{pk}.json")
            for pk in NetworkRun.objects.values_list("pk", flat=True):
                dump(f"reti/{pk}/", f"rete-{pk}.json")

        # menzioni per entità, comprese quelle delle entità ricondotte
        canonical = dict(Entity.objects.exclude(merged_into=None).values_list("pk", "merged_into"))
        by_entity = defaultdict(list)
        qs = (Mention.objects.select_related("segment__document__version__source")
              .order_by("segment__document", "segment__index"))
        for m in qs.iterator(chunk_size=5000):
            row = {"surface": m.surface, "provenance": m.provenance, "cert": m.cert,
                   "fonte": m.segment.document.version.source.title, "versione": m.segment.document.version_id,
                   "documento": m.segment.document_id, "testo": m.segment.text[:400]}
            by_entity[m.entity_id].append(row)
            if m.entity_id in canonical:
                by_entity[canonical[m.entity_id]].append(row)
        (out / "menzioni.json").write_text(json.dumps(by_entity, ensure_ascii=False, separators=(",", ":")),
                                           encoding="utf-8")
        files = sorted(p.name for p in out.glob("*.json"))
        self.stdout.write(f"Esportati {len(files)} file in {out}: {', '.join(files)}")
