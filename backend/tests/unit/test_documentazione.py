"""Rete o documentazione: fondi, periodi e confronto (REQ-CMP-13, REQ-QUA-10).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest

from rfm import documentazione as dc


@pytest.mark.req("REQ-QUA-10")
@pytest.mark.parametrize("segnatura, nome", [
    ("Archivio di Montevergine, XLV, 103", "Archivio di Montevergine"),
    ("ASM SPE, Napoli, 246, s.n. (originale)", "ASM SPE"),
    ("ASAq, ACA, V35, cc. 61r-62r: copia semplice.", "ASAq"),
    ("Collaterale, Capitulationum 1490-1493, fol. 43", "Collaterale"),
    ("2648", None), ("LVI-90", None), ("LVI, 90", None), ("C-450", None), ("F.P.3301", None), ("(originale)", None), ("", None),
])
def test_nome_dell_archivio_dalla_segnatura(segnatura, nome):
    assert dc.nome_archivio(segnatura) == nome


@pytest.mark.req("REQ-QUA-10")
def test_fondo_di_un_documento():
    assert dc.fondo_di({"tradizione": {"registro_perduto": "Reg. 32, f. 300"}}, "Ed.") == ("Registri perduti", "registro")
    assert dc.fondo_di({"tradizione": {"archivio": ["12", "Archivio di Montevergine, I, 2"]}}, "Ed.") == \
        ("Archivio di Montevergine", "archivio")
    # la biblioteca che conserva una copia non è il fondo da cui viene l'atto
    assert dc.fondo_di({"tradizione": {"archivio": ["2648"], "manoscritti": [{"deposito": "Biblioteca"}]}}, "Ed.") == \
        ("Ed.", "edizione")
    assert dc.fondo_di({"tradizione": None}, "Ed.") == dc.fondo_di(None, "Ed.") == ("Ed.", "edizione")


@pytest.mark.req("REQ-CMP-13")
def test_periodi_con_documenti_simili_o_con_i_confini_scelti():
    anni = [1200, *range(1266, 1275)]                         # una data isolata non lascia periodi quasi vuoti
    assert dc.dividi(anni, 1200, 1274) == [(1200, 1267), (1268, 1270), (1271, 1274)]
    assert dc.dividi([1266, 1267], 1266, 1267) == [(1266, 1266), (1267, 1267)]
    assert dc.dividi([1266], 1266, 1266) == dc.dividi([], 1266, 1266) == [(1266, 1266)]
    assert dc.dividi(anni, 1266, 1274, [1270]) == [(1266, 1269), (1270, 1274)]
    assert dc.dividi(anni, 1266, 1274, [1270, 1266, 1300]) == [(1266, 1269), (1270, 1274)]       # fuori: ignorati


def periodo(atti=100, anni=10, persone=5.0, tipi=None, fondi=None, nodi=50, legami=100, primi=(1, 2, 3)):
    return {"atti": atti, "anni": anni, "persone_per_atto": persone, "tipi": tipi or {"charta": 1},
            "fondi": [{"nome": k, "atti": v} for k, v in (fondi or {"A": 1}).items()], "nodi": nodi, "legami": legami,
            "primi": [{"id": i} for i in primi]}


@pytest.mark.req("REQ-CMP-13")
def test_esito_del_confronto():
    base = periodo()
    assert dc.confronta(base, periodo())["esito"] == "stabile"
    assert dc.confronta(base, periodo(legami=30))["esito"] == "rete"
    assert dc.confronta(base, periodo(atti=60, legami=30))["esito"] == "entrambe"
    assert dc.confronta(base, periodo(atti=30, legami=30))["esito"] == "documentazione"       # alla pari: lo si dice
    assert dc.confronta(base, periodo(primi=(7, 8, 9)))["esito"] == "rete"
    assert dc.confronta(base, periodo(atti=60, primi=(7, 8, 9)))["esito"] == "documentazione"   # il ricambio non la copre
    lungo = dc.confronta(base, periodo(anni=40, legami=30))                                  # la durata non decide
    assert lungo["documentazione"]["durata"] == 0.75 and lungo["esito"] == "rete"
    assert dc.confronta(base, periodo(atti=4, legami=30))["esito"] == "pochi_atti"
    c = dc.confronta(base, periodo(fondi={"B": 1}, tipi={"charta": 1, "notitia": 1}, primi=(1, 8, 9)))
    assert c["documentazione"] == {"atti": 0, "durata": 0, "persone_per_atto": 0, "tipi": 0.5, "fondi": 1}
    assert c["rete"]["primi"] == 0.667 and c["esito"] == "documentazione"


@pytest.mark.req("REQ-CMP-13")
def test_distanze_ai_margini():
    assert dc.scarto(0, 0) == 0 and dc.scarto(0, 3) == 1
    assert dc.distanza({}, {"a": 1}) == 0 and dc.ricambio([], [1]) == 0
