"""Concordanze tra documenti di edizioni diverse (REQ-VAL-32): proposte, tavole, decisioni, API.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from apps.sources.concordanze import TavolaNonValida, importa_tavola, proponi
from apps.sources.models import Concordanza, Document, Source
from apps.sources.services import import_version

pytestmark = pytest.mark.req("REQ-VAL-32")


@pytest.fixture
def due_edizioni(versione, fixture_path, tmp_path):
    """La stessa cronaca in una seconda edizione, con una grafia diversa in un nome."""
    xml = fixture_path.read_text(encoding="utf-8").replace("Gervasio de Matino", "Gervasius de Matino")
    f = tmp_path / "seconda.xml"
    f.write_text(xml + "\n<!-- seconda -->\n", encoding="utf-8")
    fonte = Source.objects.create(slug="seconda", title="Seconda edizione", portal="Textor", connector="textor",
                                  kind=Source.Kind.NARRATIVA)
    return versione, import_version(fonte, f)


def test_proposte_tra_edizioni_e_nessuna_riproposta(due_edizioni):
    prima, seconda = due_edizioni
    esito = proponi()
    assert esito["nuove"] == esito["coppie"] == Document.objects.filter(version=prima).count() == 2
    for c in Concordanza.objects.all():                               # ogni documento con la sua copia, non con l'altro
        assert {c.documento_a.version_id, c.documento_b.version_id} == {prima.pk, seconda.pk}
        assert c.documento_a.xml_id == c.documento_b.xml_id
    c = Concordanza.objects.first()
    assert (c.origine, c.stato, c.relazione) == ("proposta", "proposta", "copia")   # tra cronache: testo ripreso
    assert c.evidenza["contenimento_del_testo"] > .9 and c.evidenza["motivo"].startswith("testo contenuto")
    assert c.tavola == "rfm.concordanze 0.1"
    Concordanza.objects.update(stato=Concordanza.Stato.RIFIUTATA)
    assert proponi()["nuove"] == 0                                    # le coppie rifiutate non tornano
    assert set(Concordanza.objects.values_list("stato", flat=True)) == {"rifiutata"}


def test_tavola_di_concordanza(due_edizioni, tmp_path):
    prima, _ = due_edizioni
    doc = Document.objects.filter(version=prima).first().xml_id
    tavola = tmp_path / "tavola.csv"
    tavola.write_text(f"fonte_a,documento_a,fonte_b,documento_b,relazione,nota\n"
                      f"cronaca-prova,{doc},seconda,{doc},copia,Edizione 1950 p. 12\n"
                      f"cronaca-prova,{doc},seconda,manca,,\n", encoding="utf-8")
    esito = importa_tavola(tavola, "Concordanza di prova (1950)")
    assert esito == {"importate": 1, "gia_presenti": 0, "non_trovate": [3]}
    c = Concordanza.objects.get()
    assert (c.origine, c.stato, c.relazione, c.tavola, c.motivazione) == (
        "tavola", "accettata", "copia", "Concordanza di prova (1950)", "Edizione 1950 p. 12")
    assert importa_tavola(tavola, "Concordanza di prova (1950)")["gia_presenti"] == 1
    assert proponi()["nuove"] == 1                                    # la coppia della tavola non si ripropone
    out = StringIO()
    call_command("importa_concordanze", str(tavola), "--nome", "Concordanza di prova (1950)", stdout=out)
    assert "già presenti: 1 (righe non trovate: 3)" in out.getvalue()
    sbagliata = tmp_path / "sbagliata.csv"
    sbagliata.write_text("fonte_a,documento_a\nx,y\n", encoding="utf-8")
    with pytest.raises(TavolaNonValida, match="mancano le colonne: documento_b, fonte_b"):
        importa_tavola(sbagliata, "x")
    with pytest.raises(CommandError):
        call_command("importa_concordanze", str(tmp_path / "non-c-e.csv"), "--nome", "x")
    relazione = tmp_path / "relazione.csv"
    relazione.write_text(f"fonte_a,documento_a,fonte_b,documento_b,relazione\ncronaca-prova,{doc},seconda,{doc},parente\n",
                         encoding="utf-8")
    with pytest.raises(TavolaNonValida, match="relazione sconosciuta"):
        importa_tavola(relazione, "x")


def test_api_e_decisione_solo_amministratori(due_edizioni, anonimo, client_studioso, client_amministratore):
    out = StringIO()
    call_command("proponi_concordanze", stdout=out)
    assert "nuove proposte: 2" in out.getvalue()
    c = Concordanza.objects.order_by("pk").first()
    lista = anonimo.get("/api/concordanze/?stato=proposta").json()["results"]
    assert lista[0]["documento_a"]["fonte"] in ("cronaca-prova", "seconda") and lista[0]["evidenza"]["data"] == "manca"
    assert len(anonimo.get(f"/api/concordanze/?documento={c.documento_b_id}").json()["results"]) == 1
    assert len(anonimo.get("/api/concordanze/").json()["results"]) == 2
    assert anonimo.get("/api/concordanze/?documento=999999").json()["results"] == []
    url = f"/api/concordanze/{c.pk}/decidi/"
    assert client_studioso.post(url, {"esito": "accettata", "motivazione": "x"}).status_code == 403
    assert client_amministratore.post(url, {"esito": "accettata"}).status_code == 400
    assert client_amministratore.post(url, {"esito": "forse", "motivazione": "x"}).status_code == 400
    assert client_amministratore.post(url, {"esito": "accettata", "motivazione": "x", "relazione": "zio"}).status_code == 400
    r = client_amministratore.post(url, {"esito": "accettata", "motivazione": "stesso testo", "relazione": "copia"}, format="json")
    assert r.status_code == 200 and r.json()["stato"] == "accettata" and r.json()["decisa_da"] == "admin"
    assert r.json()["relazione"] == "copia"
    assert client_amministratore.post(url, {"esito": "rifiutata", "motivazione": "x"}).status_code == 400
    assert str(Concordanza.objects.get(pk=c.pk)).endswith("(copia o inserto, accettata)")


def test_moduli_nel_registro_dei_plugin():
    from apps.quality.portal import duplicates
    from rfm import plugins
    assert plugins.get("enricher", "concordanze-documenti").factory() is proponi
    assert plugins.get("rule", "abbinamento-persone").factory() is duplicates
    assert "Broder 1997" in plugins.get("enricher", "concordanze-documenti").references


def test_tra_fonti_documentarie_la_proposta_e_lo_stesso_atto(due_edizioni):
    Source.objects.update(kind=Source.Kind.DOCUMENTARIA)
    proponi()
    assert set(Concordanza.objects.values_list("relazione", flat=True)) == {"stesso_atto"}


# ------------------------------------------------- nella casella delle proposte e nelle reti
CODA = "/api/proposte/coda/"


def test_le_proposte_si_decidono_dalla_casella_anche_cambiando_la_relazione(due_edizioni, client_amministratore,
                                                                            client_studioso):
    prima, seconda = due_edizioni
    proponi()
    d = client_amministratore.get(CODA, {"tipi": "concordanza"}).json()
    assert d["per_tipo"]["concordanza"] == 2 and d["totale"] == 2
    v = d["risultati"][0]
    assert v["tipo"] == "concordanza" and v["stato"] == "attesa" and v["autore"] == "rfm.concordanze 0.1"
    assert v["fonte"] == f"{prima.source.title} ↔ Seconda edizione"
    assert v["dettaglio"]["estratti"]["a"] and v["dettaglio"]["evidenza"]["motivo"]
    assert {r["codice"] for r in v["dettaglio"]["relazioni_possibili"]} == {"stesso_atto", "regesto", "copia", "citato"}
    assert client_amministratore.get("/api/proposte/da-decidere/").json()["concordanze"] == 2
    # filtri: per fonte (una delle due), per testo, per scheda citata in uno dei documenti
    assert client_amministratore.get(CODA, {"tipi": "concordanza", "fonte": seconda.source_id}).json()["totale"] == 2
    assert client_amministratore.get(CODA, {"tipi": "concordanza", "q": "nessun titolo così"}).json()["totale"] == 0
    # chi non amministra non le vede
    assert "concordanza" not in client_studioso.get(CODA).json()["per_tipo"]
    # la motivazione serve sempre; la relazione si può cambiare accettando
    no = client_amministratore.post(f"{CODA}decidi/", {"voci": [v["voce"]], "esito": "accetta"}, format="json").json()
    assert no["errori"][0]["errore"] == "serve una motivazione"
    assert client_amministratore.post(f"{CODA}decidi/", {"voci": [v["voce"]], "esito": "accetta", "motivazione": "x",
                                                         "relazione_concordanza": "zio"}, format="json").status_code == 400
    ok = client_amministratore.post(f"{CODA}decidi/", {"voci": [v["voce"]], "esito": "accetta", "motivazione": "stesso atto",
                                                       "relazione_concordanza": "stesso_atto"}, format="json").json()
    assert ok["decise"] == [v["voce"]]
    c = Concordanza.objects.get(pk=v["id"])
    assert (c.stato, c.relazione, c.motivazione, c.decisa_da.username) == ("accettata", "stesso_atto", "stesso atto", "admin")
    # una fonte disattivata porta fuori dalla casella le sue concordanze
    Source.objects.filter(pk=seconda.source_id).update(attiva=False)
    assert client_amministratore.get(CODA, {"tipi": "concordanza", "stato": ""}).json()["totale"] == 0


def test_nelle_reti_lo_stesso_atto_in_due_edizioni_conta_una_volta(due_edizioni, client_amministratore):
    from apps.factoids.models import Mention
    from apps.networks.services import atti_concordanti, collect_units, graph_from_units
    prima, seconda = due_edizioni
    versioni = [prima, seconda]
    # le schede della seconda edizione unite a quelle della prima, come dopo l'abbinamento delle persone
    della_prima = dict(Mention.objects.filter(segment__document__version=prima).values_list("source_key", "entity_id"))
    for m in Mention.objects.filter(segment__document__version=seconda):
        m.entity_id = della_prima.get(m.source_key, m.entity_id)
        m.save(update_fields=["entity"])
    separate = graph_from_units(collect_units(versioni, ["person"], "document"))
    proponi()
    in_attesa = graph_from_units(collect_units(versioni, ["person"], "document"))
    assert sorted(in_attesa.edges(data="weight")) == sorted(separate.edges(data="weight"))   # le proposte non contano
    Concordanza.objects.update(stato=Concordanza.Stato.ACCETTATA)
    u = collect_units(versioni, ["person"], "document")
    assert len(u.concordanze) == 2 and len(set(u.atto.values())) == 2
    unite = graph_from_units(u)
    assert unite.graph["atti_concordanti"] == 2 and unite.graph["documenti_concordanti"] == 4
    assert any(w > 1 for _, _, w in separate.edges(data="weight"))
    for a, b, w in separate.edges(data="weight"):              # la stessa cronaca due volte: conta una volta
        assert unite[a][b]["weight"] == (w + 1) // 2
    tenute = graph_from_units(collect_units(versioni, ["person"], "document", filters={"concordanze": "separate"}))
    assert sorted(tenute.edges(data="weight")) == sorted(separate.edges(data="weight"))
    # «citato nell'altro» non è lo stesso atto
    Concordanza.objects.update(relazione=Concordanza.Relazione.CITATO)
    assert atti_concordanti(set(u.document.values())) == ({}, [])
    Concordanza.objects.update(relazione=Concordanza.Relazione.COPIA)
    # in Esplora: dichiarate nell'impronta e nelle statistiche; «concordanze=separate» le tiene separate
    d = client_amministratore.get("/api/esplora/", {"unita": "document"}).json()
    assert d["stats"]["atti_concordanti"] == 2 and d["params"]["concordanze"] and d["filtri"]["concordanze"] == "unite"
    s = client_amministratore.get("/api/esplora/", {"unita": "document", "concordanze": "separate"}).json()
    assert "atti_concordanti" not in s["stats"] and s["filtri"]["concordanze"] == "separate" and s["sha256"] != d["sha256"]


def test_nel_lettore_ogni_documento_porta_le_sue_concordanze(due_edizioni, client_studioso, client_amministratore):
    prima, seconda = due_edizioni
    proponi()
    c = Concordanza.objects.order_by("pk").first()
    testo = lambda cl: {d["id"]: d["concordanze"] for d in cl.get(f"/api/versioni/{prima.pk}/testo/").json()["documents"]}
    assert all(v == [] for v in testo(client_studioso).values())               # le proposte solo a chi amministra
    gemelli = testo(client_amministratore)
    qui = c.documento_a_id if c.documento_a.version_id == prima.pk else c.documento_b_id
    li = c.documento_b if qui == c.documento_a_id else c.documento_a
    assert gemelli[qui] == [{"id": c.pk, "relazione": "copia", "relazione_etichetta": "copia o inserto", "stato": "proposta",
                             "origine": "proposta", "tavola": "rfm.concordanze 0.1", "documento": li.pk,
                             "versione": seconda.pk, "titolo": li.title or li.xml_id, "fonte": "Seconda edizione"}]
    Concordanza.objects.filter(pk=c.pk).update(stato=Concordanza.Stato.ACCETTATA)
    assert testo(client_studioso)[qui][0]["stato"] == "accettata"
    Source.objects.filter(pk=seconda.source_id).update(attiva=False)             # fonte disattivata: il legame sparisce
    assert testo(client_studioso)[qui] == []
