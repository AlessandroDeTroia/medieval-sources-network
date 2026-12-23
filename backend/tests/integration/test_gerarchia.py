"""Ordine degli archivi esterni: opzione, Esplora, controlli, omonimi e scheda (REQ-ARR-35).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest

from apps.prosopography import gerarchia
from apps.prosopography.models import DatoEsterno, Entity, OpzioniModulo
from apps.quality.portal import wikidata_coherence
from apps.sources.disambiguazione import _vite
from tests.integration.test_persone_in_vita import atti, data_esterna, esplora  # noqa: F401  (atti è una fixture)

pytestmark = pytest.mark.req("REQ-ARR-35")
INDIRIZZO = "/api/moduli/rule/gerarchia-archivi/"
NS, WD = "norman-sicily", "wikidata"


def del_progetto(persona, tipo, da, a=None):
    d = data_esterna(persona, tipo, da, a)
    d.archivio = NS
    d.save()
    return d


@pytest.fixture
def discordi(atti):  # noqa: F811
    """Federico morto nel 1250 per Wikidata e nel 1256 per il progetto."""
    del_progetto(atti["Federico"], "morte", 1256)
    return atti


def test_cambiare_l_ordine_cambia_subito_la_rete(discordi, client_amministratore):
    def rete():
        return client_amministratore.get("/api/esplora/?dal=1255&al=1255&vita=possibili").json()
    federico = str(discordi["Federico"].pk)
    prima = rete()                                                        # predefinito: prima il progetto
    assert prima["vita"]["date"][federico]["a"] == 1256 and prima["vita"]["tolte_totale"] == 0
    assert prima["vita"]["date"][federico]["archivi"] == [NS, WD]          # la nascita la dà solo Wikidata
    assert client_amministratore.post(INDIRIZZO, {"ordine": [WD, NS]}, format="json").status_code == 200
    dopo = rete()                                                         # la risposta in cache non vale più
    assert [x["label"] for x in dopo["vita"]["tolte"]] == ["Federico"] and dopo["vita"]["tolte"][0]["a"] == 1250
    assert prima["params"]["date_di_vita"] != dopo["params"]["date_di_vita"]
    client_amministratore.delete(INDIRIZZO)
    assert rete()["vita"]["tolte_totale"] == 0


def test_controlli_e_omonimi_usano_lo_stesso_ordine(discordi, client_amministratore):
    def fuori():
        return [f.message for f in wikidata_coherence() if f.rule == "menzione_dopo_la_morte"
                and f.target == f"entita-{discordi['Federico'].pk}"]
    assert fuori() == [] and _vite({})[discordi["Federico"].pk] == (1194, 1256)
    client_amministratore.post(INDIRIZZO, {"ordine": [WD, NS]}, format="json")
    messaggio, = fuori()
    assert "(1250) secondo Wikidata (es." in messaggio
    assert _vite({})[discordi["Federico"].pk] == (1194, 1250)


def test_una_data_rifiutata_lascia_il_posto_al_secondo(discordi):
    DatoEsterno.objects.filter(archivio=NS).update(stato=DatoEsterno.Stato.RIFIUTATO)
    assert gerarchia.date_di_vita()[discordi["Federico"].pk]["morte"] == [(WD, "morte", 1250, 1250)]


def test_le_date_di_una_scheda_ricondotta_contano_per_la_principale(discordi):
    doppia = Entity.objects.create(kind="person", label="Federicus", merged_into=discordi["Manfredi"])
    del_progetto(doppia, "morte", 1270)
    assert gerarchia.riepilogo()["discordi"] == 2
    r = esplora("dal=1255&al=1255")
    assert r["vita"]["date"][str(discordi["Manfredi"].pk)]["a"] == 1270


def test_la_scheda_mostra_tutto_e_segna_la_data_usata(discordi, anonimo):
    def date_(cosa):
        return {(d["archivio"], d["tipo"]): d["prevale"] for d in
                anonimo.get(f"/api/entita/{discordi['Federico'].pk}/esterni/").json() if d["tipo"] == cosa}
    assert date_("morte") == {(NS, "morte"): True, (WD, "morte"): False}
    assert date_("nascita") == {(WD, "nascita"): None}


def test_riquadro_solo_per_amministratori(discordi, client_amministratore, anonimo):
    assert anonimo.get("/api/arricchimenti/gerarchia/").status_code in (401, 403)
    assert anonimo.post(INDIRIZZO, {"ordine": [WD, NS]}, format="json").status_code == 403
    r = client_amministratore.get("/api/arricchimenti/gerarchia/").json()
    assert [(a["archivio"], a["persone"]) for a in r["archivi"]] == [(NS, 1), (WD, 2)]
    assert r["discordi"] == 1 and r["aggiornata_da"] is None
    for sbagliato in ([WD], [WD, WD], [WD, NS, "altro"], "wikidata"):
        assert client_amministratore.post(INDIRIZZO, {"ordine": sbagliato}, format="json").status_code == 400
    client_amministratore.post(INDIRIZZO, {"ordine": [WD, NS]}, format="json")
    r = client_amministratore.get("/api/arricchimenti/gerarchia/").json()
    assert [a["archivio"] for a in r["archivi"]] == [WD, NS] and r["aggiornata_da"] == "admin"


def test_un_archivio_aggiunto_dopo_va_in_fondo_senza_perdere_l_ordine_scelto(db):
    OpzioniModulo.objects.create(tipo="rule", nome="gerarchia-archivi", valori={"ordine": [WD]})     # NS non c'era
    assert gerarchia.ordine() == [WD, NS]
    OpzioniModulo.objects.update(valori={"ordine": ["tolto", WD, NS]})
    assert gerarchia.ordine() == [WD, NS]
