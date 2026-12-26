"""Decisioni personali sulle schede: vista dell'utente sovrapposta alla base comune, che resta invariata (REQ-MOD-08…10)."""
from datetime import date

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.sources.models import Document, Segment
from apps.factoids.models import Mention, Provenance
from apps.networks import explore as exploration
from apps.networks.models import NetworkRun, NetworkSpec
from apps.networks.services import compute
from apps.prosopography.models import DecisionePersonale, Entity, ExternalId, Proposta
from apps.prosopography.vista import Vista, verifica
from tests.integration.test_esplora import archi, codice  # noqa: F401  (fixture)


def nomi(r):
    return {n[1] for n in r["nodes"]}


@pytest.fixture
def altro(db):
    return get_user_model().objects.create_user("altra", password="x")


def decidi(utente, entita, tipo, bersaglio=None):
    return DecisionePersonale.objects.create(utente=utente, entita=entita, tipo=tipo, bersaglio=bersaglio)


# ------------------------------------------------------------------ vista
@pytest.mark.req("REQ-MOD-08", "REQ-MOD-09")
def test_unione_personale_cambia_solo_la_vista_di_chi_la_decide(codice, studioso, altro):
    p = codice["p"]
    decidi(studioso, p["Ugo"], "unisci", p["Pietro"])
    q = {"fonti": str(codice["cdb"].pk), "unita": "document", "vista": "personale"}
    mia = exploration.explore(q, studioso)
    assert "Ugo" not in nomi(mia) and "Pietro" in nomi(mia)
    assert mia["vista"]["tipo"] == "personale" and mia["vista"]["decisioni"] == 1
    # altri utenti, chi non ha fatto l'accesso e la vista comune non vedono nulla di diverso
    for r in (exploration.explore(q, altro), exploration.explore(q), exploration.explore({**q, "vista": ""}, studioso)):
        assert "Ugo" in nomi(r) and r["vista"] == {"tipo": "comune", "decisioni": 0, "impronta": None}
    assert Entity.objects.get(pk=p["Ugo"].pk).merged_into_id is None       # base comune invariata
    # nella vista personale la ricerca trova Pietro anche cercando Ugo, con le menzioni sommate
    trovate = exploration.search_persons({"q": "ugo", "fonti": str(codice["cdb"].pk), "vista": "personale"}, studioso)
    assert trovate == [{"id": p["Pietro"].pk, "label": "Pietro", "menzioni": 3}]
    assert exploration.search_persons({"q": "ugo", "fonti": str(codice["cdb"].pk)}, studioso)[0]["label"] == "Ugo"
    # la rete ego di Pietro comprende le menzioni di Ugo
    ego = exploration.explore({**q, "persona": str(p["Pietro"].pk)}, studioso)
    assert [x["label"] for x in ego["persone"]] == ["Pietro"]


@pytest.mark.req("REQ-MOD-08", "REQ-MOD-09")
def test_separare_escludere_e_reincludere(codice, studioso):
    p = codice["p"]
    Entity.objects.filter(pk=p["Ugo"].pk).update(merged_into=p["Pietro"])          # unione della base comune
    Entity.objects.filter(pk=p["Guido"].pk).update(attrs={"escluso_dalle_reti": True})
    q = {"fonti": str(codice["cdb"].pk), "unita": "document"}
    comune = exploration.explore(q, studioso)
    assert "Ugo" not in nomi(comune) and "Guido" not in nomi(comune)
    decidi(studioso, p["Ugo"], "separa")
    decidi(studioso, p["Guido"], "includi")
    decidi(studioso, p["Carlo"], "escludi")
    mia = exploration.explore({**q, "vista": "personale"}, studioso)
    assert nomi(mia) == {"Roberto", "Guido", "Pietro", "Ugo"}
    assert ("Pietro", "Ugo") in archi(mia, p)
    assert mia["vista"]["decisioni"] == 3 and len(mia["vista"]["impronta"]) == 64


@pytest.mark.req("REQ-MOD-08")
def test_vista_operazioni_impronta_e_catene():
    v = Vista(unisci={5: 3, 3: 1}, separa=frozenset({9}))
    assert v.operazioni() == {"unisci": [[3, 1], [5, 3]], "separa": [9], "escludi": [], "includi": []}
    assert Vista.da_operazioni(v.operazioni()) == v and Vista.da_filtri(v.filtri()).impronta() == v.impronta()
    assert Vista().filtri() == {} and Vista().vuota and v.numero() == 3
    v._padri = {1: 7, 9: 2}
    assert v.canonico(5) == 7 and v.canonico(9) == 9 and v.alias({7}) == {1, 3, 5, 7}
    cerchio = Vista(unisci={1: 2}, _padri={2: 1})
    assert cerchio.ciclo(1) and cerchio.canonico(1) == 2 and not v.ciclo(5)


# ------------------------------------------------------------------ verifiche
@pytest.mark.req("REQ-MOD-08")
def test_verifiche_prima_di_unire(codice, studioso):
    p = codice["p"]
    errori, avvisi = verifica(studioso, p["Carlo"], "unisci", p["Roberto"])
    assert not errori and [a["codice"] for a in avvisi] == ["stessa_frase"] and avvisi[0]["valore"] == 1
    assert avvisi[0]["messaggio"].startswith("compaiono insieme in 1 frase:")
    assert verifica(studioso, p["Carlo"], "unisci", codice["lucera"])[0] == ["le schede sono di tipo diverso (persona e luogo)"]
    assert verifica(studioso, p["Carlo"], "unisci", None)[0] == ["serve la scheda a cui ricondurre questa"]
    assert verifica(studioso, p["Carlo"], "unisci", p["Carlo"])[0] == ["nella tua vista le due schede sono già la stessa"]
    # tempi lontani e identificativi esterni diversi
    lontano = Entity.objects.create(kind="person", label="Carlo il Grande")
    d = Document.objects.create(version=codice["v"], xml_id="antico", date_not_before=date(800, 1, 1), date_not_after=date(814, 1, 1))
    Mention.objects.create(segment=Segment.objects.create(document=d, index=0, text="…"), entity=lontano, start=0, end=1,
                           surface="Karolus", provenance=Provenance.EDITION, resp="prova")
    ExternalId.objects.create(entity=lontano, scheme="wikidata", value="Q3044")
    ExternalId.objects.create(entity=p["Carlo"], scheme="wikidata", value="Q172916")
    codici = {a["codice"]: a for a in verifica(studioso, p["Carlo"], "unisci", lontano)[1]}
    assert codici["tempi_lontani"]["valore"] > 400
    assert codici["identificativi_diversi"]["valore"] == ["wikidata"]
    # bersaglio escluso: solo un'informazione
    Entity.objects.filter(pk=p["Ugo"].pk).update(attrs={"escluso_dalle_reti": True})
    info = verifica(studioso, p["Guido"], "unisci", Entity.objects.get(pk=p["Ugo"].pk))[1]
    assert [a["livello"] for a in info if a["codice"] == "bersaglio_escluso"] == ["info"]
    # separare, escludere, reincludere
    assert verifica(studioso, p["Carlo"], "separa", None)[0][0].startswith("nella base comune questa scheda non è ricondotta")
    assert verifica(studioso, p["Carlo"], "includi", None)[0] == ["la scheda è già nelle tue reti"]
    assert verifica(studioso, Entity.objects.get(pk=p["Ugo"].pk), "escludi", None)[0] == ["la scheda è già esclusa dalle tue reti"]
    assert verifica(studioso, p["Carlo"], "escludi", None) == ([], [])


# ------------------------------------------------------------------ API
@pytest.mark.req("REQ-MOD-08")
def test_api_delle_decisioni(codice, client_studioso, studioso, altro, anonimo):
    p = codice["p"]
    url = "/api/decisioni/"
    assert anonimo.get(url).status_code in (401, 403)
    r = client_studioso.post(url, {"entita": p["Carlo"].pk, "tipo": "unisci", "bersaglio": p["Roberto"].pk}, format="json")
    assert r.status_code == 409 and r.json()["avvisi"][0]["codice"] == "stessa_frase"
    assert not DecisionePersonale.objects.exists()
    r = client_studioso.post(url, {"entita": p["Carlo"].pk, "tipo": "unisci", "bersaglio": p["Roberto"].pk,
                                   "nota": "stesso giustiziere?", "conferma": True}, format="json")
    assert r.status_code == 201 and r.json()["avvisi"][0]["codice"] == "stessa_frase"
    assert r.json()["bersaglio_scheda"]["label"] == "Roberto" and r.json()["proposta"] is None
    # stesso ambito: la nuova decisione sostituisce la precedente; ambito diverso: si aggiunge
    r = client_studioso.post(url, {"entita": p["Carlo"].pk, "tipo": "unisci", "bersaglio": p["Ugo"].pk, "conferma": True},
                             format="json")
    assert r.status_code == 201
    assert client_studioso.post(url, {"entita": p["Carlo"].pk, "tipo": "escludi"}, format="json").status_code == 201
    mie = client_studioso.get(url, {"entita": p["Carlo"].pk}).json()
    assert sorted((d["tipo"], d["bersaglio"]) for d in mie) == [("escludi", None), ("unisci", p["Ugo"].pk)]
    assert client_studioso.post(url, {"entita": p["Carlo"].pk, "tipo": "separa"}, format="json").status_code == 400
    assert client_studioso.post(url, {"entita": p["Carlo"].pk, "tipo": "boh"}, format="json").status_code == 400
    # gli altri non vedono e non toccano le mie decisioni
    c = APIClient()
    c.force_authenticate(altro)
    assert c.get(url).json() == []
    assert c.delete(f"{url}{mie[0]['id']}/").status_code == 404
    assert client_studioso.delete(f"{url}{mie[0]['id']}/").status_code == 204
    assert len(client_studioso.get(url).json()) == 1
    # le menzioni della scheda nella vista personale comprendono quelle delle schede ricondotte
    ugo = client_studioso.get(f"/api/entita/{p['Ugo'].pk}/menzioni/", {"vista": "personale"}).json()
    comune = client_studioso.get(f"/api/entita/{p['Ugo'].pk}/menzioni/").json()
    assert ugo["count"] == comune["count"] + 3


@pytest.mark.req("REQ-MOD-09", "REQ-ANA-11")
def test_rete_salvata_con_le_decisioni_personali_resta_riproducibile(codice, client_studioso, studioso):
    p = codice["p"]
    decidi(studioso, p["Ugo"], "unisci", p["Pietro"])
    q = {"fonti": str(codice["cdb"].pk), "unita": "document", "vista": "personale", "nome": "Con Ugo = Pietro"}
    spec, ids = exploration.save(q, q["nome"], studioso)
    assert spec.filters["decisioni"]["operazioni"]["unisci"] == [[p["Ugo"].pk, p["Pietro"].pk]]
    run = compute(spec, ids)
    assert run.sha256 == exploration.explore(q, studioso)["sha256"]
    assert run.sha256 != exploration.explore({**q, "vista": ""}, studioso)["sha256"]
    # cambiare idea non cambia la rete salvata: le decisioni sono nei filtri
    DecisionePersonale.objects.all().delete()
    assert compute(NetworkSpec.objects.get(pk=spec.pk), ids).sha256 == run.sha256
    assert NetworkRun.objects.count() == 2
    # anche dall'API
    r = client_studioso.post("/api/esplora/salva/", {**q, "fonti": codice["cdb"].pk}, format="json")
    assert r.status_code == 202
    assert "decisioni" not in NetworkSpec.objects.get(pk=r.json()["specifica"]).filters   # niente più decisioni


# ------------------------------------------------------------------ proposte per la base comune
@pytest.mark.req("REQ-MOD-10")
def test_proposte_accettate_o_rifiutate_da_un_amministratore(codice, client_studioso, studioso, amministratore, altro):
    p = codice["p"]
    d = decidi(studioso, p["Ugo"], "unisci", p["Pietro"])
    r = client_studioso.post(f"/api/decisioni/{d.pk}/proponi/", {"nota": "stessa persona nei due atti"}, format="json")
    assert r.status_code == 201 and r.json()["stato"] == "in attesa" and r.json()["autore_nome"] == "studioso"
    assert client_studioso.post(f"/api/decisioni/{d.pk}/proponi/", {}, format="json").status_code == 400
    assert client_studioso.get("/api/decisioni/").json()[0]["proposta"]["stato"] == "in attesa"
    pid = r.json()["id"]
    c = APIClient()
    c.force_authenticate(altro)
    assert c.get("/api/proposte/").json() == []                                      # ognuno vede le sue
    assert len(client_studioso.get("/api/proposte/").json()) == 1
    assert client_studioso.post(f"/api/proposte/{pid}/esito/", {"esito": "accettata"}, format="json").status_code == 403
    adm = APIClient()
    adm.force_authenticate(amministratore)
    assert adm.get("/api/proposte/", {"stato": "in attesa"}).json()[0]["id"] == pid
    assert adm.post(f"/api/proposte/{pid}/esito/", {"esito": "forse"}, format="json").status_code == 400
    assert adm.post(f"/api/proposte/{pid}/esito/", {"esito": "rifiutata"}, format="json").status_code == 400
    r = adm.post(f"/api/proposte/{pid}/esito/", {"esito": "accettata", "motivazione": "confermato dai regesti"}, format="json")
    assert r.status_code == 200 and r.json()["stato"] == "accettata" and r.json()["decisa_da_nome"] == "admin"
    ugo = Entity.objects.get(pk=p["Ugo"].pk)
    assert ugo.merged_into_id == p["Pietro"].pk and ugo.attrs["storia"][0]["da"] == "studioso"
    assert not DecisionePersonale.objects.filter(pk=d.pk).exists()                  # ora superflua
    assert adm.post(f"/api/proposte/{pid}/esito/", {"esito": "rifiutata", "motivazione": "x"}, format="json").status_code == 400
    # rifiuto motivato; separare, escludere e reincludere arrivano alla base comune allo stesso modo
    rif = Proposta.objects.create(autore=studioso, entita=p["Carlo"], tipo="escludi")
    r = adm.post(f"/api/proposte/{rif.pk}/esito/", {"esito": "rifiutata", "motivazione": "è una persona storica"}, format="json")
    assert r.json()["stato"] == "rifiutata" and not Entity.objects.get(pk=p["Carlo"].pk).attrs.get("escluso_dalle_reti")
    for tipo, controllo in (("separa", lambda e: e.merged_into_id is None),
                            ("escludi", lambda e: e.attrs.get("escluso_dalle_reti")),
                            ("includi", lambda e: "escluso_dalle_reti" not in e.attrs)):
        x = Proposta.objects.create(autore=studioso, entita=p["Ugo"], tipo=tipo, nota="prova")
        assert adm.post(f"/api/proposte/{x.pk}/esito/", {"esito": "accettata"}, format="json").status_code == 200
        assert controllo(Entity.objects.get(pk=p["Ugo"].pk))
    assert str(d).startswith("studioso · unisci")


@pytest.mark.req("REQ-MOD-15")
def test_piu_decisioni_proposte_insieme(client_studioso, studioso, altro):
    s = {n: Entity.objects.create(kind="person", label=n) for n in ("Ugo", "Ugone", "Hugo", "Carlo")}
    avviso = {"codice": "tempi_lontani", "livello": "alto", "messaggio": "lontane", "valore": 90}
    d1 = DecisionePersonale.objects.create(utente=studioso, entita=s["Ugone"], tipo="unisci", bersaglio=s["Ugo"],
                                           nota="stesso atto", avvisi=[avviso])
    d2 = decidi(studioso, s["Hugo"], "escludi")
    sua = decidi(altro, s["Carlo"], "escludi")
    url = "/api/decisioni/proponi/"
    for sbagliati in (None, [], ["1"], [True], "1"):
        assert client_studioso.post(url, {"ids": sbagliati}, format="json").status_code == 400
    r = client_studioso.post(url, {"ids": [d1.pk, d2.pk, d2.pk, sua.pk], "nota": "per tutti"}, format="json")
    assert r.status_code == 200
    # ciascuna tiene la sua nota, quella comune vale per chi non ne ha; le decisioni degli altri non si toccano
    assert [(p["entita"], p["nota"], p["stato"]) for p in r.json()["proposte"]] == [
        (s["Ugone"].pk, "stesso atto", "in attesa"), (s["Hugo"].pk, "per tutti", "in attesa")]
    assert r.json()["proposte"][0]["avvisi"] == [avviso]
    assert r.json()["errori"] == [{"id": sua.pk, "errore": "decisione inesistente"}]
    # già in attesa: non si ripete; dopo un rifiuto si può riproporre
    Proposta.objects.filter(entita=s["Hugo"]).update(stato="rifiutata", motivazione="perché?")
    r = client_studioso.post(url, {"ids": [d1.pk, d2.pk]}, format="json").json()
    assert [p["entita"] for p in r["proposte"]] == [s["Hugo"].pk]
    assert r["errori"] == [{"id": d1.pk, "errore": "c'è già una proposta in attesa per questa decisione"}]
    assert Proposta.objects.filter(autore=studioso).count() == 3 and not Proposta.objects.filter(autore=altro).exists()
    assert APIClient().post(url, {"ids": [d1.pk]}, format="json").status_code in (401, 403)


@pytest.mark.req("REQ-MOD-10")
def test_proposte_filtrate_per_scheda_e_decise_insieme(client_amministratore, client_studioso, studioso):
    s = {n: Entity.objects.create(kind="person", label=n) for n in ("Ugo", "Ugone", "Hugo", "Pietro", "Petrus", "Carlo")}
    variante = Entity.objects.create(kind="person", label="Ugo II", merged_into=s["Ugo"])
    p1 = Proposta.objects.create(autore=studioso, entita=s["Ugone"], tipo="unisci", bersaglio=s["Ugo"])
    p2 = Proposta.objects.create(autore=studioso, entita=s["Hugo"], tipo="unisci", bersaglio=s["Ugo"])
    p3 = Proposta.objects.create(autore=studioso, entita=s["Ugo"], tipo="escludi")
    p4 = Proposta.objects.create(autore=studioso, entita=variante, tipo="includi")
    p5 = Proposta.objects.create(autore=studioso, entita=s["Petrus"], tipo="unisci", bersaglio=s["Pietro"])
    p6 = Proposta.objects.create(autore=studioso, entita=s["Pietro"], tipo="unisci", bersaglio=s["Petrus"])   # al contrario
    ids = lambda **q: sorted(x["id"] for x in client_amministratore.get("/api/proposte/", q).json())    # noqa: E731

    # una scheda vista da tutte e due le parti, con le sue varianti ricondotte; o solo da una
    assert ids(scheda=s["Ugo"].pk) == sorted([p1.pk, p2.pk, p3.pk, p4.pk])
    assert ids(scheda=s["Ugo"].pk, ruolo="bersaglio") == sorted([p1.pk, p2.pk])
    assert ids(scheda=s["Ugo"].pk, ruolo="proposta") == sorted([p3.pk, p4.pk])
    assert ids(scheda=s["Ugo"].pk, tipo="unisci") == sorted([p1.pk, p2.pk])
    assert ids(scheda="x") == []

    url = "/api/proposte/esiti/"
    assert client_studioso.post(url, {"ids": [p1.pk], "esito": "accettata"}, format="json").status_code == 403
    assert client_amministratore.post(url, {"ids": [p1.pk], "esito": "rifiutata"}, format="json").status_code == 400
    assert client_amministratore.post(url, {"ids": [], "esito": "accettata"}, format="json").status_code == 400
    assert client_amministratore.post(url, {"ids": ["a"], "esito": "accettata"}, format="json").status_code == 400

    # più insieme: quelle che non si possono decidere non fermano le altre e si dice perché
    r = client_amministratore.post(url, {"ids": [p1.pk, p2.pk, p5.pk, p6.pk, 999999], "esito": "accettata",
                                         "motivazione": "stessa persona"}, format="json").json()
    assert sorted(x["id"] for x in r["decise"]) == sorted([p1.pk, p2.pk, p5.pk])
    assert {x["id"]: x["errore"] for x in r["errori"]} == {
        p6.pk: "unione circolare: «Petrus» è già ricondotta a «Pietro»", 999999: "proposta inesistente"}
    assert Entity.objects.get(pk=s["Ugone"].pk).merged_into_id == s["Ugo"].pk
    assert Entity.objects.get(pk=s["Pietro"].pk).merged_into_id is None
    assert Proposta.objects.get(pk=p6.pk).stato == "in attesa"
    r = client_amministratore.post(url, {"ids": [p1.pk, p3.pk], "esito": "rifiutata", "motivazione": "persona storica"},
                                   format="json").json()
    assert [x["id"] for x in r["decise"]] == [p3.pk] and r["errori"] == [{"id": p1.pk, "errore": "la proposta è già accettata"}]
    assert Proposta.objects.get(pk=p3.pk).motivazione == "persona storica"
    # anche la decisione singola rifiuta il cerchio
    r = client_amministratore.post(f"/api/proposte/{p6.pk}/esito/", {"esito": "accettata"}, format="json")
    assert r.status_code == 400 and "circolare" in r.json()["errore"]
