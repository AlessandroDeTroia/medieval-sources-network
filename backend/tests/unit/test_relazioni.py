"""Regole del modulo delle relazioni sulle formule del testo (REQ-ARR-12, 17, 18, 23, 24).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest

from rfm import relazioni as r

CFG = r.carica()


def segmento(testo: str, *menzioni: tuple[str, str, str]):
    """Menzioni (superficie, tipo, entità) cercate nell'ordine nel testo."""
    out, da = [], 0
    for sup, kind, ent in menzioni:
        i = testo.index(sup, da)
        out.append(r.M(i, i + len(sup), kind, ent))
        da = i + len(sup)
    return testo, out


def tipi(testo, ms):
    return [(a.tipo, a.soggetto, a.oggetto, a.valore) for a in r.asserzioni_segmento(testo, ms, CFG)]


@pytest.mark.req("REQ-ARR-17", "REQ-ARR-18")
@pytest.mark.parametrize("testo,menzioni,atteso", [
    ("Guerrerius de Montefusculo, filius Thomasii, dom.", [("Guerrerius de Montefusculo", "person", "G"), ("Thomasii", "person", "T")],
     [("figlio-di", "G", "T", "")]),
    ("cum Maria, filia olim Theodini de", [("Maria", "person", "M"), ("Theodini", "person", "T")], [("figlio-di", "M", "T", "")]),
    ("Fulco nepos predicti Petri", [("Fulco", "person", "F"), ("Petri", "person", "P")], [("nipote-di", "F", "P", "")]),
    ("Margarite, uxori Reginaldi", [("Margarite", "person", "M"), ("Reginaldi", "person", "R")], [("coniuge-di", "M", "R", "")]),
    ("Ludovicus frater Bertholdi", [("Ludovicus", "person", "L"), ("Bertholdi", "person", "B")], [("fratello-di", "L", "B", "")]),
    ("Thomas pater Riccardi", [("Thomas", "person", "T"), ("Riccardi", "person", "R")], [("figlio-di", "R", "T", "")]),
])
def test_parentela_dalle_formule(testo, menzioni, atteso):
    assert tipi(*segmento(testo, *menzioni)) == atteso


@pytest.mark.req("REQ-ARR-17", "REQ-ARR-24")
@pytest.mark.parametrize("testo,menzioni", [
    ("Riccardus de Trentenaria, heredes Iacobi", [("Riccardus de Trentenaria", "person", "R"), ("Iacobi", "person", "I")]),
    ("Petrus et Iohannes", [("Petrus", "person", "P"), ("Iohannes", "person", "I")]),
    ("Petrus filius et heres Iohannis", [("Petrus", "person", "P"), ("Iohannis", "person", "I")]),
])
def test_niente_parentela_senza_formula_esatta(testo, menzioni):
    assert tipi(*segmento(testo, *menzioni)) == []


@pytest.mark.req("REQ-ARR-17", "REQ-ARR-23")
@pytest.mark.parametrize("testo,menzioni,atteso", [
    ("Bonifacius de Galiberto, mil., fam., Iustitiarius Terre Laboris", [("Bonifacius de Galiberto", "person", "B"), ("Terre Laboris", "place", "TL")],
     [("ufficio-in", "B", "TL", "giustiziere")]),
    ("Robino tunc castellano castri Trani", [("Robino", "person", "R"), ("Trani", "place", "T")], [("ufficio-in", "R", "T", "castellano")]),
    ("Roberto, Comestabulo Venafri", [("Roberto", "person", "R"), ("Venafri", "place", "V")], [("ufficio-in", "R", "V", "conestabile")]),
    ("Thomas comes Acerre", [("Thomas", "person", "T"), ("Acerre", "place", "A")], [("signore-di", "T", "A", "conte")]),
    ("Philippus de Russiaco, mil., dominus castri Spelturi", [("Philippus de Russiaco", "person", "P"), ("Spelturi", "place", "S")],
     [("signore-di", "P", "S", "signore")]),
    ("Raymundus, dominus castri de Cellis", [("Raymundus", "person", "R"), ("Cellis", "place", "C")], [("signore-di", "R", "C", "signore")]),
    ("Ligorio Caraczulo, de Neapoli, et sociis", [("Ligorio Caraczulo", "person", "L"), ("Neapoli", "place", "N")], [("origine-da", "L", "N", "")]),
])
def test_uffici_signorie_e_origine(testo, menzioni, atteso):
    assert tipi(*segmento(testo, *menzioni)) == atteso


@pytest.mark.req("REQ-ARR-23", "REQ-ARR-24")
@pytest.mark.parametrize("testo,menzioni", [
    ("regis Conradini vicarium in Sicilia", [("Conradini", "person", "C"), ("Sicilia", "place", "S")]),   # vicario di Corradino
    ("princeps de Acerris", [("princeps", "person", "P"), ("Acerris", "place", "A")]),                    # provenienza, non origine
    ("Petrus dominus Barolum venit", [("Petrus", "person", "P"), ("Barolum", "place", "B")]),             # «dominus» senza «castri»
    ("Bertholdi cum quingentis militibus Cornetum", [("Bertholdi", "person", "B"), ("Cornetum", "place", "C")]),
    ("Petrus, princeps de Acerris", [("Petrus", "person", "P"), ("Acerris", "place", "A")]),
])
def test_luoghi_senza_formula_affidabile_non_danno_relazioni(testo, menzioni):
    assert tipi(*segmento(testo, *menzioni)) == []


@pytest.mark.req("REQ-ARR-12")
def test_destinatario_dopo_la_formula_d_indirizzo():
    testo, ms = segmento("Scriptum est mag. Palmerio de Riso. Cum audita", ("Palmerio de Riso", "person", "P"))
    d = r.destinatario(testo, ms, CFG["atto"])
    assert d.soggetto == "P" and d.tipo == "destinatario" and d.certezza == "medium"
    assert d.prova == "Scriptum est mag. Palmerio de Riso"


@pytest.mark.req("REQ-ARR-12", "REQ-ARR-24")
@pytest.mark.parametrize("testo,menzioni", [
    ("Scriptum est eidem. Cum velimus ut Bartholomeus", [("Bartholomeus", "person", "B")]),
    ("Scriptum est Camerario Urbis ut restituat Petro", [("Petro", "person", "P")]),
    ("Scriptum est hominibus Guilionisii etc. Ex parte Guilielmi", [("Guilielmi", "person", "G")]),
    ("Ex parte Guilielmi", [("Guilielmi", "person", "G")]),
    ("Scriptum est Capue", [("Capue", "place", "C")]),
])
def test_niente_destinatario_se_tra_formula_e_nome_c_e_altro(testo, menzioni):
    assert r.destinatario(*segmento(testo, *menzioni), CFG["atto"]) is None


@pytest.mark.req("REQ-ARR-17")
def test_menzioni_sovrapposte_o_della_stessa_entita_sono_ignorate():
    testo = "Petrus filius Petri"
    ms = [r.M(0, 6, "person", "P"), r.M(14, 19, "person", "P")]
    assert r.asserzioni_segmento(testo, ms, CFG) == []
    sovrapposte = [r.M(0, 12, "person", "A"), r.M(7, 19, "person", "B")]
    assert r.asserzioni_segmento(testo, sovrapposte, CFG) == []


@pytest.mark.req("REQ-ARR-18")
def test_ogni_tipo_ha_livelli_noti_lettura_inversa_e_oggetto():
    livelli = set(CFG["livelli"])
    codici = {t["code"] for t in CFG["tipi"]}
    for t in CFG["tipi"]:
        assert t["livelli"] and set(t["livelli"]) <= livelli
        assert t["inverso"] and t["oggetto"] in ("persona", "luogo")
    usati = set(CFG["parentela"]["parole"].values()) | set(CFG["parentela"]["inversi"].values())
    usati |= {v[0] for v in CFG["uffici"]["uffici"].values()} | {"origine-da", "a-capo-di", "membro-di"}
    usati |= {v[0] for v in CFG["fedelta"]["parole"].values()}
    usati |= set(CFG["fonte"]["diretti"].values()) | set(CFG["fonte"]["inversi"].values())
    assert usati <= codici


@pytest.mark.req("REQ-ARR-24")
@pytest.mark.parametrize("testo,menzioni", [
    ("Petrus Capua", [("Petrus", "person", "P"), ("Capua", "place", "C")]),                              # nessuna parola
    ("Petrus, mil., fam., Capua", [("Petrus", "person", "P"), ("Capua", "place", "C")]),                 # solo titoli
    ("Petrus, castellanus et custos castri Capue", [("Petrus", "person", "P"), ("Capue", "place", "C")]),  # parole non ammesse
    ("Petrus, castellanus de Capua", [("Petrus", "person", "P"), ("Capua", "place", "C")]),               # «de» subito dopo
    ("Petrus, dominus generalis Capue", [("Petrus", "person", "P"), ("Capue", "place", "C")]),            # signoria senza castri
    ("Petrus magister in Capua", [("Petrus", "person", "P"), ("Capua", "place", "C")]),                   # caso discordante
    ("Petrus, castellanus quidem nobilis atque fidelis valde Capue",
     [("Petrus", "person", "P"), ("Capue", "place", "C")]),                                               # troppe parole
])
def test_uffici_casi_limite(testo, menzioni):
    assert tipi(*segmento(testo, *menzioni)) == []


@pytest.mark.req("REQ-ARR-24")
def test_accordo_richiede_una_parola():
    assert r._accordo("", "castellano", CFG["uffici"]) is False


# ------------------------------------------------------------------ versione 0.4: gruppi, fedeltà, «fidelis noster»
P, G, L = "person", "group", "place"


@pytest.mark.req("REQ-ARR-17")
@pytest.mark.parametrize("testo,menzioni,atteso", [
    ("Alaricus, rex Gothorum, venit", [("Alaricus", P, "A"), ("Gothorum", G, "GG")], [("a-capo-di", "A", "GG", "re")]),
    ("cum Lodewicus Francorum rex iret", [("Lodewicus", P, "L"), ("Francorum", G, "FF")], [("a-capo-di", "L", "FF", "re")]),
    ("rex Anglorum Henricus obiit", [("Anglorum", G, "AA"), ("Henricus", P, "H")], [("a-capo-di", "H", "AA", "re")]),
    ("frater Iohannes de ordine Predicatorum", [("Iohannes", P, "I"), ("Predicatorum", G, "OP")], [("membro-di", "I", "OP", "")]),
    ("Rinaldo, vassallo mag. Gaufridi", [("Rinaldo", P, "R"), ("Gaufridi", P, "G")], [("fedele-di", "R", "G", "vassallo")]),
    ("Giroldus miles Petri venit", [("Giroldus", P, "G"), ("Petri", P, "P")], [("cavaliere-di", "G", "P", "miles")]),
    ("Conradus, imperatoris Friderici filius", [("Conradus", P, "C"), ("Friderici", P, "F")], [("figlio-di", "C", "F", "")]),
])
def test_gruppi_fedelta_e_parentela_posposta(testo, menzioni, atteso):
    assert tipi(*segmento(testo, *menzioni)) == atteso


@pytest.mark.req("REQ-ARR-17", "REQ-ARR-24")
@pytest.mark.parametrize("testo,menzioni", [
    ("Petrus miles, Iohannis filius", [("Petrus", P, "P"), ("Iohannis", G, "I")]),                 # il titolo non dice di chi
    ("Petrus miles Iohannes", [("Petrus", P, "P"), ("Iohannes", P, "I")]),                         # due nominativi: un elenco
    ("Petrum vassallus Iohannis", [("Petrum", P, "P"), ("Iohannis", P, "I")]),                     # casi discordi
    ("Imperatorem magistrum domus Theutonicorum", [("Imperatorem", P, "F"), ("Theutonicorum", G, "T")]),  # due persone
    ("Henricus rex Anglos vicit", [("Henricus", P, "H"), ("Anglos", G, "A")]),                     # il gruppo non è al genitivo
    ("Chunradus, frater Bertholdus", [("Chunradus", P, "C"), ("Bertholdus", P, "B")]),             # un frate, non un fratello
    ("nepos Karoli, filius Berte", [("Karoli", P, "K"), ("Berte", P, "B")]),                       # figlio di Berta è il nipote
    ("Henrico Salaxesio, Constantini filii quondam Petri", [("Henrico Salaxesio", P, "H"), ("Constantini", P, "C")]),   # un elenco
    ("Philippus comes in Angliam rediit", [("Philippus", P, "P"), ("Angliam", L, "A")]),
    ("Thomasio, filio Osmundi, justitiario Basilicate", [("Osmundi", P, "O"), ("Basilicate", L, "B")]),   # lo è Tommaso
])
def test_formule_che_somigliano_ma_non_bastano(testo, menzioni):
    assert tipi(*segmento(testo, *menzioni)) == []


ATTO = segmento("Fridericus, Dei gratia Romanorum imperator, universis.", ("Fridericus", P, "F"))


def fedeli(testo, *menzioni, chi="F"):
    return [(a.tipo, a.soggetto, a.oggetto, a.valore, a.prova)
            for a in r.fedeli_dell_emittente(*segmento(testo, *menzioni), chi, CFG)]


@pytest.mark.req("REQ-ARR-17")
def test_fidelis_noster_lega_a_chi_emette_l_atto():
    assert r.emittente([ATTO], CFG) == "F"
    assert fedeli("quod Petrus de Vinea, dilectus fidelis noster, dixit", ("Petrus de Vinea", P, "P")) == [
        ("fedele-di", "P", "F", "fidelis noster", "Petrus de Vinea, dilectus fidelis noster")]
    assert fedeli("mandamus fideli nostro Riccardo", ("Riccardo", P, "R"))[0][:3] == ("fedele-di", "R", "F")
    # il luogo che la fonte marca dentro il nome non conta
    assert fedeli("per Petrum de Capua notarium et fidelem nostrum", ("Petrum", P, "P"), ("Capua", L, "C"))[0][:3] == (
        "fedele-di", "P", "F")


@pytest.mark.req("REQ-ARR-17", "REQ-ARR-24")
def test_fidelis_noster_tace_se_non_si_sa_di_chi():
    altro = segmento("Henricus, Dei gratia rex, omnibus.", ("Henricus", P, "H"))
    assert r.emittente([ATTO, altro], CFG) is None                                    # due intitolazioni nella stessa unità
    assert r.emittente([segmento("Fridericus venit Capuam.", ("Fridericus", P, "F"))], CFG) is None
    assert r.emittente([("Nota.", [])] * 3 + [ATTO], CFG) is None                     # troppo avanti
    assert fedeli("Petrum, fidelis noster", ("Petrum", P, "P")) == []                 # casi discordi
    assert fedeli("Fridericus fidelis noster", ("Fridericus", P, "F")) == []          # chi parla
    assert fedeli("Petrus venit et castrum tenuit fidelis noster", ("Petrus", P, "P")) == []
    assert fedeli("comes Tholosanus et fidelis noster, Ricardus comes", ("Ricardus", P, "R")) == []     # un elenco
    assert fedeli("Arnoldus scultetus Aquensis, fidelis noster", ("Aquensis", P, "A")) == []            # non è il nome
