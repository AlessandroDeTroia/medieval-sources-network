"""Chi partecipa a un atto e con quale ruolo, letto dalle formule (REQ-ARR-12). Testi inventati, sul modello degli atti editi.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import re

import pytest

from rfm import ruoli, titoli
from rfm.relazioni import M

RIEMPI = " qui supra declaro quod bona mea voluntate ante presentiam bonorum hominum vendidi unam petiam de terra cum omnibus pertinentiis suis pro remedio anime mee et parentum meorum."


def atto(*passi: str):
    """Ogni «[Petrus|P]» è una persona marcata; con «@» in testa un luogo."""
    out = []
    for passo in passi:
        testo, ms = "", []
        for pezzo in re.split(r"(\[[^\]]+\])", passo):
            if pezzo.startswith("["):
                nome, chi = pezzo[1:-1].split("|")
                ms.append(M(len(testo), len(testo) + len(nome), "place" if chi[0] == "@" else "person", chi))
                pezzo = nome
            testo += pezzo
        out.append((testo, ms))
    return out


def letti(*passi: str, **altro):
    return {(p.soggetto, p.ruolo) for p in ruoli.partecipazioni(atto(*passi), **altro)}


@pytest.mark.req("REQ-ARR-12")
def test_atto_privato_con_tutti_i_ruoli():
    assert letti(
        "Ego [Robbertus Francus|R] civis Troie," + RIEMPI + " Et vendidi tibi [Paulo|P] presbitero.",
        "Hec omnia facta sunt in presentia [Leonis|L] iudicis et subscriptorum testium. Quam te [Iohannem|I] notarium scribere rogavi.",
        "† Ego qui supra [Leo|L] iudex. † Ego [Maraldus|M] testis sum. † Signum manus [Petri|X] de Bisantio.",
    ) == {("R", "autore"), ("P", "beneficiario"), ("L", "giudice"), ("I", "scrittore"), ("M", "testimone"), ("X", "testimone")}


@pytest.mark.req("REQ-ARR-12")
def test_diploma_con_emittente_testimoni_in_elenco_e_datario():
    passi = ("[Fridericus|F] Dei gratia Romanorum imperator semper augustus.",
             "Huius rei testes sunt: [Albertus|A] Tridentinus episcopus, [Ludovicus|L] dux Bawarie et [Wernerus|W] dapifer et alii quam plures.",
             "Datum Fogie per manus [Conradi|C] cancellarii, anno dominice incarnationis millesimo.")
    assert letti(*passi, emittente="F") == {
        ("F", "autore"), ("A", "testimone"), ("L", "testimone"), ("W", "testimone"), ("C", "datario")}


@pytest.mark.req("REQ-ARR-12")
def test_nel_mandato_registrato_c_e_l_esecutore():
    assert letti("([Riccardo|R], castellano castri, mandatum quod mittat armigeros).") == {("R", "esecutore")}
    # «mandatum quod mittatur»: non è detto che tocchi a lui
    assert letti("([Riccardo|R], castellano castri, mandatum quod mittatur pecunia).") == set()


@pytest.mark.req("REQ-ARR-12")
@pytest.mark.parametrize("passi", [
    ("Regnante domino nostro [Guillelmo|G] rege anno tertio.",),                                    # chi data l'atto non vi partecipa
    ("In loco qui dicitur Vadum iuxta terram [Pascalis|P] et vineam [Mathei|M].",),                 # i confinanti
    ("Testes sunt: filius [Petri|P].",),                                                            # il padre non è il testimone
    ("Et hoc factum est coram vobis domino [Rogerio|R] nostro.",),
    ("Ego [Matheus|M] notarius, rogatus ab eo, quod vidi et audivi in hanc formam redegi." + RIEMPI,),   # racconta l'atto di altri
    ("Presentibus litteris [Petrus|P] mandat.",),
])
def test_chi_e_solo_nominato_non_partecipa(passi):
    assert letti(*passi) == set()


@pytest.mark.req("REQ-ARR-12")
def test_il_caso_del_nome_decide_a_chi_va_l_ufficio():
    """«Mathias notarius iudicis Lionii filius»: il giudice è Lionio, non Mattia."""
    assert ("M", "giudice") not in letti("† Ego [Mathias|M] notarius iudicis [Lionii|L] filius testis sum.")


@pytest.mark.req("REQ-ARR-12")
def test_la_cerchia_di_un_testimone_si_dice_solo_se_il_testo_la_dichiara():
    passi = atto("Ego [Robbertus|R] civis Troie," + RIEMPI + " Et vendidi tibi [Paulo|P] presbitero.",
                 "† Ego [Maraldus|M] testis sum. † Ego [Leo|L] testis sum. † Ego [Bisantius|B] testis sum.")

    def cerchie(legami=()):
        return {p.soggetto: p.cerchia for p in ruoli.partecipazioni(passi, legami=legami) if p.ruolo == "testimone"}
    assert cerchie() == {"M": "", "L": "", "B": ""}
    # parente dell'autore, parente del beneficiario, e legato a tutti e due: di quest'ultimo non si può dire
    assert cerchie([("M", "R"), ("P", "L"), ("B", "R"), ("B", "P")]) == {"M": "autore", "L": "beneficiario", "B": ""}
    elenco = ruoli.partecipazioni(atto("[Fridericus|F] Dei gratia Romanorum imperator.",
                                       "Testes sunt: [Conradus|C] consanguineus noster et [Albertus|A] episcopus."), "F")
    assert {p.soggetto: p.cerchia for p in elenco if p.ruolo == "testimone"} == {"C": "autore", "A": ""}


@pytest.mark.req("REQ-ARR-12")
def test_ogni_ruolo_una_volta_con_la_prova():
    pp = ruoli.partecipazioni(atto("† Ego [Maraldus|M] testis sum.", "† Ego [Maraldus|M] testis sum."))
    assert [(p.segmento, p.soggetto, p.ruolo, p.certezza) for p in pp] == [(0, "M", "testimone", "high")]
    assert "Maraldus testis sum" in pp[0].prova


@pytest.mark.req("REQ-ARR-12", "REQ-MOD-03")
def test_i_ruoli_che_le_regole_assegnano_sono_nel_vocabolario():
    voci = {r["codice"] for r in titoli.ruoli()}
    assert {ruoli.AUTORE, ruoli.BENEFICIARIO, ruoli.TESTIMONE, ruoli.GIUDICE, ruoli.SCRITTORE, ruoli.DATARIO, ruoli.ESECUTORE} <= voci
    assert set(ruoli.CERCHIE) <= voci and ruoli.resp("modulo v1").endswith("ruoli v0.1")
