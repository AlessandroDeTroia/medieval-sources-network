"""Il modulo «disambiguazione»: proposte sulle menzioni con più schede omonime (REQ-ARR-11, REQ-ARR-03, REQ-ARR-05).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import datetime

import pytest

from apps.factoids.models import Mention, PropostaMenzione, Provenance, ReviewStatus
from apps.notifications.models import Notifica
from apps.prosopography.models import Arricchimento, Entity, ExternalId, Proposta
from apps.sources import opzioni
from apps.sources.disambiguazione import disambigua
from apps.sources.models import Document, Segment, SourceVersion

pytestmark = pytest.mark.req("REQ-ARR-11")
PASSO = "Troie et Fogie homines"
NUDO = "Item apud Fogiam et Luceriam, inde Troie"


def menzione(seg, forma, scheda, **altro):
    a = seg.text.index(forma)
    return Mention.objects.create(segment=seg, entity=scheda, start=a, end=a + len(forma), surface=forma,
                                  **{"provenance": Provenance.EDITION, "resp": "edizione", **altro})


@pytest.fixture
def troia(fonte):
    """Due Troia; nella fonte «Troie» accanto a Foggia è marcata come quella in Asia Minore."""
    v = SourceVersion.objects.create(source=fonte, sha256="a" * 64, file_path="x.xml")
    luogo = lambda nome, lat, lon: Entity.objects.create(kind="place", label=nome, latitude=lat, longitude=lon)  # noqa: E731
    s = {"puglia": luogo("Troia", 41.36, 15.31), "asia": luogo("Troia", 39.96, 26.24), "foggia": luogo("Foggia", 41.46, 15.54),
         "lucera": luogo("Lucera", 41.51, 15.33)}
    doc = Document.objects.create(version=v, xml_id="d1", date_not_before=datetime.date(1270, 1, 1),
                                  date_not_after=datetime.date(1270, 1, 1))
    s["seg"] = Segment.objects.create(document=doc, index=0, text=PASSO)
    s["nudo"] = Segment.objects.create(document=doc, index=1, text=NUDO)
    s["sbagliata"] = menzione(s["seg"], "Troie", s["asia"])
    menzione(s["seg"], "Fogie", s["foggia"])
    menzione(s["nudo"], "Fogiam", s["foggia"])
    menzione(s["nudo"], "Luceriam", s["lucera"])
    s["versione"] = v
    return s


def avvia(fonte, chi):
    return disambigua(Arricchimento.objects.create(modulo="disambiguazione", parametri={"fonte": fonte.pk}, avviato_da=chi))


@pytest.mark.req("REQ-ARR-03", "REQ-MOD-13")
def test_propone_con_certezza_e_prove_e_non_cambia_nulla(amministratore, fonte, troia, client_amministratore):
    prima = list(Mention.objects.order_by("pk").values_list("pk", "entity_id"))
    esito = avvia(fonte, amministratore)
    assert esito["menzioni_ambigue"] == 1 and esito["nomi_non_marcati_ambigui"] == 1
    assert esito["proposte"] == 2 and esito["di_cui_correzioni"] == 1
    assert esito["accordo_con_la_fonte"]["discordi"] == 1              # senza guardare la marcatura sceglie la Puglia
    assert list(Mention.objects.order_by("pk").values_list("pk", "entity_id")) == prima
    assert not Notifica.objects.filter(tipo=Notifica.Tipo.PROPOSTA).exists()                               # niente notifica per ogni proposta
    correzione = PropostaMenzione.objects.get(segmento=troia["seg"])
    assert correzione.entita == troia["puglia"] and correzione.menzione == troia["sbagliata"]
    assert correzione.prima[0]["label"] == "Troia" and "Contro la scheda attuale" in correzione.nota
    voce = next(v for v in client_amministratore.get("/api/proposte/coda/", {"tipi": "citazione"}).json()["risultati"]
                if v["id"] == correzione.pk)
    assert voce["avvisi"] == []
    scelta = voce["dettaglio"]["avvisi"][0]
    assert scelta["certezza"] in ("medium", "high") and [c["id"] for c in scelta["candidate"]] == [troia["puglia"].pk, troia["asia"].pk]
    # accettata, la menzione passa alla scheda giusta
    r = client_amministratore.post(f"/api/proposte-citazioni/{correzione.pk}/esito/", {"esito": "accettata"})
    assert r.status_code == 200
    nuova = Mention.objects.get(segment=troia["seg"], surface="Troie")
    assert nuova.entity == troia["puglia"] and nuova.provenance == Provenance.INTERPRETATION


@pytest.mark.req("REQ-ARR-05")
def test_si_riesegue_e_un_rifiuto_non_torna(amministratore, fonte, troia):
    avvia(fonte, amministratore)
    rifiutata = PropostaMenzione.objects.get(segmento=troia["seg"])
    rifiutata.stato = PropostaMenzione.Stato.RIFIUTATA
    rifiutata.save()
    di_qualcuno = PropostaMenzione.objects.get(segmento=troia["nudo"])
    di_qualcuno.avvisi = []                                            # come se l'avesse fatta uno studioso
    di_qualcuno.save()
    esito = avvia(fonte, amministratore)
    assert esito["proposte"] == 0 and esito["gia_proposte_o_rifiutate"] == 2 and esito["proposte_rifatte"] == 0
    di_qualcuno.delete()
    assert avvia(fonte, amministratore)["proposte"] == 1
    esito = avvia(fonte, amministratore)
    assert esito["proposte"] == 1 and esito["proposte_rifatte"] == 1 and PropostaMenzione.objects.count() == 2


def test_non_tocca_cio_che_e_deciso_e_rispetta_le_opzioni(amministratore, fonte, troia):
    Mention.objects.filter(pk=troia["sbagliata"].pk).update(status=ReviewStatus.VALIDATED)
    opzioni.salva("enricher", "disambiguazione", {"non_marcati": False}, amministratore)
    esito = avvia(fonte, amministratore)
    assert esito["menzioni_ambigue"] == esito["nomi_non_marcati_ambigui"] == esito["proposte"] == 0


@pytest.fixture
def doppie(fonte):
    """Due schede «Thomasius de Aquino»; il documento d1 cita quella sbagliata accanto ai compagni dell'altra."""
    v = SourceVersion.objects.create(source=fonte, sha256="b" * 64, file_path="y.xml")
    p = lambda nome: Entity.objects.create(kind="person", label=nome)                     # noqa: E731
    a, b, x, y = p("Thomasius de Aquino"), p("Thomasio de Aquino"), p("Riccardus de Rebursa"), p("Gervasius de Matino")
    for i, scheda in (("d0", a), ("d1", b)):
        doc = Document.objects.create(version=v, xml_id=i)
        seg = Segment.objects.create(document=doc, index=0, text="Thomasius de Aquino, Riccardus de Rebursa, Gervasius de Matino")
        for forma, e in (("Thomasius de Aquino", scheda), ("Riccardus de Rebursa", x), ("Gervasius de Matino", y)):
            menzione(seg, forma, e, provenance=Provenance.INFERENCE)
    return a, b


def test_due_schede_forse_doppie_non_si_scambiano_le_menzioni(amministratore, fonte, doppie):
    a, b = doppie
    opzioni.salva("enricher", "disambiguazione", {"soglia_proposta": 0.6}, amministratore)
    esito = avvia(fonte, amministratore)
    assert esito["proposte"] == 0 and esito["forse_schede_doppie"] >= 1          # serve un'unione, non uno spostamento
    # si sa che sono due persone: identificativi diversi nello stesso archivio
    for e, q in ((a, "Q1"), (b, "Q2")):
        ExternalId.objects.create(entity=e, scheme="wikidata", value=q)
    assert avvia(fonte, amministratore)["proposte"] >= 1
    # ma se l'unione è già proposta, si aspetta quella decisione
    Proposta.objects.create(autore=amministratore, entita=b, tipo="unisci", bersaglio=a)
    assert avvia(fonte, amministratore)["proposte"] == 0


@pytest.mark.req("REQ-ARR-25")
def test_dal_pannello(fonte, troia, client_amministratore, client_studioso):
    m = next(x for x in client_amministratore.get("/api/arricchimenti/moduli/").json() if x["nome"] == "disambiguazione")
    assert m["documentazione"] == "docs/disambiguazione.md" and m["parametri"][0]["tipo"] == "fonte"
    assert client_studioso.post("/api/arricchimenti/", {"modulo": "disambiguazione", "fonte": fonte.pk}).status_code == 403
    r = client_amministratore.post("/api/arricchimenti/", {"modulo": "disambiguazione", "fonte": fonte.pk})
    assert r.status_code == 202
    lavoro = Arricchimento.objects.get(pk=r.json()["id"])
    assert lavoro.stato == "finito", lavoro.errore
    assert lavoro.esito["proposte"] == 2
