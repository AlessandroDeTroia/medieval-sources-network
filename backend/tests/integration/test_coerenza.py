"""Controlli di coerenza su relazioni, date di vita e luoghi dell'intera base (REQ-VAL-21, REQ-ARR-19).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest
from django.utils import timezone

from apps.factoids.models import Factoid, Mention, Provenance, ReviewStatus
from apps.factoids.relazioni import assicura_vocabolario
from apps.prosopography.models import DatoEsterno, Entity
from apps.quality.coerenza import incoerenze
from apps.quality.controls import load_policy, validate_portal
from apps.quality.effetti import oggetto, scelte
from apps.quality.models import Anomaly
from apps.sources.models import Segment
from rfm import relazioni as formule

pytestmark = pytest.mark.req("REQ-VAL-21")


@pytest.fixture
def base(versione):
    """Una base con le sole schede che ogni prova aggiunge: via menzioni e coordinate della fonte."""
    Mention.objects.all().delete()
    Entity.objects.filter(kind="place").update(latitude=None, longitude=None)
    return Prova(versione)


class Prova:
    def __init__(self, versione):
        self.tipi = assicura_vocabolario(formule.carica())
        self.frasi = list(Segment.objects.filter(document__version=versione).order_by("pk"))

    def persona(self, nome, **campi):
        return Entity.objects.create(kind="person", label=nome, **campi)

    def luogo(self, nome, lat, lon):
        return Entity.objects.create(kind="place", label=nome, latitude=lat, longitude=lon)

    def relazione(self, a, tipo, b, **campi):
        return Factoid.objects.create(kind=Factoid.Kind.RELATION, segment=self.frasi[0], subject=a, obj=b,
                                      relation_type=self.tipi[tipo], provenance=Provenance.INFERENCE, resp="prova", **campi)

    def esterna(self, a, rapporto, b, stato=DatoEsterno.Stato.ACCETTATO):
        return DatoEsterno.objects.create(entita=a, oggetto=b, rapporto=rapporto, tipo="parentela", proprieta="P22",
                                          elemento="Q1", letto_il=timezone.now(), stato=stato)

    def vita(self, e, nascita=None, morte=None, stato=DatoEsterno.Stato.INFORMATIVO):
        for tipo, anno in (("nascita", nascita), ("morte", morte)):
            if anno:
                DatoEsterno.objects.create(entita=e, tipo=tipo, proprieta="P569", elemento="Q1", anno_da=anno,
                                           anno_a=anno, letto_il=timezone.now(), stato=stato)

    def cita(self, frase, *luoghi):
        for i, x in enumerate(luoghi):
            Mention.objects.create(segment=self.frasi[frase], entity=x, start=i, end=i + 1, surface=x.label[:5],
                                   provenance=Provenance.EDITION, resp="fonte")


def trovate(regola=None):
    return [f for f in incoerenze() if regola in (None, f.rule)]


@pytest.mark.req("REQ-ARR-19")
def test_genealogia_in_cerchio_anche_dopo_un_unione_e_con_archivi(base):
    a, b, c = (base.persona(x) for x in ("Rogerius", "Tancredus", "Guillelmus"))
    variante = base.persona("Tancredi", merged_into=b)
    base.relazione(a, "figlio-di", variante)
    base.relazione(b, "figlio-di", c)
    assert trovate() == []
    proposta = base.esterna(a, "figlio o figlia", c, DatoEsterno.Stato.PROPOSTA)       # c figlio di a
    assert trovate() == []                                                              # non ancora accettata
    DatoEsterno.objects.filter(pk=proposta.pk).update(stato=DatoEsterno.Stato.ACCETTATO)
    f, = trovate("genealogia_in_cerchio")
    assert f.target == f"entita-{a.pk}, entita-{b.pk}, entita-{c.pk}"
    assert "«Rogerius» → «Tancredus» → «Guillelmus» → «Rogerius»" in f.message
    assert len(f.evidence["fattoidi"]) == 2 and f.evidence["archivi"] == ["Wikidata"]
    assert f.evidence["passi"][0]["documento"] == base.frasi[0].document_id


@pytest.mark.req("REQ-ARR-19")
def test_relazioni_che_si_escludono(base):
    a, b, c = (base.persona(x) for x in ("Constantia", "Henricus", "Manfridus"))
    base.relazione(a, "coniuge-di", b)
    base.relazione(a, "vedova-di", b)
    base.relazione(a, "figlio-di", c)
    rifiutata = base.relazione(b, "figlio-di", a, status=ReviewStatus.REJECTED)
    assert trovate("relazioni_incompatibili") == []
    Factoid.objects.filter(pk=rifiutata.pk).update(status=ReviewStatus.UNREVIEWED)
    f, = trovate("relazioni_incompatibili")
    assert f.target == f"entita-{a.pk}, entita-{b.pk}" and f.evidence["tipi"] == ["coniuge-di", "figlio-di", "vedova-di"]


def test_piu_genitori_per_la_stessa_persona(base):
    iohannes, paganus, geronimus = (base.persona(x) for x in ("Iohannes", "Pagani", "Geronimi"))
    base.relazione(iohannes, "figlio-di", paganus)
    base.relazione(iohannes, "figlio-di", paganus)                        # lo stesso padre in due passi
    assert trovate() == []
    base.relazione(iohannes, "figlio-di", geronimus)
    f, = trovate()
    assert (f.rule, f.target, f.severity) == ("genitori_in_eccesso", f"entita-{iohannes.pk}", "")
    assert "omonimi" in f.message and not f.evidence["forse_stesso_genitore"]
    base.relazione(iohannes, "figlio-di", base.persona("Pagani de Terlitio"))
    f, = trovate()
    assert f.severity == "media" and f.evidence["forse_stesso_genitore"]


@pytest.mark.parametrize("prova", ["sposi", "ruoli"])
def test_padre_e_madre_non_sono_un_anomalia(base, prova):
    figlio, padre, madre = (base.persona(x) for x in ("Rogerius", "Guillelmus", "Margarita"))
    base.relazione(figlio, "figlio-di", padre)
    base.relazione(figlio, "figlio-di", madre)
    assert len(trovate("genitori_in_eccesso")) == 1
    if prova == "sposi":
        base.relazione(madre, "coniuge-di", padre)
    else:
        base.esterna(figlio, "padre", padre, DatoEsterno.Stato.PROPOSTA)
        base.esterna(figlio, "madre", madre, DatoEsterno.Stato.PROPOSTA)
    assert trovate() == []


@pytest.mark.req("REQ-ARR-19")
def test_eta_incompatibili_e_date_impossibili(base):
    figlio, padre = base.persona("Henricus"), base.persona("Fridericus")
    base.vita(figlio, 1211, 1242)
    base.vita(padre, 1194, 1250)
    f1 = base.relazione(figlio, "figlio-di", padre)
    base.relazione(figlio, "figlio-di", padre)
    assert trovate() == []
    DatoEsterno.objects.filter(entita=padre, tipo="nascita").update(anno_da=1205, anno_a=1205)
    f, = trovate()                                                        # una volta sola, anche con due passi
    assert (f.rule, f.target) == ("eta_incompatibili", f"fattoide-{f1.pk}") and "1211" in f.message
    # se le date del padre non stanno insieme si segnalano quelle, e non provano nulla sul figlio
    DatoEsterno.objects.filter(entita=padre, tipo="nascita").update(anno_da=1300, anno_a=1300)
    f, = trovate()
    assert (f.rule, f.target) == ("date_di_vita_impossibili", f"entita-{padre.pk}")
    DatoEsterno.objects.filter(entita=padre, tipo="nascita").update(stato=DatoEsterno.Stato.RIFIUTATO)
    assert trovate() == []


def test_relazione_con_una_scheda_del_tipo_sbagliato(base):
    a, b = base.persona("Thomas"), base.persona("Acerre")
    gruppo = Entity.objects.create(kind="group", label="Saraceni")
    base.relazione(a, "figlio-di", b)
    base.relazione(a, "figlio-di", gruppo)
    base.relazione(a, "signore-di", base.luogo("Aversa", 40.97, 14.2))
    assert trovate("relazione_tra_tipi_sbagliati") == []
    Entity.objects.filter(pk=b.pk).update(kind="place")                   # la scheda cambia tipo
    f, = trovate("relazione_tra_tipi_sbagliati")
    assert "ci vuole una persona" in f.message and "registrata come luogo" in f.message


def test_luoghi_fuori_posto(base):
    roma, ostia, tivoli = (base.luogo(*x) for x in (("Roma", 41.89, 12.48), ("Ostia", 41.76, 12.29), ("Tivoli", 41.96, 12.8)))
    basilio = base.luogo("San Basilio (chiesa)", 47.56, 7.59)
    base.luogo("Palermo", 38.12, 13.36)
    galca = base.luogo("Galca (Halqa) di Palermo", 46.5, 2.9)
    base.cita(0, roma, basilio)
    base.cita(1, ostia, basilio)
    assert [f.target for f in trovate()] == [f"entita-{galca.pk}"]        # due vicini non bastano a dire la zona
    base.cita(1, tivoli)
    per_nome, per_zona = sorted(trovate(), key=lambda f: "stessi passi" in f.message)
    assert "«Palermo», che il suo nome indica" in per_nome.message
    assert per_zona.target == f"entita-{basilio.pk}" and 700 < per_zona.evidence["distanza_km"] < 760
    base.cita(0, base.luogo("Napoli", 40.85, 14.27))                      # vicini sparsi: il luogo può essere lontano
    assert len(trovate()) == 1


def test_le_anomalie_entrano_in_revisione_con_la_politica(base):
    a, b, c = (base.persona(x) for x in ("Rogerius", "Tancredus", "Guillelmus"))
    for x, y in ((a, b), (b, c), (c, a), (a, c)):
        base.relazione(x, "figlio-di", y)
    validate_portal()
    regole = set(Anomaly.objects.filter(rule__in=load_policy()["rules"]).values_list("rule", flat=True))
    assert {"parentela_circolare", "genitori_in_eccesso"} <= regole
    Factoid.objects.filter(subject=a, obj=c).delete()
    validate_portal()
    x = Anomaly.objects.get(rule="genealogia_in_cerchio")
    assert (x.severity, x.decision) == ("alta", "rinviare")
    assert oggetto(x)["tipo"] == "nessuno" and scelte(x) == ["accettare"]  # tre schede: si guarda, poi si decide una per una
    assert not Anomaly.objects.get(rule="parentela_circolare").active


def test_ogni_regola_ha_la_sua_politica():
    regole = load_policy()["rules"]
    for r in ("relazione_con_se_stessa", "relazione_tra_tipi_sbagliati", "parentela_circolare", "genealogia_in_cerchio",
              "relazioni_incompatibili", "genitori_in_eccesso", "eta_incompatibili", "date_di_vita_impossibili", "luogo_fuori_posto"):
        assert r in regole, r
