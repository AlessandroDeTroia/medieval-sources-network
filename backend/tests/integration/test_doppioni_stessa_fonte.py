"""Doppioni dentro la stessa fonte e identificativi in contrasto, dai dati alla revisione (REQ-VAL-51, REQ-VAL-22).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from datetime import date

import pytest

from apps.factoids.models import Mention
from apps.prosopography.models import Entity, ExternalId, Proposta
from apps.quality import doppioni
from apps.quality.controls import validate_portal
from apps.quality.models import Anomaly
from apps.sources import opzioni
from apps.sources.models import Document, Segment, SourceVersion

pytestmark = pytest.mark.req("REQ-VAL-51", "REQ-VAL-22")
R = ("rule", "abbinamento-persone")
NOMI = ["Galvanus", "Berardus", "Corradus", "Thomasius", "Gentilis", "Landulfus", "Marinus"]
LUOGHI = ["Aquino", "Trano", "Fogia", "Luceria", "Melfia", "Capua", "Sulmona"]


@pytest.fixture
def registro(fonte):
    """Un registro con una frase per persona: 49 persone diverse e una scritta in due modi."""
    v = SourceVersion.objects.create(source=fonte, sha256="1" * 64, outcome="accettato", file_path="x")
    d = Document.objects.create(version=v, xml_id="d", title="d", date_not_before=date(1270, 1, 1))

    def cita(etichetta, tipo="person", frase=None, **campi):
        e = campi.pop("scheda", None) or Entity.objects.create(
            kind=tipo, label=etichetta, attrs={"identita": "nome pieno"} if tipo == "person" else {}, **campi)
        s = frase or Segment.objects.create(document=d, index=Segment.objects.count(), text=etichetta)
        Mention.objects.create(segment=s, entity=e, surface=etichetta, start=0, end=len(etichetta),
                               provenance="prov-edition", resp="prova")
        return e
    for n in NOMI:
        for p in LUOGHI:
            cita(f"{n} de {p}")
    cita.a, cita.b = cita("Riccardus de Rebursa"), cita("Riccardo de Rebursia")
    return cita


def _coppie(**params):
    return {tuple(f.evidence["entita"]): f for f in doppioni.stessa_fonte(params)}


def test_dal_controllo_alla_decisione(registro, client_amministratore):
    a, b = registro.a, registro.b
    validate_portal()
    x = Anomaly.objects.get(rule="doppione_stessa_fonte")
    assert x.target == f"entita-{a.pk}, entita-{b.pk}" and (x.severity, x.decision) == ("media", "tenere entrambi")
    assert "Forse la stessa persona in due schede della stessa fonte" in x.message
    assert x.evidence["modulo"].startswith("rfm.doppioni ") and x.evidence["esito"] == "probabile"
    assert not Anomaly.objects.filter(rule="duplicato_candidato").exists()          # quello confronta fonti diverse
    r = client_amministratore.post(f"/api/anomalie/{x.pk}/decide/", {"decision": "unire", "reason": "varianti"}, format="json")
    assert r.status_code == 200
    a.refresh_from_db(), b.refresh_from_db()
    assert a.merged_into == b or b.merged_into == a
    validate_portal()
    x.refresh_from_db()
    assert not x.active and x.decision == "unire"


def test_una_coppia_si_decide_una_volta_sola(registro, amministratore):
    from apps.prosopography.decisioni import Decisioni
    k = (registro.a.pk, registro.b.pk)
    assert k in _coppie()
    p = Proposta.objects.create(autore=amministratore, entita=registro.a, bersaglio=registro.b, tipo="unisci")
    assert k not in _coppie()                                                       # già tra le proposte
    p.stato = Proposta.Stato.RIFIUTATA
    p.save()
    assert k not in _coppie()
    p.delete()
    validate_portal()                                                               # tenute distinte in revisione:
    Anomaly.objects.filter(rule="doppione_stessa_fonte").update(decision="accettare", decision_status="rivista")
    assert Decisioni().gia_decisa(*k)                                                       # il confronto non le ripropone


def test_opzione_e_possibili(registro, amministratore):
    registro("Andreas de Argento"), registro("Andreas Bonellus de Argento")          # in comune la sola origine
    probabili, tutte = _coppie(), _coppie(stessa_fonte="tutte")
    assert len(tutte) > len(probabili) == 1
    assert {f.severity for k, f in tutte.items() if k not in probabili} == {""}      # gravità bassa, dalla politica
    assert _coppie(stessa_fonte="no") == {}
    opzioni.salva(*R, {"stessa_fonte": "no"}, amministratore)
    validate_portal()
    assert not Anomaly.objects.filter(rule="doppione_stessa_fonte").exists()


def test_contano_solo_fonti_attive_menzioni_buone_e_schede_nelle_reti(registro, fonte):
    assert _coppie()
    fonte.attiva = False
    fonte.save()
    assert not _coppie()
    fonte.attiva = True
    fonte.save()
    Mention.objects.filter(entity=registro.b).update(status="rifiutato")
    assert not _coppie()
    Mention.objects.filter(entity=registro.b).update(status="non verificato")
    registro.b.attrs["escluso_dalle_reti"] = True
    registro.b.save()
    assert not _coppie()


def test_le_menzioni_delle_varianti_contano_nella_scheda_principale(registro):
    frase = Mention.objects.get(entity=registro.b).segment
    variante = registro("Riccardus Rebursa", frase=frase, merged_into=registro.a)    # a è citata, unita, nella frase di b
    assert not _coppie()
    variante.delete()
    assert _coppie()


def test_luoghi_con_lo_stesso_nome_vicini_tra_loro(registro):
    x = registro("Fogia", "place", latitude=41.46, longitude=15.55)
    y = registro("Foggia", "place", latitude=41.47, longitude=15.56)
    lontana = registro("Foggia", "place", latitude=45.0, longitude=7.6)
    f = _coppie()[(x.pk, y.pk)]
    assert "Forse lo stesso luogo" in f.message and f.evidence["modulo"].startswith("rfm.abbinamento_luoghi ")
    assert not any(lontana.pk in k for k in _coppie())
    for e in (x, y):                 # lo stesso identificativo: lo dice già «identificativo_condiviso_portale»
        ExternalId.objects.create(entity=e, scheme="wikidata", value="https://www.wikidata.org/wiki/Q1")
    assert (x.pk, y.pk) not in _coppie()


def test_identificativi_in_contrasto(db):
    a = Entity.objects.create(kind="person", label="Corrado Capece")
    b = Entity.objects.create(kind="person", label="Corradus", merged_into=a)
    w = "https://www.wikidata.org/"
    ExternalId.objects.create(entity=a, scheme="wikidata", value=f"{w}wiki/Q1")
    altro = ExternalId.objects.create(entity=b, scheme="wikidata", value=f"{w}entity/Q1")      # la stessa voce
    for n in (1, 2):                                                                           # VIAF ne ha spesso più d'uno
        ExternalId.objects.create(entity=a, scheme="viaf", value=f"https://viaf.org/viaf/{n}")
    luogo = Entity.objects.create(kind="place", label="Troia")
    for v in ("https://sws.geonames.org/12/", "12"):
        ExternalId.objects.create(entity=luogo, scheme="geonames", value=v)
    assert doppioni.identificativi_in_contrasto() == []
    altro.value = f"{w}wiki/Q2"
    altro.save()
    validate_portal()
    x = Anomaly.objects.get(rule="identificativi_in_contrasto")
    assert x.severity == "media" and x.target == f"entita-{a.pk}, wikidata"
    assert "2 identificativi Wikidata diversi: Q1, Q2" in x.message and "«Corradus»" in x.message
    assert x.evidence["schede"] == {"Q1": a.pk, "Q2": b.pk}
    altro.ignored = True                                                                       # messo da parte: risolto
    altro.save()
    validate_portal()
    x.refresh_from_db()
    assert not x.active
