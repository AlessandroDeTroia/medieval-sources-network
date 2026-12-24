"""Scaricare la rete disegnata in Esplora: solo con un account, e solo ciò che si vede (REQ-ESP-01).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import csv
import io

import networkx as nx
import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from apps.networks import livelli
from apps.networks.models import NetworkSpec
from apps.networks.services import compute
from tests.integration.test_livelli_esplora import base, esplora  # noqa: F401 - «base» è una fixture

URL = "/api/esplora/esporta/"
CON_LIVELLI = {"inferenze": "1", "livelli": "parentela", "pesi": "copresenza:0.5,parentela:3"}


def esporta(client, formato="csv-archi", **corpo):
    return client.post(URL, {"formato": formato, **corpo}, format="json")


def righe(r) -> list[dict]:
    assert r.status_code == 200, r.content
    return list(csv.DictReader(io.StringIO(r.content.decode())))


@pytest.mark.req("REQ-ESP-01", "REQ-NF-04")
def test_senza_account_non_si_scarica_nessun_formato(versione, anonimo, settings):
    for formato in ("graphml", "gexf", "csv-nodi", "csv-archi", "graphml-livelli", "csv-livelli", "muxviz", "multinet"):
        assert esporta(anonimo, formato).status_code == 403, formato
    # con il portale riservato, anche se Esplora è aperta a tutti
    settings.ACCESSO_RISERVATO, settings.SEZIONI_PUBBLICHE = True, ["esplora"]
    visitatore = Client(HTTP_HOST="localhost")
    assert visitatore.get("/api/esplora/").status_code == 200
    assert visitatore.post(URL, {"formato": "csv-archi"}, content_type="application/json").status_code == 401


@pytest.mark.req("REQ-ESP-01", "REQ-NF-04")
def test_l_esportazione_vuole_il_token_csrf(versione):
    get_user_model().objects.create_user("tester", password="parola-lunga-di-prova")
    c = Client(HTTP_HOST="localhost", enforce_csrf_checks=True)
    c.login(username="tester", password="parola-lunga-di-prova")
    assert c.post(URL, {"formato": "csv-archi"}, content_type="application/json").status_code == 403


@pytest.mark.req("REQ-ESP-01")
def test_si_scarica_la_stessa_rete_che_si_vede(versione, anonimo, client_studioso):
    vista = esplora(anonimo)
    r = esporta(client_studioso, "graphml", impronta=vista["sha256"], parametri={})
    assert r["Content-Disposition"] == f'attachment; filename="msn-{vista["sha256"][:12]}-graphml.graphml"'
    g = nx.read_graphml(io.BytesIO(r.content), node_type=int)
    assert {frozenset(e) for e in g.edges} == {frozenset(e[:2]) for e in vista["edges"]}
    assert g.graph["impronta"] == vista["sha256"] and "disegno" not in g.graph

    a, b, _ = vista["edges"][0]
    nodi = righe(esporta(client_studioso, "csv-nodi", nodi=[a, b], ponte={str(a): 0.25}))
    per = {int(n["id"]): n for n in nodi}
    assert set(per) == {a, b} and float(per[a]["ponte"]) == 0.25 and float(per[b]["ponte"]) == 0
    assert float(per[a]["forza"]) == vista["measures"][str(a)]["forza"]        # misure della rete intera
    assert {n["ponte"] for n in righe(esporta(client_studioso, "csv-nodi", ponte={}))} == {"0.0"}    # nessun ponte: la colonna resta
    assert [{int(x["sorgente"]), int(x["destinazione"])} for x in righe(esporta(client_studioso, nodi=[a, b]))] == [{a, b}]
    assert righe(esporta(client_studioso, peso_minimo=1000)) == []
    parte = nx.read_graphml(io.BytesIO(esporta(client_studioso, "graphml", nodi=[a, b]).content))
    assert parte.graph["disegno"].startswith(f"2 nodi su {len(vista['nodes'])} e 1 legami su")


@pytest.mark.req("REQ-ESP-01")
def test_richieste_errate_e_dati_cambiati(versione, client_studioso):
    r = esporta(client_studioso, impronta="0" * 64)
    assert r.status_code == 409 and "ricaricare" in r.json()["errore"]
    for errato in ({"formato": "xls"}, {"nodi": [999999]}, {"nodi": "tutti"}, {"peso_minimo": "molto"},
                   {"peso_minimo": "nan"}, {"ponte": [1]}, {"parametri": "x"}, {"rete": 999999}, {"rete": "x"},
                   {"parametri": {"livelli": "astrologico"}}, {"formato": "muxviz"}):
        assert esporta(client_studioso, **errato).status_code == 400, errato
    assert client_studioso.post(URL, [1], format="json").status_code == 400


@pytest.mark.req("REQ-ESP-01", "REQ-RET-02")
def test_ogni_livello_ha_il_suo_peso(base, anonimo, client_studioso, monkeypatch):  # noqa: F811
    vista = esplora(anonimo, **CON_LIVELLI)
    r = righe(esporta(client_studioso, "csv-livelli", parametri=CON_LIVELLI, impronta=vista["sha256"]))
    assert {x["livello"] for x in r} == {"parentela", "copresenza"}
    assert [x["tipi"] for x in r if x["livello"] == "parentela"] == ["fratello-di"]
    # il peso di ogni livello è quello di prima dei coefficienti, e la loro somma pesata ridà la rete aggregata
    somma: dict = {}
    for x in r:
        k = frozenset((int(x["sorgente"]), int(x["destinazione"])))
        somma[k] = somma.get(k, 0) + float(x["peso"]) * {"copresenza": 0.5, "parentela": 3}[x["livello"]]
    assert somma == {frozenset(e[:2]): e[2] for e in vista["edges"]}
    solo_testo = {frozenset(e[:2]): e[2] for e in esplora(anonimo, inferenze=1)["edges"]}
    assert {frozenset((int(x["sorgente"]), int(x["destinazione"]))): float(x["peso"])
            for x in r if x["livello"] == "copresenza"} == solo_testo
    for formato in ("graphml-livelli", "muxviz", "multinet", "graphml", "gexf"):
        assert esporta(client_studioso, formato, parametri=CON_LIVELLI).status_code == 200, formato

    from django.core.cache import cache
    cache.clear()
    monkeypatch.setattr(livelli, "ELENCO_ARCHI", 0)              # legami non tutti descritti: meglio nessun file che uno a metà
    r = esporta(client_studioso, "multinet", parametri=CON_LIVELLI)
    assert r.status_code == 400 and "meno fonti" in r.json()["errore"]
    cache.clear()


@pytest.mark.req("REQ-ESP-01", "REQ-RET-06")
def test_rete_salvata_con_i_filtri_della_vista(versione, client_studioso):
    run = compute(NetworkSpec.objects.create(name="Persone", kinds=["person"]), [versione.pk])
    a, b, _ = run.edges[0]
    assert len(righe(esporta(client_studioso, rete=run.pk, impronta=run.sha256))) == len(run.edges)
    assert len(righe(esporta(client_studioso, "csv-nodi", rete=run.pk, nodi=[a, b]))) == 2
    assert esporta(client_studioso, "multinet", rete=run.pk).status_code == 400
