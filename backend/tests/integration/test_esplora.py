"""Esplorazione: ambito, filtri dipendenti e calcolo al volo (REQ-ANA-09, 10, 11; REQ-ANA-05, 06).

Il codice diplomatico di prova ha quattro atti: due datati 1266, uno a cavallo 1269-1270 e uno senza
data; una cronaca di Textor ha un capitolo senza data. Le persone si incontrano negli atti in modo noto,
così si possono controllare pesi aoristici, esclusioni e rete ego.
"""
from datetime import date

import pytest

from apps.factoids.models import Mention, Provenance
from apps.networks import explore as exploration
from apps.networks.models import NetworkRun
from apps.prosopography.models import Entity
from apps.sources.models import Corpus, Document, Segment, Source, SourceVersion

pytestmark = pytest.mark.django_db


@pytest.fixture
def codice(db):
    corpus = Corpus.objects.create(slug="capitanata", name="Capitanata")
    cdb = Source.objects.create(slug="cdb-prova", title="Codice diplomatico di prova", portal="Mezzogiorno medievale",
                                connector="mezzogiorno", kind=Source.Kind.DOCUMENTARIA)
    cdb.corpora.add(corpus)
    cronaca = Source.objects.create(slug="cronaca-prova", title="Cronaca di prova", portal="Textor",
                                    connector="textor", kind=Source.Kind.NARRATIVA)
    v_old = SourceVersion.objects.create(source=cdb, sha256="0" * 64, file_path="x", label="vecchia")
    v = SourceVersion.objects.create(source=cdb, sha256="a" * 64, file_path="x", label="nuova")
    vc = SourceVersion.objects.create(source=cronaca, sha256="b" * 64, file_path="y")
    p = {n: Entity.objects.create(kind="person", label=n) for n in ("Carlo", "Roberto", "Guido", "Pietro", "Ugo")}
    lucera = Entity.objects.create(kind="place", label="Lucera", latitude=41.5, longitude=15.33)
    foggia = Entity.objects.create(kind="place", label="Foggia")                      # senza coordinate
    atti = [("a1", date(1266, 3, 1), date(1266, 3, 31), ["Carlo", "Roberto", lucera]),
            ("a2", date(1266, 6, 1), date(1266, 6, 30), ["Carlo", "Guido", foggia]),
            ("a3", date(1269, 1, 1), date(1270, 12, 31), ["Roberto", "Guido", "Pietro", lucera]),
            ("a4", None, None, ["Pietro", "Ugo"])]

    def documento(version, xml_id, nb, na, members, prov=Provenance.EDITION):
        d = Document.objects.create(version=version, xml_id=xml_id, date_not_before=nb, date_not_after=na)
        s = Segment.objects.create(document=d, index=0, text="…")
        for m in members:
            e = m if isinstance(m, Entity) else p[m]
            Mention.objects.create(segment=s, entity=e, start=0, end=1, surface=e.label, provenance=prov, resp="prova")
        return d

    for xml_id, nb, na, members in atti:
        documento(v, xml_id, nb, na, members)
    documento(v_old, "vecchio", date(1200, 1, 1), date(1200, 1, 1), ["Ugo", "Guido"])
    documento(vc, "cap1", None, None, ["Carlo", "Ugo"])
    documento(vc, "cap2", None, None, ["Roberto", "Ugo"], prov=Provenance.INFERENCE)
    return {"cdb": cdb, "cronaca": cronaca, "v": v, "v_old": v_old, "vc": vc, "p": p, "lucera": lucera}


def esplora(**q):
    return exploration.explore({k: str(v) for k, v in q.items()})


def archi(result, p):
    names = {pid.pk: n for n, pid in p.items()}
    return {(names[a], names[b]): w for a, b, w in result["edges"]}


# ------------------------------------------------------------------ ambito (REQ-ANA-09)
@pytest.mark.req("REQ-ANA-09")
def test_opzioni_di_ambito(codice):
    opts = exploration.scope_options()
    assert [x["nome"] for x in opts["portali"]] == ["Mezzogiorno medievale", "Textor"]
    assert {x["valore"] for x in opts["tipi_fonte"]} == {"documentaria", "narrativa"}
    assert opts["raccolte"] == [{"slug": "capitanata", "nome": "Capitanata", "edizioni": 1}]


@pytest.mark.req("REQ-ANA-09")
def test_si_usa_l_ultima_versione_di_ogni_edizione(codice):
    r = esplora(fonti=codice["cdb"].pk, unita="document")
    assert [e["versione"] for e in r["disponibili"]["edizioni"]] == [codice["v"].pk]
    assert r["disponibili"]["anni"] == {"min": 1266, "max": 1270}     # l'atto del 1200 è della versione vecchia


@pytest.mark.req("REQ-ANA-09")
@pytest.mark.parametrize("ambito,fonti", [
    ({"portale": "Textor"}, {"cronaca"}),
    ({"portale": "Mezzogiorno medievale"}, {"cdb"}),
    ({"tipo_fonte": "documentaria"}, {"cdb"}),
    ({"tipo_fonte": "narrativa"}, {"cronaca"}),
    ({"raccolta": "capitanata"}, {"cdb"}),
    ({}, {"cdb", "cronaca"}),
])
def test_ambito_per_portale_tipo_raccolta_o_intero_portale(codice, ambito, fonti):
    r = esplora(**ambito)
    assert {e["id"] for e in r["disponibili"]["edizioni"]} == {codice[f].pk for f in fonti}


@pytest.mark.req("REQ-ANA-09")
def test_ambito_vuoto_e_parametri_errati(codice):
    with pytest.raises(exploration.ScopeError):
        esplora(portale="Regesta Imperii")
    for bad in ({"unita": "capitolo"}, {"tipo_fonte": "giuridica"}, {"fonti": "uno"}, {"dal": "MCCLX"},
                {"persona": "Carlo"}):
        with pytest.raises(exploration.ScopeError):
            esplora(**bad)


# ------------------------------------------------------------------ filtri (REQ-ANA-10, REQ-ANA-05)
@pytest.mark.req("REQ-ANA-10")
def test_filtri_disponibili_dipendono_dall_ambito(codice):
    cdb = esplora(fonti=codice["cdb"].pk, unita="document")["disponibili"]
    cron = esplora(portale="Textor")["disponibili"]
    assert {x["label"] for x in cdb["persone"]} == {"Carlo", "Roberto", "Guido", "Pietro", "Ugo"}
    assert {x["label"] for x in cron["persone"]} == {"Carlo", "Ugo"}      # l'inferenza resta fuori
    assert cron["anni"] is None and cron["documenti"]["non_datati"] == 2
    assert cron["menzioni"] == {"totali": 4, "inferite": 2}
    assert esplora(portale="Textor", inferenze=1)["disponibili"]["menzioni"]["inferite"] == 2
    assert {x["label"] for x in esplora(portale="Textor", inferenze=1)["disponibili"]["persone"]} == {"Carlo", "Roberto", "Ugo"}


@pytest.mark.req("REQ-ANA-05", "REQ-ANA-10")
def test_linea_del_tempo_aoristica(codice):
    serie = esplora(fonti=codice["cdb"].pk)["disponibili"]["linea_del_tempo"]
    per_anno = {x["anno"]: x["documenti"] for x in serie}
    assert per_anno[1266] == 2
    assert per_anno[1269] == pytest.approx(0.5, abs=0.01) and per_anno[1270] == pytest.approx(0.5, abs=0.01)
    assert sum(per_anno.values()) == pytest.approx(3)                     # l'atto senza data non si spalma


@pytest.mark.req("REQ-ANA-05", "REQ-ANA-10")
def test_periodo_pesa_gli_atti_ed_esclude_e_conta_gli_altri(codice):  # peso: REQ-RET-04
    r = esplora(fonti=codice["cdb"].pk, unita="document", dal=1270, al=1270)
    a = archi(r, codice["p"])
    assert set(a) == {("Roberto", "Guido"), ("Roberto", "Pietro"), ("Guido", "Pietro")}
    assert all(w == pytest.approx(0.5, abs=0.01) for w in a.values())   # metà della datazione cade nel 1270
    assert r["esclusi"] == {"documenti_non_datati": 1, "documenti_fuori_periodo": 2, "periodo": True}


@pytest.mark.req("REQ-ANA-05", "REQ-ANA-10")
def test_periodo_somma_i_pesi_degli_atti(codice):
    r = esplora(fonti=codice["cdb"].pk, unita="document", dal=1266, al=1270)
    a = archi(r, codice["p"])
    assert a[("Carlo", "Roberto")] == 1 and a[("Roberto", "Guido")] == 1
    assert ("Pietro", "Ugo") not in a                                    # atto senza data escluso
    tutto = archi(esplora(fonti=codice["cdb"].pk, unita="document"), codice["p"])
    assert tutto[("Pietro", "Ugo")] == 1 and esplora(fonti=codice["cdb"].pk)["esclusi"]["periodo"] is False


@pytest.mark.req("REQ-ANA-06", "REQ-ANA-10")
def test_persona_restringe_alla_rete_ego(codice):
    carlo = codice["p"]["Carlo"].pk
    r = esplora(fonti=codice["cdb"].pk, unita="document", persona=carlo)
    assert {n[1] for n in r["nodes"]} == {"Carlo", "Roberto", "Guido"}
    assert ("Roberto", "Guido") in archi(r, codice["p"])                 # legame tra alter
    assert r["persona"] == {"id": carlo, "label": "Carlo", "nella_rete": True}
    due = esplora(fonti=codice["cdb"].pk, unita="document", persona=carlo, raggio=2)
    assert {n[1] for n in due["nodes"]} == {"Carlo", "Roberto", "Guido", "Pietro"}


@pytest.mark.req("REQ-ANA-06", "REQ-ANA-10")
def test_piu_persone_unione_delle_reti_ego(codice):
    p = codice["p"]
    carlo, ugo = p["Carlo"].pk, p["Ugo"].pk
    r = esplora(fonti=codice["cdb"].pk, unita="document", persona=f"{ugo},{carlo}")
    assert {n[1] for n in r["nodes"]} == {"Carlo", "Roberto", "Guido", "Pietro", "Ugo"}
    assert ("Guido", "Pietro") in archi(r, p)                           # i legami tra le due cerchie restano
    assert [x["label"] for x in r["persone"]] == ["Carlo", "Ugo"] and r["persona"]["label"] == "Carlo"
    assert r["filtri"]["persone"] == sorted([carlo, ugo])
    # la cronologia somma le persone; i luoghi sono quelli citati con almeno una di esse
    solo = {x["anno"]: x["menzioni"] for x in esplora(fonti=codice["cdb"].pk, persona=carlo)["persona_nel_tempo"]}
    insieme = {x["anno"]: x["menzioni"] for x in r["persona_nel_tempo"]}
    assert insieme == solo                                               # Ugo solo nell'atto senza data
    con_luoghi = esplora(fonti=codice["cdb"].pk, unita="document", tipi="person,place", persona=f"{carlo},{ugo}")
    assert [x["label"] for x in con_luoghi["luoghi"]] == ["Lucera"]
    # una sola persona resta un numero nei filtri: le reti salvate prima hanno la stessa impronta
    assert exploration.spec_for(exploration.parse({"persona": str(carlo)})).filters["persona"] == carlo
    assert exploration.spec_for(exploration.parse({"persona": f"{ugo},{carlo}"})).filters["persona"] == sorted([carlo, ugo])
    with pytest.raises(exploration.ScopeError, match="al massimo 20"):
        exploration.parse({"persona": ",".join(str(i) for i in range(1, 30))})
    with pytest.raises(exploration.ScopeError):
        exploration.parse({"persona": "Carlo"})


@pytest.mark.req("REQ-ANA-10")
def test_cerca_le_persone_per_nome_nell_ambito(codice, anonimo):
    p = codice["p"]
    assert exploration.search_persons({"q": "o"}) == []                   # almeno due lettere
    trovate = exploration.search_persons({"q": "ROB", "fonti": str(codice["cdb"].pk)})
    assert [x["label"] for x in trovate] == ["Roberto"]
    assert trovate[0]["menzioni"] == 2
    # più risultati: i più citati prima, a parità in ordine alfabetico
    assert [x["label"] for x in exploration.search_persons({"q": "ro", "fonti": str(codice["cdb"].pk)})] == ["Pietro", "Roberto"]
    # inferenze escluse se non richieste; varianti ricondotte trovate con il nome canonico
    assert exploration.search_persons({"q": "ugo", "fonti": str(codice["cronaca"].pk)})[0]["menzioni"] == 1
    assert exploration.search_persons({"q": "ugo", "fonti": str(codice["cronaca"].pk), "inferenze": "1"})[0]["menzioni"] == 2
    assert exploration.search_persons({"q": "rob", "fonti": str(codice["cronaca"].pk)}) == []
    assert exploration.search_persons({"q": "rob", "fonti": str(codice["cronaca"].pk), "inferenze": "1"})[0]["label"] == "Roberto"
    p["Ugo"].merged_into = p["Pietro"]
    p["Ugo"].save()
    assert exploration.search_persons({"q": "ugo", "fonti": str(codice["cdb"].pk)}) == [{"id": p["Pietro"].pk, "label": "Pietro", "menzioni": 3}]
    p["Guido"].attrs = {"escluso_dalle_reti": True}
    p["Guido"].save()
    assert exploration.search_persons({"q": "guido"}) == []
    r = anonimo.get("/api/esplora/persone/", {"q": "carl"})
    assert r.status_code == 200 and r.json()[0]["label"] == "Carlo"
    assert anonimo.get("/api/esplora/persone/", {"q": "carl", "unita": "capitolo"}).status_code == 400


@pytest.mark.req("REQ-ANA-06", "REQ-ANA-10")
def test_persona_fuori_periodo_e_cronologia_della_persona(codice):
    ugo = codice["p"]["Ugo"].pk
    r = esplora(fonti=codice["cdb"].pk, unita="document", persona=ugo, dal=1266, al=1266)
    assert r["nodes"] == [] and r["persona"]["nella_rete"] is False
    roberto = codice["p"]["Roberto"].pk
    serie = {x["anno"]: x["menzioni"] for x in esplora(fonti=codice["cdb"].pk, persona=roberto)["persona_nel_tempo"]}
    assert serie[1266] == 1 and serie[1269] == pytest.approx(0.5, abs=0.01)


@pytest.mark.req("REQ-ANA-10")
def test_entita_ricondotte_ed_escluse(codice):
    p = codice["p"]
    p["Ugo"].merged_into = p["Pietro"]
    p["Ugo"].save()
    p["Guido"].attrs = {"escluso_dalle_reti": True}
    p["Guido"].save()
    r = esplora(fonti=codice["cdb"].pk, unita="document")
    labels = {x["label"]: x["menzioni"] for x in r["disponibili"]["persone"]}
    assert "Ugo" not in labels and "Guido" not in labels and labels["Pietro"] == 3
    assert {n[1] for n in r["nodes"]} == {"Carlo", "Roberto", "Pietro"}


@pytest.mark.req("REQ-ANA-10")
def test_tipi_di_nodo_e_luoghi_per_la_mappa(codice):
    r = esplora(fonti=codice["cdb"].pk, unita="document", tipi="person,place")
    assert {n[3] for n in r["nodes"]} == {"person", "place"}
    assert r["disponibili"]["tipi"] == {"person": 9, "place": 3}
    assert r["luoghi"] == [{"id": codice["lucera"].pk, "label": "Lucera", "lat": 41.5, "lon": 15.33, "weight": 2}]
    r = esplora(fonti=codice["cdb"].pk, unita="document", dal=1266, al=1266, persona=codice["p"]["Carlo"].pk)
    assert [x["label"] for x in r["luoghi"]] == ["Lucera"] and r["luoghi"][0]["weight"] == 1


# ------------------------------------------------------------------ viste coordinate e salvataggio (REQ-ANA-11)
@pytest.mark.req("REQ-ANA-11")
def test_una_risposta_per_tutte_le_viste(codice):
    r = esplora(fonti=codice["cdb"].pk, unita="document", dal=1266, al=1270)
    for key in ("nodes", "edges", "measures", "stats", "sha256", "disponibili", "esclusi", "luoghi",
                "persona_nel_tempo", "ambito", "filtri"):
        assert key in r
    assert r["stats"]["nodi"] == len(r["nodes"]) == 4
    assert set(r["measures"]) == {str(n[0]) for n in r["nodes"]}


@pytest.mark.req("REQ-ANA-11", "REQ-RET-06")
def test_impronta_cambia_con_i_filtri_ed_e_stabile(codice):
    a = esplora(fonti=codice["cdb"].pk, unita="document")["sha256"]
    assert a == esplora(fonti=codice["cdb"].pk, unita="document")["sha256"]
    assert a != esplora(fonti=codice["cdb"].pk, unita="document", dal=1266)["sha256"]


@pytest.mark.req("REQ-ANA-11", "REQ-ANA-09")
def test_api_esplora(codice, anonimo):
    assert anonimo.get("/api/esplora/ambito/").status_code == 200
    r = anonimo.get("/api/esplora/", {"fonti": codice["cdb"].pk, "unita": "document", "dal": 1266, "al": 1266})
    assert r.status_code == 200 and r.json()["stats"]["nodi"] == 3
    assert anonimo.get("/api/esplora/", {"unita": "capitolo"}).status_code == 400


@pytest.mark.req("REQ-ANA-11", "REQ-RET-06")
def test_salvare_l_esplorazione_la_rende_riproducibile(codice, anonimo, client_studioso):
    q = {"fonti": str(codice["cdb"].pk), "unita": "document", "dal": "1266", "al": "1270",
         "persona": str(codice["p"]["Roberto"].pk), "nome": "Roberto 1266-1270"}
    assert anonimo.post("/api/esplora/salva/", q, format="json").status_code == 403
    assert client_studioso.post("/api/esplora/salva/", {**q, "nome": " "}, format="json").status_code == 400
    r = client_studioso.post("/api/esplora/salva/", q, format="json")
    assert r.status_code == 202
    run = NetworkRun.objects.get(pk=r.json()["run"])
    live = exploration.explore(q)
    assert run.sha256 == live["sha256"] and run.edges == live["edges"]
    assert run.spec.filters["ambito"] == {"fonti": [codice["cdb"].pk]}
    assert list(run.versions.values_list("pk", flat=True)) == [codice["v"].pk]


@pytest.mark.req("REQ-ESP-05", "REQ-ANA-22")
def test_demo_precalcola_persone_e_luoghi_anche_per_periodo(codice, tmp_path):
    """Nella versione dimostrativa grafo e mappa restano collegati anche scegliendo un decennio o un anno."""
    import json

    from django.core.management import call_command

    from apps.sources.management.commands.esporta_demo import fnv1a
    call_command("esporta_demo", str(tmp_path / "demo"))
    chiavi = {e["k"]: e["l"] for e in json.loads((tmp_path / "demo" / "esplora-indice.json").read_text())}
    for chiave in ("al=1269&dal=1260&tipi=person,place", "al=1266&dal=1266&tipi=person,place", "al=1269&dal=1260"):
        assert chiave in chiavi
    assert chiavi["al=1266&dal=1266&tipi=person,place"] == "tutto il portale · 1266 · persone e luoghi"
    chiave = "al=1266&dal=1266&tipi=person,place"
    rete = json.loads((tmp_path / "demo" / "esplora" / f"{fnv1a(chiave)[0]}.json").read_text())[fnv1a(chiave)]
    assert {n[3] for n in rete["nodes"]} == {"person", "place"}


@pytest.mark.req("REQ-ESP-05", "REQ-ANA-26")
def test_demo_precalcola_anche_le_date_ereditate(codice, tmp_path):
    """Nella dimostrativa la scelta «usa anche le date ereditate» ha le sue combinazioni, per decennio e per anno."""
    import json
    from datetime import date

    from django.core.management import call_command
    fonte = codice["cdb"]
    fonte.copertura_da, fonte.copertura_a = date(1240, 1, 1), date(1270, 12, 31)
    fonte.save()
    codice["v"].documents.filter(pk=codice["v"].documents.order_by("pk").first().pk).update(
        date_not_before=None, date_not_after=None)
    call_command("esporta_demo", str(tmp_path / "demo"))
    chiavi = {e["k"]: e["l"] for e in json.loads((tmp_path / "demo" / "esplora-indice.json").read_text())}
    assert chiavi["al=1249&dal=1240&date=ereditate"] == "tutto il portale · 1240–1249 · con date ereditate"
    assert "al=1269&dal=1260&date=ereditate" in chiavi
    assert not any("date=ereditate" in k and "portale=" in k for k in chiavi)        # solo intero portale ed edizioni
    assert chiavi["al=1266&dal=1266&date=ereditate"] == "tutto il portale · 1266 · con date ereditate"   # un anno cliccato
