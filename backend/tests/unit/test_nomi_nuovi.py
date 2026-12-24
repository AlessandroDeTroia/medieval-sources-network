"""Nomi mai visti: imparare dalle edizioni marcate, misurarsi, trovare (REQ-ARR-10).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import re

import pytest

from rfm import nomi_nuovi as nn

NOMI = ["Petrus", "Iohannes", "Riccardus", "Robertus", "Guillelmus", "Rogerius", "Matheus", "Nicolaus"]
COGNOMI = ["Aufido", "Brittaldo", "Cannis", "Dragone", "Esculo", "Fogia", "Gildone", "Iuvenatio", "Lavello", "Monte",
           "Nusco", "Ordona", "Pando", "Quarata", "Riso", "Serra", "Trocta", "Ursara", "Vico", "Zuncolo"]
LUOGHI = ["Troiam", "Fogiam", "Barolum", "Luceriam", "Asculum", "Biccarum", "Civitatem", "Dragonariam"]


def passo(n: int, sfasa: int = 0) -> tuple[str, list]:
    """«+ Signum manus Petrus de Aufido testis. Item venit apud Troiam cum equis.», con il nome e il luogo marcati."""
    nome = f"{NOMI[n % len(NOMI)]} de {COGNOMI[(n + sfasa) % len(COGNOMI)]}"
    luogo = LUOGHI[(n * 3 + sfasa) % len(LUOGHI)]
    testo = f"+ Signum manus {nome} testis. Item venit apud {luogo} cum equis. Deinde Curia mandavit."
    return testo, [(testo.index(nome), testo.index(nome) + len(nome), "person"),
                   (testo.index(luogo), testo.index(luogo) + len(luogo), "place")]


def edizione(nome: str, da: int, quanti: int = 60, sfasa: int = 0) -> nn.Edizione:
    passi = [passo(n, sfasa) for n in range(da, da + quanti)]
    return nn.Edizione(nome, passi, nn.insegna(passi))


@pytest.mark.req("REQ-ARR-10")
def test_insegna_solo_un_edizione_marcata_davvero():
    passi = [passo(n) for n in range(60)]
    assert nn.insegna(passi) == {"person", "place"}
    assert nn.insegna(passi[:10]) == frozenset()                                # troppo poche marcature
    assert nn.insegna([(t, [m for m in ms if m[2] == "place"]) for t, ms in passi]) == frozenset()   # solo luoghi
    assert nn.insegna([(t, ms if n < 25 else []) for n, (t, ms) in enumerate(passi * 4)]) == frozenset()  # marcata a metà


@pytest.mark.req("REQ-ARR-10")
def test_impara_e_trova_un_nome_mai_visto():
    edizioni = [edizione("a", 0), edizione("b", 100, sfasa=5)]
    testo = "+ Signum manus Gualterius de Xanto testis. Item venit apud Venusiam cum equis. Deinde Curia mandavit."
    maiuscole = nn.Maiuscole([t for e in edizioni for t, _ in e.passi] + [testo])
    r = nn.Riconoscitore(maiuscole).impara(edizioni)
    trovati = r.trova(testo)
    assert [(x.forma, x.tipo) for x in trovati] == [("Gualterius de Xanto", "person"), ("Venusiam", "place")]
    assert all(testo[x.start:x.end] == x.forma and x.punteggio > 0 for x in trovati)
    assert trovati[0].chiave == nn.forma_nota("Gualterius de | Xanto")           # il segno di a capo non conta
    di_nuovo = nn.Riconoscitore(maiuscole).impara(edizioni).trova(testo)
    assert [x.punteggio for x in di_nuovo] == [x.punteggio for x in trovati]      # un rilancio dà lo stesso risultato
    assert r.trova("") == [] and r.trova("nihil hic scriptum est.") == []


@pytest.mark.req("REQ-ARR-10")
def test_la_prova_conta_solo_i_nomi_mai_visti():
    a, b = edizione("a", 0), edizione("b", 0)                                     # gli stessi nomi nelle due metà
    maiuscole = nn.Maiuscole(t for t, _ in a.passi)
    m = nn.prova([a, b], maiuscole, 0.7)
    assert m["person"].da_trovare == 0 and m["person"].soglia is None
    diversi = [(re.sub(r"de (\w+)", r"de X\1", t), ms) for t, ms in b.passi]
    diversi = [(t, [(x, y + (1 if k == "person" else 0), k) if k == "person" else (x + 1, y + 1, k) for x, y, k in ms])
               for t, ms in diversi]
    m = nn.prova([a, nn.Edizione("b", diversi, b.tipi)], maiuscole, 0.7)
    assert m["person"].da_trovare == 120 and m["person"].soglia is not None and m["person"].precisione >= 0.7
    assert m["place"].da_trovare == 0 and m["place"].come_dict()["proposto"] is False
    niente = nn.prova([a, nn.Edizione("b", diversi, b.tipi)], maiuscole, 0.7, accetta=lambda t, x: x.tipo != "person")
    assert niente["person"].da_trovare == 0 and niente["person"].punteggi == []


@pytest.mark.req("REQ-ARR-10")
def test_soglia_dalla_quota_richiesta():
    m = nn.Misura(da_trovare=80, punteggi=[(100 - n, n < 40 or n % 2 == 0) for n in range(100)])
    m.scegli(0.9)
    alta = m.soglia
    assert m.precisione >= 0.9 and m.richiamo == m.giusti / 80
    m.scegli(0.7)
    assert m.soglia < alta and m.trovati > 40 and m.quota(99) > m.quota(1)
    coda = nn.Misura(da_trovare=200, punteggi=[(300 - n, n < 200) for n in range(300)])
    coda.scegli(0.6)                                       # 200 giuste coprirebbero 100 sbagliate: la coda resta fuori
    assert coda.trovati == 225
    poche = nn.Misura(punteggi=[(1.0, True)] * 5)
    poche.scegli(0.5)
    assert poche.soglia is None                            # cinque casi non dicono nulla
    pari = nn.Misura(da_trovare=30, punteggi=[(1.0, True)] * 25 + [(1.0, False)] * 25)
    pari.scegli(0.9)
    assert pari.soglia is None                             # a pari punteggio, dentro o fuori tutti insieme


@pytest.mark.req("REQ-ARR-10")
def test_due_meta():
    a, b, c = edizione("a", 0, 90), edizione("b", 0, 50), edizione("c", 0, 40)
    assert [[e.nome for e in g] for g in nn.due_meta([c, a, b])] == [["a"], ["b", "c"]]
    x, y = nn.due_meta([a])
    assert len(x[0].passi) == len(y[0].passi) == 45 and x[0].passi[0] != y[0].passi[0]
