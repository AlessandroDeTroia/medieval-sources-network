"""Quanto cambiano centralità e comunità dopo una correzione d'identità decisa in revisione (REQ-VAL-22).

La rete «dopo» è quella di oggi. Quella «prima» non si conserva: si ricostruisce con la stessa sovrapposizione delle
decisioni personali (``apps.prosopography.vista``), annullando la sola correzione. Così le due reti differiscono solo per
lei, e non per ciò che è cambiato intanto. Le impostazioni sono quelle di partenza di Esplora: co-presenza nella frase
tra schede dello stesso tipo di quelle corrette, nelle fonti che le citano (al più :data:`FONTI`, le più ricche di loro
menzioni). Se le schede vengono anche da menzioni inferite, come nelle edizioni in cui i nomi li ha marcati un modulo, la
rete le comprende e lo dice: senza, le schede non ci sarebbero. Il confronto è in ``rfm.correzione``; il risultato sta nella cache delle esplorazioni.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from django.db.models import Count

from apps.factoids.models import Mention, Provenance
from apps.networks.cache import memorizza
from apps.networks.explore import parse, spec_for
from apps.networks.services import build_graph
from apps.prosopography.models import Entity
from apps.prosopography.vista import Vista
from apps.quality.models import Anomaly
from apps.sources.models import SourceVersion
from apps.sources.versioni import id_in_uso
from rfm import correzione
from rfm.errori import DatiNonValidi

FONTI = 5


def _operazioni(a: Anomaly) -> tuple[dict, list[int], list[int]]:
    """(che cosa annulla la correzione, schede prima, schede dopo)."""
    prove, comune = a.evidence or {}, Vista.comune()
    if a.decision == Anomaly.Decision.MERGE and (u := prove.get("unione")):
        p, v = comune.canonico(u["principale"]), u["variante"]
        if comune.canonico(v) != p:
            raise DatiNonValidi("l'unione è stata annullata: la rete è tornata quella di prima")
        ops = {"separa": [v], "unisci": [[x, v] for x in u.get("spostate", []) if comune.canonico(x) == p]}
        return ops, [p, v], [p]
    if a.decision == Anomaly.Decision.SPLIT and (d := prove.get("divisione")):
        p = comune.canonico(d["scheda"])
        nuove = [n["scheda"] for n in d["nuove"] if comune.canonico(n["scheda"]) != p]
        if not nuove:
            raise DatiNonValidi("le schede divise sono state riunite: la rete è tornata quella di prima")
        return {"unisci": [[n, p] for n in nuove]}, [p], [p, *dict.fromkeys(comune.canonico(n) for n in nuove)]
    raise DatiNonValidi("l'effetto sulla rete si misura dopo aver unito o diviso delle schede")


def effetto(a: Anomaly) -> dict:
    """Il confronto tra la rete senza e con la correzione decisa su questa anomalia."""
    ops, prima, dopo = _operazioni(a)
    chiave = {"operazioni": ops, "prima": prima, "dopo": dopo}
    return memorizza("effetto-correzione", chiave, lambda: _confronta(ops, prima, dopo), una_volta=60)[0]


def _confronta(ops: dict, prima: list[int], dopo: list[int]) -> dict:
    tutte = Vista.comune().alias({*prima, *dopo})
    menzioni = Mention.objects.filter(entity__in=tutte, segment__document__version__in=id_in_uso()).nelle_reti().order_by()
    per_versione = list(menzioni.values("segment__document__version").annotate(n=Count("pk"))
                        .order_by("-n", "segment__document__version").values_list("segment__document__version", flat=True))
    if not per_versione:
        raise DatiNonValidi("nessuna fonte in uso cita queste schede")
    versioni = list(SourceVersion.objects.filter(pk__in=per_versione[:FONTI]).select_related("source").order_by("source__title"))
    inferenze = menzioni.filter(provenance=Provenance.INFERENCE).exists()
    scelte = {"tipi": Entity.objects.values_list("kind", flat=True).get(pk=dopo[0]), "inferenze": inferenze}
    spec, di_prima = spec_for(parse(scelte)), spec_for(parse(scelte))
    di_prima.filters.update(Vista.da_operazioni(ops).filtri())
    return {"fonti": [{"id": v.source_id, "titolo": v.source.title} for v in versioni], "fonti_totali": len(per_versione),
            "inferenze": inferenze,
            **correzione.confronta(build_graph(di_prima, versioni), build_graph(spec, versioni), prima, dopo)}
