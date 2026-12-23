"""Il modulo «non-marcati» e i nomi mai visti: proposte da decidere, mai menzioni o schede da sole (REQ-ARR-10).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import pytest

from apps.factoids.models import Mention, PropostaMenzione, Provenance, ReviewStatus
from apps.prosopography.models import Arricchimento, Entity
from apps.sources import nomi_nuovi, opzioni
from apps.sources.models import Document, Segment, Source, SourceVersion
from apps.sources.non_marcate import cerca
from tests.unit.test_nomi_nuovi import passo

pytestmark = pytest.mark.django_db
FORMULA = "+ Signum manus {} testis. Item venit apud {} cum equis. Deinde Curia mandavit."
IN_ATTESA = PropostaMenzione.Stato.IN_ATTESA


def edizione(nome: str, passi: list) -> SourceVersion:
    fonte = Source.objects.create(slug=nome, title=nome, portal="Textor", connector="textor", kind="documentaria")
    v = SourceVersion.objects.create(source=fonte, label="1", sha256=nome, file_path=nome)
    doc = Document.objects.create(version=v, xml_id=f"{nome}-1", title=nome)
    segmenti = Segment.objects.bulk_create([Segment(document=doc, index=i, text=t) for i, (t, _) in enumerate(passi)])
    schede: dict = {}
    menzioni = []
    for s, (t, ms) in zip(segmenti, passi):
        for a, b, tipo in ms:
            e = Entity.objects.filter(kind=tipo, label=t[a:b]).first() or Entity.objects.create(kind=tipo, label=t[a:b])
            schede[tipo, t[a:b]] = e
            menzioni.append(Mention(segment=s, entity=e, start=a, end=b, surface=t[a:b], provenance=Provenance.EDITORIAL,
                                    resp="edizione"))
    Mention.objects.bulk_create(menzioni)
    return v


@pytest.fixture
def marcate():
    return [edizione("marcata-a", [passo(n) for n in range(60)]), edizione("marcata-b", [passo(n, 5) for n in range(100, 160)])]


@pytest.fixture
def nuda(marcate):
    return edizione("nuda", [(FORMULA.format(*x), []) for x in [
        ("Gualterius de Xanto", "Venusiam"), ("Gualterius de Xanto", "Troiam"), ("Gualterius", "Venusiam"),
        ("Petro de Aufido", "Troiam")]])


def avvia(v, chi) -> dict:
    return cerca(Arricchimento.objects.create(modulo="non-marcati", parametri={"fonte": v.source_id}, avviato_da=chi))["nomi_nuovi"]


@pytest.mark.req("REQ-ARR-10", "REQ-MOD-13")
def test_una_proposta_per_nome_senza_toccare_schede_e_menzioni(amministratore, nuda):
    schede = Entity.objects.count()
    esito = avvia(nuda, amministratore)
    persona = PropostaMenzione.objects.get(nuova_kind="person")
    assert (persona.testo, persona.nuova_label, persona.entita) == ("Gualterius de Xanto", "Gualterius de Xanto", None)
    assert persona.avvisi[0]["codice"] == "nomi-nuovi" and persona.avvisi[0]["passi"] == 2
    assert "Compare in 2 passi" in persona.nota and "su 100" in persona.nota
    # «Gualterius» da solo non si propone; «Petro de Aufido» è una forma nuova di una scheda che c'è già
    assert not PropostaMenzione.objects.filter(testo="Gualterius").exists()
    nota = PropostaMenzione.objects.get(testo="Petro de Aufido")
    assert nota.entita == Entity.objects.get(label="Petrus de Aufido") and nota.nuova_label == ""
    assert esito["nomi_nuovi_proposti"] == PropostaMenzione.objects.count() and esito["di_cui_per_schede_esistenti"] == 1
    assert esito["edizioni_da_cui_impara"] == 2 and esito["prova"]["persona"]["proposto"] is True
    assert Entity.objects.count() == schede                                       # nessuna scheda finché non si decide
    assert not Mention.objects.filter(segment__document__version=nuda, surface__contains="Xanto").exists()


@pytest.mark.req("REQ-ARR-10", "REQ-ARR-05")
def test_accettata_nasce_la_scheda_e_il_rilancio_trova_gli_altri_passi(amministratore, nuda, client_amministratore):
    avvia(nuda, amministratore)
    p = PropostaMenzione.objects.get(nuova_kind="person")
    r = client_amministratore.post("/api/proposte/coda/decidi/", {"voci": [f"citazione:{p.pk}"], "esito": "accetta"}, format="json")
    assert r.json()["decise"] == [f"citazione:{p.pk}"], r.json()
    scheda = Entity.objects.get(label="Gualterius de Xanto")
    assert scheda.mentions.get().status == ReviewStatus.VALIDATED
    avvia(nuda, amministratore)
    altra = scheda.mentions.exclude(status=ReviewStatus.VALIDATED).get()          # ora è un nome noto
    assert altra.provenance == Provenance.INFERENCE and altra.surface == "Gualterius de Xanto"
    assert not PropostaMenzione.objects.filter(testo="Gualterius de Xanto", stato=IN_ATTESA).exists()


@pytest.mark.req("REQ-ARR-10", "REQ-ARR-05")
def test_un_nome_rifiutato_non_torna_e_le_attese_si_rifanno(amministratore, nuda, client_amministratore):
    n = avvia(nuda, amministratore)["nomi_nuovi_proposti"]
    voci = [f"citazione:{p.pk}" for p in PropostaMenzione.objects.filter(testo__in=["Gualterius de Xanto", "Petro de Aufido"])]
    r = client_amministratore.post("/api/proposte/coda/decidi/", {"voci": voci, "esito": "rifiuta", "motivazione": "no"},
                                   format="json")
    assert len(r.json()["decise"]) == 2
    esito = avvia(nuda, amministratore)
    # neanche nell'altro passo in cui compare
    assert esito["nomi_nuovi_proposti"] == n - 2 and esito["nomi_nuovi_rifatti"] == n - 2
    assert PropostaMenzione.objects.filter(stato=PropostaMenzione.Stato.RIFIUTATA).count() == 2
    assert not PropostaMenzione.objects.filter(stato=IN_ATTESA, testo__in=["Gualterius de Xanto", "Petro de Aufido"]).exists()


@pytest.mark.req("REQ-ARR-10")
def test_proposte_degli_altri_schede_escluse_e_omonime(amministratore, nuda):
    passi = list(Segment.objects.filter(document__version=nuda).order_by("index"))
    for s in passi[:2]:                                                         # già proposto a mano: non si raddoppia
        a = s.text.index("Gualterius de Xanto")
        PropostaMenzione.objects.create(autore=amministratore, versione=nuda, segmento=s, documento_xml_id="nuda-1",
                                        indice_segmento=s.index, start=a, end=a + 19, testo="Gualterius de Xanto",
                                        nuova_label="Gualterius", nuova_kind="person")
    Entity.objects.create(kind="person", label="Petri de Aufido")                 # seconda scheda per lo stesso nome
    Entity.objects.create(kind="place", label="Venusiam", attrs={"escluso_dalle_reti": True})
    esito = avvia(nuda, amministratore)
    assert esito["di_piu_schede_omonime"] == 1 and esito["nomi_nuovi_proposti"] == 0
    assert PropostaMenzione.objects.count() == 2


@pytest.mark.req("REQ-ARR-10", "REQ-UI-30")
def test_senza_edizioni_da_cui_imparare_e_opzioni(amministratore, nuda, marcate):
    opzioni.salva("enricher", "non-marcati", {"nomi_nuovi": False}, amministratore)
    lavoro = Arricchimento.objects.create(modulo="non-marcati", parametri={"fonte": nuda.source_id}, avviato_da=amministratore)
    assert "nomi_nuovi" not in cerca(lavoro)
    opzioni.ripristina("enricher", "non-marcati")
    assert "amministratore" in avvia(nuda, None)["motivo"]
    # le marcature aggiunte dal portale e non riviste non insegnano
    Mention.objects.filter(segment__document__version__in=marcate).update(resp="non-marcati 0.1", provenance=Provenance.INFERENCE)
    assert "nessun'altra edizione" in avvia(nuda, amministratore)["motivo"]
    assert not PropostaMenzione.objects.exists()


@pytest.mark.req("REQ-ARR-10", "REQ-NF-19")
def test_un_campione_quando_il_testo_e_troppo(nuda, marcate):
    assert nomi_nuovi._parte_per_edizione({1: 10, 2: 100, 3: 100}, 90) == {1: 1.0, 2: 0.4, 3: 0.4}
    assert nomi_nuovi._parte_per_edizione({1: 10, 2: 0}, 90) == {1: 1.0, 2: 1.0}
    lungo = sum(len(s.text) for s in Segment.objects.filter(document__version__in=marcate))
    interi = nomi_nuovi.edizioni_marcate(nuda.pk)
    meta = nomi_nuovi.edizioni_marcate(nuda.pk, massimo=lungo // 2)
    assert [len(e.passi) for e in interi] == [60, 60]
    assert all(28 <= len(e.passi) <= 32 for e in meta) and len(meta) == 2
