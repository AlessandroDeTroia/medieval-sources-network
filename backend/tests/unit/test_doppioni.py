"""Schede doppie dentro la stessa fonte: che cosa si confronta, che cosa si scarta (REQ-VAL-51, REQ-VAL-22).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
import pytest

from rfm import abbinamento, doppioni
from rfm.doppioni import Interna

pytestmark = pytest.mark.req("REQ-VAL-51", "REQ-VAL-22")
NOMI = ["Galvanus", "Berardus", "Corradus", "Fridericus", "Thomasius", "Gentilis", "Landulfus", "Marinus", "Bonifacius", "Simon"]
LUOGHI = ["Aquino", "Trano", "Barolo", "Fogia", "Luceria", "Melfia", "Capua", "Sulmona", "Venusio", "Potentia"]


def _i(id_, etichetta, **altro):
    return Interna(abbinamento.scheda(id_, {"f"}, etichetta), **altro)


def _registro():
    """Cento persone diverse, perché frequenze e probabilità di partenza abbiano senso."""
    return [_i(f"r{i}{j}", f"{n} de {p}") for i, n in enumerate(NOMI) for j, p in enumerate(LUOGHI)]


def _trova(*voci):
    ids = {v.scheda.id for v in voci}
    return [g for g in doppioni.cerca(_registro() + list(voci)) if {g.a.id, g.b.id} <= ids]


def test_la_stessa_persona_scritta_in_due_modi():
    g, = _trova(_i("a", "Riccardus de Rebursa"), _i("b", "Riccardo de Rebursia"))
    assert g.esito == "probabile" and g.probabilita >= .9
    assert [(c["campo"], c["livello"]) for c in g.campi] == [("nome", "uguale"), ("aggiunta", "concorda")]


@pytest.mark.parametrize("a, b", [
    ("Nicolao Rufulo de Ravello", "Nicolao Campanino de Ravello"),          # in comune solo la città
    ("Rogerii de Sancto Severino", "Rogerii de Sancto Blasio"),             # in comune solo «san»
    ("Fridericus II imperator", "Fridericus III rex"),                       # ordinali diversi
    ("Philippo", "Philippus"),                                              # nomi nudi (REQ-ARR-28)
    ("Philippo", "Philippus de Rebursa"),
])
def test_coppie_che_non_si_propongono(a, b):
    assert _trova(_i("a", a), _i("b", b)) == []


def test_in_comune_la_sola_origine_non_basta_per_probabile():
    a, b = (abbinamento.scheda(i, {"f"}, e) for i, e in (("a", "Andreas de Barulo"), ("b", "Andreas Bonellus de Barulo")))
    assert doppioni.aggiunte(a, b) == "solo origine"
    # il cognome in comune, con l'origine scritta una volta sola, invece basta
    c, d = (abbinamento.scheda(i, {"f"}, e) for i, e in (("c", "Sergio Bovi"), ("d", "Sergio Bovi de Ravello")))
    assert doppioni.aggiunte(c, d) == "piene"
    assert all(g.esito == "possibile" for g in _trova(_i("a", "Andreas de Rebursa"), _i("b", "Andreas Bonellus de Rebursa")))


@pytest.mark.parametrize("a, b", [
    ({"frasi": {1, 2}}, {"frasi": {2}}),                                    # citate insieme nella stessa frase
    ({"anni": (1100, 1110)}, {"anni": (1200, 1201)}),                       # a più di una vita di distanza
    ({"indice": True}, {"indice": True}),                                   # voci distinte dell'indice curato
    ({"esterni": {"wikidata": {"Q1"}}}, {"esterni": {"wikidata": {"Q2"}}}),
])
def test_coppie_impossibili(a, b):
    assert _trova(_i("a", "Riccardus de Rebursa", **a), _i("b", "Riccardo de Rebursia", **b)) == []


def test_prove_che_non_escludono():
    # un indice contro il testo, archivi diversi, frasi diverse: la coppia resta
    assert _trova(_i("a", "Riccardus de Rebursa", indice=True, frasi={1}, esterni={"wikidata": {"Q1"}}),
                  _i("b", "Riccardo de Rebursia", frasi={2}, esterni={"gnd": {"7"}}))


def test_gli_anni_pesano_solo_se_nella_fonte_distinguono():
    def peso(registro, anni_b):
        voci = [_i(v.scheda.id, v.scheda.etichetta, anni=registro(i)) for i, v in enumerate(_registro())]
        voci += [_i("a", "Riccardus de Rebursa", anni=(1200, 1200)), _i("b", "Riccardo de Rebursia", anni=anni_b)]
        g = next(g for g in doppioni.cerca(voci, soglia_possibile=0) if {g.a.id, g.b.id} == {"a", "b"})
        campo, = (c for c in g.campi if c["campo"] == "anni")
        return campo["livello"], campo["peso"]
    un_anno, tre_secoli = (lambda i: (1200, 1200)), (lambda i: (1000 + 3 * i, 1000 + 3 * i))
    assert peso(un_anno, (1200, 1200)) == ("vicini", 0)
    assert peso(tre_secoli, (1201, 1210))[1] > 1
    livello, contro = peso(tre_secoli, (1250, 1250))
    assert livello == "lontani" and contro < 0


def test_poche_schede():
    assert doppioni.cerca([]) == [] and doppioni.cerca([_i("a", "Riccardus de Rebursa")]) == []
