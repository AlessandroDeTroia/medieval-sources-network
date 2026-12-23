"""Lettura della genealogia del Norman Sicily Project, senza rete (REQ-ARR-34).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest

from rfm import normansicily as ns


def persona(codice: str, nome: str, q: str = "", tipo: str = "Man", **prop) -> dict:
    """Un nodo come nel file del progetto (JSON-LD espanso). ``prop``: nome della proprietà → valori."""
    n = {"@id": ns.PERSONA + codice, "@type": [ns.NSP + tipo], ns.ETICHETTA: [{"@value": nome}]}
    if q:
        n[ns.UGUALE] = [{"@id": f"http://www.wikidata.org/entity/{q}"}]
    for k, valori in prop.items():
        if k.startswith("is"):
            n[ns.NSP + k] = [{"@id": ns.PERSONA + v} for v in valori]
        else:
            n[ns.SCHEMA + k] = [{"@value": v} for v in valori]
    return n


def matrimonio(lui: str, lei: str) -> dict:
    return {"@id": f"{ns.PERSONA}{lui}#marriage-1", "@type": [ns.NSP + "Marriage"],
            ns.NSP + "hasMalePartner": [{"@id": ns.PERSONA + lui}], ns.NSP + "hasFemalePartner": [{"@id": ns.PERSONA + lei}]}


@pytest.mark.req("REQ-ARR-34")
@pytest.mark.parametrize("testo,atteso", [
    ("1154", (1154, 1154, "anno", None)),
    ("16 Apr 1118", (1118, 1118, "giorno", "1118-04-16")),
    ("November 11, 1111", (1111, 1111, "giorno", "1111-11-11")),
    ("Sep 1092", (1092, 1092, "mese", None)),
    ("ca. 1072", (1072 - ns.CIRCA, 1072 + ns.CIRCA, "circa", None)),
    ("ca. 29 Aug 1145", (1145 - ns.CIRCA, 1145 + ns.CIRCA, "circa", None)),
    ("before 1089", (None, 1089, "prima di", None)),
    ("bef. Sept. 1092", (None, 1092, "prima di", None)),
    ("by Aug 1155", (None, 1155, "prima di", None)),
    ("after1103", (1103, None, "dopo", None)),
    ("afterSept 1127", (1127, None, "dopo", None)),
    ("1130 - 1132", (1130, 1132, "intervallo", None)),
    ("16 Mar 1138 - 16 Mar 1142", (1138, 1142, "intervallo", None)),
    ("9/8/1087", (1087, 1087, "anno", None)),
    ("31 Feb 1100", (1100, 1100, "anno", None)),
    ("1142 - 1138", (None, None, "non letta", None)),
    ("12th century", (None, None, "non letta", None)),
    ("4 Foo 1100", (None, None, "non letta", None)),
])
def test_date_come_intervalli_con_il_testo_del_progetto(testo, atteso):
    t = ns.data(testo)
    assert (t["da"], t["a"], t["precisione"], t["data"]) == atteso and t["testo"] == testo


@pytest.mark.req("REQ-ARR-34")
def test_parentele_nei_due_versi_senza_doppi_e_solo_persone_con_qid():
    grafo = [
        persona("1", "Roger I", "Q1", isFatherOf=["3"], isBrotherOf=["5"], honorificSuffix=["Count of Sicily"]),
        persona("2", "Adelasia", "Q2", "Woman", isMotherOf=["3"], birthDate=["ca. 1072"]),
        persona("3", "Roger II", "Q3"),
        persona("4", "Unnamed", "", "Woman", isSisterOf=["1"]),
        persona("5", "Serlo", "", isBrotherOf=["1"]),
        persona("6", "Doppio", "Q9"), persona("7", "Doppio", "Q9"),
        matrimonio("1", "2"),
    ]
    p = ns.leggi(grafo)
    assert set(p) == {"Q1", "Q2", "Q3"}                      # senza QID, o con un QID di due persone, si salta
    legami = {q: {(d["rapporto"], d["oggetto"]) for d in x["dati"] if d["tipo"] == "parentela"} for q, x in p.items()}
    assert legami["Q3"] == {("padre", "Q1"), ("madre", "Q2")}
    assert legami["Q2"] == {("figlio o figlia", "Q3"), ("coniuge", "Q1")}
    assert legami["Q1"] == {("figlio o figlia", "Q3"), ("coniuge", "Q2"), ("fratello o sorella", "nsp:5")}   # non «Unnamed»
    assert len([d for d in p["Q1"]["dati"] if d["tipo"] == "parentela"]) == 3
    assert [d["etichetta"] for d in p["Q1"]["dati"] if d["tipo"] == "carica"] == ["Count of Sicily"]


@pytest.mark.req("REQ-ARR-34")
def test_un_file_senza_persone_e_un_errore():
    with pytest.raises(ValueError, match="formato"):
        ns.leggi([{"@id": "x", "@type": ["altro"]}])
