"""Scollegare o eliminare edizioni e gruppi di edizioni; decisioni in blocco su tutto un gruppo (REQ-AGG-10).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import pytest

from apps.factoids.models import Mention
from apps.notifications.models import Attivita, Notifica
from apps.prosopography.models import DecisionePersonale, Entity
from apps.quality.models import Anomaly
from apps.sources import rimozione
from apps.sources.models import Edizione, GruppoFonti, Segment, Source, SourceVersion
from apps.sources.services import import_version

from ..conftest import FIXTURES


@pytest.fixture
def gruppo(versione, fonte):
    altra = Source.objects.create(slug="raccolta", title="Raccolta", portal="Textor", connector="textor", kind="epistolare")
    v2 = import_version(altra, FIXTURES / "textor_raccolta.xml")
    g = GruppoFonti.objects.create(slug="serie", nome="Serie di prova")
    Source.objects.filter(pk__in=[fonte.pk, altra.pk]).update(gruppo=g)
    return g, versione, v2


def _solo_in(fonte):
    """Schede menzionate solo in questa fonte."""
    qui = set(Mention.objects.filter(segment__document__version__source=fonte).values_list("entity_id", flat=True))
    fuori = set(Mention.objects.exclude(segment__document__version__source=fonte).values_list("entity_id", flat=True))
    return sorted(qui - fuori)


@pytest.mark.req("REQ-AGG-10")
def test_riepilogo_ed_eliminazione_di_una_fonte(client_amministratore, client_studioso, amministratore, gruppo, fonte):
    g, v1, v2 = gruppo
    sole = _solo_in(fonte)
    assert len(sole) >= 3
    protetta, condivisa, libera = sole[0], sole[1], sole[2:]
    DecisionePersonale.objects.create(utente=amministratore, entita_id=protetta, tipo="escludi")
    seg = Segment.objects.filter(document__version=v2).first()                 # la seconda compare anche nell'altra fonte
    Mention.objects.create(segment=seg, entity_id=condivisa, start=0, end=1, surface="x", provenance="source", resp="prova")
    ed = Edizione.objects.create(portale="textor", codice="cronaca-prova", titolo="Cronaca", url="https://example.org/c",
                                 fonte=fonte, segui=True)

    assert client_studioso.get(f"/api/fonti/{fonte.pk}/rimozione/").status_code == 403
    r = client_amministratore.get(f"/api/fonti/{fonte.pk}/rimozione/").json()
    assert r["fonti"] == [{"id": fonte.pk, "nome": "Cronaca di prova", "attiva": True}] and r["versioni"] == 1
    assert r["documenti"] == v1.documents.count() and r["menzioni"] > 0 and r["edizioni_nel_catalogo"] == 1
    protette = rimozione._protette(set(sole) - {condivisa})
    assert protetta in protette and r["schede"]["conservate"] == len(protette)
    assert r["schede"]["da_eliminare"] == len(set(libera) - protette)
    assert r["schede"]["anche_altrove"] >= 1 and r["reti_salvate"] == 0

    assert client_studioso.post(f"/api/fonti/{fonte.pk}/elimina/", {"conferma": "Cronaca di prova"}).status_code == 403
    r = client_amministratore.post(f"/api/fonti/{fonte.pk}/elimina/", {"conferma": "cronaca"})
    assert r.status_code == 400 and "Cronaca di prova" in r.json()["errore"]
    r = client_amministratore.post(f"/api/fonti/{fonte.pk}/elimina/", {"conferma": " Cronaca di prova "})
    assert r.status_code == 202
    esito = r.json()["esito"]
    assert esito["fonti"] == 1 and esito["versioni"] == 1 and esito["schede_eliminate"] == len(set(libera) - protette)
    assert esito["schede_conservate"] == len(protette) and esito["edizioni_non_piu_seguite"] == 1
    assert not Source.objects.filter(pk=fonte.pk).exists() and not SourceVersion.objects.filter(pk=v1.pk).exists()
    assert Entity.objects.filter(pk=protetta).exists() and Entity.objects.filter(pk=condivisa).exists()
    assert not Entity.objects.filter(pk__in=set(libera) - protette).exists()
    ed.refresh_from_db()
    assert ed.fonte is None and ed.segui is False                         # resta nel catalogo, reimportabile
    a = Attivita.objects.get(task_id=r.json()["task"])
    assert a.tipo == "eliminazione" and a.stato == "finita" and "schede eliminate" in a.esito
    assert a.titolo == "Eliminazione di «Cronaca di prova»"
    assert GruppoFonti.objects.filter(pk=g.pk).exists()                   # una fonte sola: il gruppo resta


@pytest.mark.req("REQ-AGG-10")
def test_gruppo_scollegato_ricollegato_ed_eliminato(client_amministratore, client_studioso, amministratore, studioso, gruppo):
    g, v1, v2 = gruppo
    assert client_studioso.post(f"/api/gruppi/{g.pk}/attiva/", {"attiva": False, "motivo": "x"}, format="json").status_code == 403
    assert client_amministratore.post(f"/api/gruppi/{g.pk}/attiva/", {"attiva": "no"}, format="json").status_code == 400
    r = client_amministratore.post(f"/api/gruppi/{g.pk}/attiva/", {"attiva": False}, format="json")
    assert r.status_code == 400 and "motivo" in r.json()["errore"]
    Notifica.objects.all().delete()
    r = client_amministratore.post(f"/api/gruppi/{g.pk}/attiva/", {"attiva": False, "motivo": "da ricontrollare"}, format="json")
    assert r.json() == {"cambiate": 2, "fonti": 2}
    assert not Source.objects.filter(gruppo=g, attiva=True).exists()
    assert Notifica.objects.count() == 0                                   # chi l'ha fatto non riceve la propria notifica
    rimozione.attiva_gruppo(g, True, "", studioso)
    assert Notifica.objects.filter(titolo="Ricollegate 2 fonti di «Serie di prova»").count() == 1
    assert rimozione.attiva_gruppo(g, True, "", None) == []                  # già accese: nulla cambia, nessuna notifica
    riep = client_amministratore.get(f"/api/gruppi/{g.pk}/rimozione/").json()
    assert riep["gruppo"] == {"id": g.pk, "nome": "Serie di prova"} and riep["attive"] == 2 and riep["versioni"] == 2
    assert client_studioso.get(f"/api/gruppi/{g.pk}/rimozione/").status_code == 403

    assert client_amministratore.post(f"/api/gruppi/{g.pk}/elimina/", {"conferma": "Serie"}).status_code == 400
    r = client_amministratore.post(f"/api/gruppi/{g.pk}/elimina/", {"conferma": "Serie di prova"})
    assert r.status_code == 202 and r.json()["esito"]["fonti"] == 2 and r.json()["esito"]["gruppo_eliminato"] is True
    assert not GruppoFonti.objects.filter(pk=g.pk).exists() and not Source.objects.exists()
    assert not Mention.objects.exists() and not Entity.objects.exists()
    assert Attivita.objects.get(task_id=r.json()["task"]).titolo == "Eliminazione di 2 fonti"
    assert Notifica.objects.filter(titolo="Eliminate 2 fonti").count() == 0          # a chi l'ha fatto no
    vuoto = GruppoFonti.objects.create(slug="vuoto", nome="Vuoto")
    r = client_amministratore.post(f"/api/gruppi/{vuoto.pk}/elimina/", {"conferma": "Vuoto"})
    assert r.status_code == 400 and "scioglilo" in r.json()["errore"]


@pytest.mark.req("REQ-AGG-10")
def test_eliminazione_in_errore_e_notifica_agli_altri(client_amministratore, amministratore, studioso, gruppo, fonte, monkeypatch):
    from django.contrib.auth import get_user_model
    altro = get_user_model().objects.create_superuser("admin2", "b@example.org", "x")
    esito = rimozione.elimina([fonte.pk], None)
    assert esito["fonti"] == 1
    assert Notifica.objects.filter(destinatario__in=[amministratore, altro], titolo="Eliminata «Cronaca di prova»").count() == 2
    Notifica.objects.all().delete()
    tre = [Source.objects.create(slug=f"s{i}", title=f"Fonte {i}", portal="Textor", connector="textor") for i in range(6)]
    rimozione.elimina([s.pk for s in tre], amministratore)
    n = Notifica.objects.get(destinatario=altro)
    assert n.titolo == "Eliminate 6 fonti" and "e altre 1" in n.testo
    s = Source.objects.create(slug="rotta", title="Rotta", portal="Textor", connector="textor")
    monkeypatch.setattr(rimozione, "elimina", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("guasto")))
    r = client_amministratore.post(f"/api/fonti/{s.pk}/elimina/", {"conferma": "Rotta"})
    assert r.status_code == 502 and "guasto" in r.json()["errore"]
    assert rimozione._protette(set()) == set() and rimozione._altrove(set(), []) == set()


@pytest.mark.req("REQ-AGG-10")
def test_decisioni_in_blocco_su_tutto_il_gruppo(client_amministratore, gruppo):
    g, v1, v2 = gruppo
    rev = {e["id"]: e for e in client_amministratore.get("/api/versioni/revisione/").json()["results"]}
    assert rev[v1.pk]["gruppo"] == {"id": g.pk, "nome": "Serie di prova", "edizioni": 2}
    aperte = Anomaly.objects.filter(version__in=[v1, v2], active=True, decision_status=Anomaly.DecisionStatus.AUTO).count()
    assert aperte > 0
    r = client_amministratore.post("/api/anomalie/decidi-in-blocco/", {"version": v1.pk, "decision": "conferma",
                                   "reason": "riviste in blocco", "gruppo": True}, format="json")
    assert r.json() == {"decise": aperte, "saltate": 0, "edizioni": 2}
    r = client_amministratore.post(f"/api/versioni/{v1.pk}/esito/", {"esito": "accettato", "motivazione": "serie rivista",
                                   "gruppo": True}, format="json")
    assert r.json()["edizioni_decise"] == 2 and r.json()["esito"] == "accettato"
    assert set(SourceVersion.objects.values_list("outcome", flat=True)) == {"accettato"}
    sola = Source.objects.create(slug="sola", title="Sola", portal="Textor", connector="textor")
    v3 = import_version(sola, FIXTURES / "textor_minimo.xml")
    r = client_amministratore.post("/api/anomalie/decidi-in-blocco/", {"version": v3.pk, "decision": "conferma",
                                   "reason": "x", "gruppo": True}, format="json")
    assert r.status_code == 400 and "non è in un gruppo" in r.json()["errore"]
    r = client_amministratore.post(f"/api/versioni/{v3.pk}/esito/", {"esito": "rifiutato", "motivazione": "x", "gruppo": True},
                                   format="json")
    assert r.json()["edizioni_decise"] == 1 and r.json()["gruppo"] is None
    Source.objects.filter(gruppo=g).update(attiva=False)                     # tutte spente: resta l'edizione scelta
    r = client_amministratore.post(f"/api/versioni/{v1.pk}/esito/", {"esito": "rifiutato", "motivazione": "x", "gruppo": True},
                                   format="json")
    assert r.json()["edizioni_decise"] == 1


@pytest.mark.django_db
@pytest.mark.req("REQ-AGG-10")
def test_schede_unite_protette_solo_se_un_figlio_resta():
    padre = Entity.objects.create(kind="person", label="Padre")
    figlio = Entity.objects.create(kind="person", label="Figlio", merged_into=padre)
    nipote = Entity.objects.create(kind="person", label="Nipote", merged_into=figlio)
    tutti = {padre.pk, figlio.pk, nipote.pk}
    assert rimozione._protette(tutti) == set()                               # se ne vanno tutti insieme
    assert rimozione._protette({padre.pk, figlio.pk}) == {padre.pk, figlio.pk}   # il nipote resta: restano anche loro
