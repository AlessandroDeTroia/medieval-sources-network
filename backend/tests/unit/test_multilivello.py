"""Misure a più livelli e deduzioni di parentela (REQ-ARR-19, REQ-RET-02, REQ-ANA-16).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest

from rfm import multilivello as mm


def L(a, b, tipo, livelli, origine="fonte", certezza="high", prova=None):
    return mm.Legame(a=a, b=b, tipo=tipo, livelli=tuple(livelli), origine=origine, certezza=certezza,
                     prova=(prova or f"f{a}{b}",))


@pytest.mark.req("REQ-ARR-19")
def test_fratelli_per_genitore_comune_con_la_certezza_piu_bassa():
    legami = [L(1, 9, "figlio-di", ["parentela"], certezza="high", prova="f1"),
              L(2, 9, "figlio-di", ["parentela"], certezza="medium", prova="w2"),
              L(3, 9, "figlio-di", ["parentela"], prova="f3"),
              L(1, 3, "fratello-di", ["parentela"], prova="f4")]           # già noti come fratelli: nessuna deduzione
    d = mm.deduci(legami)
    assert [(x.a, x.b, x.tipo, x.regola) for x in d] == [
        (1, 2, "fratello-di", "fratelli-per-genitore-comune"), (2, 3, "fratello-di", "fratelli-per-genitore-comune")]
    assert d[0].certezza == "medium" and d[0].prova == ("f1", "w2") and d[0].origine == "deduzione"
    assert not d[0].validato


@pytest.mark.req("REQ-ARR-19")
def test_affinita_per_matrimonio_e_nessuna_catena_di_deduzioni():
    legami = [L(1, 2, "coniuge-di", ["parentela"], certezza="medium", prova="f1"),
              L(2, 7, "figlio-di", ["parentela"], prova="f2"),             # suocero
              L(8, 2, "fratello-di", ["parentela"], prova="f3"),           # cognato
              L(1, 1, "coniuge-di", ["parentela"]),                        # con se stesso: ignorato
              mm.Legame(a=5, b=6, tipo="figlio-di", livelli=("parentela",), origine="deduzione")]
    d = {(x.a, x.b): x for x in mm.deduci(legami)}
    assert set(d) == {(1, 7), (1, 8)}
    assert all(x.tipo == "affine-di" and x.certezza == "medium" for x in d.values())
    assert d[(1, 7)].prova == ("f1", "f2")


@pytest.mark.req("REQ-ANA-16")
def test_partecipazione_e_sovrapposizione_come_battiston_et_al():
    legami = [L(1, 2, "figlio-di", ["parentela"]), L(1, 3, "ufficio-in", ["politico", "luoghi"]),
              L(1, 2, "copresenza", ["copresenza"]), L(2, 4, "copresenza", ["copresenza"])]
    gs = mm.strati(legami, ["parentela", "politico", "copresenza", "militare"])
    p = mm.partecipazione(gs)
    # nodo 1: un legame in parentela, politico e co-presenza; il livello militare è vuoto e non conta (M = 3)
    assert p[1]["o"] == 3 and p[1]["P"] == pytest.approx(1.0)
    assert p[4]["P"] == 0.0 and p[4]["livelli"] == 1
    assert p[2]["P"] == pytest.approx(1.5 * (1 - (1 / 3) ** 2 - (2 / 3) ** 2), abs=1e-4)
    s = mm.sovrapposizione(gs)
    comuni = {(c["a"], c["b"]): c for c in s["coppie"]}
    assert comuni[("copresenza", "parentela")]["comuni"] == 1
    assert comuni[("copresenza", "parentela")]["jaccard"] == 0.5
    # coppie collegate: (1,2) in due livelli, (1,3) in uno, (2,4) in uno; livelli con legami: 3
    assert s["coppie_collegate"] == 3 and s["coppie_in_piu_livelli"] == 1
    assert s["media"] == pytest.approx((2 + 1 + 1) / (3 * 3), abs=1e-4)


@pytest.mark.req("REQ-ANA-16")
def test_contrasti_dicono_quanto_e_grande_l_altro_livello():
    politico = [L(1, k, "ufficio-in", ["politico"]) for k in (10, 11, 12)] + [L(2, 10, "ufficio-in", ["politico"])]
    parentela = [L(2, 3, "figlio-di", ["parentela"])]
    c = mm.contrasti(mm.strati(politico + parentela), {1: "Pietro"})
    assert {"id": 1, "nome": "Pietro", "centrale_in": "politico", "grado": 3, "senza_legami_in": "parentela",
            "legami_dell_altro_livello": 1, "nodi_dell_altro_livello": 2} in c
    assert not [x for x in c if x["centrale_in"] == "parentela"]       # troppo pochi legami per dire chi è centrale


@pytest.mark.req("REQ-RET-02", "REQ-ANA-16")
def test_valuta_livelli_vuoti_copresenza_e_deduzioni_dichiarate():
    legami = [L(1, 9, "figlio-di", ["parentela"]), L(2, 9, "figlio-di", ["parentela"])]
    legami += [L(a, b, "copresenza", ["copresenza"], origine="copresenza") for a, b in [(1, 2), (1, 3), (2, 3), (3, 4)]]
    v = mm.valuta(legami, ["parentela", "militare", "copresenza"], {"parentela": "parentela e matrimonio"},
                  {1: "A", 2: "B"}, deduzioni=True)
    per = {x["codice"]: x for x in v.livelli}
    assert per["parentela"]["legami"] == 3 and per["parentela"]["origini"] == {"fonte": 2, "deduzione": 1}
    assert per["militare"]["legami"] == 0
    assert v.deduzioni == [{"a": 1, "b": 2, "nome_a": "A", "nome_b": "B", "tipo": "fratello-di",
                            "regola": "fratelli-per-genitore-comune", "certezza": "high", "prove": ["f19", "f29"]}]
    testi = " ".join(v.avvertenze)
    assert "Nessun legame nel livello «militare»" in testi and "non applicabile" in testi
    assert "La co-presenza ha 4 legami contro 3" in testi and "1 legami dedotti" in testi
    assert v.aggregata["nodi"] == 5 and v.distribuzione == {1: 3, 2: 2}         # 1 e 2 su due livelli; 3, 4 e 9 su uno
    senza = mm.valuta(legami, ["parentela"], deduzioni=False)
    assert senza.deduzioni == [] and senza.livelli[0]["legami"] == 2


@pytest.mark.req("REQ-ARR-19")
def test_troppi_figli_per_una_scheda_niente_deduzioni():
    legami = [L(k, 99, "figlio-di", ["parentela"]) for k in range(mm.MASSIMO_PER_SCHEDA + 1)]
    legami += [L(1000, 98, "figlio-di", ["parentela"]), L(1001, 98, "figlio-di", ["parentela"])]
    v = mm.valuta(legami, ["parentela"], deduzioni=True)
    assert v.deduzioni_totale == 1 and (v.deduzioni[0]["a"], v.deduzioni[0]["b"]) == (1000, 1001)
    assert any("non applicate a 1 schede con più di 20 figli" in a for a in v.avvertenze)


def _famiglie(livello, gruppi):
    """Un legame tra ogni due schede dello stesso gruppo."""
    import itertools
    return [L(a, b, "x", [livello]) for g in gruppi for a, b in itertools.combinations(g, 2)]


@pytest.mark.req("REQ-ANA-16")
def test_comunita_per_livello_confrontate_nmi_e_rand_corretto():
    # parentela: due famiglie; politico: due fazioni che tagliano le famiglie a metà; feudale: come la parentela
    legami = (_famiglie("parentela", [(1, 2, 3, 4), (5, 6, 7, 8)]) + _famiglie("politico", [(1, 2, 5, 6), (3, 4, 7, 8)])
              + _famiglie("feudale", [(1, 2, 3, 4), (5, 6, 7, 8)]))
    c = mm.comunita(mm.strati(legami, ["parentela", "politico", "feudale"]), {1: "Galvano", 3: "Manfredi"})
    per = {x["codice"]: x for x in c["livelli"]}
    assert per["parentela"]["comunita"] == 2 and per["parentela"]["modularita"] == pytest.approx(0.5)
    assert [g["dimensione"] for g in per["parentela"]["gruppi"]] == [4, 4]
    assert per["parentela"]["gruppi"][0]["membri"][0] == {"id": 1, "nome": "Galvano", "grado": 3}
    conf = {(x["a"], x["b"]): x for x in c["confronti"]}
    stessi = conf[("feudale", "parentela")]
    assert (stessi["comuni"], stessi["nmi"], stessi["ari"]) == (8, 1.0, 1.0)
    tagliati = conf[("parentela", "politico")]
    assert tagliati["nmi"] == 0.0
    # Rand corretto: 4 coppie insieme in entrambi; attese 12·12/28; massimo 12
    assert tagliati["ari"] == pytest.approx((4 - 144 / 28) / (12 - 144 / 28), abs=1e-4)
    assert tagliati["pochi"] is True                                    # 8 schede in comune: meno di 10
    famiglia = next(d for d in tagliati["divisi"] if d["livello"] == "parentela" and d["capo"]["id"] == 1)
    assert famiglia | {"capo": None} == {"livello": "parentela", "altro": "politico", "gruppo": 0, "capo": None,
                                          "dimensione": 4, "comuni": 4, "gruppi_nell_altro": 2, "nel_maggiore": 2}
    assert not stessi["divisi"] or all(d["gruppi_nell_altro"] == 1 for d in stessi["divisi"])


@pytest.mark.req("REQ-ANA-16")
def test_confronto_di_partizioni_casi_limite():
    assert mm.confronta_partizioni({1: 0}, {2: 0}) == {"comuni": 0, "nmi": None, "ari": None}
    # un gruppo solo in entrambi: nulla da confrontare
    assert mm.confronta_partizioni({1: 0, 2: 0, 3: 0}, {1: 5, 2: 5, 3: 5})["nmi"] is None
    # stesse divisioni con etichette diverse: identiche
    r = mm.confronta_partizioni({1: 0, 2: 0, 3: 1, 4: 1}, {1: 7, 2: 7, 3: 2, 4: 2, 9: 1})
    assert r == {"comuni": 4, "nmi": 1.0, "ari": 1.0}


@pytest.mark.req("REQ-ANA-16")
def test_comunita_livelli_troppo_grandi_e_dentro_valuta(monkeypatch):
    legami = _famiglie("parentela", [(1, 2, 3), (4, 5, 6)]) + _famiglie("copresenza", [(1, 2, 3, 4, 5, 6)])
    monkeypatch.setattr(mm, "COMUNITA_MAX_LEGAMI", 10)
    v = mm.valuta(legami, ["parentela", "copresenza", "militare"])
    per = {x["codice"]: x for x in v.comunita["livelli"]}
    assert set(per) == {"parentela", "copresenza"}                      # il livello vuoto non c'è
    assert per["copresenza"]["calcolate"] is False and per["copresenza"]["legami"] == 15
    assert "grafo di Esplora" in per["copresenza"]["motivo"]
    assert per["parentela"]["calcolate"] is True and v.comunita["confronti"] == []
