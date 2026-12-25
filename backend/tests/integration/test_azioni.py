"""Le azioni delle cronache come relazioni del portale: solo nelle fonti narrative, con segno, passo e revisione (REQ-ARR-22).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import networkx as nx
import pytest

from apps.factoids import multilivello
from apps.factoids.models import Factoid, Mention, Provenance, ReviewStatus
from apps.factoids.relazioni import applica
from apps.networks import livelli
from apps.prosopography.models import Entity
from apps.prosopography.schede import profilo
from apps.sources.models import Source
from apps.sources.services import import_version
from tests.conftest import FIXTURES

pytestmark = pytest.mark.req("REQ-ARR-22")
TIPI = ("agisce-contro", "rifiuta-fedelta-a", "favorisce")


@pytest.fixture
def cronaca(fonte):
    """Una versione importata con due passi riscritti: una cattura e un giuramento rifiutato."""
    v = import_version(fonte, FIXTURES / "textor_relazioni.xml")
    galvano, manfredi = Entity.objects.get(label="Galvano Lancia"), Entity.objects.get(label="Manfredi di Svevia")
    passi = v.documents.first().segments.order_by("index")
    for seg, testo in ((passi[0], "Galvanus Manfredum cepit."), (passi[1], "Galvanus Manfredo fidelitatem iurare noluit.")):
        seg.mentions.all().delete()
        seg.text = testo
        seg.save()
        for e, forma in ((galvano, "Galvanus"), (manfredi, testo.split()[1])):
            i = testo.index(forma)
            Mention.objects.create(segment=seg, entity=e, start=i, end=i + len(forma), surface=forma, provenance=Provenance.EDITION, resp="edizione")
    return v


def azioni(v):
    return Factoid.objects.filter(segment__document__version=v, relation_type__code__in=TIPI).order_by("segment__index")


def test_direzione_segno_e_passo(cronaca):
    assert applica(cronaca)["azioni"] == 2
    cattura, rifiuto = azioni(cronaca)
    assert (cattura.subject.label, cattura.relation_type.code, cattura.obj.label, cattura.value, cattura.sign) == (
        "Galvano Lancia", "agisce-contro", "Manfredi di Svevia", "cattura", -1)
    assert cattura.segment.text == "Galvanus Manfredum cepit." and cattura.provenance == Provenance.INFERENCE
    assert (rifiuto.relation_type.code, rifiuto.value) == ("rifiuta-fedelta-a", "fedeltà rifiutata")
    assert not Factoid.objects.filter(relation_type__code="giura-fedelta-a").exists()        # nessuna fedeltà inventata
    # riapplicato, ritrova le stesse
    pk = [f.pk for f in azioni(cronaca)]
    applica(cronaca)
    assert [f.pk for f in azioni(cronaca)] == pk


def test_nei_documenti_non_si_leggono(cronaca):
    Source.objects.filter(pk=cronaca.source_id).update(kind=Source.Kind.DOCUMENTARIA)
    cronaca.refresh_from_db()
    assert "azioni" not in applica(cronaca) and not azioni(cronaca).exists()


def test_correggere_il_tipo_corregge_il_segno(cronaca, django_user_model):
    applica(cronaca)
    f = azioni(cronaca).first()
    multilivello.decidi(f, django_user_model.objects.create_user("storica"), "corretto", "lo accoglie", "favorisce")
    f.refresh_from_db()
    assert f.sign == 1 and f.status == ReviewStatus.CORRECTED
    assert applica(cronaca)["gia_rivisti"] == 1 and azioni(cronaca).count() == 2             # la cattura non torna


def test_la_scheda_dice_l_azione_e_il_segno(cronaca):
    applica(cronaca)
    righe = profilo(Entity.objects.get(label="Manfredi di Svevia"))["relazioni"]
    r = next(x for x in righe if x["tipo"] == "agisce contro")
    assert r["lettura"] == "subisce l'azione di" and r["azione"] == {"valore": "cattura", "segno": -1, "tentativo": False}
    assert all(x["azione"] is None for x in righe if x["categoria"] == "parentela")


@pytest.mark.req("REQ-ARR-22", "REQ-ANA-15")
def test_le_opposizioni_sommate_ad_altri_legami_si_segnalano():
    def avvisi(accesi, copresenza):
        return livelli.avvertenze(nx.Graph(), {"accesi": accesi, "copresenza": copresenza}, {})
    assert avvisi(["conflitto"], False) == [] and avvisi(["parentela"], False) == []
    assert avvisi(["conflitto", "politico"], False) == [livelli.OSTILI]
    assert avvisi(["conflitto"], True)[-1] == livelli.OSTILI
