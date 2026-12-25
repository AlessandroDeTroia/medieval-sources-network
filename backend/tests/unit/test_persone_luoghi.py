"""Possesso e presenza nei luoghi dalle formule del testo (REQ-ARR-23, REQ-ARR-24). I passi sono presi dalle edizioni
usate per scrivere e misurare le regole (docs/relazioni-dalle-fonti.md).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import re

import pytest

from rfm import persone_luoghi as pl
from rfm import relazioni as r


def leggi(marcato: str):
    """«{P:Oddoni} donatur castrum {L:Atini}» → testo e menzioni."""
    testo, ms = "", []
    for pezzo in re.split(r"(\{[PL]:[^}]*\})", marcato):
        if m := re.fullmatch(r"\{([PL]):([^}]*)\}", pezzo):
            ms.append(r.M(len(testo), len(testo) + len(m[2]), "person" if m[1] == "P" else "place", m[2]))
            testo += m[2]
        else:
            testo += pezzo
    return testo, ms


def legami(marcato: str):
    testo, ms = leggi(marcato)
    return [(tipo, persona, luogo, valore) for _, tipo, persona, luogo, _, valore, _, _ in pl.legami(testo, ms)]


@pytest.mark.req("REQ-ARR-23")
@pytest.mark.parametrize("passo,persona,luogo,valore", [
    ("(Dom. {P:Oddoni de Tremblay} mil. et fam. donatur castrum {L:Atini} de Iustitiariatu", "Oddoni de Tremblay", "Atini", "concessione"),
    ("({P:Guidoni de Foresta}, mil., concessio castri {L:Brundusii}", "Guidoni de Foresta", "Brundusii", "concessione"),
    ("({P:Drivo de Regibaio} mil., \"cui concessimus terram {L:Tirioli}\", provisio", "Drivo de Regibaio", "Tirioli", "concessione"),
    ("Domino {P:Guillelmo de Donna Maria}, militi exequtoria concessionis castri {L:Graniani}", "Guillelmo de Donna Maria", "Graniani", "concessione"),
    ("({P:Riccardo de Marapota} donantur nonnulla bona in {L:Aversa}", "Riccardo de Marapota", "Aversa", "concessione"),
    ("({P:Girardo Sepino} fam. donatur medietas castri {L:Tritani}", "Girardo Sepino", "Tritani", "concessione"),
    ("({P:Nicolao de Orcla}, mil., donat Rex castrum {L:Malveti}", "Nicolao de Orcla", "Malveti", "concessione"),
    ("(Mag. {P:Leonardus Lamberti} possidet quedam bona in {L:Sicilia}).", "Leonardus Lamberti", "Sicilia", "tenuta"),
    ("dominus {P:Corradus} possedit castrum {L:Sculcule}", "Corradus", "Sculcule", "tenuta"),
    ("Cum castrum {L:Moliterni}, quod actenus tenuit {P:Riccardus de Monte Nigro}", "Riccardus de Monte Nigro", "Moliterni", "tenuta (passata)"),
    ("domini casalis {L:Iulliani}, quod fuit {P:Nicolai Flammingi}, usurpaverunt", "Nicolai Flammingi", "Iulliani", "tenuta (passata)"),
    ("conceduntur bona proditorum in {L:Aversa}, que fuerunt {P:Riccardi de Rebursa}", "Riccardi de Rebursa", "Aversa", "tenuta (passata)"),
    ("castri {L:Talliacotii}, que fuit {P:Risabelle de Tallacotio}", "Risabelle de Tallacotio", "Talliacotii", "tenuta (passata)"),
])
def test_possesso(passo, persona, luogo, valore):
    assert legami(passo) == [("possesso-di", persona, luogo, valore)]


@pytest.mark.req("REQ-ARR-23")
@pytest.mark.parametrize("passo,persona,luogo,valore", [
    ("iussimus communiri. Dat. {L:Neapoli}, per mag. {P:Symonem de Parisius}, Regni Sicilie", "Symonem de Parisius", "Neapoli", "data dell'atto"),
    ("Data in urbe felici {L:Panormi} per manus {P:Gualterii de Pallena}", "Gualterii de Pallena", "Panormi", "data dell'atto"),
    ("Datum per {P:Goffredum de Cusentia} apud {L:Barolum}.", "Goffredum de Cusentia", "Barolum", "data dell'atto"),
    ("Cum autem {P:princeps} apud {L:Venusium} morans talia nova recepisset", "princeps", "Venusium", "soggiorno"),
    ("quo audito dominus {P:Imperator}, qui tunc erat {L:Melfie}, ubique", "Imperator", "Melfie", "soggiorno"),
    ("{P:Imperator} apud {L:Troiam} natalem Domini celebrat.", "Imperator", "Troiam", "soggiorno"),
    ("rege vero {P:Karolo} apud {L:Regium} commorante ac altero", "Karolo", "Regium", "soggiorno"),
    ("{P:Petrus} moram faciens in {L:Apulia} scripsit", "Petrus", "Apulia", "soggiorno"),
    ("quod predicto {P:Gualvano} perveniente {L:Messanam} factus est", "Gualvano", "Messanam", "arrivo"),
    ("{P:Oddo} reversus est ad {L:Fogiam}", "Oddo", "Fogiam", "arrivo"),
    ("{P:princeps} erat adhuc in obsidione {L:Orie}: cumque", "princeps", "Orie", "assedio"),
    ("{P:Conradus} obsedit civitatem {L:Neapolim}", "Conradus", "Neapolim", "assedio"),
    ("{P:Rogerius} rex obsedit {L:Barum} terra marique", "Rogerius", "Barum", "assedio"),
    ("domnus {P:Karolus} princeps apud {L:Neapolim} pugnavit cum galeis Siciliae", "Karolus", "Neapolim", "battaglia"),
    ("{P:Iohanne} igitur apud {L:Viterbium} obeunte, quamquam", "Iohanne", "Viterbium", "morte"),
])
def test_presenza(passo, persona, luogo, valore):
    assert legami(passo) == [("presenza-in", persona, luogo, valore)]


@pytest.mark.req("REQ-ARR-23", "REQ-ARR-24")
@pytest.mark.parametrize("passo", [
    "Guilielmo, mil., nepoti {P:Ade Morrerii}, exequtoria concessionis casalis {L:Casamassime}",   # riceve il nipote
    "Dom. Roberto castellano de Salpamis dom. de {P:Bellomonte} donatur terra {L:Sarni}",         # riceve Roberto
    "{P:Karolus} concedit castrum {L:Atini}",                                    # chi concede non possiede
    "({P:Honorato Fornerio}, mil., mandat Rex ut revocetur concessio castri {L:Rocce}",   # concessione revocata
    "({P:Philippo de Alneto} fam. donatur terra Tursii in {L:Basilicata})",      # il bene è Tursi, non la Basilicata
    "{P:Philippi de Lagonessa} qui possidet castrum {L:Vayrani}",                # genitivo: possiede il figlio, nominato prima
    "{P:Petrus} non tenet castrum {L:Atini}",
    "{P:Petrus} tenet castrum",
    "{P:Petrus} possidet {L:Atinum}",                                            # il bene non è detto
    "quem in {L:Sicilia} obsidem tenuerat {P:Imperator}",                        # tiene un ostaggio
    "existentem in portu {L:Brundusii}, que fuit {P:Philippi Chinardi}",         # una nave
    "castrum {L:Atini} quod",
    "({P:Oddoni}, exequtoria castri {L:Atini}",                                  # manca «concessionis»
    "castrum {L:Atini} quod fuit {P:Riccardus}",                                 # manca il genitivo
    "castrum {L:Atini} quod tenuit {P:Riccardi} filius",
    "castrum {L:Atini} quod olim {P:Riccardi}",
    "castrum {L:Atini} quod custodivit {P:Riccardus}",
    "castrum {L:Atini} quod fuit uxoris {P:Riccardi}",
    "civitatis {L:Messane}, et huius exemplaris fuerunt testes {P:Leonardus}",
])
def test_niente_possesso(passo):
    assert legami(passo) == []


@pytest.mark.req("REQ-ARR-23", "REQ-ARR-24")
@pytest.mark.parametrize("passo", [
    "eidem {P:Gualterio} pareatis. Datum apud {L:Barolum}",                      # il luogo è della data, non di Gualtiero
    "pro parte {P:Curie}). Dat. {L:Neapoli}",
    "gens {P:principis} ingressa erat in {L:Capuam}",                            # la gente del principe
    "ad {P:principem} apud {L:Acerras} accesserunt",
    "{P:Petrus}, cum rex venisset {L:Capuam}, recessit",                         # viene il re
    "{P:Imperator} non venit {L:Capuam}",
    "{P:Imperator} apud {L:Capuam} non erat",
    "si {P:Imperator} veniret {L:Capuam}",
    "cum {P:Petro} veniente {L:Capuam}",
    "{P:Petrus} apud {L:Capuam} erat captus",                                    # «erat» regge un altro verbo
    "{P:Petrus} in {L:Capuam} venit",
    "{P:Petrus} venit super castrum {L:Capue}",
    "{P:Petrus} obsedit gentem in {L:Capua}",
    "{P:Petrus} est {L:Capue}",
    "in qua erat comes dominus {P:Madius}, qui erat {L:Apulus}, ubi",            # un etnico marcato come luogo
    "{P:Petrus} apud {L:Capuam}",
    "{P:Petrus} de {L:Capua}",
    "{P:Petrus} qui {L:Capue}",
    "{P:Capicius} nuntios apud {L:Capuam} misit",
    "scripsit {L:Neapoli} per {P:Petrum}",                                       # non è la formula della data
    "Datum per notarium regium et {P:Petrum} apud {L:Capuam}",
    "portam sancti {P:Leonardi} in {L:Barolo} existentem",                       # una porta, non una persona
    "{P:Petrus} {P:Paulus} {L:Capua} {L:Fogia}",
])
def test_niente_presenza(passo):
    assert legami(passo) == []


@pytest.mark.req("REQ-ARR-23")
def test_la_stessa_cosa_detta_due_volte_conta_una_volta():
    p = "{P:Petrus} venit {L:Capuam}, et iterum {P:Petrus} pervenit {L:Capuam}"
    assert legami(p) == [("presenza-in", "Petrus", "Capuam", "arrivo")]


@pytest.mark.req("REQ-ARR-23", "REQ-ARR-17")
def test_passano_dal_modulo_delle_relazioni_con_certezza_prova_e_tempo():
    testo, ms = leggi("Cum castrum {L:Andrette}, quod fuit {P:Landulphi de Monticulo}, proditoris")
    a, = r.asserzioni_segmento(testo, ms, r.carica())
    assert (a.regola, a.tipo, a.soggetto, a.oggetto) == ("possesso", "possesso-di", "Landulphi de Monticulo", "Andrette")
    assert a.passato and a.certezza == "medium" and a.prova == "Andrette, quod fuit Landulphi de Monticulo"
    testo, ms = leggi("{P:princeps} existeret apud {L:Tranum}")
    a, = r.asserzioni_segmento(testo, ms, r.carica())
    assert a.regola == "presenza" and a.certezza == "high" and not a.passato
    # chi dà l'atto è una presenza probabile, non esplicita
    testo, ms = leggi("Datum {L:Neapoli} per {P:Sparanum de Baro}")
    assert r.asserzioni_segmento(testo, ms, r.carica())[0].certezza == "medium"
