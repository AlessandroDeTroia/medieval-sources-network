"""«Solo persone in vita» in Esplora, nelle reti salvate, nelle relazioni e nei passi (REQ-ANA-35).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from datetime import date

import pytest
from django.http import QueryDict
from django.utils import timezone

from apps.factoids.models import Factoid, Mention, Provenance
from apps.factoids.relazioni import assicura_vocabolario
from apps.networks import explore, livelli
from apps.networks.services import compute
from apps.prosopography.models import DatoEsterno, Entity
from apps.sources.models import Document, Segment
from rfm import relazioni

pytestmark = pytest.mark.req("REQ-ANA-35")
D = date


def data_esterna(persona, tipo, da, a=None, stato=DatoEsterno.Stato.INFORMATIVO):
    return DatoEsterno.objects.create(entita=persona, elemento="Q0", letto_il=timezone.now(), tipo=tipo, rapporto=tipo,
                                      proprieta={"nascita": "P569", "morte": "P570"}.get(tipo, "P1317"),
                                      anno_da=da, anno_a=a or da, stato=stato)


@pytest.fixture
def atti(versione):
    """Tre atti (1240, 1255, senza data) che citano insieme le stesse tre persone: Federico morto nel 1250, Manfredi
    vissuto dal 1232 al 1266, Ignoto senza date."""
    Mention.objects.filter(segment__document__version=versione).delete()
    p = {n: Entity.objects.create(kind="person", label=n) for n in ("Federico", "Manfredi", "Ignoto")}
    data_esterna(p["Federico"], "nascita", 1194)
    data_esterna(p["Federico"], "morte", 1250)
    data_esterna(p["Manfredi"], "nascita", 1232)
    data_esterna(p["Manfredi"], "morte", 1266)
    p["segmenti"] = []
    for i, anno in enumerate((1240, 1255, None)):
        quando = D(anno, 5, 1) if anno else None
        d = Document.objects.create(version=versione, xml_id=f"atto{i}", date_not_before=quando,
                                    date_not_after=quando)
        s = Segment.objects.create(document=d, index=0, paragraph=1, text="Fridericus, Manfridus, Ignotus")
        p["segmenti"].append(s)
        for e in (p["Federico"], p["Manfredi"], p["Ignoto"]):
            Mention.objects.create(segment=s, entity=e, surface=e.label, start=0, end=3, provenance=Provenance.EDITION)
    return p


def esplora(q=""):
    return explore.explore(QueryDict(q))


def nomi(r):
    return {n[1] for n in r["nodes"]}


def legami(r):
    n = {x[0]: x[1] for x in r["nodes"]}
    return {frozenset((n[a], n[b])): w for a, b, w in r["edges"]}


def test_senza_la_modalita_restano_tutti_e_le_date_si_leggono(atti):
    r = esplora("dal=1255&al=1255")
    assert nomi(r) == {"Federico", "Manfredi", "Ignoto"}
    assert "vita" not in r["params"]["filtri"] and "date_di_vita" not in r["params"]      # impronte di prima invariate
    assert r["vita"]["modo"] is None and "tolte" not in r["vita"] and r["vita"]["senza_date"] == 1
    assert r["vita"]["date"][str(atti["Federico"].pk)] == {"da": 1194, "a": 1250, "nascita": (1194, 1194),
                                                            "morte": (1250, 1250), "floruit": None, "archivi": ["wikidata"]}
    assert r["disponibili"]["persone_con_date_di_vita"] == 2


def test_i_nodi_compaiono_e_spariscono_con_il_periodo(atti):
    assert nomi(esplora("dal=1240&al=1240&vita=possibili")) == {"Federico", "Manfredi", "Ignoto"}
    r = esplora("dal=1255&al=1255&vita=possibili")
    assert nomi(r) == {"Manfredi", "Ignoto"}
    v = r["vita"]
    assert [(x["label"], x["menzioni"], x["a"]) for x in v["tolte"]] == [("Federico", 1, 1250)]
    assert (v["tolte_totale"], v["tolte_in_parte"], v["tolte_senza_date"], v["senza_date"]) == (1, 0, 0, 1)


def test_un_periodo_lungo_conta_solo_gli_atti_coevi(atti):
    """Nel 1240-1260 Federico c'è, ma solo con l'atto scritto mentre era vivo."""
    r = esplora("dal=1240&al=1260&vita=possibili")
    fm, mi = frozenset(("Federico", "Manfredi")), frozenset(("Manfredi", "Ignoto"))
    assert legami(r)[fm] == 1 and legami(r)[mi] == 2
    assert legami(esplora("dal=1240&al=1260"))[fm] == 2
    assert r["vita"]["tolte_totale"] == 0 and r["vita"]["tolte_in_parte"] == 1


def test_senza_periodo_gli_atti_senza_data_non_si_filtrano(atti):
    assert legami(esplora("vita=possibili"))[frozenset(("Federico", "Manfredi"))] == 2         # 1240 e senza data
    assert legami(esplora())[frozenset(("Federico", "Manfredi"))] == 3


def test_solo_chi_ha_date_note(atti):
    r = esplora("dal=1240&al=1240&vita=note")
    assert nomi(r) == {"Federico", "Manfredi"}
    assert r["vita"]["tolte_senza_date"] == 1 and r["vita"]["senza_date"] == 0


def test_date_ereditate_confrontate_con_il_periodo_scelto(atti, versione):
    f = versione.source
    f.copertura_da, f.copertura_a = D(1210, 1, 1), D(1258, 12, 31)
    f.save()
    assert "Federico" in nomi(esplora("dal=1245&al=1245&vita=possibili&date=ereditate"))
    assert "Federico" not in nomi(esplora("dal=1252&al=1252&vita=possibili&date=ereditate"))
    assert "Federico" in nomi(esplora("dal=1252&al=1252&date=ereditate"))


def test_date_rifiutate_e_schede_ricondotte(atti):
    DatoEsterno.objects.filter(entita=atti["Federico"], tipo="morte").update(stato=DatoEsterno.Stato.RIFIUTATO)
    # resta la sola nascita, 1194: al più fino al 1294
    r = esplora("dal=1255&al=1255&vita=possibili")
    assert "Federico" in nomi(r) and r["vita"]["date"][str(atti["Federico"].pk)]["a"] == 1294
    doppia = Entity.objects.create(kind="person", label="Ignotus", merged_into=atti["Ignoto"])
    data_esterna(doppia, "morte", 1245)
    assert nomi(esplora("dal=1255&al=1255&vita=possibili")) == {"Federico", "Manfredi"}


def test_relazioni_e_passi_seguono_la_modalita(atti):
    tipi = assicura_vocabolario(relazioni.carica())
    for s in atti["segmenti"][:2]:
        Factoid.objects.create(kind=Factoid.Kind.RELATION, segment=s, subject=atti["Manfredi"], obj=atti["Federico"],
                               relation_type=tipi["figlio-di"], provenance=Provenance.EDITION, resp="prova")
    q = "dal=1255&al=1255&livelli=parentela"
    assert "Federico" in nomi(esplora(q)) and "Federico" not in nomi(esplora(q + "&vita=possibili"))
    coppia = f"a={atti['Manfredi'].pk}&b={atti['Federico'].pk}&dal=1240&al=1260"
    assert livelli.passi_insieme(QueryDict(coppia))["totale"] == 2
    assert livelli.passi_insieme(QueryDict(coppia + "&vita=possibili"))["totale"] == 1


def test_parentela_da_wikidata_e_valutazione_per_livelli(atti):
    from apps.factoids.multilivello import valuta
    DatoEsterno.objects.create(entita=atti["Manfredi"], elemento="Q0", letto_il=timezone.now(), proprieta="P22",
                               tipo="parentela", rapporto="padre", oggetto=atti["Federico"], stato="accettato")
    q = "dal=1255&al=1255&livelli=parentela"
    assert "Federico" in nomi(esplora(q)) and "Federico" not in nomi(esplora(q + "&vita=possibili"))
    # la parentela vale finché sono in vita entrambi (REQ-RET-10): nel 1240 c'è, nel 1255 il padre è morto
    for anno, quanti in ((1240, 1), (1255, 0)):
        q = f"dal={anno}&al={anno}&livelli=parentela"
        assert valuta(QueryDict(q))["legami_totale"] == valuta(QueryDict(q + "&vita=possibili"))["legami_totale"] == quanti


def test_rete_salvata_riproducibile_con_le_date_usate(atti):
    q = QueryDict("dal=1255&al=1255&vita=possibili")
    spec, versioni = explore.save(q, "In vita nel 1255")
    assert spec.filters["vita"] == "possibili"
    run = compute(spec, versioni)
    assert {n[1] for n in run.nodes} == {"Manfredi", "Ignoto"} and run.sha256 == esplora(q.urlencode())["sha256"]
    # una data riletta cambia l'impronta anche quando la rete resta uguale
    data_esterna(atti["Ignoto"], "nascita", 1230)
    r = esplora(q.urlencode())
    assert nomi(r) == {"Manfredi", "Ignoto"} and r["sha256"] != run.sha256


def test_documentazione_conta_le_stesse_persone_della_rete(atti, versione):
    """Il riquadro «rete o documentazione» (REQ-CMP-13) segue la modalità, anche con le date ereditate."""
    from apps.networks.documentazione import documentazione
    f = versione.source
    f.copertura_da, f.copertura_a = D(1210, 1, 1), D(1258, 12, 31)
    f.save()
    for q in ("dal=1240&al=1260", "dal=1252&al=1258&date=ereditate", "dal=1240&al=1260&date=ereditate"):
        for vita in ("", "&vita=possibili", "&vita=note"):
            r, d = esplora(q + vita), documentazione(QueryDict(q + vita))
            assert (d["insieme"]["nodi"], d["insieme"]["legami"]) == (len({x for a in r["edges"] for x in a[:2]}), len(r["edges"])), q + vita
    d = documentazione(QueryDict("dal=1240&al=1260&vita=possibili&confini=1251"))
    assert [x["nodi"] for x in d["periodi"]] == [3, 2]


def test_valore_non_previsto(atti, anonimo):
    with pytest.raises(explore.ScopeError):
        explore.parse(QueryDict("vita=boh"))
