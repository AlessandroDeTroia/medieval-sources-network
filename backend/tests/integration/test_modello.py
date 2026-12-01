"""Modello dei dati: factoid, vocabolario delle relazioni, intervalli di date, profili d'uso."""
from datetime import date

import pytest
from django.core.exceptions import ValidationError
from django.db.models import ProtectedError

from apps.factoids.models import Cert, Event, Factoid, Provenance, RelationType, ReviewStatus
from apps.networks.models import NetworkSpec
from apps.networks.services import compute
from apps.prosopography.models import Entity
from apps.quality.models import ThresholdProfile
from apps.sources.models import Document, Segment


@pytest.fixture
def segmento(versione):
    return Segment.objects.filter(document__version=versione).first()


@pytest.mark.req("REQ-MOD-03", "REQ-NF-03")
def test_factoid_con_provenienza_certezza_e_stato(segmento):
    a, b = Entity.objects.filter(kind="person")[:2]
    padre = RelationType.objects.create(code="padre-di", label="padre di", core_category="parentela")
    f = Factoid.objects.create(kind=Factoid.Kind.RELATION, segment=segmento, subject=a, obj=b, relation_type=padre,
                               provenance=Provenance.INTERPRETATION, resp="Alessandro De Troia", cert=Cert.MEDIUM,
                               not_before=date(1250, 1, 1), not_after=date(1254, 12, 31))
    f.full_clean()
    assert f.status == ReviewStatus.UNREVIEWED and f.sign == 1
    assert list(a.factoids_as_subject.all()) == [f]


@pytest.mark.req("REQ-MOD-05")
def test_vocabolario_gerarchico_delle_relazioni(db):
    parentela = RelationType.objects.create(code="parentela", label="parentela", core_category="parentela")
    coniugi = RelationType.objects.create(code="coniugi", label="coniugi", core_category="parentela",
                                          parent=parentela, symmetric=True)
    podesta = RelationType.objects.create(code="podesta", label="podestà di", core_category="ufficio", area="Comuni")
    assert list(parentela.children.all()) == [coniugi] and coniugi.symmetric
    assert podesta.area == "Comuni" and str(podesta) == "podestà di"
    with pytest.raises(ProtectedError):           # un tipo con sottotipi non si cancella
        parentela.delete()


@pytest.mark.req("REQ-MOD-06")
@pytest.mark.parametrize("prima,dopo,valido", [
    (date(1258, 8, 10), date(1258, 8, 10), True),
    (date(1250, 1, 1), date(1266, 2, 26), True),
    (date(1266, 2, 26), date(1250, 1, 1), False),
    (None, date(1266, 2, 26), True),
])
def test_intervalli_di_date_coerenti(versione, segmento, prima, dopo, valido):
    doc = versione.documents.first()
    doc.date_not_before, doc.date_not_after = prima, dopo
    evento = Event(event_type="battaglia", label="Benevento", not_before=prima, not_after=dopo)
    a = Entity.objects.first()
    f = Factoid(kind=Factoid.Kind.ATTRIBUTE, segment=segmento, subject=a, value="principe di Taranto",
                provenance=Provenance.EDITION, resp="t", not_before=prima, not_after=dopo)
    for obj in (doc, evento, f):
        if valido:
            obj.full_clean(exclude=["version", "segment", "subject"])
        else:
            with pytest.raises(ValidationError, match="precede"):
                obj.full_clean(exclude=["version", "segment", "subject"])


@pytest.mark.req("REQ-QUA-07")
def test_ogni_rete_dichiara_il_profilo_d_uso(versione):
    esplorazione = ThresholdProfile.objects.create(name="esplorazione", is_default=True)
    pubblicazione = ThresholdProfile.objects.create(name="pubblicazione")
    a = compute(NetworkSpec.objects.create(name="a", kinds=["person"], profile=esplorazione), [versione.pk])
    b = compute(NetworkSpec.objects.create(name="b", kinds=["person"], profile=pubblicazione), [versione.pk])
    assert a.params["profilo"] == "esplorazione v1" and b.params["profilo"] == "pubblicazione v1"
    assert a.sha256 != b.sha256               # il profilo fa parte dell'identità della rete


@pytest.mark.req("REQ-RET-04")
def test_peso_dell_arco_conta_le_attestazioni(versione):
    run = compute(NetworkSpec.objects.create(name="p", kinds=["person"]), [versione.pk])
    persone = {e.pk: e for e in Entity.objects.filter(kind="person")}
    for a, b, w in run.edges:
        insieme = Segment.objects.filter(document__version=versione, mentions__entity__in=[a, *persone[a].merged.all()]) \
            .filter(mentions__entity__in=[b, *persone[b].merged.all()]).distinct().count()
        assert w == insieme, (persone[a].label, persone[b].label)
