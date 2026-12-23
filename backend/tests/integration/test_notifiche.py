"""Notifiche (REQ-UI-18): eventi, destinatari, lettura, preferenze.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from apps.notifications import servizi
from apps.notifications.models import Notifica, PreferenzeNotifiche
from apps.prosopography.models import Entity, Proposta
from apps.quality.controls import Finding, start_run, sync
from apps.sources import versioni
from apps.sources.catalogo import importa_edizione
from apps.sources.models import Edizione
from apps.sources.services import import_version
from rfm.portali import ErrorePortale

pytestmark = pytest.mark.req("REQ-UI-18")


def tipi(utente):
    return sorted(Notifica.objects.filter(destinatario=utente).values_list("tipo", flat=True))


def test_nuova_versione_e_versione_fissata_superata(amministratore, studioso, fonte, fixture_path, tmp_path):
    v1 = import_version(fonte, fixture_path)
    n = Notifica.objects.get(destinatario=amministratore, tipo="importazione")
    assert n.titolo == f"Nuova versione di «{fonte.title}»" and n.esito == "ok" and n.collegamento == "/fonti"
    assert tipi(studioso) == []                                   # solo agli amministratori
    testo = fixture_path.read_text(encoding="utf-8")
    for n, (prima, dopo) in enumerate([("consilium dederunt", "consilium dedit"), ("consilium dederunt", "consilia")], 2):
        f = tmp_path / f"v{n}.xml"
        f.write_text(testo.replace(prima, dopo), encoding="utf-8")
        import_version(fonte, f)
        if n == 2:
            assert not Notifica.objects.filter(tipo="versione").exists()     # nessuna versione fissata
            versioni.fissa(fonte, v1, "in verifica", amministratore)
    n = Notifica.objects.get(destinatario=amministratore, tipo="versione", titolo__contains="più recente")
    assert "più recente" in n.titolo and "in verifica" in n.testo and n.collegamento == f"/amministrazione?scheda=edizioni&fonte={fonte.pk}"


def test_segnalazione_lettura_e_preferenze(amministratore, client_amministratore, client_studioso, studioso, versione,
                                           anonimo):
    Notifica.objects.all().delete()
    a = versione.anomalies.first()
    assert client_studioso.post(f"/api/anomalie/{a.pk}/segnala/", {"decision": "rifiutare", "reason": "rinvio"}).status_code == 200
    n = Notifica.objects.get(destinatario=amministratore)
    assert n.tipo == "segnalazione" and n.titolo.startswith("studioso segnala") and n.collegamento == f"/revisione?versione={versione.pk}&segnalate=true"
    client_studioso.post(f"/api/anomalie/{a.pk}/segnala/", {"decision": "rinviare", "reason": "altro"})
    assert Notifica.objects.filter(destinatario=amministratore).count() == 1   # la modifica non rinotifica
    # l'amministratore che segnala non notifica sé stesso
    client_amministratore.post(f"/api/anomalie/{a.pk}/segnala/", {"decision": "rinviare", "reason": "vedo"})
    assert Notifica.objects.filter(destinatario=amministratore).count() == 1

    assert anonimo.get("/api/notifiche/").status_code in (401, 403)
    r = client_amministratore.get("/api/notifiche/").json()
    assert r["non_lette"] == 1 and r["notifiche"][0]["letta"] is False
    assert client_studioso.get("/api/notifiche/").json() == {"non_lette": 0, "notifiche": []}   # solo le proprie
    assert client_amministratore.get("/api/notifiche/conteggio/").json() == {"non_lette": 1}
    assert client_amministratore.post("/api/notifiche/segna-lette/", {"ids": "tutte"}, format="json").status_code == 400
    r = client_amministratore.post("/api/notifiche/segna-lette/", {"ids": [n.pk]}, format="json").json()
    assert r == {"segnate": 1, "non_lette": 0}
    assert client_amministratore.get("/api/notifiche/", {"solo": "non-lette"}).json()["notifiche"] == []
    servizi.ad_amministratori("anomalie", "prova")
    assert client_amministratore.post("/api/notifiche/segna-lette/", {}, format="json").json()["segnate"] == 1

    # preferenze: un tipo spento non arriva più
    r = client_amministratore.get("/api/notifiche/preferenze/").json()
    assert r["spenti"] == [] and {"tipo": "segnalazione", "etichetta": "Segnalazioni"} in r["tipi"]
    assert client_amministratore.put("/api/notifiche/preferenze/", {"spenti": ["boh"]}, format="json").status_code == 400
    r = client_amministratore.put("/api/notifiche/preferenze/", {"spenti": ["segnalazione"]}, format="json").json()
    assert r["spenti"] == ["segnalazione"]
    b = versione.anomalies.exclude(pk=a.pk).first()
    client_studioso.post(f"/api/anomalie/{b.pk}/segnala/", {"decision": "rifiutare", "reason": "x"})
    assert not Notifica.objects.filter(destinatario=amministratore, tipo="segnalazione", letta_il__isnull=True).exists()
    assert str(PreferenzeNotifiche.objects.get()) and str(Notifica.objects.first())


def test_arricchimento_in_errore(amministratore, client_amministratore):
    f = SimpleUploadedFile("rotto.rds", b"non e' un file R")
    client_amministratore.post("/api/arricchimenti/", {"modulo": "regesta-imperii", "file": f}, format="multipart")
    n = Notifica.objects.get(destinatario=amministratore, tipo="arricchimento")
    assert n.esito == "errore" and n.titolo.endswith(": errore") and "FormatoNonSupportato" in n.testo
    assert n.collegamento == "/amministrazione?scheda=arricchimenti"


@pytest.mark.req("REQ-UI-44")
def test_dalla_notifica_e_dall_attivita_alla_riga(amministratore, client_amministratore):
    from apps.notifications.attivita import alla_riga
    from apps.prosopography.models import Arricchimento
    f = SimpleUploadedFile("rotto.rds", b"non e' un file R")
    client_amministratore.post("/api/arricchimenti/", {"modulo": "regesta-imperii", "file": f}, format="multipart")
    riga = f"/amministrazione?scheda=arricchimenti&lavoro={Arricchimento.objects.get().pk}"
    notifiche = client_amministratore.get("/api/notifiche/").json()["notifiche"]
    assert [n["collegamento"] for n in notifiche if n["tipo"] == "arricchimento"] == [riga]
    for elenco in ("/api/attivita/", "/api/attivita/registro/?stato=tutte"):
        voci = client_amministratore.get(elenco).json()["attivita"]
        assert [a["collegamento"] for a in voci if a["tipo"] == "arricchimento"] == [riga]
    edizioni = "/amministrazione?scheda=edizioni"
    assert alla_riga(edizioni, "edizione:12") == f"{edizioni}&edizione=12"
    assert alla_riga(f"{edizioni}&q=ra04", "edizione:12") == f"{edizioni}&q=ra04"      # già preciso: resta com'è
    assert alla_riga(edizioni, "catalogo") == edizioni and alla_riga("/fonti", "fonte:3") == "/fonti" == alla_riga("/", "fonte:3") and alla_riga("", "") == ""


def test_arricchimento_finito_senza_chi_l_ha_avviato(amministratore, versione):
    from apps.prosopography.models import Arricchimento
    lavoro = Arricchimento.objects.create(modulo="sconosciuto")
    lavoro.stato = Arricchimento.Stato.FINITO
    lavoro.save()
    n = Notifica.objects.get(destinatario=amministratore, tipo="arricchimento")
    assert n.titolo == "sconosciuto: finito" and n.esito == "ok"
    lavoro.save()                                                 # già finito: nessuna nuova notifica
    assert Notifica.objects.filter(tipo="arricchimento").count() == 1


def test_proposte(amministratore, studioso, versione):
    e = Entity.objects.filter(kind="person").first()
    p = Proposta.objects.create(autore=studioso, entita=e, tipo="escludi", nota="figura letteraria")
    n = Notifica.objects.get(destinatario=amministratore, tipo="proposta")
    assert "studioso propone" in n.titolo and n.testo == "figura letteraria"
    p.stato, p.motivazione, p.decisa_da = Proposta.Stato.RIFIUTATA, "è storica", amministratore
    p.save()
    n = Notifica.objects.get(destinatario=studioso)
    assert n.titolo.endswith("è stata rifiutata") and n.testo == "è storica" and n.collegamento == f"/schede/{e.pk}"
    p.save()                                                      # nessun cambio di stato: niente di nuovo
    assert Notifica.objects.filter(destinatario=studioso).count() == 1


def test_anomalie_gravi_nuove_e_doppioni(amministratore, versione, monkeypatch):
    Notifica.objects.all().delete()
    run = start_run("versione", "richiesta", versione)
    sync(versione, [Finding(rule="prova_grave", level="edizione", target="x", message="m", severity="alta"),
                    Finding(rule="prova_lieve", level="edizione", target="y", message="m", severity="bassa")], run)
    n = Notifica.objects.get(destinatario=amministratore)
    assert n.tipo == "anomalie" and n.titolo.startswith("1 anomalia grave nuova") and n.collegamento == f"/revisione?versione={versione.pk}&gravita=alta"
    run2 = start_run("portale", "richiesta")
    sync(None, [Finding(rule="a", level="base dati", target="1", message="m", severity="alta"),
                Finding(rule="a", level="base dati", target="2", message="m", severity="alta")], run2)
    assert Notifica.objects.filter(titolo="2 anomalie gravi nuove in l'intera base").exists()
    # stessa chiave: una sola notifica; si conservano al massimo TENERE notifiche lette
    servizi.ad_amministratori("anomalie", "uno", chiave="k")
    servizi.ad_amministratori("anomalie", "due", chiave="k")
    assert Notifica.objects.filter(chiave="k").count() == 1
    monkeypatch.setattr(servizi, "TENERE", 2)
    Notifica.objects.update(letta_il="2026-01-01T00:00Z")
    servizi.ad_amministratori("anomalie", "nuova")
    assert Notifica.objects.filter(destinatario=amministratore).count() == 3     # 2 lette + 1 nuova


def test_errore_di_importazione_dal_catalogo(amministratore, db):
    ed = Edizione.objects.create(portale="textor", codice="assente", titolo="Assente", url="https://www.cesura.info/textor/assente")

    def rotto(url):
        raise ErrorePortale("HTTP 404")
    with pytest.raises(ErrorePortale):
        importa_edizione(ed, fetch=rotto)
    with pytest.raises(ErrorePortale):
        importa_edizione(ed, fetch=rotto)                         # stesso giorno: una sola notifica
    n = Notifica.objects.get(destinatario=amministratore)
    assert n.tipo == "importazione" and n.esito == "errore" and "Assente" in n.titolo
    assert n.collegamento == "/amministrazione?scheda=edizioni&q=assente"


def test_utenti_inattivi_e_nessuno(db, studioso):
    studioso.is_active = False
    studioso.save()
    assert servizi.notifica([studioso, None], "anomalie", "x") == []
    c = APIClient()
    assert c.get("/api/notifiche/conteggio/").status_code in (401, 403)
