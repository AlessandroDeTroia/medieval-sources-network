"""Indicatori di portale, raccolte e gruppi (REQ-QUA-08) e schede di qualità di corpus e reti (REQ-QUA-09).

Due edizioni scritte per il test, con una persona in comune, unita da una scheda all'altra.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import json
from datetime import date

import pytest

from apps.factoids.models import Mention, Provenance
from apps.networks.models import NetworkSpec
from apps.networks.services import compute
from apps.prosopography.models import Entity, ExternalId
from apps.quality.models import Anomaly, Threshold, ThresholdProfile
from apps.sources.models import Corpus, Document, GruppoFonti, Segment, Source, SourceVersion

pytestmark = pytest.mark.django_db
SCHEDA = "/api/qualita/scheda/"


@pytest.fixture
def base():
    nomi = ("Federico", "Federico II", "Pietro", "Tommaso")
    p = {n: Entity.objects.create(kind="person", label=n) for n in nomi}
    p["Federico II"].merged_into = p["Federico"]
    p["Federico II"].save()
    ExternalId.objects.create(entity=p["Federico II"], scheme="wikidata", value="Q130221")
    ExternalId.objects.create(entity=p["Pietro"], scheme="source", value="pietro")            # chiave della fonte: non identifica
    p["Lucera"] = Entity.objects.create(kind="place", label="Lucera", latitude=41.5, longitude=15.3)
    corpus = Corpus.objects.create(slug="mezzogiorno", name="Mezzogiorno", description="Fonti del Regno")
    gruppo = GruppoFonti.objects.create(slug="registri", nome="Registri")
    v = {}
    for slug, licenza, indicatori in (
            ("cronaca", "https://creativecommons.org/licenses/by/4.0/", {"persone_identificate": 0.5, "tracciabilita": 1.0,
                                                                        "conformita_schema": 1.0, "duplicati_sospetti": 0.0}),
            ("registro", "", {"persone_identificate": 0.0, "tracciabilita": 1.0, "conformita_schema": None})):
        s = Source.objects.create(slug=slug, title=slug.capitalize(), portal="Prova", portal_url="https://example.org/" + slug,
                                  connector="textor", kind=Source.Kind.NARRATIVA, editor="A. Prova", licence=licenza,
                                  gruppo=gruppo if slug == "registro" else None)
        s.corpora.add(corpus)
        v[slug] = SourceVersion.objects.create(source=s, sha256=slug.ljust(64, "0"), file_path="x", indicators=indicatori,
                                               label="1.0", outcome=SourceVersion.Outcome.ACCETTATO, meta={"data_edizione": "2020"},
                                               doi="https://doi.org/10.0000/prova" if slug == "cronaca" else "")

    def atto(slug, xml_id, anno, chi, prov=Provenance.EDITION):
        d = Document.objects.create(version=v[slug], xml_id=xml_id, doc_type="charta" if slug == "registro" else "",
                                    date_not_before=anno and date(anno, 1, 1), date_not_after=anno and date(anno, 12, 31))
        seg = Segment.objects.create(document=d, index=0, text="…")
        for n in chi:
            Mention.objects.create(segment=seg, entity=p[n], start=0, end=1, surface=n, provenance=prov, resp="prova")
    atto("cronaca", "c1", 1229, ["Federico", "Pietro", "Lucera"])
    atto("cronaca", "c2", 1231, ["Federico", "Pietro", "Tommaso"])
    atto("registro", "r1", None, ["Federico II", "Lucera"], Provenance.INFERENCE)
    return {"p": p, "v": v, "corpus": corpus, "gruppo": gruppo}


def _insiemi(client):
    return {(i["tipo"], i["nome"]): i for i in client.get("/api/qualita/").json()["insiemi"]}


@pytest.mark.req("REQ-QUA-08")
def test_portale_raccolte_e_gruppi_ciascuno_con_le_sue_edizioni(base, anonimo):
    r = _insiemi(anonimo)
    assert list(r) == [("portale", ""), ("raccolta", "Mezzogiorno"), ("gruppo", "Registri")]
    assert [i["edizioni"] for i in r.values()] == [2, 2, 1]
    ind = {x["code"]: x for x in r["portale", ""]["indicatori"]}
    # 3 persone nella cronaca (metà identificate), 1 nel registro (nessuna)
    assert ind["persone_identificate"]["media"] == 0.375
    assert ind["persone_identificate"]["peggiore"]["titolo"] == "Registro"
    assert (ind["conformita_schema"]["misurate"], ind["conformita_schema"]["non_misurate"]) == (1, 1)
    assert "per_versione" not in r["portale", ""]


@pytest.mark.req("REQ-QUA-08")
def test_nell_insieme_una_persona_unita_conta_una_volta_e_collega_le_edizioni(base, anonimo):
    i = _insiemi(anonimo)["portale", ""]["insieme"]
    assert i["persone"] == {"schede": 3, "identificate": 1, "in_piu_edizioni": 1, "citate_una_volta": 1, "provvisorie": 3}
    assert i["luoghi"]["schede"] == 1 and i["luoghi"]["con_coordinate"] == 1 and i["luoghi"]["in_piu_edizioni"] == 1
    assert (i["documenti"], i["datati"], i["dal"], i["al"]) == (3, 2, 1229, 1231)
    assert (i["menzioni"], i["provenienza"], i["inferite"], i["quota_edizione_maggiore"]) == \
        (8, {"prov-edition": 6, "prov-inference": 2}, 2, 0.75)
    assert i["archivi"] == {"wikidata": 1}


@pytest.mark.req("REQ-QUA-08")
def test_ciò_che_cambia_si_vede_subito(base, anonimo):
    assert _insiemi(anonimo)["portale", ""]["insieme"]["menzioni"] == 8
    seg = Segment.objects.filter(document__version=base["v"]["registro"]).first()
    Mention.objects.create(segment=seg, entity=base["p"]["Tommaso"], start=0, end=1, surface="T.", provenance=Provenance.EDITION, resp="p")
    for v, gravita in ((base["v"]["cronaca"], "alta"), (None, "media")):
        Anomaly.objects.create(version=v, code="X", level="edizione", rule="prova", severity=gravita, target="t", message="m",
                               decision=Anomaly.Decision.DEFER)
    SourceVersion.objects.create(source=base["v"]["cronaca"].source, sha256="n" * 64, file_path="x",
                                 outcome=SourceVersion.Outcome.QUARANTENA)
    r = _insiemi(anonimo)
    portale, raccolta = r["portale", ""], r["raccolta", "Mezzogiorno"]
    assert portale["insieme"]["menzioni"] == 9 and portale["insieme"]["persone"]["in_piu_edizioni"] == 2
    assert portale["anomalie"]["da_rivedere"] == {"alta": 1, "media": 1}       # quelle dell'intera base solo nel portale
    assert raccolta["anomalie"]["da_rivedere"] == {"alta": 1}
    assert portale["trattenute"] == 1 and portale["esiti"] == {"accettato": 2}
    s = base["v"]["cronaca"].source
    s.attiva = False
    s.save()
    assert _insiemi(anonimo)["portale", ""]["edizioni"] == 1


@pytest.mark.req("REQ-QUA-08")
def test_le_deroghe_alle_soglie_valgono_per_la_raccolta_e_non_per_il_portale(base, anonimo):
    profilo = ThresholdProfile.objects.filter(is_default=True).first() or ThresholdProfile.objects.create(name="prova", is_default=True)
    Threshold.objects.create(profile=profilo, corpus=base["corpus"], indicator="persone_identificate", direction="min",
                             attention=0.2, critical=0.1)
    livello = {k: next(x["livello"] for x in i["indicatori"] if x["code"] == "persone_identificate") for k, i in _insiemi(anonimo).items()}
    assert livello["portale", ""] == "attenzione" and livello["raccolta", "Mezzogiorno"] == "ok"


@pytest.mark.req("REQ-QUA-08")
def test_portale_vuoto(db, anonimo):
    vuoto = anonimo.get("/api/qualita/").json()["insiemi"]
    assert len(vuoto) == 1 and vuoto[0]["edizioni"] == 0 and vuoto[0]["insieme"]["menzioni"] == 0
    assert anonimo.get(SCHEDA).status_code == 400


# ---------------------------------------------------------------- schede dei corpus
@pytest.mark.req("REQ-QUA-09")
def test_scheda_di_una_raccolta(base, anonimo):
    s = anonimo.get(SCHEDA, {"raccolta": "mezzogiorno"}).json()
    assert (s["genere"], s["ambito"]["nome"], s["ambito"]["descrizione"]) == ("corpus", "Mezzogiorno", "Fonti del Regno")
    assert s["indirizzo"] == "/qualita?raccolta=mezzogiorno" and s["tipi_documento"] == [{"tipo": "charta", "n": 1}]
    cronaca, registro = s["edizioni"]
    assert (cronaca["doi"], cronaca["licenza_aperta"], cronaca["persone"], cronaca["identificate"]) == ("10.0000/prova", True, 3, 1)
    assert (registro["doi"], registro["licenza_aperta"], registro["identificate"]) == ("", False, 1)
    fair = {x["codice"]: x for x in s["fair"]}
    assert [m["titolo"] for m in fair["doi"]["mancano"]] == ["Registro"] and fair["schema"]["non_verificabile"] == 1
    assert s["revisione"]["esiti"] == {"accettato": 2}
    # stesso contenuto, stessa impronta; un'altra scelta, un'altra impronta
    assert anonimo.get(SCHEDA, {"raccolta": "mezzogiorno"}).json()["impronta"] == s["impronta"]
    assert anonimo.get(SCHEDA, {"gruppo": base["gruppo"].pk}).json()["impronta"] != s["impronta"]
    una = anonimo.get(SCHEDA, {"fonti": str(base["v"]["registro"].source_id)}).json()
    assert una["ambito"]["nome"] == "Registro" and len(una["edizioni"]) == 1


@pytest.mark.req("REQ-QUA-09")
@pytest.mark.parametrize("domanda", [{"raccolta": "altra"}, {"gruppo": "99"}, {"gruppo": "x"}, {"fonti": "a,b"}, {"fonti": "999"}])
def test_un_ambito_che_non_c_e_si_dice(base, anonimo, domanda):
    r = anonimo.get(SCHEDA, domanda)
    assert r.status_code == 400 and r.json()["errore"]


@pytest.mark.req("REQ-QUA-09", "REQ-NF-23")
def test_a_chi_visita_nessuno_stato_della_revisione(base, anonimo, client_studioso, settings):
    a, b = (str(base["p"][x].pk) for x in ("Federico", "Pietro"))
    settings.ACCESSO_RISERVATO = True
    settings.SEZIONI_PUBBLICHE = ["fonti", "esplora"]
    assert anonimo.get("/api/qualita/").status_code == 401
    for path in (SCHEDA, "/api/esplora/scheda/"):
        s = anonimo.get(path).json()
        testo = json.dumps(s)
        for parola in ("revisione", "esiti", "anomalie_alte", "decisioni_riviste", "livello", "provvisorie", "riviste", "attenzione"):
            assert f'"{parola}' not in testo, (path, parola)
        assert s["insieme"]["persone"]["schede"] == 3 and a and b
    assert anonimo.get(SCHEDA, {"formato": "jsonld"}).status_code == 200


@pytest.mark.req("REQ-QUA-09", "REQ-NF-23")
def test_stessa_impronta_per_chi_visita_e_per_chi_lavora(base, anonimo, settings):
    aperta = anonimo.get(SCHEDA).json()
    settings.ACCESSO_RISERVATO = True
    settings.SEZIONI_PUBBLICHE = ["fonti"]
    visita = anonimo.get(SCHEDA).json()
    assert "revisione" in aperta and "revisione" not in visita
    assert aperta["impronta"] == visita["impronta"]


@pytest.mark.req("REQ-QUA-09")
def test_scheda_in_json_ld(base, anonimo):
    r = anonimo.get(SCHEDA, {"raccolta": "mezzogiorno", "formato": "jsonld"})
    assert r["Content-Type"].startswith("application/ld+json") and "attachment" in r["Content-Disposition"]
    d = json.loads(r.content)
    assert d["@type"] == "Dataset" and d["name"] == "Mezzogiorno" and d["temporalCoverage"] == "1229/1231"
    assert [e["name"] for e in d["isBasedOn"]] == ["Cronaca", "Registro"]
    assert d["isBasedOn"][0]["identifier"] == "https://doi.org/10.0000/prova" and "identifier" not in d["isBasedOn"][1]
    misure = {m["dqv:isMeasurementOf"]["skos:prefLabel"]: m["dqv:value"] for m in d["dqv:hasQualityMeasurement"]}
    assert misure["Persone identificate"] == 0.375
    assert "ORCID" not in d["creator"] and d["creator"]["sameAs"].endswith("0009-0004-0661-6516")
    assert "@example" not in r.content.decode() and "gmail" not in r.content.decode()


# ---------------------------------------------------------------- schede delle reti
@pytest.mark.req("REQ-QUA-09")
def test_scheda_della_rete_mostrata_da_esplora(base, anonimo):
    domanda = {"dal": "1200", "al": "1240"}
    s, rete = anonimo.get("/api/esplora/scheda/", domanda).json(), anonimo.get("/api/esplora/", domanda).json()
    assert s["genere"] == "rete" and s["costruzione"]["sha256"] == rete["sha256"]
    assert (s["struttura"]["nodi"], s["struttura"]["archi"]) == (rete["stats"]["nodi"], rete["stats"]["archi"]) == (3, 3)
    assert s["struttura"]["diametro"] == 1 and s["struttura"]["coesione"] == 1 and s["struttura"]["assortativita"] is None
    assert s["nodi"] == {"per_tipo": {"person": 3}, "identificati": 1, "menzioni": 5, "inferite": 0}
    assert s["indirizzo"] == "/qualita?tipo=rete&al=1240&dal=1200"
    assert [e["titolo"] for e in s["edizioni"]] == ["Cronaca", "Registro"] and s["ridotta"] is None
    assert anonimo.get("/api/esplora/scheda/", {"dal": "x"}).status_code == 400


@pytest.mark.req("REQ-QUA-09")
def test_scheda_di_una_rete_salvata_sulle_versioni_di_allora(base, anonimo):
    spec = NetworkSpec.objects.create(name="Corte", kinds=["person"], filters={})
    run = compute(spec, [base["v"]["cronaca"].pk])
    nuova = SourceVersion.objects.create(source=base["v"]["cronaca"].source, sha256="n" * 64, file_path="x",
                                         outcome=SourceVersion.Outcome.ACCETTATO)
    s = anonimo.get(f"/api/reti/{run.pk}/scheda/").json()
    assert s["ambito"]["nome"] == "Corte" and s["indirizzo"] == f"/qualita?rete={run.pk}"
    assert [e["id"] for e in s["edizioni"]] == [base["v"]["cronaca"].pk] != [nuova.pk]
    assert s["costruzione"]["sha256"] == run.sha256 and s["struttura"]["nodi"] == 3
    d = json.loads(anonimo.get(f"/api/reti/{run.pk}/scheda/", {"formato": "jsonld"}).content)
    assert {"@type": "PropertyValue", "name": "nodi", "value": 3} in d["variableMeasured"]
    assert anonimo.get("/api/reti/999/scheda/").status_code == 404


@pytest.mark.req("REQ-QUA-09", "REQ-MOD-09")
def test_la_vista_personale_si_dichiara_senza_mostrare_le_decisioni(base, studioso, client_studioso):
    from apps.prosopography.models import DecisionePersonale
    DecisionePersonale.objects.create(utente=studioso, entita=base["p"]["Tommaso"], tipo="escludi")
    s = client_studioso.get("/api/esplora/scheda/", {"vista": "personale"}).json()
    assert s["costruzione"]["vista_personale"] is True and "decisioni" not in s["costruzione"]["filtri"]
    assert client_studioso.get("/api/esplora/scheda/").json()["costruzione"]["vista_personale"] is False
