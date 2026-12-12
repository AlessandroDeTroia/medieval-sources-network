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
