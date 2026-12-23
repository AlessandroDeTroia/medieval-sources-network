"""Scegliere tra schede omonime dal contesto: chiavi, prove, certezza (REQ-ARR-11), senza database.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import pytest

from rfm.disambiguazione import (Candidata, Contesto, Indice, chiave, descrivi, giudica, qualifica_prima, qualifica_scheda,
                                 titoli_accanto)

pytestmark = pytest.mark.req("REQ-ARR-11")
TROIA = ("place", "troi")
RE = ("person", "carlo", ("t:re",))


def test_la_chiave_di_un_nome():
    assert chiave("person", "Karolus rex") == chiave("person", "Karoli regis") is not None
    assert chiave("person", "Thomasius de Aquino") == chiave("person", "Thomasio de Aquino") is not None
    assert chiave("person", "Karolus") is None and chiave("person", "dominus Robertus") is None     # REQ-ARR-28
    assert chiave("place", "Lucerie") == chiave("place", "Lucera")
    assert chiave("place", "Terre Idronti") != chiave("place", "Idronti")          # la provincia e la città


def test_la_data_esclude_chi_era_morto():
    primo = Candidata(1, "person", "Carlo I d'Angiò", vita=(1226, 1285))
    secondo = Candidata(2, "person", "Carlo II d'Angiò", vita=(1254, 1309))
    e = giudica(Contesto("d", RE, anni=(1292, 1292), attuale=1), [primo, secondo])
    assert e.migliore.scheda.id == 2 and e.certezza == "medium"        # una prova sola: mai certezza alta
    assert next(v for v in e.voti if v.scheda.id == 1).contro and "dopo la morte (1285)" in str(e.voti[1].campi)
    assert sum(v.probabilita for v in e.voti) + e.nessuna == pytest.approx(1, abs=.01)
    # «quondam Karolus rex»: si parla di un defunto, e la data non dice nulla contro il primo
    defunto = giudica(Contesto("d", RE, anni=(1292, 1292), postumo=True, attuale=1), [primo, secondo])
    assert not any(v.contro for v in defunto.voti)
    # senza data non c'è nulla su cui scegliere
    assert giudica(Contesto("d", RE), [primo, secondo]).certezza == "low"


def test_gli_anni_di_attestazione_non_vengono_dallo_stesso_documento():
    a = Candidata(1, "person", "A", anni={"d": (1300, 1300), "x": (1150, 1160)})
    b = Candidata(2, "person", "B", anni={"y": (1295, 1305)})
    e = giudica(Contesto("d", RE, anni=(1300, 1300)), [a, b])
    assert e.migliore.scheda.id == 2 and e.voti[1].contro              # A nel 1300 c'è solo qui


def test_contano_solo_i_compagni_di_una_sola_candidata():
    a = Candidata(1, "person", "A", accanto={10: {"x"}, 11: {"x"}, 12: {"x"}})
    b = Candidata(2, "person", "B", accanto={10: {"y"}, 13: {"d"}})
    e = giudica(Contesto("d", RE, accanto={10, 11, 12, 13}), [a, b])
    assert e.migliore.scheda.id == 1
    assert [c["valore"] for c in e.migliore.campi if c["campo"] == "accanto"] == ["2 solo con questa scheda"]
    assert not [c for c in e.voti[1].campi if c["campo"] == "accanto"]     # 13 le sta accanto solo in questo documento


def test_le_due_troia():
    puglia = Candidata(1, "place", "Troia", lat=41.36, lon=15.31)
    asia = Candidata(2, "place", "Troia", lat=39.96, lon=26.24)
    foggia, lucera = (41.46, 15.54), (41.51, 15.33)
    e = giudica(Contesto("d", TROIA, luoghi=[foggia, lucera], attuale=2), [puglia, asia])
    assert e.migliore.scheda.id == 1 and e.voti[1].contro and "distanza dagli altri luoghi" in descrivi(e)
    # basta una candidata senza coordinate, o un territorio, e la distanza non si usa
    senza = Candidata(3, "place", "Troia")
    regno = Candidata(4, "place", "Regno di Troia", lat=39.96, lon=26.24)
    for altra in (senza, regno):
        e = giudica(Contesto("d", TROIA, luoghi=[foggia]), [puglia, altra])
        assert not [c for v in e.voti for c in v.campi if c["campo"] == "distanza"]


def test_che_cosa_e_il_luogo():
    def prima(testo, nome):
        return qualifica_prima(testo, testo.index(nome))
    assert prima("rex Ierusalem et Sicilie, ducatus Apulie", "Sicilie") == "regno"
    assert prima("rex Ierusalem et Sicilie, ducatus Apulie", "Apulie") == "ducato"
    assert prima("versus rebellem insulam Sicilie", "Sicilie") == "isola"
    assert prima("rex venit in Siciliam", "Siciliam") == "" and prima("obiit rex. Sicilie", "Sicilie") == ""
    assert qualifica_scheda("Regno di Sicilia") == "regno" and qualifica_scheda("Sicilia") == ""
    sicilia = Candidata(1, "place", "Sicilia", frequenza={("place", "sicil"): {"x": 3}})
    regno = Candidata(2, "place", "Regno di Sicilia", frequenza={("place", "sicil"): {"y": 3}})
    k = ("place", "sicil")
    assert giudica(Contesto("d", k, qualifica="regno"), [sicilia, regno]).migliore.scheda.id == 2
    isola = giudica(Contesto("d", k, qualifica="isola"), [sicilia, regno])
    assert next(v for v in isola.voti if v.scheda.id == 2).contro and isola.migliore.scheda.id == 1


def test_i_titoli_accanto_al_nome():
    def titoli(testo, nome, altri=()):
        a = testo.index(nome)
        tratti = [(testo.index(x), testo.index(x) + len(x)) for x in (nome, *altri)]
        return titoli_accanto(testo, a, a + len(nome), tratti)
    assert titoli("Riccardus de Aquino, comes Acerrarum", "Riccardus de Aquino") == {"conte"}
    assert titoli("notarius Petrus de Capua venit", "Petrus de Capua") == {"notaio"}
    assert titoli("Riccardus de Aquino, comes Robertus", "Riccardus de Aquino", ("Robertus",)) == set()
    assert titoli("Riccardus de Aquino et comes", "Riccardus de Aquino") == set()
    assert titoli("dominus Petrus de Capua", "Petrus de Capua") == set()           # cortesia: non distingue


def test_i_nomi_ambigui_nel_testo():
    indice = Indice([(1, "place", ["Troia"]), (2, "place", ["Troia", "Troie"]), (3, "place", ["Foggia", "Fogia"]),
                     (4, "person", ["Robertus"]), (5, "person", ["Robertus"]), (6, "place", ["Capuana"]), (7, "place", ["Capuana"])])
    assert set(indice.ambigue()) == {TROIA, ("place", "capuan")}
    testo = "Robertus venit Troiam. Apud Troiam? Troie et Fogia; Petrus Capuana."
    assert [testo[a:b] for a, b, _ in indice.trova(testo)] == ["Troie"]       # «Troiam» non è una forma letta, «Capuana» è un cognome
    a = testo.index("Troie")
    assert indice.trova(testo, [(a, a + 5)]) == []
