"""Date ereditate nella base di dati, in Esplora, nel Lettore e nei controlli (REQ-ARR-26, REQ-ANA-26).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from datetime import date

import pytest
from django.core.management import call_command
from django.http import QueryDict

from apps.networks import explore
from apps.prosopography.models import DatoEsterno, Entity, ExternalId
from apps.prosopography.wikidata import aggiorna
from apps.quality.portal import wikidata_coherence
from apps.sources.datazione import coperture_dal_catalogo, per_documento, per_segmento, riepilogo
from apps.sources.models import Corpus, Edizione, Segment
from tests.integration.test_wikidata import BASE, risposte

pytestmark = pytest.mark.req("REQ-ARR-26")
D = date


@pytest.fixture
def cronaca(versione):
    """La cronaca di prova senza date proprie, con il periodo coperto dichiarato e una raccolta datata."""
    f = versione.source
    f.copertura_da, f.copertura_a, f.datazione_nota = D(1250, 1, 1), D(1258, 12, 31), "titolo dell'opera"
    f.redazione_da, f.redazione_a = D(1300, 1, 1), D(1320, 12, 31)
    f.save()
    versione.documents.update(date_not_before=None, date_not_after=None)
    return versione


def test_catena_nella_base(cronaca, corpus_mezzogiorno):
    docs = list(cronaca.documents.order_by("pk"))
    datazioni = per_documento(cronaca.documents.all())
    x = datazioni[docs[0].pk]
    assert (x.origine, x.da, x.a, x.nota) == ("fonte", D(1250, 1, 1), D(1258, 12, 31), "titolo dell'opera")
    assert riepilogo(datazioni.values()) == {"origini": {"fonte": len(docs)}, "ampiezza_media_ereditate_anni": 9.0}
    docs[0].date_not_before = docs[0].date_not_after = D(1255, 6, 1)               # data propria
    docs[0].save()
    assert per_documento(ids=[docs[0].pk])[docs[0].pk].origine == "documento"
    seg = Segment.objects.filter(document=docs[0]).first()
    seg.date_not_before = D(1254, 5, 1)
    seg.save()
    assert (per_segmento(seg).origine, per_segmento(seg).da) == ("segmento", D(1254, 5, 1))
    seg2 = Segment.objects.filter(document=docs[1]).first()
    assert per_segmento(seg2).origine == "fonte"
    # senza periodo della fonte, la raccolta; con due raccolte, l'intervallo che le contiene tutte
    f = cronaca.source
    f.copertura_da = f.copertura_a = None
    f.save()
    corpus_mezzogiorno.copertura_da, corpus_mezzogiorno.copertura_a = D(1194, 1, 1), D(1266, 12, 31)
    corpus_mezzogiorno.datazione_nota = "età sveva"
    corpus_mezzogiorno.save()
    altra = Corpus.objects.create(slug="angioini", name="Angioini", copertura_da=D(1266, 1, 1), copertura_a=D(1282, 12, 31))
    f.corpora.add(altra)
    r = per_documento(ids=[docs[1].pk])[docs[1].pk]
    assert (r.origine, r.da, r.a) == ("raccolta", D(1194, 1, 1), D(1282, 12, 31))
    assert "età sveva" in r.nota and "più raccolte" in r.nota
    f.corpora.clear()
    assert per_documento(ids=[docs[1].pk])[docs[1].pk] is None
    assert riepilogo([None]) == {"origini": {"nessuna": 1}, "ampiezza_media_ereditate_anni": None}


@pytest.mark.req("REQ-ANA-26")
def test_esplora_solo_su_richiesta(cronaca):
    q = "tipi=person&inferenze=1&dal=1255&al=1255"
    proprie = explore.explore(QueryDict(q))
    assert proprie["stats"]["nodi"] == 0 and proprie["esclusi"]["documenti_non_datati"] > 0
    assert proprie["date"] == {"modo": "proprie", "documenti_con_data_ereditata": 0, "origini": {},
                               "quota_peso_ereditato": 0.0}
    eredi = explore.explore(QueryDict(q + "&date=ereditate"))
    assert eredi["stats"]["nodi"] > 0 and eredi["esclusi"]["documenti_non_datati"] == 0
    assert eredi["date"]["modo"] == "ereditate" and eredi["date"]["quota_peso_ereditato"] == 1.0
    assert eredi["date"]["origini"] == {"fonte": eredi["date"]["documenti_con_data_ereditata"]}
    assert eredi["filtri"]["date"] == "ereditate" and eredi["params"]["filtri"]["date"] == "ereditate"
    assert "date" not in proprie["params"]["filtri"]                    # le impronte di prima non cambiano
    senza_periodo = explore.explore(QueryDict("tipi=person&inferenze=1&date=ereditate"))
    assert "date" not in senza_periodo["params"]["filtri"]              # senza periodo non cambia nulla
    # lo stesso peso in ogni anno dell'opera: le stesse persone nel 1250 e nel 1258
    a = explore.explore(QueryDict("tipi=person&inferenze=1&dal=1250&al=1250&date=ereditate"))
    b = explore.explore(QueryDict("tipi=person&inferenze=1&dal=1258&al=1258&date=ereditate"))
    assert {n[0] for n in a["nodes"]} == {n[0] for n in b["nodes"]}
    fuori = explore.explore(QueryDict("tipi=person&inferenze=1&dal=1270&al=1270&date=ereditate"))
    assert fuori["stats"]["nodi"] == 0 and fuori["esclusi"]["documenti_fuori_periodo"] > 0
    # disponibili: la linea del tempo tiene separate le due serie
    d = eredi["disponibili"]
    assert d["anni"] is None and d["anni_con_ereditate"] == {"min": 1250, "max": 1258}
    assert all(x["documenti"] == 0 and x["ereditati"] > 0 for x in d["linea_del_tempo"])
    assert d["documenti"]["date_ereditate"]["origini"] == {"fonte": d["documenti"]["totale"]}


@pytest.mark.req("REQ-ANA-26")
def test_persona_nel_tempo_e_misto(cronaca):
    docs = list(cronaca.documents.order_by("pk"))
    docs[0].date_not_before = docs[0].date_not_after = D(1255, 6, 1)
    docs[0].save()
    pid = Entity.objects.get(label="Manfredi di Svevia", merged_into__isnull=True).pk
    r = explore.explore(QueryDict(f"tipi=person&inferenze=1&persona={pid}&dal=1255&al=1255&date=ereditate"))
    anni = {x["anno"]: x for x in r["persona_nel_tempo"]}
    assert anni[1255]["menzioni"] > 0 and anni[1255]["menzioni_ereditate"] > 0
    assert anni[1250]["menzioni"] == 0 and anni[1250]["menzioni_ereditate"] > 0
    assert 0 < r["date"]["quota_peso_ereditato"] < 1


def test_lettore_e_controlli(cronaca, anonimo):
    r = anonimo.get(f"/api/versioni/{cronaca.pk}/testo/").json()
    assert r["documents"][0]["datazione"] == {"da": "1250-01-01", "a": "1258-12-31", "origine": "fonte",
                                              "ereditata": True, "nota": "titolo dell'opera"}
    # Manfredi muore nel 1266 secondo Wikidata: con la cronaca datata 1270 solo per eredità, nessuna anomalia
    aggiorna(fetch=risposte(BASE), pause=0)
    f = cronaca.source
    f.copertura_da, f.copertura_a = D(1270, 1, 1), D(1280, 12, 31)
    f.save()
    assert not {x.rule for x in wikidata_coherence()} & {"menzione_dopo_la_morte", "menzione_prima_della_nascita"}


def test_periodo_dal_catalogo(cronaca):
    f = cronaca.source
    f.copertura_da = f.copertura_a = None
    f.save()
    Edizione.objects.create(portale="mezzogiorno-medievale", codice="ra04", titolo="Vol. IV", url="https://x/ra04.zip",
                            periodo="1266-1270", fonte=f)
    assert coperture_dal_catalogo() == {"aggiornate": 1}
    f.refresh_from_db()
    assert (f.copertura_da, f.copertura_a) == (D(1266, 1, 1), D(1270, 12, 31))
    assert "catalogo del portale mezzogiorno-medievale" in f.datazione_nota and "«1266-1270»" in f.datazione_nota
    assert coperture_dal_catalogo() == {"gia_presenti": 1}                        # un periodo già scritto resta
    f.copertura_da = f.copertura_a = None
    f.save()
    Edizione.objects.filter(codice="ra04").update(periodo="sec. XIII")
    call_command("aggiorna_coperture")
    f.refresh_from_db()
    assert f.copertura_da is None
