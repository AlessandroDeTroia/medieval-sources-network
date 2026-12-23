"""Abbinamento delle persone tra fonti (REQ-VAL-51): nomi, aggiunte, titoli, vicini, pesi e giudizio.

I casi vengono dalle coppie candidate della versione dimostrativa (registri angioini, Pseudo-Iamsilla,
Saba Malaspina). Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest

from rfm import abbinamento as ab

pytestmark = pytest.mark.req("REQ-VAL-51")


@pytest.mark.parametrize("etichetta, nome, aggiunte, titoli", [
    ("Simoni de Casalinovo", "simone", ["casalinou"], set()),
    ("Giovanni di Mele (nipote di Pietro I Ruffo)", "giovanni", ["mel"], set()),
    ("Amadeus comes Sabaudie", "amade", ["sabaudi"], {"conte"}),
    ("Guglielmo (decano di Nicastro)", "guglielmo", [], {"decano"}),
    ("Federico II imperatore", "federico", ["#ii"], {"imperatore"}),
    ("Iacobus de Sabello", "giacomo", ["sabel"], set()),
    ("Manfredi, re di Sicilia", "manfredi", [], {"re"}),
    ("Pietro I Ruffo di Calabria", "pietro", ["#i", "ruf", "calabri"], set()),
    ("Bertoldo, nipote di Bertoldo marchese di Hohenburg", "bertoldo", [], set()),   # il titolo è del parente
    ("Gervasio de Matino", "geruas", ["matin"], set()),
    ("Gervasius de Matino", "geruas", ["matin"], set()),
])
def test_analisi_del_nome(etichetta, nome, aggiunte, titoli):
    n = ab.analizza(etichetta)
    assert (n.nome, n.aggiunte, n.titoli) == (nome, aggiunte, titoli)


def test_casi_latini_e_italiani_dello_stesso_nome():
    for forme, atteso in ((["Iohannes", "Iohanni", "Iohannis", "Iohanne", "Johannem", "Giovanni"], "giovanni"),
                          (["Iohanna", "Iohannam", "Giovanna"], "giovanna"),
                          (["Philippo", "Philippus", "Filippo"], "filippo"),
                          (["Manfridus", "Manfredus", "Manfredi"], "manfredi"),
                          (["Guillelmi", "Guglielmo"], "guglielmo")):
        assert {ab.analizza(f).nome for f in forme} == {atteso}


def test_iniziali_nomi_generici_e_vuoti():
    assert ab.analizza("I.?").nome == ""
    assert ab.analizza("").nome == ""
    assert ab.analizza("Italicus").generico and ab.analizza("Theutonicus").generico
    assert ab.analizza("Comes").titoli == {"conte"} and ab.analizza("Comes").nome == ""


def test_ortografia_radice_e_distanza():
    assert ab.ortografia("Theobaldus") == "teobaldus" and ab.ortografia("Philippus") == "filipus"
    assert ab.radice("Bartholomeus") == ab.radice("Bartolomeo") == "bartolome"
    assert ab.radice("Ugo") == "ugo"                                   # resta una radice di almeno tre lettere
    assert ab.levenshtein("capic", "capec") == 1 and ab.levenshtein("", "abc") == 3
    assert ab.stessa_aggiunta("filanger", "filangier") and ab.stessa_aggiunta("capic", "capec")
    assert not ab.stessa_aggiunta("montefort", "montefeltr")           # Jaro-Winkler li darebbe uguali
    assert not ab.stessa_aggiunta("martin", "martiran")


def s(id_, fonte, etichetta, vicini=()):
    return ab.scheda(id_, {fonte}, etichetta, vicini)


def test_confronto_per_campi():
    lv = ab.confronta(s(1, "a", "Galvanus Lancea"), s(2, "b", "Galvano Lancia"))
    assert lv == {"nome": "uguale", "aggiunta": "concorda", "titolo": None, "vicini": None}
    assert ab.confronta(s(1, "a", "Giovanni di Mareri"), s(2, "b", "Giovanni di Trani"))["aggiunta"] == "discorda"
    assert ab.confronta(s(1, "a", "Corrado IV di Germania"), s(2, "b", "Corradinus"))["nome"] == "diverso"
    assert ab.confronta(s(1, "a", "Pandolfo II conte"), s(2, "b", "Pandulfus comes"))["nome"] == "simile"
    assert ab.confronta(s(1, "a", "Federico I"), s(2, "b", "Federico II"))["aggiunta"] == "discorda"
    assert ab.confronta(s(1, "a", "Pietro III d’Aragona"), s(2, "b", "Petrus III"))["aggiunta"] == "concorda"
    assert ab.confronta(s(1, "a", "Federico II"), s(2, "b", "Federico II"))["aggiunta"] == "concorda"
    assert ab.confronta(s(1, "a", "Bertoldo marchese"), s(2, "b", "Bertholdus marchio"))["titolo"] == "concorda"
    assert ab.confronta(s(1, "a", "Bertoldo marchese"), s(2, "b", "Bertholdus comes"))["titolo"] == "discorda"
    assert ab.confronta(s(1, "a", "I."), s(2, "b", "Iohannes"))["nome"] is None
    vic = ab.confronta(s(1, "a", "Pippione", ["manfredi|", "corrado|"]), s(2, "b", "Pipionus", ["manfredi|", "corrado|"]))
    assert vic["vicini"] == "molti"
    assert ab.confronta(s(1, "a", "X", ["a|"]), s(2, "b", "X", ["a|", "b|"]))["vicini"] == "uno"
    assert ab.confronta(s(1, "a", "X", ["a|"]), s(2, "b", "X", ["b|"]))["vicini"] == "nessuno"
    assert ab.scheda(1, {"a"}, "Galvano Lancia", ["galvano|lanci", "x|"]).vicini == {"x|"}   # se stessa non conta


def popolazione():
    """Una cronaca piccola e un registro grande con molti Giovanni e un solo Galvano."""
    cronaca = [s(1, "c", "Galvano Lancia", ["manfredi|"]), s(2, "c", "Giovanni di Mareri"), s(3, "c", "Stefano"),
               s(4, "c", "Manfredi, re di Sicilia", ["galvano|lanci"]), s(5, "c", "Bertoldo marchese di Hohenburg")]
    registro = [s(100 + i, "r", f"Iohannes de Loco{i}") for i in range(40)]
    registro += [s(200 + i, "r", f"Stephanus de Terra{i}") for i in range(10)]
    registro += [s(300, "r", "Galvanus Lancea", ["manfredi|"]), s(301, "r", "Iohannes de Trano"),
                 s(302, "r", "Manfridus", ["galvano|lanci"]), s(303, "r", "Bertholdus marchio"),
                 s(304, "r", "Gualterius"), s(305, "r", "Italicus")]
    return cronaca + registro


def test_giudizio_e_pesi():
    schede = popolazione()
    giudizi, mod = ab.giudica(schede)
    coppie = {(g.a.etichetta, g.b.etichetta): g for g in giudizi}
    galvano = coppie[("Galvano Lancia", "Galvanus Lancea")]
    assert galvano.esito == "probabile" and galvano.probabilita > .95
    assert [c["campo"] for c in galvano.campi] == ["nome", "aggiunta", "vicini"]
    assert all(c["peso"] >= 0 for c in galvano.campi) and galvano.campi[1]["peso"] > 5
    assert not any("Mareri" in a for a, _ in coppie)                    # Giovanni di Mareri non è Iohannes de Trano
    assert not any(a == "Stefano" for a, _ in coppie)                    # un nome comune da solo non basta
    assert mod.a_priori(schede[0], schede[-1]) == pytest.approx(1 / 56)
    assert mod.u_nome("giovanni") > mod.u_nome("galvano")
    assert "nome di battesimo uguale" in ab.descrivi(galvano) and ab.descrivi(galvano).startswith("probabile")


def test_solo_nome_mai_probabile():
    schede = [s(1, "c", "Davide"), s(2, "r", "David"), s(3, "r", "Gualterius"), s(4, "c", "Romualdus")]
    assert ab.giudica(schede, soglia_possibile=.1)[0] == []                    # nomi nudi: mai proposti (REQ-ARR-28)
    giudizi, _ = ab.giudica(schede, soglia_possibile=.1, nomi_nudi="possibili")
    assert [(g.a.etichetta, g.b.etichetta, g.esito) for g in giudizi] == [("Davide", "David", "possibile")]
    assert giudizi[0].probabilita > .5


def test_stessa_fonte_e_generici_esclusi():
    schede = [s(1, "c", "Galvano Lancia"), s(2, "c", "Galvanus Lancea"), s(3, "r", "Italicus"), s(4, "c", "Italicus")]
    assert ab.candidate(schede) == []


def test_aggiunte_diverse_ma_stessi_compagni_si_guardano():
    a = s(1, "c", "Corrado di Truich", ["manfredi|", "galvano|lanci"])
    b = s(2, "r", "Corradus de Trivio", ["manfredi|", "galvano|lanci"])
    assert len(ab.candidate([a, b])) == 1


def test_probabilita_m_dalla_politica_e_monotonia():
    schede = popolazione()
    mod = ab.stima(schede, {"aggiunta": {"concorda": .5, "discorda": .5}})
    assert mod.m["aggiunta"] == {"concorda": .5, "discorda": .5} and mod.m["nome"] == ab.M_PREDEFINITE["nome"]
    mod.u["vicini"]["uno"] = .9                                          # pochissimi dati: «uno» quasi sempre
    assert mod.pesi({"vicini": "uno"})["vicini"] == 0.0                  # un accordo non pesa mai contro
    mod.u["vicini"]["nessuno"] = .99
    assert mod.pesi({"vicini": "nessuno"})["vicini"] < 0
    assert ab.stima_u([s(1, "a", "X")])["nome"]["uguale"] == pytest.approx(1 / 3)   # senza coppie: uniforme
    vuoto, m0 = ab.giudica([])
    assert vuoto == [] and m0.persone_per_fonte == {}


def test_tavola_dei_nomi_coerente():
    cfg = ab.carica()
    assert "ioan" not in cfg["_nomi"]                                   # radice di Giovanni e di Giovanna: ambigua
    assert cfg["_nomi_esatti"]["ioanes"] == "giovanni"
    assert {ab.ortografia(t) for t in ("rex", "comes", "marchio")} <= set(cfg["_titoli"])


def test_nome_raro_e_un_vicino_comune():
    """Come «Manfredus» e «Manfredi di Svevia» nella demo: nome raro, nessuna aggiunta, un compagno in comune."""
    a, b = s(1, "c", "Manfredi di Svevia", ["galvano|lanci"]), s(2, "r", "Manfredus", ["galvano|lanci"])
    mod = ab.Modello(m={c: dict(v) for c, v in ab.M_PREDEFINITE.items()},
                     u={"nome": {"uguale": .01, "simile": .001, "diverso": .989}, "aggiunta": {"concorda": .004, "discorda": .996},
                        "titolo": {"concorda": .25, "discorda": .75}, "vicini": {"molti": .0003, "uno": .009, "nessuno": .99}},
                     frequenze={"manfredi": .002}, persone_per_fonte={"c": 128, "r": 230})
    assert ab.giudica([a, b], modello=mod)[0] == []                            # «Manfredus» da solo non dice chi è
    giudizi, _ = ab.giudica([a, b], modello=mod, nomi_nudi="possibili")
    assert giudizi[0].esito == "possibile" and giudizi[0].probabilita > .9    # al più «possibile», anche se molto probabile


def _tutte_le_coppie(schede):
    """Il confronto di riferimento: ogni coppia di ogni blocco, una per una."""
    blocchi = {}
    for x in schede:
        if x.nome.nome and not x.nome.generico:
            blocchi.setdefault(x.nome.nome[:2], []).append(x)
    out = []
    for k in sorted(blocchi):
        membri = sorted(blocchi[k], key=lambda x: str(x.id))
        for i, a in enumerate(membri):
            for b in membri[i + 1:]:
                if (lv := ab._valuta(a, b)) is not None:
                    out.append((a, b, lv))
    return out


def test_coppie_candidate_uguali_al_confronto_una_per_una():
    """Il blocco si confronta per gruppi di nomi e scarta prima le aggiunte che discordano: le coppie, il loro ordine e i
    livelli devono restare quelli del confronto di ogni coppia (con nomi simili, aggiunte, compagni comuni, stesse fonti)."""
    import random
    rnd = random.Random(7)
    nomi = ["Riccardo", "Ricardus", "Rinaldo", "Raynaldus", "Rizzardo", "Roberto", "Robertus", "Rogerius", "Ruggero",
            "Gualterius", "Gualtiero", "Guglielmo", "Guillelmus", "Guido", "Iohannes", "Giovanni", "Riccius"]
    aggiunte = ["", " de Monte", " de Montefortis", " de Montefeltro", " Filangerius", " Filangieri", " de Aquino",
                " de Aquila", " II", " III", " comes Acerrarum", " de Sancto Severino"]
    vicini = [f"compagno{i}|" for i in range(6)]
    schede = [ab.scheda(i, {f"f{rnd.randrange(4)}"}, rnd.choice(nomi) + rnd.choice(aggiunte),
                        set(rnd.sample(vicini, rnd.randrange(4)))) for i in range(400)]
    veloce = ab.candidate(schede)
    lento = _tutte_le_coppie(schede)
    assert len(veloce) > 100
    assert [(a.id, b.id, lv) for a, b, lv in veloce] == [(a.id, b.id, lv) for a, b, lv in lento]
    con = {x.id for x in schede[:30]}
    attese = [(a.id, b.id, lv) for a, b, lv in lento if a.id in con or b.id in con]
    assert sorted((a.id, b.id, str(lv)) for a, b, lv in ab.candidate(schede, con)) == sorted(
        (a, b, str(lv)) for a, b, lv in attese)


@pytest.mark.req("REQ-NF-19")
def test_il_confronto_non_tiene_le_coppie_in_memoria():
    """Un server da 4 GB si è bloccato per i milioni di coppie tra omonimi tenute tutte insieme (23 dicembre 2026)."""
    import tracemalloc
    lettere = "abcdefgilmnoprstuz"
    schede = [s(i, f"f{i % 50}", "Iohannes") for i in range(600)]                      # nomi nudi: 180.000 coppie
    schede += [s(1000 + i, f"f{i % 50}", "Iohannes de " + "".join(lettere[(i // 18 ** k) % 18] * 1 + "a" for k in range(3)))
               for i in range(600)]                                                    # e cognomi quasi tutti diversi
    ab.stima(schede)                                                                   # riempie le cache dei nomi
    tracemalloc.start()
    trovati, _ = ab.giudizi(schede)
    picco = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    assert picco < 30e6, f"{picco / 1e6:.0f} MB"
    assert len(trovati) == len(list(trovati)) == len(list(trovati))                    # si rilegge quante volte serve


def test_aggiunte_scartate_senza_contare_le_lettere():
    import random
    rnd = random.Random(3)
    parole = ["".join(rnd.choice("abc") for _ in range(rnd.randrange(1, 14))) for _ in range(150)]
    for x in parole:
        for y in parole:
            assert ab.stessa_aggiunta(x, y) == (ab.levenshtein(x, y) < .25 * max(len(x), len(y)))
