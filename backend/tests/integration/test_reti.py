"""Reti: parametri di costruzione, inferenze, tipi di nodo, esportazione."""
import csv
import io
import xml.etree.ElementTree as ET

import networkx as nx
import pytest

from apps.networks.models import NetworkRun, NetworkSpec
from apps.networks.services import EXPORT_FORMATS, compute, export_run, run_graph
from apps.networks.tasks import compute_network
from apps.sources.enrichment import apply_coreference_rule
from apps.sources.tasks import import_source_version


def rete(versione, **spec):
    return compute(NetworkSpec.objects.create(name=spec.pop("name", "r"), **spec), [versione.pk])


@pytest.mark.req("REQ-RET-01")
def test_unita_paragrafo_collega_almeno_quanto_la_frase(versione):
    frase = rete(versione, kinds=["person"])
    paragrafo = rete(versione, kinds=["person"], unit="paragraph")
    assert len(paragrafo.edges) >= len(frase.edges)
    assert paragrafo.params["unita"] == "paragraph"


@pytest.mark.req("REQ-RET-05", "REQ-RET-03")
def test_persone_e_luoghi_come_nodi(versione):
    r = rete(versione, kinds=["person", "place"])
    tipi = {n[3] for n in r.nodes}
    assert tipi == {"person", "place"}
    assert any(n[1] == "Lucera" for n in r.nodes)


@pytest.mark.req("REQ-RET-03", "REQ-ARR-03", "REQ-RET-07")
def test_inferenze_incluse_solo_su_richiesta(versione, tmp_path):
    import json
    regola = tmp_path / "r.json"
    regola.write_text(json.dumps({"module": "t", "version": "1", "pattern": r"\b(cum)\b", "target_key": "Manfredi di Svevia",
                                  "divisions": ["book 1"], "cert": "low", "provenance": "prov-inference"}))
    assert apply_coreference_rule(versione, regola) == 1
    senza = rete(versione, kinds=["person"])
    con = rete(versione, kinds=["person"], include_inferred=True)
    manfredi = lambda r: next(n for n in r.nodes if n[1] == "Manfredi di Svevia")
    assert manfredi(senza)[4] == 0 and manfredi(con)[4] == 1
    assert senza.sha256 != con.sha256


@pytest.mark.req("REQ-ARR-10")
def test_regola_su_entita_assente_segnala_errore(versione, tmp_path):
    import json
    regola = tmp_path / "r.json"
    regola.write_text(json.dumps({"module": "t", "version": "1", "pattern": "x", "target_key": "Nessuno",
                                  "divisions": [], "cert": "low", "provenance": "prov-inference"}))
    with pytest.raises(ValueError, match="Nessuno"):
        apply_coreference_rule(versione, regola)


@pytest.mark.req("REQ-ESP-01", "REQ-NF-01", "REQ-NF-12")
def test_esportazione_graphml_e_gexf_leggibili(versione):
    r = rete(versione, kinds=["person"])
    data, mime, name = export_run(r, "graphml")
    g = nx.read_graphml(io.BytesIO(data))
    assert g.number_of_nodes() == len(r.nodes) and g.number_of_edges() == len(r.edges)
    assert "De Troia" in g.graph["autore"] and mime == "application/graphml+xml"
    assert "Fulvio Delle Donne" in g.graph["crediti"] and "CESURA" in g.graph["crediti"]
    data, mime, name = export_run(r, "gexf")
    assert ET.fromstring(data).tag.endswith("gexf") and name.endswith(".gexf")


@pytest.mark.req("REQ-ESP-01")
def test_esportazione_csv_nodi_e_archi(versione):
    r = rete(versione, kinds=["person"])
    nodi = list(csv.DictReader(io.StringIO(export_run(r, "csv-nodi")[0].decode())))
    archi = list(csv.DictReader(io.StringIO(export_run(r, "csv-archi")[0].decode())))
    assert len(nodi) == len(r.nodes) and {"betweenness", "comunita"} <= set(nodi[0])
    assert len(archi) == len(r.edges) and int(archi[0]["peso"]) >= int(archi[-1]["peso"])
    with pytest.raises(ValueError, match="formato non previsto"):
        export_run(r, "pdf")
    assert set(EXPORT_FORMATS) == {"graphml", "gexf", "csv-nodi", "csv-archi"}


def test_rete_ricostruita_dal_risultato_salvato(versione):
    r = rete(versione, kinds=["person"])
    g = run_graph(r)
    assert sorted(g.nodes) == sorted(n[0] for n in r.nodes)


@pytest.mark.req("REQ-RET-06", "REQ-AGG-06")
def test_lavori_in_coda_importazione_e_calcolo(fonte, fixture_path):
    vid = import_source_version(fonte.pk, str(fixture_path))["versione"]
    spec = NetworkSpec.objects.create(name="coda", kinds=["person"])
    run = NetworkRun.objects.get(pk=compute_network(spec.pk, [vid]))
    assert run.params["versioni"] == {str(vid): run.versions.get().sha256}
    assert str(spec) == "coda"


def test_rete_vuota_senza_archi(versione):
    r = rete(versione, kinds=["group"])
    assert r.nodes == [] and r.edges == [] and r.measures == {}
