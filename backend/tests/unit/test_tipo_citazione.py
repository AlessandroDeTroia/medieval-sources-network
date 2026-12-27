"""Popolo, luogo o altro: la lettura di una citazione e degli elementi Wikidata (REQ-ARR-36).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import pytest

from rfm import tipo_citazione as tc

pytestmark = pytest.mark.req("REQ-ARR-36")
ETNICI = tc.Etnici(["Gallicorum", "Messanensium", "Cusentinos", "Francie", "Brundisii"])


def leggi(testo, etichetta=""):
    """La citazione è tra parentesi quadre."""
    a, b = testo.index("["), testo.index("]") - 1
    return ETNICI.leggi(testo.replace("[", "").replace("]", ""), a, b, etichetta)


@pytest.mark.parametrize("testo, certezza", [
    ("ad subsidia [Gallicorum] venit", "high"),                      # la desinenza basta
    ("contra [Gallicos] rebellabunt", "high"),
    ("tunc [Messanenses] terga dant", "high"),
    ("propter quod [Gallici] nimium formidabant", "high"),           # -i con un verbo al plurale
    ("cum [Gallicis] pugnavit", "high"),
    ("relictis comite ac [Romanis] in conflictu", "medium"),         # -is senza altro: etnico della tavola
    ("milites [Gallicos] vociferant", "medium"),                     # aggettivo di persone
    ("gens [Gallica] fugit", "medium"),                              # singolare, ma accanto a un collettivo
    ("non toleraret populus [Messanensis]", "medium"),
    ("in carminibus suis longis [Gallicis]", "low"),                 # forse aggettivo di una cosa
])
def test_un_popolo(testo, certezza):
    x = leggi(testo, "Francia")
    assert (x.che, x.certezza) == ("popolo", certezza), x
    assert x.prove


@pytest.mark.parametrize("testo, che", [
    ("Ludovicus rex [Francorum] vir inclitus", "titolo"),
    ("rex Francorum et [Anglorum] venit", "titolo"),
    ("[Romanorum] imperator", "titolo"),
    ("captionem principis et [Gallicorum] exterminium", "popolo"),   # la congiunzione unisce due cose diverse
    ("nuntii [Syculorum] regis Aragonum presentiam adeunt", "popolo"),
    ("nulli parcit [Gallicus] sed necat", "singolo"),
    ("iuvenis natione [Theutonicus] venit", "singolo"),
    ("relatione hominis [Gallici] premonitus", "singolo"),
    ("testes sunt Stephanus [Normanni] et alii", "singolo"),         # un soprannome al genitivo
    ("ecclesie [Romane] donatur", "aggettivo"),
    ("super equos [Gallicos] ascendunt", "aggettivo"),
    ("rex [Francie] venit", ""),
    ("portum [Brundisii] intrat", ""),                                # genitivo di un luogo
    ("dominus [Petrus] venit", ""),
    ("dictis [gallicis] datis", ""),                                 # minuscolo: non è un nome
])
def test_non_un_popolo(testo, che):
    assert leggi(testo).che == che


def test_un_luogo_che_si_chiama_al_plurale_non_e_un_popolo():
    assert leggi("comes [Fundorum] venit", "Fondi").che == ""
    assert leggi("versus [Messanam] tendit", "Messina").che == ""
    etnici = tc.Etnici(["Messanos"])
    assert not etnici.indica_un_popolo("Messana", "Messina") and etnici.indica_un_popolo("Gallica", "Francia")
    assert ETNICI.radice("Cusentini") and not ETNICI.radice("Tunisii")


def elemento(p31=(), coordinate=False, abitanti=()):
    v = lambda x, q=None: {"rank": "normal", "mainsnak": {"datavalue": {"value": x}}, "qualifiers": q or {}}   # noqa: E731
    q = lambda *ids: {"P518": [{"datavalue": {"value": {"id": i}}} for i in ids]}                             # noqa: E731
    c = {"P31": [v({"id": x}) for x in p31], "P1549": [v({"language": l, "text": t}, q(*ids)) for l, t, ids in abitanti]}
    if coordinate:
        c["P625"] = [v({"latitude": 1, "longitude": 1})]
    return {"claims": c}


def test_che_cosa_e_un_elemento_wikidata():
    francia = tc.leggi_elemento(elemento(["Q3624078"], True, [("it", "francese", ["Q110786"]), ("it", "francesi", ["Q146786"]),
                                                              ("fr", "Français", [])]))
    assert francia == {"tipo": "place", "abitanti": ["Francesi"]}
    assert tc.leggi_elemento(elemento(["Q4204501"], True))["tipo"] == "group"       # i Longobardi hanno anche coordinate
    assert tc.leggi_elemento(elemento(["Q5"]))["tipo"] == "person"
    assert tc.leggi_elemento(elemento(["Q183366"]))["tipo"] == "place"              # la Tuscia, senza coordinate
    assert tc.leggi_elemento(elemento(["Q18487055"])) == {"tipo": "", "abitanti": []}
    assert tc.leggi_elemento({})["tipo"] == ""
    # solo il singolare: il plurale si forma quando ce n'è uno solo possibile; il femminile no
    assert tc.leggi_elemento(elemento(abitanti=[("it", "catalano", ["Q47088290"])]))["abitanti"] == ["Catalani"]
    assert tc.leggi_elemento(elemento(abitanti=[("it", "greco", []), ("it", "greche", ["Q47088295"])]))["abitanti"] == []


def test_il_nome_del_gruppo():
    assert tc.nome_del_gruppo("regin", "Regini", ["Calabresi", "Reggini"]) == ("Reggini", True)
    assert tc.nome_del_gruppo("galic", "Gallici", ["Francesi"]) == ("Francesi", True)
    assert tc.nome_del_gruppo("tusc", "Tusci", []) == ("Tusci", False)
    for forma, nome in (("Messanensium", "Messanenses"), ("Syculorum", "Syculi"), ("Provincialibus", "Provinciales"),
                        ("Tuscis", "Tusci"), ("Arabum", "Arabes")):
        assert tc.nominativo(forma) == nome
