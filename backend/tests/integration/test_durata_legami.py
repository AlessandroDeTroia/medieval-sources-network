"""La durata dei legami in Esplora, sulla mappa e nelle reti salvate (REQ-RET-10).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from datetime import date

import pytest
from django.http import QueryDict
from django.utils import timezone

from apps.factoids.models import DateOrigine, Factoid, Mention, Provenance, ReviewStatus
from apps.factoids.multilivello import valuta
from apps.factoids.relazioni import assicura_vocabolario
from apps.networks import explore, livelli
from apps.networks.services import compute
from apps.prosopography.models import DatoEsterno, Entity
from rfm import relazioni
from tests.integration.test_persone_in_vita import atti, data_esterna, legami, nomi  # noqa: F401

pytestmark = pytest.mark.req("REQ-RET-10")
FED = "&livelli=feudale&copresenza=0"
FM = frozenset(("Federico", "Manfredi"))
IM = frozenset(("Ignoto", "Manfredi"))


def esplora(q=""):
    return explore.explore(QueryDict(q))


def fatto(segmento, a, tipo, b, provenance=Provenance.EDITION, **campi):
    tipi = assicura_vocabolario(relazioni.carica())
    d = segmento.document
    campi = {"not_before": d.date_not_before, "not_after": d.date_not_after, **campi}
    return Factoid.objects.create(kind=Factoid.Kind.RELATION, segment=segmento, subject=a, obj=b, relation_type=tipi[tipo],
                                  provenance=provenance, resp="prova", **campi)


def test_la_fedelta_dura_dall_omaggio_alla_morte(atti):  # noqa: F811
    s1240 = atti["segmenti"][0]
    fatto(s1240, atti["Manfredi"], "fedele-di", atti["Federico"])
    assert legami(esplora("dal=1245&al=1248" + FED)) == {FM: 1}               # nessun atto in quegli anni, ma il legame c'è
    prima, dopo = esplora("dal=1230&al=1239" + FED), esplora("dal=1251&al=1260" + FED)
    assert legami(prima) == legami(dopo) == {}
    assert prima["durate"]["fuori"] == {"non_ancora": 1, "finito": 0, "senza_data": 0}
    assert dopo["durate"]["fuori"]["finito"] == 1
    arco = esplora("dal=1245&al=1248" + FED)["strati"]["archi"][0]
    assert arco["durate"] == [{"tipo": "fedele-di", "da": 1240, "a": 1250, "fino": 1250, "inizio": "attestazione", "fine": "morte"}]
    assert arco["potenziale"] is False


def test_la_regola_si_cambia_e_si_toglie(atti):  # noqa: F811
    fatto(atti["segmenti"][0], atti["Manfredi"], "fedele-di", atti["Federico"])
    q = "dal=1245&al=1248" + FED
    assert legami(esplora(q + "&durate=nessuna")) == {} == legami(esplora(q + "&durate=fedele-di:interazione"))
    r = esplora("dal=1240&al=1240" + FED + "&durate=fedele-di:interazione")
    assert legami(r) == {FM: 1}
    regola = {x["tipo"]: x for x in r["durate"]["regole"]}
    assert regola["fedele-di"] == {"tipo": "fedele-di", "etichetta": "è fedele o vassallo di", "regola": "interazione",
                                   "predefinita": "fino-alla-fine"}
    assert "figlio-di" not in regola and "dipende-da" not in regola            # solo i tipi dei livelli accesi, non i generali
    for sbagliata in ("durate=boh:interazione", "durate=fedele-di:sempre", "interazioni=5", "interazioni=x", "legami=boh"):
        with pytest.raises(explore.ScopeError):
            esplora(sbagliata)


def test_la_rottura_chiude_la_fedelta(atti):  # noqa: F811
    f = fatto(atti["segmenti"][0], atti["Manfredi"], "fedele-di", atti["Federico"])
    rotta = fatto(atti["segmenti"][1], atti["Manfredi"], "si-ribella-a", atti["Federico"], provenance=Provenance.INFERENCE,
                  not_before=date(1246, 1, 1), not_after=date(1246, 12, 31), date_origine=DateOrigine.PASSO)
    assert legami(esplora("dal=1248&al=1248" + FED)) == {FM: 1}               # l'inferenza non rivista non chiude nulla
    assert legami(esplora("dal=1248&al=1248&inferenze=1" + FED)) == {}
    rotta.status = ReviewStatus.VALIDATED
    rotta.save()
    assert legami(esplora("dal=1248&al=1248" + FED)) == {} and legami(esplora("dal=1246&al=1246" + FED)) == {FM: 1}
    # chi data a mano su più anni dice lui quando finisce
    f.not_before, f.not_after, f.date_origine = date(1240, 1, 1), date(1243, 12, 31), DateOrigine.STUDIOSO
    f.save()
    assert legami(esplora("dal=1245&al=1245" + FED)) == {}


def test_senza_date_di_vita_fino_all_ultima_attestazione(atti):  # noqa: F811
    from apps.prosopography.models import DatoEsterno
    DatoEsterno.objects.all().delete()
    fatto(atti["segmenti"][0], atti["Ignoto"], "fedele-di", atti["Manfredi"])
    assert legami(esplora("dal=1250&al=1250" + FED)) == {}
    fatto(atti["segmenti"][1], atti["Ignoto"], "fedele-di", atti["Manfredi"])
    assert legami(esplora("dal=1250&al=1250" + FED)) == {IM: 1}
    assert legami(esplora("dal=1256&al=1256" + FED)) == {}


def test_parentela_attestata_tardi_vale_negli_anni_della_vita(atti):  # noqa: F811
    fatto(atti["segmenti"][1], atti["Manfredi"], "figlio-di", atti["Federico"])              # un atto del 1255
    q = "&livelli=parentela&copresenza=0"
    assert legami(esplora("dal=1235&al=1238" + q)) == {FM: 1}
    assert legami(esplora("dal=1255&al=1255" + q)) == {} == legami(esplora("dal=1220&al=1231" + q))
    assert esplora("dal=1235&al=1238" + q)["strati"]["archi"][0]["potenziale"] is True


def test_rete_attiva_e_rete_potenziale(atti):  # noqa: F811
    s = atti["segmenti"][0]
    fatto(s, atti["Manfredi"], "figlio-di", atti["Federico"])
    fatto(s, atti["Ignoto"], "fedele-di", atti["Manfredi"])
    q = "dal=1240&al=1240&livelli=parentela,feudale"
    tutti, attivi, potenziali = (esplora(q + x) for x in ("", "&legami=attivi", "&legami=potenziali"))
    assert legami(tutti)[FM] == 2 and legami(attivi)[FM] == 1 and legami(attivi)[IM] == 2
    assert legami(potenziali) == {FM: 1} and potenziali["livelli"]["copresenza"] is False
    assert len({r["sha256"] for r in (tutti, attivi, potenziali)}) == 3
    assert potenziali["params"]["filtri"]["livelli"]["legami"] == "potenziali"
    assert "legami" not in tutti["params"]["filtri"]["livelli"]
    # i conteggi dei livelli restano quelli dell'ambito, per poterli riaccendere
    assert {x["codice"]: x["coppie"] for x in attivi["livelli"]["disponibili"]}["parentela"] == 1
    assert valuta(QueryDict(q + "&legami=potenziali&copresenza=0"))["legami_totale"] == 1
    assert esplora("legami=attivi")["filtri"]["livelli"] == []


def test_interazioni_nell_anno_e_nel_seguente(atti):  # noqa: F811
    assert legami(esplora("dal=1241&al=1241")) == {}
    r = esplora("dal=1241&al=1241&interazioni=2")
    assert legami(r)[FM] == 1 and r["params"]["filtri"]["durate"] == {"interazioni": 2}
    assert legami(esplora("dal=1240&al=1241&interazioni=2"))[FM] == 1          # un atto resta un atto
    coppia = f"a={atti['Manfredi'].pk}&b={atti['Federico'].pk}&dal=1241&al=1241"
    assert livelli.passi_insieme(QueryDict(coppia))["totale"] == 0
    assert livelli.passi_insieme(QueryDict(coppia + "&interazioni=2"))["totale"] == 1
    # chi muore nell'anno dell'atto non agisce nel seguente
    data_esterna(atti["Ignoto"], "morte", 1240)
    assert nomi(esplora("dal=1241&al=1241&interazioni=2&vita=possibili")) == {"Federico", "Manfredi"}


def test_legami_con_i_luoghi(atti):  # noqa: F811
    lucera = Entity.objects.create(kind="place", label="Lucera", latitude=41.5, longitude=15.3)
    s = atti["segmenti"][0]
    Mention.objects.create(segment=s, entity=lucera, surface="Luceria", start=5, end=9, provenance=Provenance.EDITION)
    fatto(s, atti["Manfredi"], "ufficio-in", lucera, provenance=Provenance.INFERENCE)

    def luoghi(q):
        r = esplora(q)["legami_luoghi"]
        return [x[:3] for x in r["legami"]], r["fuori"].get("inferenze_non_riviste", 0)
    uno = [atti["Manfredi"].pk, lucera.pk, "ufficio-in"]
    assert luoghi("dal=1240&al=1240") == ([], 1) and luoghi("dal=1241&al=1241") == ([], 0)
    assert luoghi("dal=1241&al=1241&inferenze=1") == ([], 0)                  # un ufficio non si allunga da solo
    assert luoghi("dal=1241&al=1241&inferenze=1&durate=ufficio-in:fino-alla-fine") == ([uno], 0)
    assert luoghi("dal=1241&al=1241&inferenze=1&interazioni=2") == ([uno], 0)


def test_impronte_di_prima_e_reti_salvate(atti):  # noqa: F811
    fatto(atti["segmenti"][0], atti["Manfredi"], "fedele-di", atti["Federico"])
    assert "durate" not in esplora("dal=1240&al=1240")["params"]["filtri"]     # la sola co-presenza resta com'era
    assert "durate" not in esplora("livelli=feudale")["params"]["filtri"]      # senza un periodo non cambia nulla
    q = QueryDict("dal=1245&al=1248" + FED)
    spec, versioni = explore.save(q, "Fedeli nel 1245")
    run = compute(spec, versioni)
    r = esplora(q.urlencode())
    assert run.sha256 == r["sha256"] and len(run.edges) == 1 and spec.filters["durate"]["regole"]["fedele-di"] == "fino-alla-fine"
    # una data di vita riletta cambia l'impronta, anche se la rete resta uguale
    data_esterna(atti["Manfredi"], "morte", 1249)
    from apps.prosopography.models import DatoEsterno
    DatoEsterno.objects.filter(entita=atti["Manfredi"], tipo="morte", anno_da=1266).delete()
    nuova = esplora(q.urlencode())
    assert nuova["edges"] == r["edges"] and nuova["sha256"] != r["sha256"]
    # una rete salvata prima, senza durate nei filtri, si ricalcola come allora: solo gli anni attestati
    del spec.filters["durate"]
    spec.save()
    assert compute(spec, versioni).edges == []


def test_le_parentele_avanti_cristo_non_fermano_esplora(atti):  # noqa: F811
    """Le cronache citano anche gli antichi: Wikidata dà loro anni negativi, che le date di Python non hanno."""
    antichi = {}
    for nome, nascita, morte in (("Cesare", -100, -44), ("Ottaviano", -63, 14), ("Azia", -85, -43)):
        e = antichi[nome] = Entity.objects.create(kind="person", label=nome)
        data_esterna(e, "nascita", nascita, nascita)
        data_esterna(e, "morte", morte, morte)
        Mention.objects.create(segment=atti["segmenti"][0], entity=e, start=0, end=4, surface="Cesa", provenance=Provenance.EDITION)
    DatoEsterno.objects.create(entita=antichi["Ottaviano"], oggetto=antichi["Azia"], elemento="Q0", letto_il=timezone.now(),
                               tipo=DatoEsterno.Tipo.PARENTELA, rapporto="madre", stato=DatoEsterno.Stato.ACCETTATO)
    DatoEsterno.objects.create(entita=antichi["Cesare"], oggetto=antichi["Ottaviano"], elemento="Q0", letto_il=timezone.now(),
                               tipo=DatoEsterno.Tipo.PARENTELA, rapporto="figlio o figlia", stato=DatoEsterno.Stato.ACCETTATO)
    coppia = frozenset(("Ottaviano", "Azia"))
    assert esplora("")["nodes"]                                                # senza livelli né periodo: la pagina che si apre
    parentela = "livelli=parentela&copresenza=0"
    assert legami(esplora(parentela))[coppia] == 1
    assert legami(esplora(parentela + "&vita=possibili"))[coppia] == 1          # senza periodo non c'è con che confrontare
    assert legami(esplora(parentela + "&dal=1240&al=1250")) == {}
