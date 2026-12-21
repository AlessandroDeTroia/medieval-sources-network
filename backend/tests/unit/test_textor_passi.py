"""Dal passo del portale al frammento TEI dell'edizione Textor, per proporre una marcatura (REQ-CON-10, REQ-CON-11).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest
from lxml import etree

from rfm import textor_passi as tp
from rfm.connectors.textor import TextorConnector
from rfm.plugins import CONFIG_DIR

from ..conftest import FIXTURES

pytestmark = pytest.mark.req("REQ-CON-10", "REQ-CON-11")


@pytest.fixture
def connettore():
    return TextorConnector(CONFIG_DIR / "textor.json")


def _carica(connettore, percorso, slug="prova"):
    return connettore.load(percorso, slug), etree.parse(str(percorso)).getroot()


def _tratto(corpus, parola, quale=-1, testo=None):
    """Il passo e la posizione di una parola (l'ultima, per impostazione)."""
    for s in corpus.segments:
        if testo and s.rif["testo"] != testo:
            continue
        i = [j for j in range(len(s.text)) if s.text.startswith(parola, j)]
        if i:
            return s, i[quale], i[quale] + len(parola)
    raise AssertionError(parola)


def test_parola_non_marcata_nel_primo_testo(connettore):
    corpus, root = _carica(connettore, FIXTURES / "textor_raccolta.xml")
    s, a, b = _tratto(corpus, "misit")
    fr = tp.frammento(connettore, root, s.rif, a, b, "misit")
    assert (fr.find, fr.occurrence, fr.primo_testo) == ("misit", 1, True)
    assert fr.unita.startswith("<p ") and 'n="1"' in fr.unita and "misit" in fr.unita
    assert tp.marcatura(fr.find, "person", "p_x") == '<persName ref="#p_x">misit</persName>'
    # dentro un elemento che non è un nome (seg del cursus) si marca
    s, a, b = _tratto(corpus, "contra")
    assert tp.frammento(connettore, root, s.rif, a, b, "contra").find == "contra"


def test_nome_gia_marcato_o_a_cavallo_di_elementi(connettore):
    corpus, root = _carica(connettore, FIXTURES / "textor_raccolta.xml")
    s, a, b = _tratto(corpus, "Petrum")
    with pytest.raises(tp.NonMarcabile) as e:
        tp.frammento(connettore, root, s.rif, a, b, "Petrum")
    assert e.value.gia_marcato
    s, a, b = _tratto(corpus, "Petrum misit")                         # a cavallo di </persName></lem>…</app>
    with pytest.raises(tp.NonMarcabile) as e:
        tp.frammento(connettore, root, s.rif, a, b)
    assert not e.value.gia_marcato and "attraversa" in str(e.value)


def test_secondo_testo_e_lettera_annidata(connettore):
    corpus, root = _carica(connettore, FIXTURES / "textor_raccolta.xml")
    s, a, b = _tratto(corpus, "Alia", testo="liber02-testo")
    fr = tp.frammento(connettore, root, s.rif, a, b, "Alia")
    assert s.rif["ref"] == "2.8" and not fr.primo_testo
    assert fr.unita.startswith("<div ") and 'type="epistola"' in fr.unita       # l'unità è la lettera intera


def test_occorrenze_contate_nel_tei_dell_unita_con_note_e_rilievi(connettore, tmp_path):
    f = tmp_path / "occorrenze.xml"
    f.write_text('<teiCorpus xmlns="http://www.tei-c.org/ns/1.0"><TEI xml:id="t1"><text type="testo"><body>'
                 '<div n="I"><l n="1">Rex venit,   <note>rex in nota</note> rex <hi>rex</hi> et rex &amp; abiit</l>'
                 '<l n="2">rex</l></div></body></text></TEI></teiCorpus>', encoding="utf-8")
    corpus, root = _carica(connettore, f)
    s = next(x for x in corpus.segments if x.rif["ref"] == "I.1")
    assert s.text == "Rex venit,  rex  et rex & abiit"               # note e rilievi non sono testo della fonte
    a = s.text.rindex("rex")
    fr = tp.frammento(connettore, root, s.rif, a, a + 3, "rex")
    assert fr.occurrence == 4                                       # nella nota, nel testo, nel rilievo, poi questa
    assert tp.conta_in(fr.unita, "rex") == 4 and "MSN" not in fr.unita
    a = s.text.index("rex &")
    assert tp.frammento(connettore, root, s.rif, a, a + 5, "rex &").find == "rex &amp;"     # come nel TEI


def test_passo_senza_riferimento_o_cambiato(connettore):
    corpus, root = _carica(connettore, FIXTURES / "textor_raccolta.xml")
    s, a, b = _tratto(corpus, "misit")
    with pytest.raises(tp.PassoNonTrovato, match="rielaborata"):
        tp.frammento(connettore, root, {}, a, b)
    with pytest.raises(tp.PassoNonTrovato, match="assente"):
        tp.frammento(connettore, root, {**s.rif, "ref": "9.9"}, a, b)
    with pytest.raises(tp.PassoNonTrovato, match="non corrisponde"):
        tp.frammento(connettore, root, s.rif, a, b, "venit")
    with pytest.raises(tp.NonMarcabile):
        tp.marcatura("x", "event", "a")
