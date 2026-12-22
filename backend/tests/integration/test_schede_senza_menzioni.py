"""Schede senza menzioni nelle fonti in uso, elenco leggero e cache propria delle schede (REQ-UI-38).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import threading

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.factoids.models import Factoid, Mention
from apps.networks import cache as cache_reti
from apps.networks.cache import CHIAVE_SCHEDE, generazione, memorizza
from apps.prosopography.models import Entity
from apps.sources.models import Source, SourceVersion
from apps.sources.services import import_version
from apps.sources.versioni import fissa, id_in_uso, versioni_in_uso
from tests.conftest import FIXTURES


@pytest.fixture
def v1(fonte):
    return import_version(fonte, FIXTURES / "textor_relazioni.xml")


def nomi(client, **p):
    return {e["label"] for e in client.get("/api/entita/", p).json()["results"]}


@pytest.mark.req("REQ-UI-38", "REQ-UI-24")
def test_le_schede_senza_menzioni_si_separano_e_si_contano(anonimo, v1):
    vuota = Entity.objects.create(kind="person", label="Solo nell'indice")
    assert vuota.label in nomi(anonimo)                                  # senza il filtro l'API dà tutte le schede
    con, senza = nomi(anonimo, menzioni="con"), nomi(anonimo, menzioni="senza")
    assert vuota.label in senza and not con & senza and con | senza == nomi(anonimo)
    f = anonimo.get("/api/entita/faccette/", {"menzioni": "con"}).json()
    assert f["menzioni"] == {"con": len(con), "senza": len(senza)}
    assert sum(f["tipi"].values()) == len(con)                           # gli altri conteggi seguono la scelta
    assert anonimo.get("/api/entita/faccette/", {"menzioni": "senza", "kind": "place"}).json()["menzioni"]["senza"] == 0


@pytest.mark.req("REQ-UI-38")
def test_da_dove_vengono_fonte_cancellata_e_versione_superata(anonimo, v1, fonte, fixture_path):
    def tutte(menzioni):                                                 # anche quelle che la versione nuova riconduce
        return nomi(anonimo, menzioni=menzioni, stato="tutte")
    prima = tutte("con")
    import_version(fonte, fixture_path)                                  # la versione nuova non cita più alcune schede
    superate = prima - tutte("con")
    assert superate and superate <= tutte("senza")
    fissa(fonte, v1, "prova")                                            # tornano da sé se la versione torna in uso
    assert tutte("con") == prima
    n = Entity.objects.count()
    Source.objects.get(pk=fonte.pk).delete()                             # cancellata senza passare da «Elimina»
    assert Entity.objects.count() == n                                   # le schede restano nella base
    assert tutte("con") == set() and prima <= tutte("senza")


@pytest.mark.req("REQ-UI-38", "REQ-UI-24")
def test_la_principale_conta_le_menzioni_delle_varianti(anonimo, v1, fonte):
    gervasio = Entity.objects.get(label="Gervasio de Matino")
    principale = Entity.objects.create(kind="person", label="Gervasio, la principale")
    gervasio.merged_into = principale
    gervasio.save()
    r = anonimo.get("/api/entita/", {"menzioni": "con", "kind": "person"}).json()["results"]
    assert r[0]["label"] == principale.label and r[0]["mention_count"] == 3
    assert anonimo.get(f"/api/entita/{principale.pk}/").json()["mention_count"] == 3
    assert principale.label in nomi(anonimo, fonte=fonte.pk)
    principale.merged_into = gervasio                                    # un cerchio non blocca il conto
    principale.save()
    assert anonimo.get("/api/entita/", {"stato": "ricondotta"}).json()["count"] == 2


@pytest.mark.req("REQ-UI-38", "REQ-UI-24")
def test_una_variante_senza_menzioni_resta_tra_le_ricondotte(anonimo, v1):
    Entity.objects.create(kind="person", label="Variante muta", merged_into=Entity.objects.get(label="Gervasio de Matino"))
    assert "Variante muta" in nomi(anonimo, stato="ricondotta", menzioni="con")
    assert "Variante muta" in nomi(anonimo, stato="ricondotta", menzioni="senza")
    assert anonimo.get("/api/entita/faccette/", {"menzioni": "con"}).json()["stati"]["ricondotta"] >= 1


@pytest.mark.req("REQ-UI-38", "REQ-NF-06")
def test_le_versioni_in_uso_senza_leggere_i_metadati(v1, fonte, fixture_path):
    v2 = import_version(fonte, fixture_path)
    with CaptureQueriesContext(connection) as q:
        assert id_in_uso() == [v.pk for v in versioni_in_uso()][:1] == [v2.pk]
    prima = q.captured_queries[0]["sql"]
    assert "diagnosis" not in prima and "indicators" not in prima and "confronto" not in prima
    fissa(fonte, v1, "prova")
    assert id_in_uso() == [v1.pk]
    SourceVersion.objects.filter(pk=v1.pk).update(outcome="rifiutato")
    fissa(fonte, None, "")
    assert id_in_uso() == [v2.pk]


@pytest.mark.req("REQ-UI-38", "REQ-NF-06")
def test_un_indice_solo_per_tutte_le_scelte(anonimo, v1):
    anonimo.get("/api/entita/")
    for p in ({"kind": "place"}, {"identificata": "no", "menzioni": "con"}, {"stato": "rivista"}, {"fonte": "x"}):
        with CaptureQueriesContext(connection) as q:
            assert anonimo.get("/api/entita/faccette/", p).status_code == 200
        assert not [x for x in q.captured_queries if "factoids_mention" in x["sql"]]    # niente nuovi conteggi


@pytest.mark.req("REQ-UI-38", "REQ-NF-06")
def test_una_relazione_non_fa_ricontare_le_schede(v1):
    m = Mention.objects.first()
    g, s = generazione(), generazione(CHIAVE_SCHEDE)
    Factoid.objects.create(kind="attributo", segment=m.segment, subject=m.entity, provenance="prov-edition", resp="x")
    assert generazione() > g and generazione(CHIAVE_SCHEDE) == s
    m.entity.save()
    assert generazione(CHIAVE_SCHEDE) > s


@pytest.mark.req("REQ-UI-38", "REQ-NF-06")
def test_due_richieste_insieme_fanno_un_calcolo_solo():
    volte, partito = [], threading.Event()

    def calcola():
        volte.append(1)
        partito.set()
        threading.Event().wait(0.2)
        return "esito"
    esiti = []
    primo = threading.Thread(target=lambda: esiti.append(memorizza("schede-prova", {}, calcola, una_volta=5)))
    primo.start()
    assert partito.wait(5)
    esiti.append(memorizza("schede-prova", {}, calcola, una_volta=5))
    primo.join()
    assert len(volte) == 1 and {e[0] for e in esiti} == {"esito"}
    # chi aspetta non resta appeso: se l'altra non finisce, calcola da sé
    cache_reti.cache.add(cache_reti.chiave("schede-altra", {}) + ":in-corso", 1, 60)
    assert memorizza("schede-altra", {}, lambda: "mio", una_volta=0.1) == ("mio", False)
