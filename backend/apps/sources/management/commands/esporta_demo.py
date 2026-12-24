"""Esporta l'archivio in file JSON per la versione dimostrativa in sola lettura.

La versione dimostrativa è l'interfaccia compilata in modalità statica: legge questi
file al posto dell'API, così può stare su un hosting statico (GitHub Pages, Zenodo).

Medieval Sources Network – opera di Alessandro De Troia
(alessandrodetroia@gmail.com, ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
import json
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlencode

from django.core.management.base import BaseCommand
from django.test import Client
from django.test.utils import override_settings

from apps.factoids.models import Mention
from apps.networks.models import NetworkRun
from apps.prosopography import schede
from apps.prosopography.models import Entity
from apps.networks import explore as exploration
from apps.networks.services import fingerprint
from apps.sources.models import SourceVersion

DEFAULTS = {"tipi": "person", "unita": "sentence", "raggio": "1"}
UNIT_LABEL = {"sentence": "frase", "paragraph": "paragrafo", "document": "documento"}
PERSONS_PER_SCOPE = 8


def canonical(params: dict) -> dict[str, str]:
    """Come exploreParams nell'interfaccia: solo i valori diversi dai predefiniti, in ordine di chiave."""
    out = {k: str(v) for k, v in params.items() if v not in (None, "", False) and DEFAULTS.get(k) != str(v)}
    if "persona" not in out:
        out.pop("raggio", None)
    if out.get("inferenze"):
        out["inferenze"] = "1"
    return dict(sorted(out.items()))


def key_of(params: dict[str, str]) -> str:
    return "&".join(f"{k}={v}" for k, v in sorted(params.items()))


def fnv1a(text: str) -> str:
    """FNV-1a a 32 bit sui byte UTF-8, come fnv1a() in frontend/src/api.ts."""
    h = 0x811C9DC5
    for byte in text.encode("utf-8"):
        h = ((h ^ byte) * 0x01000193) & 0xFFFFFFFF
    return f"{h:08x}"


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
                    results, nxt = list(data["results"]), data.get("next")
                    while nxt:
                        page = fetch(nxt.replace("http://testserver", ""))
                        results += page["results"]
                        nxt = page["next"]
                    data = results
                (out / name).write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
                return data

            for name in ("progetto", "corpora", "fonti", "versioni", "anomalie", "controlli", "specifiche-rete", "reti"):
                dump(f"{name}/", f"{name}.json")
            # tutte le schede, comprese le ricondotte, in ordine di menzioni: l'interfaccia filtra e conta da sé
            dump("entita/?stato=tutte", "entita.json")
            # revisione (REQ-UI-34): tutte le edizioni in una volta, con riepilogo e gruppi; l'interfaccia filtra e pagina da sé
            (out / "revisione-edizioni.json").write_text(json.dumps(
                fetch("/api/versioni/revisione/?stato=tutte&per_pagina=tutte"), ensure_ascii=False, separators=(",", ":"),
                default=str), encoding="utf-8")
            dump("fonti/versioni-in-uso/", "versioni-in-uso.json")
            dump("fonti/panoramica/", "fonti-panoramica.json")         # elenco delle fonti per tutti (REQ-UI-27)
            dump("moduli/", "moduli.json")                            # moduli, opzioni e bibliografia (REQ-UI-30)
            self.texts(dump)
            for pk in NetworkRun.objects.values_list("pk", flat=True):
                dump(f"reti/{pk}/", f"rete-{pk}.json")
            self.explorations(out, fetch, dump)

        # menzioni per entità nelle versioni in uso, comprese quelle delle entità ricondotte (come entita/<id>/menzioni/)
        canonical = dict(Entity.objects.exclude(merged_into=None).values_list("pk", "merged_into"))
        by_entity = defaultdict(list)
        qs = (Mention.objects.filter(segment__document__version_id__in=schede.id_versioni_in_uso())
              .select_related("segment__document__version__source").order_by("segment__document", "segment__index"))
        for m in qs.iterator(chunk_size=5000):
            doc = m.segment.document
            row = {"surface": m.surface, "provenance": m.provenance, "cert": m.cert,
                   "fonte": doc.version.source.title, "fonte_id": doc.version.source_id, "versione": doc.version_id,
                   "documento": doc.pk, "titolo": doc.title,
                   "data": doc.date_not_before.isoformat() if doc.date_not_before else None, "testo": m.segment.text[:400]}
            by_entity[m.entity_id].append(row)
            if m.entity_id in canonical:
                by_entity[canonical[m.entity_id]].append(row)
        (out / "menzioni.json").write_text(json.dumps(by_entity, ensure_ascii=False, separators=(",", ":")),
                                           encoding="utf-8")
        # dati esterni (Wikidata) per scheda, comprese le schede ricondotte, come li dà entita/<id>/esterni/
        from apps.prosopography.models import DatoEsterno
        from config.api import DatoEsternoSerializer
        esterni = defaultdict(list)
        for d in DatoEsterno.objects.select_related("entita", "oggetto", "decisa_da").order_by("tipo", "anno_da", "pk"):
            row = DatoEsternoSerializer(d).data
            esterni[d.entita_id].append(row)
            if d.entita_id in canonical:
                esterni[canonical[d.entita_id]].append(row)
        (out / "esterni.json").write_text(json.dumps(esterni, ensure_ascii=False, separators=(",", ":"), default=str),
                                          encoding="utf-8")
        # profili delle schede (entita/<id>/profilo/), in 16 file per ultima cifra esadecimale dell'identificativo
        # e, per le persone, la linea del tempo (entita/<id>/linea/)
        from apps.prosopography.linea import linea_del_tempo
        profili, linee = defaultdict(dict), defaultdict(dict)
        for ent in Entity.objects.filter(merged_into=None).iterator(chunk_size=1000):
            profili[f"{ent.pk % 16:x}"][str(ent.pk)] = schede.profilo(ent)
            if ent.kind == Entity.Kind.PERSON:
                linee[f"{ent.pk % 16:x}"][str(ent.pk)] = linea_del_tempo(ent)
        for cartella, parti in (("profili", profili), ("linee", linee)):
            (out / cartella).mkdir(exist_ok=True)
            for k, v in parti.items():
                (out / cartella / f"{k}.json").write_text(json.dumps(v, ensure_ascii=False, separators=(",", ":")),
                                                          encoding="utf-8")
        files = sorted(p.name for p in out.glob("*.json"))
        n = len(list((out / "esplora").glob("*.json")))
        self.stdout.write(f"Esplorazioni precalcolate: {n}")
        self.stdout.write(f"Esportati {len(files)} file in {out}: {', '.join(files)}")

    # ------------------------------------------------------------------ testo, per pagine
    def texts(self, dump):
        """Indice e pagine del lettore per ogni versione: ``indice-<v>.json`` e ``testo-<v>-<pagina>.json``."""
        for pk in SourceVersion.objects.values_list("pk", flat=True):
            first = dump(f"versioni/{pk}/testo/", f"testo-{pk}-1.json")
            for page in range(2, first["pagine"] + 1):
                dump(f"versioni/{pk}/testo/?pagina={page}", f"testo-{pk}-{page}.json")
            dump(f"versioni/{pk}/indice/", f"indice-{pk}.json")
            dump(f"versioni/{pk}/statistiche/", f"statistiche-{pk}.json")      # qualità dell'edizione (REQ-VAL-G6)

    # ------------------------------------------------------------------ esplorazione precalcolata
    def explorations(self, out: Path, fetch, dump):
        """Una selezione di combinazioni di Esplora, perché la versione statica non ha il server che calcola.

        Per ogni ambito (tutto, ogni portale, ogni tipo di fonte, ogni edizione, ogni raccolta): le unità, con e
        senza inferenze, persone sole o con i luoghi; le reti ego delle persone più citate a 1 e 2 passi; i
        decenni e, se sono pochi, gli anni con documenti datati, anche con i luoghi (per collegare grafo e mappa). Ogni risposta sta sotto l'hash FNV-1a della chiave
        canonica dei parametri, in uno di 16 file scelto dalla prima cifra dell'hash.
        """
        folder = out / "esplora"
        folder.mkdir(exist_ok=True)
        for old in folder.glob("*.json"):
            old.unlink()
        options = dump("esplora/ambito/", "esplora-ambito.json")
        scopes = [({}, "tutto il portale")]
        scopes += [({"portale": p["nome"]}, p["nome"]) for p in options["portali"]]
        scopes += [({"tipo_fonte": t["valore"]}, f"fonti {t['nome'].lower()}") for t in options["tipi_fonte"]]
        scopes += [({"fonti": e["id"]}, e["titolo"]) for p in options["portali"] for e in p["edizioni"]]
        scopes += [({"raccolta": r["slug"]}, f"raccolta {r['nome']}") for r in options["raccolte"]]
        index: dict[str, str] = {}
        shards: dict[str, dict] = defaultdict(dict)
        computed: dict[tuple, dict] = {}   # 16 file, per prima cifra dell'hash: pochi file da ospitare

        def save(params: dict, label: str):
            params = canonical(params)
            key = key_of(params)
            if key in index:
                return None
            # ambiti diversi con le stesse edizioni (portale, tipo, edizione) danno la stessa rete: si calcola una volta
            scope = exploration.parse(params)
            editions = tuple(sorted(exploration.scope_sources(scope).values_list("pk", flat=True)))
            same = (editions, tuple(sorted((k, v) for k, v in params.items() if k not in exploration.SCOPE_KEYS)))
            if same in computed:
                base = computed[same]
                params_copy = {**base["params"], "filtri": {**base["params"]["filtri"],
                                                             "ambito": {k: scope[k] for k in exploration.SCOPE_KEYS if scope[k]}}}
                data = {**base, "params": params_copy, "ambito": {k: scope[k] for k in exploration.SCOPE_KEYS},
                        "sha256": fingerprint(params_copy, base["edges"])}
            else:
                data = computed[same] = fetch(f"/api/esplora/?{urlencode(params)}")
            h = fnv1a(key)
            shards[h[0]][h] = data
            index[key] = label
            return data

        for scope, name in scopes:
            for unit in ("sentence", "paragraph", "document"):
                for inferred in (False, True):
                    for kinds in ("person", "person,place"):
                        label = " · ".join([name, UNIT_LABEL[unit], "persone e luoghi" if "," in kinds else "persone",
                                            *(["con inferenze"] if inferred else [])])
                        save({**scope, "unita": unit, "inferenze": inferred, "tipi": kinds}, label)
            for inferred in (False, True):
                base = fetch(f"/api/esplora/?{urlencode(canonical({**scope, 'inferenze': inferred}))}")
                extra = " · con inferenze" if inferred else ""
                top = sorted(base["disponibili"]["persone"], key=lambda p: -p["menzioni"])[:PERSONS_PER_SCOPE]
                for person in top:
                    for radius in (1, 2):
                        save({**scope, "inferenze": inferred, "persona": person["id"], "raggio": radius},
                             f"{name} · rete ego di {person['label']} ({radius} {'passo' if radius == 1 else 'passi'}){extra}")
                linea = base["disponibili"]["linea_del_tempo"]
                decades = sorted({y["anno"] // 10 * 10 for y in linea if y["documenti"]})
                # con i luoghi anche per periodo: servono a collegare grafo e mappa quando si sceglie un periodo
                for kinds, nodi in (("person", ""), ("person,place", " · persone e luoghi")):
                    for d in decades:
                        save({**scope, "inferenze": inferred, "dal": d, "al": d + 9, "tipi": kinds},
                             f"{name} · {d}–{d + 9}{nodi}{extra}")
                    years = sorted({y["anno"] for y in linea if y["documenti"]})
                    if len(years) <= 30:             # il clic su un anno della linea del tempo
                        for y in years:
                            save({**scope, "inferenze": inferred, "dal": y, "al": y, "tipi": kinds}, f"{name} · {y}{nodi}{extra}")
                # con le date ereditate (REQ-ANA-26): per decennio e, se sono pochi, per anno, solo persone, per
                # l'intero portale e per ogni edizione: bastano a vedere che cosa cambia
                if "portale" in scope or "tipo_fonte" in scope or "raccolta" in scope:
                    continue
                eredi_anni = sorted({y["anno"] for y in linea if y.get("ereditati")} | {y["anno"] for y in linea if y["documenti"]})
                for d in sorted({y // 10 * 10 for y in eredi_anni}):
                    save({**scope, "inferenze": inferred, "dal": d, "al": d + 9, "date": "ereditate"},
                         f"{name} · {d}–{d + 9} · con date ereditate{extra}")
                # per anno: tutti, se sono pochi; altrimenti gli anni con date proprie, quelli che si cliccano
                anni_propri = sorted({y["anno"] for y in linea if y["documenti"]})
                anni = eredi_anni if len(eredi_anni) <= 30 else anni_propri if len(anni_propri) <= 30 else []
                for y in anni:
                    save({**scope, "inferenze": inferred, "dal": y, "al": y, "date": "ereditate"},
                         f"{name} · {y} · con date ereditate{extra}")
        for first, items in shards.items():
            (folder / f"{first}.json").write_text(json.dumps(items, ensure_ascii=False, separators=(",", ":")),
                                                 encoding="utf-8")
        (out / "esplora-indice.json").write_text(
            json.dumps([{"k": k, "l": v} for k, v in index.items()], ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8")
