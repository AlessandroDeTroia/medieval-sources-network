"""Raccolta delle relazioni per livello, revisione, aggiunta a mano e parentele di Wikidata
(REQ-ARR-17, 19, 21, REQ-RET-02, REQ-RET-03, REQ-ANA-16).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest
from django.utils import timezone

from apps.factoids.models import Factoid, ReviewStatus
from apps.factoids.relazioni import applica
from apps.prosopography.models import DatoEsterno, Entity
from apps.sources.models import Segment
from apps.sources.services import import_version
from tests.conftest import FIXTURES


@pytest.fixture
def base(fonte):
    v = import_version(fonte, FIXTURES / "textor_relazioni.xml")
    applica(v)
    return v


def misura(client, **q):
    r = client.get("/api/multilivello/", q)
    assert r.status_code == 200, r.content
    out = r.json()
    out["per"] = {x["codice"]: x for x in out["livelli"]}
    return out


@pytest.mark.req("REQ-RET-02", "REQ-RET-03", "REQ-ANA-16")
def test_livelli_con_e_senza_inferenze(base, anonimo):
    m = misura(anonimo)
    assert m["per"]["parentela"]["legami"] == 0                           # il fratello dalle formule non è rivisto
    assert m["fuori"] == {"inferenze_non_riviste": 1, "tipo_di_scheda": 3}  # le altre legano persone e luoghi
    assert m["per"]["copresenza"]["legami"] > 0 and m["copresenza"]["unita"] == "sentence"
    assert any(a.startswith("Nessun legame nei livelli") and "«parentela e matrimonio»" in a for a in m["avvertenze"])
    assert m["dalla_cache"] is False and misura(anonimo)["dalla_cache"] is True     # stessi dati: dalla cache
    senza = misura(anonimo, copresenza=0)
    assert "copresenza" not in senza["per"] and senza["copresenza"] is None
    assert senza["legami"] == [] and senza["legami_totale"] == 0 and senza["tipi_etichette"] == {}           # le inferenze non riviste restano fuori
    r = anonimo.get("/api/multilivello/", {"livelli": "copresenza", "copresenza": 0})
    assert r.status_code == 400 and "almeno un livello" in r.json()["errore"]

    m = misura(anonimo, inferenze=1, tipi="person,place")
    legami = {k: v["legami"] for k, v in m["per"].items()}
    assert legami["parentela"] == 1 and legami["politico"] == 1 and legami["feudale"] == 1 and legami["luoghi"] == 3
    assert m["inferenze_incluse"] == 4 and m["per"]["luoghi"]["origini"] == {"modulo": 3}
    assert m["per"]["luoghi"]["tipi"] == {"ufficio-in": 1, "signore-di": 1, "origine-da": 1}
    # i legami dichiarati uno per uno, per disegnarli in Esplora: niente co-presenza, livelli nell'ordine scelto
    assert m["legami_totale"] == len(m["legami"]) == 4
    assert {x["tipo"] for x in m["legami"]} == {"fratello-di", "ufficio-in", "signore-di", "origine-da"}
    assert all(x["origine"] == "modulo" and x["validato"] is False for x in m["legami"])
    assert set(m["tipi_etichette"]) == {"fratello-di", "ufficio-in", "signore-di", "origine-da"}
    assert [x["livello"] for x in m["legami"]][0] == "parentela"
    gervasio = next(x for x in m["partecipazione"] if x["nome"] == "Gervasio de Matino")
    assert gervasio["livelli"] >= 3 and 0 < gervasio["P"] <= 1
    # comunità per livello: ogni livello con legami, con nomi delle schede; i confronti sui livelli a due a due
    com = {x["codice"]: x for x in m["comunita"]["livelli"]}
    assert set(com) == {"copresenza", "parentela", "politico", "feudale", "luoghi"}
    assert com["parentela"]["calcolate"] and com["parentela"]["comunita"] == 1
    assert len(m["comunita"]["confronti"]) == 10
    assert all(c["pochi"] for c in m["comunita"]["confronti"])            # poche schede in comune nel campione
    capi = [g["membri"][0]["nome"] for g in com["copresenza"]["gruppi"]]
    assert capi and all(not n.isdigit() for n in capi)

    m = misura(anonimo, livelli="parentela,politico", inferenze=1)
    assert [x["codice"] for x in m["livelli"]] == ["parentela", "politico"] and m["copresenza"] is None
    assert anonimo.get("/api/multilivello/", {"livelli": "astrologico"}).status_code == 400
    assert anonimo.get("/api/multilivello/", {"esterni": "forse"}).status_code == 400


@pytest.mark.req("REQ-ARR-17", "REQ-RET-03")
def test_revisione_delle_relazioni(base, anonimo, client_studioso, client_amministratore):
    elenco = anonimo.get("/api/relazioni/", {"stato": "non verificato"}).json()
    assert elenco["count"] == 4
    fratello = next(x for x in elenco["results"] if x["tipo"] == "fratello-di")
    assert fratello["origine"] == "modulo" and fratello["livelli"] == ["parentela"]
    assert "frater" in fratello["contesto"] and fratello["soggetto"]["label"] == "Galvano Lancia"
    assert anonimo.get("/api/relazioni/", {"livello": "luoghi"}).json()["count"] == 3

    url = f"/api/relazioni/{fratello['id']}/decidi/"
    assert client_studioso.post(url, {"esito": "convalidato"}, format="json").status_code == 403
    r = client_amministratore.post(url, {"esito": "rifiutato"}, format="json")
    assert r.status_code == 400 and "nota" in r.json()["errore"]
    r = client_amministratore.post(url, {"esito": "corretto", "nota": "x", "tipo": "zio-di"}, format="json")
    assert r.status_code == 400
    r = client_amministratore.post(url, {"esito": "convalidato"}, format="json")
    assert r.status_code == 200 and r.json()["status"] == "convalidato" and r.json()["decisa_da"] == "admin"

    m = misura(anonimo)                                                    # convalidata: entra senza chiedere inferenze
    assert m["per"]["parentela"]["legami"] == 1 and m["per"]["parentela"]["origini"] == {"modulo": 1}
    assert "inferenze_non_riviste" not in m["fuori"]

    ufficio = Factoid.objects.get(relation_type__code="ufficio-in")
    r = client_amministratore.post(f"/api/relazioni/{ufficio.pk}/decidi/",
                                   {"esito": "rifiutato", "nota": "castellano non è un ufficio in questo passo"},
                                   format="json")
    assert r.status_code == 200
    m = misura(anonimo, inferenze=1, tipi="person,place")
    assert m["per"]["politico"]["legami"] == 0                             # rifiutata: mai nelle reti


@pytest.mark.req("REQ-ARR-17")
def test_relazione_aggiunta_da_uno_studioso(base, anonimo, client_studioso, client_amministratore):
    seg = Segment.objects.get(document__version=base, text__contains="heredes")
    riccardo = Entity.objects.get(label="Riccardo de Trentenaria")
    iacopo = Entity.objects.get(label="Iacopo")
    dati = {"segmento": seg.pk, "soggetto": riccardo.pk, "oggetto": iacopo.pk, "tipo": "erede-di",
            "certezza": "medium", "nota": "«heredes Iacobi»: la formula non lo legge dopo la virgola"}
    assert client_studioso.post("/api/relazioni/", dati, format="json").status_code == 403
    r = client_amministratore.post("/api/relazioni/", dati, format="json")
    assert r.status_code == 201, r.content
    f = Factoid.objects.get(pk=r.json()["id"])
    assert f.provenance == "prov-interpretation" and f.status == ReviewStatus.VALIDATED and f.resp == "studioso admin"
    assert r.json()["origine"] == "studioso" and r.json()["livelli"] == ["parentela", "economico"]

    lucera = Entity.objects.get(label="Lucera")
    for errato, messaggio in [({"oggetto": lucera.pk, "tipo": "figlio-di"}, "persona"),
                              ({"tipo": "cugino-di"}, "sconosciuto"),
                              ({"certezza": "certissima"}, "certezza"),
                              ({"oggetto": riccardo.pk}, "diverse"),
                              ({"soggetto": Entity.objects.get(label="Corradino").pk,
                                "oggetto": Entity.objects.get(label="Galvano Lancia").pk}, "citata nel passo")]:
        r = client_amministratore.post("/api/relazioni/", {**dati, **errato}, format="json")
        assert r.status_code == 400 and messaggio in r.json()["errore"], (errato, r.content)

    m = misura(anonimo)
    assert m["per"]["parentela"]["origini"] == {"studioso": 1} and m["per"]["economico"]["legami"] == 1


def dato(entita, rapporto, oggetto, stato=DatoEsterno.Stato.ACCETTATO):
    return DatoEsterno.objects.create(entita=entita, elemento="Q0", letto_il=timezone.now(), proprieta="P22",
                                      tipo=DatoEsterno.Tipo.PARENTELA, rapporto=rapporto, oggetto=oggetto,
                                      oggetto_qid="Q1", stato=stato)


@pytest.mark.req("REQ-ARR-21", "REQ-ARR-19")
def test_parentele_di_wikidata_e_deduzioni(base, anonimo):
    manfredi = Entity.objects.get(label="Manfredi di Svevia")
    federico = Entity.objects.create(kind="person", label="Federico II di Svevia")
    corrado = Entity.objects.create(kind="person", label="Corrado IV di Svevia")
    dato(manfredi, "padre", federico)
    dato(federico, "figlio o figlia", manfredi)                             # la stessa parentela vista dall'altro lato
    dato(federico, "figlio o figlia", corrado)
    dato(corrado, "coniuge", manfredi, stato=DatoEsterno.Stato.PROPOSTA)    # non decisa: fuori se non si chiede

    m = misura(anonimo, livelli="parentela", deduzioni=1)
    assert m["per"]["parentela"]["legami"] == 3 and m["per"]["parentela"]["origini"] == {"wikidata": 2, "deduzione": 1}
    assert m["deduzioni"] == [{"a": manfredi.pk, "b": corrado.pk, "nome_a": "Manfredi di Svevia",
                               "nome_b": "Corrado IV di Svevia", "tipo": "fratello-di",
                               "regola": "fratelli-per-genitore-comune", "certezza": "medium",
                               "prove": m["deduzioni"][0]["prove"]}]
    assert len(m["deduzioni"][0]["prove"]) == 2 and "fratelli-per-genitore-comune" in m["regole"]

    assert misura(anonimo, livelli="parentela", esterni="no")["per"]["parentela"]["legami"] == 0
    tutti = misura(anonimo, livelli="parentela", esterni="tutti")
    assert tutti["per"]["parentela"]["tipi"] == {"figlio-di": 2, "coniuge-di": 1} and tutti["inferenze_incluse"] == 1
    # con un ambito, contano solo le schede citate nelle fonti scelte: Federico e Corrado non lo sono
    nell_ambito = misura(anonimo, livelli="parentela", fonti=base.source_id)
    assert nell_ambito["per"]["parentela"]["legami"] == 0 and nell_ambito["fuori"]["esterni_fuori_ambito"] == 3   # dati letti, prima di togliere i doppi


@pytest.mark.req("REQ-ARR-18")
def test_vocabolario_dei_livelli(db, anonimo):
    r = anonimo.get("/api/livelli/").json()
    assert {"codice": "copresenza", "etichetta": "co-presenza nel testo"} in r["livelli"]
    affine = next(t for t in r["tipi"] if t["codice"] == "affine-di")
    assert affine["livelli"] == ["parentela"] and affine["simmetrico"]
    assert set(r["regole"]) == {"fratelli-per-genitore-comune", "affinita-per-matrimonio"}


@pytest.mark.req("REQ-ANA-16")
def test_elenco_dei_legami_uno_per_coppia_e_tipo():
    from apps.factoids.multilivello import elenco
    from rfm.multilivello import Legame
    legami = [
        Legame(1, 2, "fratello-di", ("parentela",), "fonte", simmetrico=True, validato=False),
        Legame(2, 1, "fratello-di", ("parentela",), "studioso", simmetrico=True),     # la stessa coppia, convalidata
        Legame(3, 1, "figlio-di", ("parentela",), "fonte"),
        Legame(1, 3, "figlio-di", ("parentela",), "fonte"),                            # verso opposto: un altro legame
        Legame(4, 5, "signore-di", ("feudale", "luoghi"), "modulo"),
        Legame(1, 4, "copresenza", ("copresenza",), "copresenza"),
    ]
    out = elenco(legami, ["luoghi", "parentela", "copresenza"])
    assert out["legami_totale"] == 4
    assert [(x["livello"], x["tipo"]) for x in out["legami"]] == [
        ("luoghi", "signore-di"), ("parentela", "figlio-di"), ("parentela", "figlio-di"), ("parentela", "fratello-di")]
    fratelli = out["legami"][-1]
    assert (fratelli["a"], fratelli["b"], fratelli["origine"], fratelli["validato"]) == (1, 2, "fonte", True)
