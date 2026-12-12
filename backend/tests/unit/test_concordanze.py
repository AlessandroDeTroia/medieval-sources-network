"""Proposte di concordanza tra documenti (REQ-VAL-32): date, luogo, persone, testo, blocchi.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from datetime import date

import pytest

from rfm import concordanze as cc

pytestmark = pytest.mark.req("REQ-VAL-32")
TESTO = ("Karolus Dei gratia rex Sicilie iustitiario Capitinate. Mandamus tibi quatenus Gentili de Collemadio "
         "militi fideli nostro uncias auri decem de pecunia curie nostre exhibeas sine mora.")


def atto(i, ed, inizio=None, fine=None, luogo="", persone=(), testo=""):
    return cc.Atto(i, ed, inizio, fine, luogo, frozenset(persone), testo)


def test_impronte_e_contenimento():
    regesto = "Mandamus tibi quatenus Gentili de Collemadio militi fideli nostro uncias auri decem"
    assert cc.contenimento(cc.impronte(regesto), cc.impronte(TESTO)) == 1.0
    assert cc.impronte("Iohannes de Procida miles") == cc.impronte("Ioannes de Procida miles")   # grafie ricondotte
    assert cc.contenimento(frozenset(), cc.impronte(TESTO)) == 0.0
    assert cc.impronte("due parole") == frozenset()
    assert cc.contenimento(cc.impronte("Pax vobiscum omnibus fratres carissimi in Domino"), cc.impronte(TESTO)) == 0
    # parole comuni del latino in ordine diverso: nessuna sequenza in comune
    assert cc.contenimento(cc.impronte("nostro fideli militi tibi mandamus auri uncias"), cc.impronte(TESTO)) == 0


def test_giorni_di_distanza():
    a = atto(1, "x", date(1268, 3, 1), date(1268, 3, 31))
    assert cc.giorni_di_distanza(a, atto(2, "y", date(1268, 3, 15))) == 0
    assert cc.giorni_di_distanza(a, atto(2, "y", date(1268, 4, 10))) == 10
    assert cc.giorni_di_distanza(atto(2, "y", None, date(1268, 2, 20)), a) == 10   # il 1268 è bisestile
    assert cc.giorni_di_distanza(a, atto(2, "y")) is None


def test_regola_della_proposta():
    f = {"gentile|colemad": .001, "carlo|": .5, "giustiziere|": .2}
    base = atto(1, "registro", date(1268, 3, 1), date(1268, 3, 1), "Foggia", {"gentile|colemad", "carlo|"}, TESTO)
    regesto = atto(2, "regesti", date(1268, 3, 2), date(1268, 3, 2), "Foggia", {"gentile|colemad"},
                   "Mandamus tibi quatenus Gentili de Collemadio militi fideli nostro uncias auri decem")
    p = cc.confronta(base, regesto, f)
    assert cc.confronta(base, atto(2, "r", date(1268, 3, 1), testo="Mandamus tibi quatenus Gentili"), f) is None   # troppo breve
    assert (p.data, p.giorni, p.luogo, p.motivo) == ("vicina", 1, "concorda", "testo contenuto")
    assert p.evidenza()["modulo"] == "rfm.concordanze 0.1" and p.evidenza()["persone_in_comune"] == ["gentile colemad"]
    assert cc.confronta(base, atto(3, "r", date(1268, 6, 1), testo=TESTO), f) is None            # troppo lontani
    assert cc.confronta(base, atto(3, "r", date(1268, 3, 1), luogo="Napoli", testo=TESTO), f) is None   # luogo diverso
    # persone rare senza testo: bastano se c'è la data
    persone = atto(4, "r", date(1268, 3, 1), persone={"gentile|colemad", "giustiziere|"})
    base2 = atto(5, "x", date(1268, 3, 1), persone={"gentile|colemad", "giustiziere|"})
    assert cc.confronta(base2, persone, f).motivo == "persone rare in comune"
    assert cc.confronta(atto(5, "x", persone={"gentile|colemad", "giustiziere|"}),
                        atto(6, "y", persone={"gentile|colemad", "giustiziere|"}), f) is None       # senza date no
    assert cc.confronta(atto(7, "x", persone={"carlo|", "giustiziere|"}, inizio=date(1268, 1, 1)),
                        atto(8, "y", persone={"carlo|", "giustiziere|"}, inizio=date(1268, 1, 1)), f) is None   # troppo comuni
    entrambi = cc.confronta(atto(9, "x", date(1268, 3, 1), persone={"gentile|colemad", "giustiziere|"}, testo=TESTO),
                            atto(10, "y", date(1268, 3, 1), persone={"gentile|colemad", "giustiziere|"}, testo=TESTO), f)
    assert entrambi.motivo == "testo contenuto e persone rare in comune" and entrambi.data == "sovrapposta"


def test_proposte_solo_tra_edizioni_diverse_e_dai_blocchi():
    atti = [atto(1, "registro", date(1268, 3, 31), testo=TESTO),
            atto(2, "regesti", date(1268, 4, 2), testo=TESTO),                 # a cavallo di due mesi
            atto(3, "registro", date(1268, 3, 31), testo=TESTO),               # stessa edizione: no
            atto(4, "cronaca", testo="Et tunc rex Karolus venit in Apuliam cum magno exercitu " * 3),
            atto(5, "regesti", testo=TESTO)]                                   # senza data: per il testo
    coppie = {(p.a.id, p.b.id) for p in cc.proponi(atti)}
    assert coppie == {(1, 2), (2, 3), (1, 5), (3, 5)}
    assert cc.frequenze_persone([atto(1, "a", persone={"x|"}), atto(2, "b")]) == {"x|": .5}
