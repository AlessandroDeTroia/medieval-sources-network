"""Fonti disattivate: restano nella base ma non contano da nessuna parte e non si aggiornano di notte (REQ-AGG-09).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
from datetime import date

import pytest

from apps.notifications.models import Notifica
from apps.prosopography import schede
from apps.prosopography.models import Entity
from apps.sources.catalogo import aggiorna_seguite
from apps.sources.models import Edizione, Source
from apps.sources.services import import_version
from apps.sources.versioni import versioni_in_uso
from tests.conftest import FIXTURES


@pytest.fixture
def due_fonti(fonte):
    import_version(fonte, FIXTURES / "textor_relazioni.xml")
    altra = Source.objects.create(slug="altra", title="Altra cronaca", portal="Textor", connector="textor", kind="narrativa")
    import_version(altra, FIXTURES / "textor_relazioni.xml")
    return fonte, altra


def disattiva(client, fonte, motivo="edizione da rivedere"):
    return client.post(f"/api/fonti/{fonte.pk}/attiva/", {"attiva": False, "motivo": motivo}, format="json")


@pytest.mark.req("REQ-AGG-09")
def test_disattivare_e_riattivare(client_amministratore, client_studioso, anonimo, due_fonti, django_user_model):
    fonte, altra = due_fonti
    collega = django_user_model.objects.create_user("collega", password="x", is_staff=True)
    assert client_studioso.post(f"/api/fonti/{fonte.pk}/attiva/", {"attiva": False, "motivo": "x"}, format="json").status_code == 403
    assert anonimo.post(f"/api/fonti/{fonte.pk}/attiva/", {"attiva": False, "motivo": "x"}, format="json").status_code in (401, 403)
    r = disattiva(client_amministratore, fonte, "  ")
    assert r.status_code == 400 and r.json()["errore"] == "serve il motivo per disattivare una fonte"
    r = client_amministratore.post(f"/api/fonti/{fonte.pk}/attiva/", {"attiva": "no"}, format="json")
    assert r.status_code == 400
    r = disattiva(client_amministratore, fonte)
    assert r.status_code == 200
    stato = r.json()
    assert stato["attiva"] is False and stato["disattivata_motivo"] == "edizione da rivedere" and stato["disattivata_da"] == "admin"
    assert Notifica.objects.filter(destinatario=collega, titolo="Disattivata «Cronaca di prova»").exists()
    assert anonimo.get(f"/api/fonti/{fonte.pk}/").json()["attiva"] is False
    assert {v.source_id for v in versioni_in_uso()} == {altra.pk}
    assert {v.source_id for v in versioni_in_uso(anche_disattivate=True)} == {fonte.pk, altra.pk}
    r = client_amministratore.post(f"/api/fonti/{fonte.pk}/attiva/", {"attiva": True}, format="json")
    assert r.json()["attiva"] is True and r.json()["disattivata_motivo"] == "" and r.json()["disattivata_da"] is None
    assert {v.source_id for v in versioni_in_uso()} == {fonte.pk, altra.pk}


@pytest.mark.req("REQ-AGG-09", "REQ-UI-24")
def test_una_fonte_spenta_non_conta_nelle_schede_ne_in_esplora(client_amministratore, anonimo, due_fonti):
    fonte, altra = due_fonti
    manfredi = Entity.objects.filter(label="Manfredi di Svevia").order_by("pk")
    solo_altra = manfredi.last()                                       # la scheda creata dall'importazione dell'altra fonte
    prima = anonimo.get(f"/api/entita/{manfredi.first().pk}/profilo/").json()["menzioni"]["totale"]
    disattiva(client_amministratore, altra)
    nomi = [e["id"] for e in anonimo.get("/api/entita/", {"stato": "tutte"}).json()["results"]]
    if solo_altra.pk != manfredi.first().pk:
        assert solo_altra.pk not in nomi                               # compare solo nella fonte spenta
    assert manfredi.first().pk in nomi
    assert anonimo.get(f"/api/entita/{manfredi.first().pk}/profilo/").json()["menzioni"]["totale"] <= prima
    assert [f["id"] for f in anonimo.get("/api/entita/faccette/").json()["fonti"]] == [fonte.pk]
    ambito = anonimo.get("/api/esplora/ambito/").json()
    assert [e["id"] for p in ambito["portali"] for e in p["edizioni"]] == [fonte.pk]
    # le schede da nascondere si calcolano una volta: le faccette contano le stesse schede dell'elenco
    nascoste = set(schede.solo_in_fonti_spente(schede.id_versioni_in_uso()))
    assert nascoste and nascoste.isdisjoint(nomi)
    assert sum(anonimo.get("/api/entita/faccette/").json()["tipi"].values()) == anonimo.get("/api/entita/").json()["count"]
    client_amministratore.post(f"/api/fonti/{altra.pk}/attiva/", {"attiva": True}, format="json")
    assert schede.solo_in_fonti_spente(schede.id_versioni_in_uso()) == []             # riaccesa: nessuna nascosta
    assert nascoste <= {e["id"] for e in anonimo.get("/api/entita/", {"stato": "tutte"}).json()["results"]}


@pytest.mark.req("REQ-AGG-09", "REQ-ANA-05", "REQ-ANA-10")
def test_la_linea_del_tempo_non_mostra_gli_anni_di_una_fonte_spenta(client_amministratore, anonimo, due_fonti):
    """Anni, documenti datati e a data ereditata, menzioni della persona scelta: tutto viene dalle sole fonti attive,
    anche se la stessa combinazione era già in cache con la fonte accesa e anche se la si chiede per numero."""
    fonte, altra = due_fonti
    for f, anno, ereditata in ((fonte, 1250, 1255), (altra, 950, 1390)):
        docs = f.versions.get().documents.order_by("pk")
        docs.update(date_not_before=None, date_not_after=None)
        primo = docs.first()                                           # uno con data propria, gli altri ereditano
        primo.date_not_before = primo.date_not_after = date(anno, 6, 1)
        primo.save()
        f.copertura_da, f.copertura_a = date(ereditata, 1, 1), date(ereditata, 12, 31)
        f.save()
    persone = [e.pk for e in Entity.objects.filter(label="Manfredi di Svevia", mentions__isnull=False).distinct()]
    chiesta = {"persona": ",".join(map(str, persone)), "inferenze": "1"}

    def linea(**altro):
        r = anonimo.get("/api/esplora/", {**chiesta, **altro}).json()
        d = r["disponibili"]
        return ({x["anno"] for x in d["linea_del_tempo"]}, d["anni"], d["anni_con_ereditate"],
                {x["anno"] for x in r["persona_nel_tempo"]}, d["documenti"]["totale"])

    tutte = linea()
    assert tutte[0] == {950, 1250, 1255, 1390} and tutte[1] == {"min": 950, "max": 1250}
    assert tutte[3] & {950, 1390} and tutte[3] & {1250, 1255}
    assert linea() == tutte                                            # ora è in cache
    disattiva(client_amministratore, altra)
    sola = linea()
    assert sola[:3] == ({1250, 1255}, {"min": 1250, "max": 1250}, {"min": 1250, "max": 1255})
    assert sola[3] <= {1250, 1255} and sola[4] == fonte.versions.get().documents.count()
    assert linea(fonti=f"{fonte.pk},{altra.pk}") == sola               # un indirizzo salvato prima di scollegarla
    assert linea(date="ereditate", dal=900, al=1400)[:4] == sola[:4]
    assert anonimo.get("/api/esplora/", {"fonti": altra.pk}).status_code == 400
    client_amministratore.post(f"/api/fonti/{altra.pk}/attiva/", {"attiva": True}, format="json")
    assert linea() == tutte


@pytest.mark.req("REQ-AGG-09")
def test_una_fonte_spenta_non_si_aggiorna_di_notte(amministratore, due_fonti):
    fonte, altra = due_fonti
    for f, codice in ((fonte, "a"), (altra, "b")):
        Edizione.objects.create(portale="Textor", codice=codice, titolo=f.title, url="https://example.org/x", fonte=f, segui=True, presente=True)
    chiamate = []

    def fetch(url):
        chiamate.append(url)
        raise OSError("rete assente nella prova")
    from apps.sources.versioni import attiva
    attiva(altra, False, "edizione sbagliata", amministratore)
    esiti = aggiorna_seguite(fetch)
    assert [e["edizione"] for e in esiti] == [Edizione.objects.get(codice="a").pk]   # «b» è sospesa
    assert Edizione.objects.get(codice="b").segui is True                          # e riprende quando si riattiva
    attiva(altra, True, "", amministratore)
    assert len(aggiorna_seguite(fetch)) == 2


@pytest.mark.req("REQ-AGG-09", "REQ-ARR-17", "REQ-ARR-21")
def test_relazioni_e_gerarchie_di_una_fonte_spenta_non_si_vedono(client_amministratore, anonimo, fonte):
    """Le relazioni dei passi (parentele, uffici, signorie) di una fonte disattivata spariscono dall'elenco usato da
    schede, Esplora e revisione, dai livelli, dalle parentele esterne e dai controlli; riattivata, tornano."""
    from django.utils import timezone

    from apps.factoids.models import Factoid
    from apps.factoids.relazioni import applica
    from apps.prosopography.models import DatoEsterno
    from apps.quality.portal import incoherent_relations

    applica(import_version(fonte, FIXTURES / "textor_relazioni.xml"))
    galvano = Entity.objects.get(label="Galvano Lancia")
    manfredi = Entity.objects.get(label="Manfredi di Svevia")
    federico = Entity.objects.create(kind="person", label="Federico II di Svevia")      # nessuna menzione
    DatoEsterno.objects.create(entita=manfredi, elemento="Q0", letto_il=timezone.now(), proprieta="P22",
                               tipo=DatoEsterno.Tipo.PARENTELA, rapporto="padre", oggetto=federico, oggetto_qid="Q1",
                               stato=DatoEsterno.Stato.ACCETTATO)
    f = Factoid.objects.filter(kind=Factoid.Kind.RELATION).first()
    Factoid.objects.create(kind=f.kind, segment=f.segment, subject=galvano, obj=galvano, relation_type=f.relation_type,
                           provenance=f.provenance, resp="prova")                     # relazione con se stessa

    def vista():
        tutte = anonimo.get("/api/relazioni/").json()["count"]
        di_galvano = anonimo.get("/api/relazioni/", {"entita": galvano.pk}).json()["count"]
        profilo = anonimo.get(f"/api/entita/{galvano.pk}/profilo/").json()["relazioni_totale"]
        livelli = anonimo.get("/api/multilivello/", {"inferenze": 1, "tipi": "person,place", "copresenza": 0})
        legami = livelli.json()["legami_totale"] if livelli.status_code == 200 else 0
        controlli = [x for x in incoherent_relations() if x.rule == "relazione_con_se_stessa"]
        return tutte, di_galvano, profilo, legami, len(controlli)

    accesa = vista()
    assert all(accesa) and accesa[3] >= 5                       # le quattro dalle formule e la parentela di Wikidata

    disattiva(client_amministratore, fonte)
    assert vista() == (0, 0, 0, 0, 0)
    # nemmeno per decidere o per aggiungerne: il passo non conta più
    assert client_amministratore.post(f"/api/relazioni/{f.pk}/decidi/", {"esito": "convalidato"},
                                      format="json").status_code == 404
    r = client_amministratore.post("/api/relazioni/", {"segmento": f.segment_id, "soggetto": galvano.pk,
                                                       "oggetto": manfredi.pk, "tipo": "fratello-di"}, format="json")
    assert r.status_code == 400 and "disattivata" in r.json()["errore"]

    client_amministratore.post(f"/api/fonti/{fonte.pk}/attiva/", {"attiva": True}, format="json")
    assert vista() == accesa
