"""Regole dei titoli e degli uffici letti accanto a un nome, e vocabolario dei ruoli (REQ-MOD-03).

Le frasi seguono formule comuni nelle edizioni del Regno; i nomi sono inventati.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest

from rfm import relazioni, titoli


def letti(testo: str) -> list[tuple]:
    """Nomi di persona tra ``[ ]``, di luogo tra ``{ }``: ``(nome, titolo)`` nell'ordine del passo."""
    pulito, menzioni, aperta, nomi = "", [], None, {}
    for c in testo:
        if c in "[{":
            aperta = len(pulito)
        elif c in "]}":
            chi = pulito[aperta:]
            nomi[len(menzioni)] = chi
            menzioni.append(titoli.Menzione(aperta, len(pulito), "person" if c == "]" else "place", len(menzioni)))
        else:
            pulito += c
    gia = relazioni.asserzioni_segmento(pulito, menzioni, relazioni.carica())
    return [(nomi[t.soggetto], t.valore) for t in titoli.titoli_segmento(pulito, menzioni, gia)]


@pytest.mark.req("REQ-MOD-03")
@pytest.mark.parametrize("testo, attesi", [
    ("[Gervasius], miles, venit.", [("Gervasius", "cavaliere")]),
    ("coram magistro [Roberto] et [Iohanne] iudice", [("Roberto", "maestro"), ("Iohanne", "giudice")]),
    ("[Riccardus], notarius, et [Petrus] dixerunt", [("Riccardus", "notaio")]),
    ("[princeps Manfredus] venit", [("princeps Manfredus", "principe")]),
])
def test_il_titolo_va_alla_persona_giusta(testo, attesi):
    assert letti(testo) == attesi


@pytest.mark.req("REQ-MOD-03")
@pytest.mark.parametrize("testo", [
    "[Gervasius] venit.",
    "dominus [Gervasius] venit.",                       # «dominus» è un appellativo: non dice un ufficio
    "[Gervasius], fidelis noster, venit.",
    "[Nicolaus] Rex dixit",                             # maiuscolo subito dopo il nome: può essere un cognome
    "[Robertus], dictus Comes, venit",                  # un soprannome
])
def test_dove_non_c_e_un_titolo_sicuro_non_si_propone_nulla(testo):
    assert letti(testo) == []


@pytest.mark.req("REQ-MOD-03", "REQ-ARR-17")
def test_l_ufficio_con_il_luogo_resta_alla_relazione():
    assert letti("[Thomas] comes {Acerre} venit") == []
    assert letti("[Gervasius], mil., castellanus castri {Lucerie} erat") == [("Gervasius", "cavaliere")]


@pytest.mark.req("REQ-MOD-03")
def test_il_vocabolario_e_completo_e_senza_doppioni():
    valori, categorie = titoli.valori(), titoli.carica()["categorie"]
    assert len({v["valore"] for v in valori}) == len(valori) > 40
    assert {v["categoria"] for v in valori} <= set(categorie)
    ruoli = titoli.ruoli()
    assert len({r["codice"] for r in ruoli}) == len(ruoli) and all(r["etichetta"] and r["significato"] for r in ruoli)
    assert "destinatario" in {r["codice"] for r in ruoli}       # il ruolo che il modulo assegna
