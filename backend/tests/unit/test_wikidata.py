"""Lettura dei dati biografici da Wikidata, senza rete (REQ-ARR-20).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest

from rfm import wikidata as wd


def tempo(t: str, precisione: int = 9, calendario: str = wd.GIULIANO) -> dict:
    return {"time": t, "precision": precisione, "calendarmodel": calendario}


def claim(prop: str, valore, rango: str = "normal", riferimenti: int = 0, qualificatori: dict | None = None) -> dict:
    snak = {"snaktype": "value", "property": prop, "datavalue": {"value": valore}}
    c = {"mainsnak": snak, "rank": rango, "references": [{}] * riferimenti}
    if qualificatori:
        c["qualifiers"] = {p: [{"snaktype": "value", "datavalue": {"value": v}}] for p, v in qualificatori.items()}
    return c


def elemento(**claims) -> dict:
    return {"claims": claims, "lastrevid": 99}


@pytest.mark.req("REQ-ARR-20")
@pytest.mark.parametrize("valore,atteso", [
    (tempo("+1232-00-00T00:00:00Z"), (1232, 1232, "anno", None)),
    (tempo("+1266-02-26T00:00:00Z", 11), (1266, 1266, "giorno", "1266-02-26")),
    (tempo("+1266-02-00T00:00:00Z", 10), (1266, 1266, "mese", None)),
    (tempo("+1230-00-00T00:00:00Z", 8), (1230, 1239, "decennio", None)),
    (tempo("+1300-00-00T00:00:00Z", 7), (1201, 1300, "secolo", None)),
    (tempo("+1201-00-00T00:00:00Z", 7), (1201, 1300, "secolo", None)),
    (tempo("+1000-00-00T00:00:00Z", 6), (1, 1000, "millennio", None)),
    (tempo("-0044-03-15T00:00:00Z", 11), (-44, -44, "giorno", None)),
    (tempo("+1266-02-30T00:00:00Z", 11), (1266, 1266, "giorno", None)),
])
def test_date_come_intervalli_secondo_la_precisione(valore, atteso):
    t = wd.intervallo(valore)
    assert (t["da"], t["a"], t["precisione"], t["data"]) == atteso


@pytest.mark.req("REQ-ARR-20")
def test_calendario_e_valori_non_leggibili():
    assert wd.intervallo(tempo("+1232-00-00T00:00:00Z"))["calendario"] == "giuliano"
    assert wd.intervallo(tempo("+1932-00-00T00:00:00Z", 9, wd.GREGORIANO))["calendario"] == "gregoriano"
    assert wd.intervallo({"time": "ieri"}) is None
    assert wd.intervallo(None) is None
    assert wd.intervallo(tempo("+1232-00-00T00:00:00Z", 3)) is None


@pytest.mark.req("REQ-ARR-20")
def test_deprecate_escluse_e_preferite_prima():
    e = elemento(P569=[claim("P569", tempo("+1230-00-00T00:00:00Z"), "deprecated"),
                       claim("P569", tempo("+1231-00-00T00:00:00Z")),
                       claim("P569", tempo("+1232-00-00T00:00:00Z"), "preferred", 2)])
    nascite = [d for d in wd.estrai(e) if d["tipo"] == "nascita"]
    assert [(d["tempo"]["da"], d["rango"], d["riferimenti"]) for d in nascite] == [(1232, "preferred", 2)]
    solo_normali = elemento(P570=[claim("P570", tempo("+1266-00-00T00:00:00Z")),
                                  claim("P570", tempo("+1250-00-00T00:00:00Z"), "deprecated")])
    assert [d["tempo"]["da"] for d in wd.estrai(solo_normali)] == [1266]


@pytest.mark.req("REQ-ARR-20")
def test_cariche_eventi_e_parentele_con_qualificatori():
    e = elemento(
        P39=[claim("P39", {"id": "Q1"}, qualificatori={"P580": tempo("+1258-08-10T00:00:00Z", 11),
                                                      "P582": tempo("+1266-00-00T00:00:00Z")})],
        P1344=[claim("P1344", {"id": "Q2"}, qualificatori={"P585": tempo("+1266-00-00T00:00:00Z")})],
        P22=[claim("P22", {"id": "Q3"}, riferimenti=1)],
        P26=[{"mainsnak": {"snaktype": "somevalue"}, "rank": "normal"}],      # coniuge sconosciuto: niente
        P40=[claim("P40", "non un elemento")],
    )
    dati = {d["proprieta"]: d for d in wd.estrai(e)}
    assert set(dati) == {"P39", "P1344", "P22"}
    assert dati["P39"]["tipo"] == "carica" and dati["P39"]["inizio"]["data"] == "1258-08-10" and dati["P39"]["fine"]["a"] == 1266
    assert dati["P1344"]["tipo"] == "evento" and dati["P1344"]["tempo"]["da"] == 1266 and "inizio" not in dati["P1344"]
    assert dati["P22"] == {"proprieta": "P22", "rango": "normal", "riferimenti": 1, "tipo": "parentela",
                           "rapporto": "padre", "oggetto": "Q3"}


@pytest.mark.req("REQ-ARR-20")
def test_etichetta_nelle_lingue_preferite():
    assert wd.etichetta({"labels": {"en": {"value": "Manfred"}, "it": {"value": "Manfredi"}}}) == "Manfredi"
    assert wd.etichetta({"labels": {"de": {"value": "Manfred"}}}) == "Manfred"
    assert wd.etichetta({}) == ""


@pytest.mark.req("REQ-ARR-20")
def test_leggi_a_gruppi_con_etichette_degli_oggetti_e_elementi_mancanti():
    richieste = []

    def fetch(ids, props):
        richieste.append((tuple(ids), props))
        if props == "labels":
            return {"entities": {q: {"labels": {"it": {"value": f"nome {q}"}}} for q in ids}}
        return {"entities": {"Q10": elemento(P22=[claim("P22", {"id": "Q3"})]), "Q11": {"id": "Q11", "missing": ""}}}

    out = wd.leggi(["Q11", "Q10", "Q10", ""], fetch=fetch, pause=0)
    assert out["Q11"] is None
    assert out["Q10"]["revisione"] == 99
    assert out["Q10"]["dati"][0]["etichetta"] == "nome Q3"
    assert richieste == [(("Q10", "Q11"), "claims|info"), (("Q3",), "labels")]


@pytest.mark.req("REQ-ARR-21")
def test_identificativi_viaf_e_gnd_solo_se_ben_scritti():
    e = elemento(P214=[claim("P214", "12345", riferimenti=1), claim("P214", "non un codice")],
                 P227=[claim("P227", "11857708X"), claim("P227", "4079163-4", "deprecated")])
    assert [(d["rapporto"], d["codice"], d["riferimenti"]) for d in wd.estrai(e)] == [("viaf", "12345", 1), ("gnd", "11857708X", 0)]


@pytest.mark.req("REQ-ARR-21")
@pytest.mark.parametrize("fatto,atteso", [
    ({"inizio": {"da": 1258, "a": 1258}}, False),
    ({"inizio": {"da": 1267, "a": 1267}}, False),                  # un anno di margine, come nei controlli
    ({"tempo": {"da": 1300, "a": 1300}}, True),
    ({"inizio": {"da": 1200, "a": 1200}, "fine": {"da": 1210, "a": 1210}}, True),
    ({"fine": {"da": 1210, "a": 1210}}, True),
    ({}, False),
])
def test_fatti_fuori_dalla_vita(fatto, atteso):
    dati = [{"tipo": "nascita", "tempo": {"da": 1232, "a": 1232}}, {"tipo": "morte", "tempo": {"da": 1266, "a": 1266}}]
    assert wd.fuori_dalla_vita(fatto, dati) is atteso
    assert wd.fuori_dalla_vita(fatto, []) is False
