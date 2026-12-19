"""Il confronto di una fonte con le schede propone le unioni di luoghi e gruppi e tiene conto di ciò che è già
deciso (REQ-ARR-31, REQ-ARR-27).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import pytest

from apps.factoids.models import Mention
from apps.prosopography.confronto import confronta
from apps.prosopography.models import Arricchimento, Entity, ExternalId, Membership, Proposta
from apps.quality.models import Anomaly
from apps.sources import opzioni
from apps.sources.models import Document, Segment, Source, SourceVersion

M = {"provenance": "editoriale", "resp": "prova"}


def edizione(fonte, passi):
    """Una versione con un documento per passo; ogni passo è un elenco di (scheda, forma)."""
    v = SourceVersion.objects.create(source=fonte, sha256=fonte.slug.ljust(64, "1"), outcome="accettato", file_path="x")
    for i, nomi in enumerate(passi):
        d = Document.objects.create(version=v, xml_id=f"d{i}", title=f"d{i}")
        seg = Segment.objects.create(document=d, index=i, text=" ".join(f for _, f in nomi))
        for e, forma in nomi:
            Mention.objects.create(segment=seg, entity=e, surface=forma, start=0, end=len(forma), **M)
    return v


@pytest.fixture
def due_fonti(fonte):
    registri = Source.objects.create(slug="registri", title="Registri", portal="MM", connector="mezzogiorno-medievale",
                                     kind="documentaria")
    s = {n: Entity.objects.create(kind=k, label=n, **c) for n, k, c in [
        ("Lucera", "place", {"latitude": 41.505, "longitude": 15.335}),
        ("Luceria", "place", {"latitude": 41.51, "longitude": 15.34}),
        ("Troia", "place", {"latitude": 41.36, "longitude": 15.31}),
        ("Troia ", "place", {"latitude": 39.96, "longitude": 26.24}),          # Troia nella Troade: omonimo lontano
        ("Ascoli", "place", {}), ("Esculum", "place", {}),
        ("milites Lucerie", "group", {}), ("milites Luceriae", "group", {}), ("milites Fogie", "group", {}),
        ("Petrus de Prova", "person", {}), ("Iohannes de Prova", "person", {})]}
    for e in ("Ascoli", "Esculum"):
        ExternalId.objects.create(entity=s[e], scheme="wikidata", value="Q8")
    Membership.objects.create(person=s["Petrus de Prova"], group=s["milites Lucerie"])
    Membership.objects.create(person=s["Petrus de Prova"], group=s["milites Luceriae"])
    edizione(fonte, [[(s["Lucera"], "Lucera"), (s["Troia"], "Troia"), (s["milites Lucerie"], "milites Lucerie"),
                      (s["Ascoli"], "Ascoli")]])
    edizione(registri, [[(s["Luceria"], "Lucerie"), (s["Troia "], "Troia"), (s["milites Luceriae"], "milites Luceriae"),
                         (s["milites Fogie"], "milites Fogie"), (s["Esculum"], "Esculi")]])
    return s


@pytest.mark.req("REQ-ARR-31", "REQ-ARR-27")
def test_luoghi_e_gruppi_proposti_con_le_prove(amministratore, fonte, due_fonti):
    s = due_fonti
    lavoro = Arricchimento.objects.create(modulo="confronto-fonte-schede", parametri={"fonte": fonte.pk}, avviato_da=amministratore)
    esito = confronta(lavoro)
    assert esito["luoghi_e_gruppi_della_fonte"] == 4
    assert esito["proposte_luoghi"] == 2 and esito["proposte_gruppi"] == 1
    coppie = {frozenset((p.entita.label, p.bersaglio.label)): p for p in Proposta.objects.filter(tipo="unisci")}
    assert set(coppie) == {frozenset(("Lucera", "Luceria")), frozenset(("Ascoli", "Esculum")),
                           frozenset(("milites Lucerie", "milites Luceriae"))}
    lucera = coppie[frozenset(("Lucera", "Luceria"))]
    assert lucera.nota.startswith("Stesso luogo proposto dal confronto con «Cronaca di prova»")
    assert "distanza vicini" in lucera.nota
    assert {c["campo"] for c in lucera.avvisi[0]["campi"]} >= {"nome", "distanza"}
    assert lucera.avvisi[0]["abbinamento"].startswith("rfm.abbinamento_luoghi")
    assert "identificativi esterni comuni" in coppie[frozenset(("Ascoli", "Esculum"))].nota
    assert "membri in comune" in coppie[frozenset(("milites Lucerie", "milites Luceriae"))].nota
    # la seconda volta non si ripete nulla
    di_nuovo = confronta(lavoro)
    assert di_nuovo["proposte_luoghi"] == di_nuovo["proposte_gruppi"] == 0
    assert di_nuovo["luoghi_e_gruppi_gia_proposti_o_decisi"] == 3


@pytest.mark.req("REQ-ARR-31")
def test_tiene_conto_dei_duplicati_tenuti_distinti_e_delle_opzioni(amministratore, fonte, due_fonti):
    s = due_fonti
    Anomaly.objects.create(code="A1", key="x", level="base dati", rule="duplicato_candidato", severity="", target="t",
                           message="m", evidence={"entita": [s["Luceria"].pk, s["Lucera"].pk]},
                           decision=Anomaly.Decision.KEEP_BOTH, decision_status=Anomaly.DecisionStatus.REVIEWED)
    lavoro = Arricchimento.objects.create(modulo="confronto-fonte-schede", parametri={"fonte": fonte.pk}, avviato_da=amministratore)
    esito = confronta(lavoro)
    assert esito["proposte_luoghi"] == 1 and esito["luoghi_e_gruppi_gia_proposti_o_decisi"] == 1
    assert not Proposta.objects.filter(entita__label__in=["Lucera", "Luceria"]).exists()
    Proposta.objects.all().delete()
    opzioni.salva("enricher", "confronto-fonte-schede", {"luoghi_e_gruppi": False}, amministratore)
    assert "proposte_luoghi" not in confronta(lavoro)
