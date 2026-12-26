"""Chi fa che cosa a chi nelle cronache: regole, segno, tentativi, rotture e gruppi (REQ-ARR-22).

I passi con i nomi veri vengono dalle edizioni di Textor provate in docs/relazioni-dalle-cronache.md, accorciati; gli altri sono
costruiti per isolare una regola.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import json

import pytest

from rfm import azioni, relazioni
from tests.unit.test_relazioni import segmento

pytestmark = pytest.mark.req("REQ-ARR-22")
P, G, L = "person", "group", "place"


def lette(testo, *menzioni):
    return [(a.tipo, a.soggetto, a.oggetto, a.valore) for a in azioni.azioni(*segmento(testo, *menzioni))]


@pytest.mark.parametrize("testo,menzioni,atteso", [
    # attivo, con l'oggetto prima o dopo
    ("Quod rex Heinricus Sclavos subiugavit.", [("Heinricus", P, "H"), ("Sclavos", G, "S")], ("agisce-contro", "H", "S", "vittoria")),
    ("Alexander III excommunicavit Fredericum primum imperatorem", [("Alexander III", P, "A"), ("Fredericum primum", P, "F")],
     ("agisce-contro", "A", "F", "scomunica")),
    # passivo: agisce chi è all'ablativo
    ("Boamundus a Turchis captus est, et Godefredus electus est.", [("Boamundus", P, "B"), ("Turchis", G, "T")],
     ("agisce-contro", "T", "B", "cattura")),
    # preposizioni
    ("prefatus rex Balduinus pugnavit cum Salahadino", [("Balduinus", P, "B"), ("Salahadino", P, "S")],
     ("agisce-contro", "B", "S", "battaglia")),
    ("Boamundus pacem cum Alexio fecit et rediit in Apuliam.", [("Boamundus", P, "B"), ("Alexio", P, "A")],
     ("si-accorda-con", "B", "A", "pace o alleanza")),
    # influenza e comunicazione
    ("Ferdinandum Troiani invitant, misso qui", [("Ferdinandum", P, "F"), ("Troiani", G, "T")], ("influenza", "T", "F", "richiesta")),
    ("Darius statim scripsit Alexandro hoc modo", [("Darius", P, "D"), ("Alexandro", P, "A")], ("comunica-con", "D", "A", "lettera")),
    # grafie medievali
    ("Karolus Petrum uicit.", [("Karolus", P, "K"), ("Petrum", P, "P")], ("agisce-contro", "K", "P", "vittoria")),
])
def test_chi_agisce_e_verso_chi(testo, menzioni, atteso):
    assert lette(testo, *menzioni) == [atteso]


def test_il_segno_distingue_aiuto_e_ostilita():
    def segno(testo, *m):
        return [a.segno for a in azioni.azioni(*segmento(testo, *m))]
    k, p = ("Karolus", P, "K"), ("Petrum", P, "P")
    assert segno("Karolus Petrum cepit.", k, p) == [-1]
    assert segno("Karolus Petrum adiuvit.", k, p) == [1]
    assert segno("Karolus Petrum rogavit.", k, p) == [0]


def test_un_giuramento_rifiutato_non_e_una_fedelta():
    m = [("Petrus", P, "P"), ("Karolo", P, "K")]
    assert lette("Petrus Karolo fidelitatem iuravit.", *m) == [("giura-fedelta-a", "P", "K", "giuramento o omaggio")]
    assert lette("Petrus Karolo fidelitatem iurare noluit.", *m) == [("rifiuta-fedelta-a", "P", "K", "fedeltà rifiutata")]


def test_un_tentativo_si_dichiara():
    a, = azioni.azioni(*segmento("Karolus Petrum capere voluit.", ("Karolus", P, "K"), ("Petrum", P, "P")))
    assert a.tentativo and a.valore == "cattura (tentativo)" and a.segno == -1


def test_una_rottura_non_inventa_la_fedelta_di_prima():
    m = [("Petrus", P, "P"), ("Karoli", P, "K")]
    assert lette("Petrus a fidelitate regis Karoli recessit.", *m) == [("si-ribella-a", "P", "K", "rottura della fedeltà")]
    assert lette("Petrus contra Karolum rebellavit.", ("Petrus", P, "P"), ("Karolum", P, "K")) == [("si-ribella-a", "P", "K", "ribellione")]


def test_i_gruppi_restano_collettivi():
    # il gruppo marcato è una scheda sola; quello senza nome non dà nulla; il popolo di un titolo non agisce
    assert lette("Panormitani Petrum ceperunt.", ("Panormitani", G, "Pan"), ("Petrum", P, "P")) == [("agisce-contro", "Pan", "P", "cattura")]
    assert lette("quidam barones Petrum ceperunt, Karolus abiit.", ("Petrum", P, "P"), ("Karolus", P, "K")) == []
    assert lette("rex Anglorum Petrum cepit.", ("Anglorum", G, "A"), ("Petrum", P, "P")) == []
    # il verbo al plurale non è del solo ultimo nome
    assert lette("Fridericus et Karolus Petrum ceperunt.", ("Fridericus", P, "F"), ("Karolus", P, "K"), ("Petrum", P, "P")) == []


@pytest.mark.parametrize("testo,menzioni", [
    ("Karolus Petrum non cepit.", [("Karolus", P, "K"), ("Petrum", P, "P")]),
    ("si Karolus Petrum cepit", [("Karolus", P, "K"), ("Petrum", P, "P")]),
    ("filius Karoli Petrum cepit.", [("Karoli", P, "K"), ("Petrum", P, "P")]),
    ("Karolus venit. Petrum ceperunt.", [("Karolus", P, "K"), ("Petrum", P, "P")]),
    ("Karolus cepit Petrum impugnare.", [("Karolus", P, "K"), ("Petrum", P, "P")]),           # «cominciò»
    # errori trovati nelle edizioni di controllo
    ("Templarii nee Hospitalarii voluerunt Francos adiuvare.", [("Templarii", G, "T"), ("Hospitalarii", G, "H"), ("Francos", G, "F")]),
    ("Heraclius occiso Foca a Sergio patriarcha coronatus est.", [("Foca", P, "F"), ("Sergio", P, "S")]),
    ("Maxentium et Severum constituit Cesares.", [("Severum", P, "S"), ("Cesares", P, "C")]),
])
def test_nel_dubbio_tace(testo, menzioni):
    assert lette(testo, *menzioni) == []


def test_un_luogo_in_mezzo_non_conta():
    assert lette("Karolus apud Beneventum Petrum vicit.", ("Karolus", P, "K"), ("Beneventum", L, "B"), ("Petrum", P, "P")) == [
        ("agisce-contro", "K", "P", "vittoria")]


def test_ogni_azione_ha_un_tipo_un_livello_e_un_segno():
    cfg = json.loads(azioni.CONFIG.read_text(encoding="utf-8"))
    tipi = {t["code"]: t for t in relazioni.carica()["tipi"]}
    usati = {v["tipo"] for v in cfg["verbi"]} | {v["rifiutato"] for v in cfg["verbi"] if "rifiutato" in v}
    assert usati == set(cfg["tipi_segno"]) and usati <= set(tipi)
    assert tipi["influenza"]["livelli"] == ["influenza"] and tipi["comunica-con"]["livelli"] == ["comunicazione"]
    assert {t for t, s in cfg["tipi_segno"].items() if s < 0} == {t for t in tipi if tipi[t]["padre"] == "si-oppone-a"}


def test_la_descrizione_segue_il_tipo_corretto():
    assert azioni.descrivi("agisce-contro", "cattura (tentativo)") == {"valore": "cattura", "segno": -1, "tentativo": True}
    assert azioni.descrivi("favorisce", "cattura") == {"valore": "", "segno": 1, "tentativo": False}       # tipo corretto a mano
    assert azioni.descrivi("figlio-di", "") is None
