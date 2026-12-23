"""Le reti toccate dall'aggiornamento di una fonte (REQ-AGG-07).

Il confronto tra versioni dice che cosa cambia nel testo e nelle menzioni (REQ-VAL-16); qui si dice che cosa cambia nella
rete. Si costruisce la rete della fonte con le impostazioni di partenza di Esplora (persone, co-presenza nella frase)
sulla versione e su quella importata prima, e si confrontano nodi, legami e pesi. Le reti personali più toccate sono
quelle delle persone con più legami nuovi, persi o con un altro peso.

Si confrontano le due reti calcolate con le schede e le decisioni di oggi: le differenze vengono quindi solo dalla fonte,
non dalle revisioni fatte nel frattempo. Il risultato sta nella cache delle esplorazioni.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from collections import Counter

from apps.networks.cache import memorizza
from apps.networks.explore import parse, spec_for
from apps.networks.services import build_graph
from apps.sources.models import SourceVersion
from apps.sources.versioni import precedente

PERSONE = 5                                        # reti personali mostrate: le più toccate
TOLLERANZA = 1e-6                                  # sotto, due pesi sono uguali (somme di quote in virgola mobile)


def rete_cambiata(version: SourceVersion) -> dict | None:
    """Che cosa cambia nella rete della fonte rispetto alla versione precedente; ``None`` per la prima versione."""
    prima = precedente(version)
    if prima is None:
        return None
    chiave = {"versione": [version.pk, version.sha256], "precedente": [prima.pk, prima.sha256]}
    return memorizza("rete-cambiata", chiave, lambda: _confronta(prima, version), una_volta=60)[0]


def _confronta(prima: SourceVersion, dopo: SourceVersion) -> dict:
    spec = spec_for(parse({}))
    a, b = build_graph(spec, [prima]), build_graph(spec, [dopo])
    pesi_a, pesi_b = _pesi(a), _pesi(b)
    nuovi, persi = pesi_b.keys() - pesi_a.keys(), pesi_a.keys() - pesi_b.keys()
    cambiati = {k for k in pesi_a.keys() & pesi_b.keys() if abs(pesi_a[k] - pesi_b[k]) > TOLLERANZA}
    per_persona = {nome: Counter(n for coppia in gruppo for n in coppia)
                   for nome, gruppo in (("nuovi", nuovi), ("persi", persi), ("cambiati", cambiati))}
    tocchi = per_persona["nuovi"] + per_persona["persi"] + per_persona["cambiati"]
    etichette = {n: d["label"] for g in (a, b) for n, d in g.nodes(data=True)}
    ordine = sorted(tocchi, key=lambda n: (-tocchi[n], etichette[n], n))
    return {
        "precedente": prima.pk, "precedente_etichetta": prima.label or prima.sha256[:12],
        "persone": b.number_of_nodes(), "legami": b.number_of_edges(),
        "persone_nuove": len(set(b) - set(a)), "persone_perse": len(set(a) - set(b)),
        "legami_nuovi": len(nuovi), "legami_persi": len(persi), "legami_cambiati": len(cambiati),
        "reti_personali": len(tocchi),
        "piu_toccate": [{"id": n, "nome": etichette[n], "presente": n in b,
                         **{f"legami_{nome}": c[n] for nome, c in per_persona.items()}} for n in ordine[:PERSONE]],
    }


def _pesi(g) -> dict[tuple[int, int], float]:
    return {(min(a, b), max(a, b)): d["weight"] for a, b, d in g.edges(data=True)}
