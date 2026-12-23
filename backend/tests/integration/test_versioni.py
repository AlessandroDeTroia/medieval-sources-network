"""Versioni di una fonte: confronto con la precedente (REQ-VAL-16), schema dichiarato (REQ-VAL-11) e
versione in uso, l'ultima salvo scelta motivata di un amministratore (REQ-AGG-08).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import zipfile

import pytest

from apps.networks import explore as exploration
from apps.networks.models import NetworkSpec
from apps.networks.services import compute
from apps.quality.controls import revalidate_version, run_all, validate_portal
from apps.quality.models import Anomaly
from apps.sources import versioni
from apps.sources.services import import_version
from rfm import schema as sc

RNG_LIBERO = """<grammar xmlns="http://relaxng.org/ns/structure/1.0"><start><element><anyName/>
<ref name="qualsiasi"/></element></start><define name="qualsiasi"><zeroOrMore><choice><attribute><anyName/></attribute>
<text/><element><anyName/><ref name="qualsiasi"/></element></choice></zeroOrMore></define></grammar>"""


def seconda_versione(fixture_path, tmp_path):
    t = fixture_path.read_text(encoding="utf-8")
    t = t.replace('<persName key="Gervasio de Matino" ref="#persona-3">Gervasius</persName>',
                  '<placeName key="Foggia" ref="#luogo-2">Gervasius</placeName>')
    t = t.replace("consilium dederunt", "consilium dedit")
    t = t.replace('<persName>Galvano Lancia</persName><idno type="URI">https://www.wikidata.org/wiki/Q9000002</idno>',
                  "<persName>Galvano Lancia</persName>")
    t = t.replace('ref="#persona-2" sameAs="https://www.wikidata.org/wiki/Q9000002"', 'ref="#persona-2"')
    p = tmp_path / "v2.xml"
    p.write_text(t, encoding="utf-8")
    return p


@pytest.mark.req("REQ-VAL-16", "REQ-AGG-02")
def test_la_nuova_versione_si_confronta_con_la_precedente(versione, fonte, fixture_path, tmp_path):
    assert versione.confronto == {}                                     # prima versione: niente da confrontare
    v2 = import_version(fonte, seconda_versione(fixture_path, tmp_path))
    c = v2.confronto
    assert c["precedente"] == versione.pk and not c["stesso_testo"]
    assert c["segmenti"]["testo_cambiato"] == 1
    assert c["menzioni"]["passaggi_di_tipo"] == {"person→place": 1}
    persi = {x["entita"]["etichetta"]: x["persi"] for x in c["entita"]["identificativi_persi"]}
    assert any("Q9000002" in x for x in persi["Galvano Lancia"])
    regole = set(Anomaly.objects.filter(version=v2, level="confronto").values_list("rule", flat=True))
    assert {"cambio_tipo_menzioni", "regressione_testo_cambiato", "regressione_identificativi"} <= regole
    a = Anomaly.objects.get(version=v2, rule="cambio_tipo_menzioni")
    assert a.decision == "rinviare" and a.evidence["a"]["tipo"] == "place"
    # le segnalazioni non escludono voci dalle reti: l'oggetto non è un'entità
    assert not a.target.startswith(fonte.slug)
    r = versioni.riassunto(c)
    assert r["cambio_tipo"] == 1 and r["segmenti_cambiati"] == 1 and r["identificativi_persi"] >= 1
    assert versioni.riassunto({}) is None


@pytest.mark.req("REQ-VAL-16")
def test_il_ricontrollo_conserva_le_anomalie_del_confronto(versione, fonte, fixture_path, tmp_path):
    v2 = import_version(fonte, seconda_versione(fixture_path, tmp_path))
    prima = set(Anomaly.objects.filter(version=v2, active=True).values_list("key", flat=True))
    run = revalidate_version(v2)
    assert run.error == "" or run.error is None
    dopo = set(Anomaly.objects.filter(version=v2, active=True).values_list("key", flat=True))
    assert prima == dopo
    v2.refresh_from_db()
    assert v2.confronto["precedente"] == versione.pk


@pytest.mark.req("REQ-VAL-16")
def test_indicatore_peggiorato_e_precedente_illeggibile(versione, fonte, fixture_path, tmp_path):
    versione.indicators = {**versione.indicators, "luoghi_identificati": 1.0, "integrita": 1.0}
    versione.save(update_fields=["indicators"])
    v2 = import_version(fonte, seconda_versione(fixture_path, tmp_path))
    assert v2.indicators["luoghi_identificati"] < 0.99
    assert Anomaly.objects.filter(version=v2, rule="regressione_indicatore",
                                  target="indicatore:luoghi_identificati").exists()
    assert any(x["codice"] == "luoghi_identificati" for x in v2.confronto["indicatori"])
    versione.stored_path.unlink()
    revalidate_version(v2)
    v2.refresh_from_db()
    assert "non si legge più" in v2.confronto["errore"]
    assert versioni.riassunto(v2.confronto)["errore"]


@pytest.mark.req("REQ-VAL-11")
def test_schema_dichiarato_entra_negli_indicatori(fonte, fixture_path, tmp_path, settings):
    t = fixture_path.read_text(encoding="utf-8").replace(
        "<teiCorpus", '<?xml-model href="https://esempio.org/libero.rng" schematypens="http://relaxng.org/ns/structure/1.0"?>'
                      '<?xml-model href="https://esempio.org/regole.sch" schematypens="http://purl.oclc.org/dsdl/schematron"?>'
                      "<teiCorpus", 1)
    p = tmp_path / "con-schema.xml"
    p.write_text(t, encoding="utf-8")
    cartella = versioni.cartella_schemi()
    sc.Schemi(cartella=cartella, scaricatore=lambda u: RNG_LIBERO.encode())._remoto("https://esempio.org/libero.rng")
    v = import_version(fonte, p)
    assert v.indicators["conformita_schema"] == 1.0
    assert v.schema["file_validi"] == 1
    assert {s["href"]: s["stato"] for s in v.schema["schemi"]} == {
        "https://esempio.org/libero.rng": "verificato", "https://esempio.org/regole.sch": "non verificabile"}
    assert Anomaly.objects.filter(version=v, rule="schema_non_verificabile").count() == 1
    assert any(i["code"] == "conformita_schema" and i["livello"] == "ok" for i in v.evaluation["indicatori"])


@pytest.mark.req("REQ-VAL-11")
def test_file_non_valido_in_un_archivio(tmp_path):
    z = tmp_path / "a.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("x.xml", "<?xml-model href='s.rng' schematypens='http://relaxng.org/ns/structure/1.0'?><a/>")
        f.writestr("s.rng", "<grammar xmlns='http://relaxng.org/ns/structure/1.0'><start><element name='b'><empty/></element></start></grammar>")
    e = versioni.verifica_schema(z)
    assert e["conformita"] == 0.0
    assert versioni.verifica_schema(tmp_path / "non-esiste.xml")["conformita"] is None


@pytest.mark.req("REQ-AGG-08", "REQ-AGG-07")
def test_vale_l_ultima_salvo_scelta_motivata(versione, fonte, fixture_path, tmp_path, amministratore):
    v2 = import_version(fonte, seconda_versione(fixture_path, tmp_path))
    assert versioni.in_uso(fonte) == v2 and versioni.versioni_in_uso() == [v2]
    assert exploration.latest_versions([fonte]) == [v2]
    with pytest.raises(ValueError):
        versioni.fissa(fonte, versione, "  ")                               # serve il motivo
    versioni.fissa(fonte, versione, "La 2 cambia gli etnonimi in luoghi: in attesa di verifica", amministratore)
    fonte.refresh_from_db()
    assert versioni.in_uso(fonte) == versione and versioni.versioni_in_uso([fonte]) == [versione]
    assert exploration.latest_versions([fonte]) == [versione]
    s = versioni.stato(fonte)
    assert s["fissata"] and s["ultima"] == v2.pk and s["in_uso"] == versione.pk and s["scelta_da"] == "admin"
    assert s["versioni"][0]["confronto"]["cambio_tipo"] == 1
    # i controlli del portale ricontrollano la versione in uso
    runs = run_all(portal=False)
    assert [r.version_id for r in runs] == [versione.pk]
    # scegliere l'ultima equivale a tornare alla regola
    versioni.fissa(fonte, v2, "")
    fonte.refresh_from_db()
    assert fonte.versione_in_uso is None and fonte.versione_motivo == ""
    other = type(fonte).objects.create(slug="altra", title="Altra", portal="Textor", connector="textor", kind="narrativa")
    with pytest.raises(ValueError):
        versioni.fissa(other, versione, "x")


@pytest.mark.req("REQ-AGG-08")
def test_pannello_versioni_in_uso_api(versione, fonte, fixture_path, tmp_path, anonimo, client_studioso,
                                      client_amministratore):
    v2 = import_version(fonte, seconda_versione(fixture_path, tmp_path))
    r = anonimo.get("/api/fonti/versioni-in-uso/")
    assert r.status_code == 200 and r.json()[0]["in_uso"] == v2.pk and not r.json()[0]["fissata"]
    url = f"/api/fonti/{fonte.pk}/versione-in-uso/"
    assert client_studioso.post(url, {"versione": versione.pk, "motivo": "x"}, format="json").status_code == 403
    assert client_amministratore.post(url, {"versione": versione.pk}, format="json").status_code == 400
    assert client_amministratore.post(url, {"versione": 999999, "motivo": "x"}, format="json").status_code == 400
    r = client_amministratore.post(url, {"versione": versione.pk, "motivo": "verifica in corso"}, format="json")
    assert r.status_code == 200 and r.json()["fissata"] and r.json()["motivo"] == "verifica in corso"
    r = client_amministratore.post(url, {"versione": None}, format="json")
    assert r.status_code == 200 and r.json()["in_uso"] == v2.pk
    d = anonimo.get(f"/api/versioni/{v2.pk}/").json()
    assert d["confronto"]["precedente"] == versione.pk and "schema" in d


@pytest.mark.req("REQ-AGG-07")
def test_reti_toccate_da_una_nuova_versione(versione, fonte, fixture_path, tmp_path, anonimo):
    url = "/api/versioni/{}/rete-cambiata/"
    assert anonimo.get(url.format(versione.pk)).json() == {"cambi": None}    # prima versione: niente da confrontare
    v2 = import_version(fonte, seconda_versione(fixture_path, tmp_path))      # «Gervasius» non è più una persona
    c = anonimo.get(url.format(v2.pk)).json()["cambi"]
    prima, dopo = (exploration._explore(exploration.parse({}), [v]) for v in (versione, v2))
    coppie = [{(a, b): w for a, b, w in r["edges"]} for r in (prima, dopo)]
    nodi = [{n[0] for n in r["nodes"]} for r in (prima, dopo)]
    assert c["precedente"] == versione.pk
    assert (c["persone"], c["legami"]) == (len(nodi[1]), len(coppie[1]))       # la rete che si apre in Esplora
    assert (c["persone_nuove"], c["persone_perse"]) == (len(nodi[1] - nodi[0]), len(nodi[0] - nodi[1]))
    assert (c["legami_nuovi"], c["legami_persi"]) == (len(coppie[1].keys() - coppie[0]), len(coppie[0].keys() - coppie[1]))
    assert c["legami_persi"] + c["legami_cambiati"] > 0
    assert 0 < len(c["piu_toccate"]) <= 5 and c["reti_personali"] >= len(c["piu_toccate"])
    assert "Gervasio de Matino" in {p["nome"] for p in c["piu_toccate"]}


@pytest.mark.req("REQ-AGG-07")
def test_file_diverso_ma_rete_uguale(versione, fonte, fixture_path, tmp_path, anonimo):
    copia = tmp_path / "v2.xml"
    copia.write_text(fixture_path.read_text(encoding="utf-8") + "\n<!-- v2 -->\n", encoding="utf-8")
    c = anonimo.get(f"/api/versioni/{import_version(fonte, copia).pk}/rete-cambiata/").json()["cambi"]
    assert c["reti_personali"] == c["persone_nuove"] == c["persone_perse"] == 0 and c["piu_toccate"] == []


@pytest.mark.req("REQ-VAL-51", "REQ-AGG-09")
def test_i_controlli_non_si_fermano_con_una_rete_di_una_fonte_disattivata(versione, fonte, amministratore):
    compute(NetworkSpec.objects.create(name="Persone", kinds=["person"]), [versione.pk])
    versioni.attiva(fonte, False, "importata per errore", amministratore)
    assert not validate_portal().error
    assert not Anomaly.objects.filter(rule="rete_su_versione_superata").exists()
