"""Linea del tempo di una persona: archivi esterni accanto alle menzioni datate, con le incoerenze (REQ-UI-11).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from datetime import date

import pytest
from django.utils import timezone

from apps.factoids.models import Mention, Provenance, ReviewStatus
from apps.prosopography.linea import linea_del_tempo
from apps.prosopography.models import DatoEsterno, Entity
from apps.quality.portal import wikidata_coherence
from apps.sources.models import Document, Segment

pytestmark = pytest.mark.req("REQ-UI-11")


@pytest.fixture
def persona(versione):
    return Entity.objects.create(label="Ruggero di prova", kind="person")


def _dato(e, tipo, da=None, a=None, archivio="wikidata", **campi):
    return DatoEsterno.objects.create(entita=e, archivio=archivio, elemento="Q1", letto_il=timezone.now(), tipo=tipo,
                                      anno_da=da, anno_a=a, **campi)


def _menzione(versione, e, da, a=None, prima="", provenienza=Provenance.EDITION, **campi):
    d = Document.objects.create(version=versione, xml_id=f"prova-{Document.objects.count()}", title=f"Atto {da}",
                                date_not_before=da and date(da, 3, 1), date_not_after=a and date(a, 3, 1))
    s = Segment.objects.create(document=d, index=0, text=f"{prima}Rogerius miles")
    return Mention.objects.create(segment=s, entity=e, start=len(prima), end=len(prima) + 8, surface="Rogerius",
                                  provenance=provenienza, resp="prova", **campi)


def _codici(linea):
    return [x["codice"] for x in linea["incoerenze"]]


def test_menzioni_per_anno_con_la_provenienza_e_solo_date_proprie(versione, persona):
    _menzione(versione, persona, 1240)
    _menzione(versione, persona, 1240, provenienza=Provenance.INFERENCE)
    _menzione(versione, persona, 1240, 1241)                                  # un atto a due anni pesa metà in ciascuno
    _menzione(versione, persona, None)
    _menzione(versione, persona, 1300, status=ReviewStatus.REJECTED)          # una menzione rifiutata non conta
    variante = Entity.objects.create(label="Rogerius", kind="person", merged_into=persona)
    _menzione(versione, variante, 1242)
    m = linea_del_tempo(persona)["menzioni"]
    assert m["serie"] == [{"anno": 1240, "marcate": 1.5, "inferite": 1.0, "fuori": 0.0},
                          {"anno": 1241, "marcate": 0.5, "inferite": 0.0, "fuori": 0.0},
                          {"anno": 1242, "marcate": 1.0, "inferite": 0.0, "fuori": 0.0}]
    assert m["senza_data"] == 1


def test_menzioni_fuori_dalla_vita_come_nei_controlli(versione, persona):
    _dato(persona, "nascita", 1232, 1232)
    _dato(persona, "morte", 1266, 1266)
    for anno in (1231, 1250, 1267, 1270, 1271):                               # 1267: dentro il margine di un anno
        _menzione(versione, persona, anno)
    _menzione(versione, persona, 1272, prima="filius quondam ")               # un defunto nominato come tale
    linea = linea_del_tempo(persona)
    dopo, prima = (next(x for x in linea["incoerenze"] if x["codice"] == c) for c in ("menzioni_dopo", "menzioni_prima"))
    assert (dopo["anno"], dopo["archivio"], dopo["menzioni"], dopo["documenti"]) == (1266, "wikidata", 2, 2)
    assert [(x["titolo"], x["da"], x["versione"]) for x in dopo["esempi"]] == [("Atto 1270", 1270, versione.pk), ("Atto 1271", 1271, versione.pk)]
    assert (prima["anno"], prima["menzioni"]) == (1232, 1)
    assert linea["menzioni"]["di_un_defunto"] == 1
    assert [x["anno"] for x in linea["menzioni"]["serie"] if x["fuori"]] == [1231, 1270, 1271]
    trovate = {f.rule: f.message for f in wikidata_coherence() if f.target == f"entita-{persona.pk}"}
    assert trovate["menzione_dopo_la_morte"].startswith("2 menzioni") and trovate["menzione_prima_della_nascita"].startswith("1 menzioni")


def test_cariche_ed_eventi_in_ordine_senza_doppi_e_con_quelli_fuori_dalla_vita(versione, persona):
    _dato(persona, "nascita", 1232, 1232)
    _dato(persona, "morte", 1266, 1266)
    re_ = _dato(persona, "carica", 1258, None, etichetta="re di Sicilia", oggetto_qid="Q10", stato="proposta")
    battaglia = _dato(persona, "evento", 1266, 1266, etichetta="battaglia di Benevento", oggetto_qid="Q11", proprieta="P607")
    doppia = _dato(persona, "evento", 1266, 1266, etichetta="battaglia di Benevento", oggetto_qid="Q11", proprieta="P1344", stato="accettato")
    postuma = _dato(persona, "evento", 1300, 1300, etichetta="traslazione", oggetto_qid="Q12")
    muta = _dato(persona, "carica", etichetta="vicario", oggetto_qid="Q13")
    _dato(persona, "carica", 1250, 1255, etichetta="sbagliata", oggetto_qid="Q14", stato="rifiutato")
    linea = linea_del_tempo(persona)
    fatti = [f["id"] for f in linea["fatti"] if f["tipo"] in ("carica", "evento")]
    assert fatti == [re_.pk, doppia.pk, postuma.pk, muta.pk] and battaglia.pk not in fatti
    assert {f["id"]: f["fuori"] for f in linea["fatti"] if f["fuori"]} == {postuma.pk: "dopo"}
    assert [(x["codice"], x["fatto"]) for x in linea["incoerenze"]] == [("fatto_dopo", postuma.pk)]


def test_archivi_discordi_vale_il_primo_e_date_impossibili_non_accusano_nessuno(versione, persona):
    _dato(persona, "morte", 1266, 1266)
    _dato(persona, "morte", 1280, 1280, archivio="norman-sicily")             # primo nell'ordine predefinito
    _menzione(versione, persona, 1275)
    linea = linea_del_tempo(persona)
    assert linea["vita"]["morte"] == {"da": 1280, "a": 1280, "archivio": "norman-sicily"}
    assert _codici(linea) == ["archivi_discordi"]                             # nel 1275 è in vita secondo chi vale
    assert {f["archivio"]: f["prevale"] for f in linea["fatti"]} == {"norman-sicily": True, "wikidata": False}
    _dato(persona, "nascita", 1290, 1290)
    assert _codici(linea_del_tempo(persona)) == ["date_impossibili", "archivi_discordi"]


def test_api_un_visitatore_non_vede_le_proposte(versione, persona, settings, client_studioso):
    from django.core.cache import cache
    from django.test import Client
    settings.ACCESSO_RISERVATO, settings.SEZIONI_PUBBLICHE = True, ["schede"]
    cache.clear()
    _menzione(versione, persona, 1240)
    _dato(persona, "nascita", 1232, 1232)
    _dato(persona, "carica", 1258, None, etichetta="proposta", oggetto_qid="Q10", stato="proposta")
    _dato(persona, "carica", 1250, None, etichetta="accettata", oggetto_qid="Q11", stato="accettato", motivazione="nota riservata")
    path = f"/api/entita/{persona.pk}/linea/"
    r = Client().get(path)
    assert r.status_code == 200 and [f["etichetta"] for f in r.json()["fatti"] if f["tipo"] == "carica"] == ["accettata"]
    assert "riservata" not in r.content.decode()
    assert len(client_studioso.get(path).json()["fatti"]) == 3


def test_persona_senza_dati_esterni_ne_date(versione, persona):
    linea = linea_del_tempo(persona)
    assert linea["fatti"] == linea["incoerenze"] == linea["menzioni"]["serie"] == []
    assert linea["vita"] == {"nascita": None, "morte": None}
