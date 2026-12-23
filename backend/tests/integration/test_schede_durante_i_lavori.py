"""Schede veloci anche mentre si importa o si rilegge (REQ-NF-20): conti per versione e elenco preparato da chi scrive.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from pathlib import Path

import pytest
from django.core.cache import cache
from django.core.management import call_command
from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from apps.factoids.models import Mention
from apps.networks import cache as c
from apps.prosopography import schede
from apps.prosopography.models import Entity
from apps.sources.models import Source
from apps.sources.services import import_version

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
pytestmark = pytest.mark.req("REQ-NF-20")


def _fonte(slug: str) -> Source:
    return Source.objects.create(slug=slug, title=f"Cronaca {slug}", connector="textor", kind=Source.Kind.NARRATIVA)


@pytest.fixture(autouse=True)
def _cache_vuota():
    cache.clear()
    yield
    cache.clear()
    c._locale.__dict__.clear()


@pytest.fixture
def due(db):
    return [import_version(_fonte(s), FIXTURES / "textor_relazioni.xml") for s in ("prima", "seconda")]


@pytest.fixture
def lavoro(monkeypatch):
    """Le scritture come se venissero da un lavoro in coda, ciascuna già confermata."""
    monkeypatch.setattr(c, "_in_un_lavoro", lambda: True)
    monkeypatch.setattr(c, "_in_transazione", lambda: False)


def _su_menzioni(q) -> list[str]:
    return [x["sql"] for x in q.captured_queries if 'FROM "factoids_mention"' in x["sql"]]


def test_una_scheda_cambiata_non_fa_ricontare_le_menzioni(due):
    versioni = schede.id_versioni_in_uso()
    prima = schede.indice(versioni)
    e = Entity.objects.filter(label="Gervasio de Matino").first()
    e.label = "Zeta"
    e.save()
    with CaptureQueriesContext(connection) as q:
        dopo = schede.indice(versioni)
        schede.riassunti([e.pk], versioni)
    assert not _su_menzioni(q)
    assert dopo["menzioni"] == prima["menzioni"] and dopo["righe"] != prima["righe"]      # il nome nuovo c'è


def test_una_menzione_cambiata_fa_ricontare_solo_la_sua_versione(due):
    versioni = schede.id_versioni_in_uso()
    prima = schede.menzioni_per_scheda(versioni)
    m = Mention.objects.filter(segment__document__version=due[0]).first()
    chiavi = schede._chiavi_dei_conti(versioni)
    Mention.objects.create(segment=m.segment, entity=m.entity, start=0, end=1, surface="x")
    nuove = schede._chiavi_dei_conti(versioni)
    assert nuove[due[0].pk] != chiavi[due[0].pk] and nuove[due[1].pk] == chiavi[due[1].pk]
    assert schede.menzioni_per_scheda(versioni)[m.entity_id] == prima[m.entity_id] + 1
    m.delete()
    assert schede.menzioni_per_scheda(versioni)[m.entity_id] == prima[m.entity_id]


def test_un_documento_eliminato_toglie_le_sue_menzioni(due):
    versioni = schede.id_versioni_in_uso()
    assert schede.menzioni_per_scheda(versioni)
    chiavi = schede._chiavi_dei_conti(versioni)
    due[0].documents.all().delete()
    assert schede._chiavi_dei_conti(versioni)[due[1].pk] == chiavi[due[1].pk]
    attese = Mention.objects.filter(segment__document__version_id__in=versioni).count()
    assert sum(schede.menzioni_per_scheda(versioni).values()) == attese
    Mention.objects.all().delete()                                    # in blocco: si ricontano tutte
    assert schede.menzioni_per_scheda(versioni) == {}


def test_i_riassunti_contano_varianti_fonti_e_anni(due):
    a, b = (Mention.objects.filter(segment__document__version=v).first().entity for v in due)
    d = Mention.objects.filter(entity=b, segment__document__version=due[1]).first().segment.document
    d.date_not_before, d.date_not_after = "1201-01-01", "1203-12-31"
    d.save()
    b.merged_into = a
    b.save()
    versioni = schede.id_versioni_in_uso()
    r = schede.riassunti([a.pk], versioni)[a.pk]
    sue = Mention.objects.filter(entity__in=[a, b], segment__document__version_id__in=versioni)
    assert {f["id"]: f["n"] for f in r["fonti"]} == {
        v.source_id: sue.filter(segment__document__version=v).count() for v in due}
    assert sum(f["n"] for f in r["fonti"]) == schede.menzioni_per_scheda(versioni)[a.pk] == sue.count()
    assert r["anni"]["da"] <= 1201 and r["anni"]["a"] >= 1203


def test_la_ricerca_trova_nomi_e_forme_senza_interrogare_di_nuovo(due):
    e = Entity.objects.filter(label="Gervasio de Matino").first()
    e.attrs = {**e.attrs, "forme": ["Gervàsius Miles"]}
    e.save()
    api = APIClient()
    for q in ("gervàsius", "MILES", "de matino"):
        assert e.pk in [x["id"] for x in api.get("/api/entita/", {"q": q}).json()["results"]]
    with CaptureQueriesContext(connection) as q:
        schede._con_testo("altro nome")
    assert not [x for x in q.captured_queries if "prosopography_entity" in x["sql"]]


def test_in_una_transazione_molte_scritture_contano_una_volta(due, django_capture_on_commit_callbacks):
    g = c.generazione(c.CHIAVE_SCHEDE)
    with django_capture_on_commit_callbacks(execute=True) as richiami, transaction.atomic():
        for e in Entity.objects.all():
            e.save()
    assert len(richiami) == 1 and c.generazione(c.CHIAVE_SCHEDE) == g + 2


def test_chi_scrive_e_rilegge_nella_transazione_vede_le_sue_scritture(due):
    versioni = schede.id_versioni_in_uso()
    with transaction.atomic():
        for nome in ("Primo", "Secondo"):
            e = Entity.objects.create(kind="person", label=nome)
            assert e.pk in [r[0] for r in schede.indice(versioni)["righe"]]


def test_un_lavoro_nella_transazione_non_tocca_l_elenco_degli_altri(due, monkeypatch):
    versioni = schede.id_versioni_in_uso()
    g = c.generazione(c.CHIAVE_SCHEDE)
    monkeypatch.setattr(c, "_in_un_lavoro", lambda: True)
    with transaction.atomic():
        e = Entity.objects.create(kind="person", label="Non confermata")
        assert e.pk in [r[0] for r in schede.indice(versioni)["righe"]]        # chi scrive la vede
        assert cache.get(c.CHIAVE_SCHEDE) == g                                 # per gli altri non è cambiato nulla


@pytest.mark.django_db(transaction=True)
def test_dopo_un_annullamento_non_resta_nulla(monkeypatch):
    """Ciò che un lavoro aveva scritto e annullato non si vede nella transazione dopo, che vede le proprie scritture."""
    monkeypatch.setattr(c, "_in_un_lavoro", lambda: True)

    def nomi():
        return {x[0] for x in schede.indice([])["righe"]}
    with transaction.atomic():
        annullata = Entity.objects.create(kind="person", label="Annullata")
        assert annullata.pk in nomi()
        Entity.objects.create(kind="person", label="Non riletta")
        transaction.set_rollback(True)
    with transaction.atomic():
        assert nomi() == set()
        nuova = Entity.objects.create(kind="person", label="Nuova")
        assert nomi() == {nuova.pk}
    assert nomi() == {nuova.pk}


def test_un_lavoro_prepara_l_elenco_prima_di_cambiarlo(due, lavoro):
    versioni = schede.id_versioni_in_uso()
    schede.scalda()
    e = Entity.objects.create(kind="person", label="Nuova")
    with CaptureQueriesContext(connection) as q:                               # già pronto: chi legge non calcola
        righe = schede.indice(versioni)["righe"]
        schede.faccette({"menzioni": "con"})
    assert e.pk in [r[0] for r in righe]
    assert not [x for x in q.captured_queries if "prosopography_entity" in x["sql"]]
    g = c.generazione(c.CHIAVE_SCHEDE)
    altra = Entity.objects.create(kind="person", label="Durante la pausa")
    assert c.generazione(c.CHIAVE_SCHEDE) == g                                 # si raccoglie con le prossime
    c.chiudi_sospesi()                                                         # il lavoro finisce
    assert c.generazione(c.CHIAVE_SCHEDE) == g + 1
    assert altra.pk in [r[0] for r in schede.indice(versioni)["righe"]]


def test_se_il_lavoro_si_interrompe_legge_chi_arriva(due, lavoro):
    Entity.objects.create(kind="person", label="Prima")
    altra = Entity.objects.create(kind="person", label="Seconda")
    g = c.generazione(c.CHIAVE_SCHEDE)
    cache.delete(c._RECENTE)                                                   # è passato SILENZIO
    assert c.generazione(c.CHIAVE_SCHEDE) == g + 1 == c.generazione(c.CHIAVE_SCHEDE)
    assert altra.pk in [r[0] for r in schede.indice(schede.id_versioni_in_uso())["righe"]]


def test_un_errore_nella_preparazione_non_ferma_il_lavoro(due, lavoro, monkeypatch):
    g = c.generazione(c.CHIAVE_SCHEDE)

    def rotto():
        raise RuntimeError("prova")
    monkeypatch.setattr(schede, "scalda", rotto)
    Entity.objects.create(kind="person", label="Nuova")
    assert c.generazione(c.CHIAVE_SCHEDE) == g + 1


def test_misura_schede_non_cambia_nulla(due, capsys):
    schede.scalda()
    g = c.generazione(c.CHIAVE_SCHEDE)
    call_command("misura_schede", attesa=0)
    testo = capsys.readouterr().out
    assert "versioni in uso: 2" in testo and "Da capo, a cache vuota" in testo and "elenco rifatto 0 volte" in testo
    assert "NON pronto" not in testo and c.generazione(c.CHIAVE_SCHEDE) == g
    Entity.objects.create(kind="person", label="Si scrive ancora")


def test_un_compito_della_coda_si_riconosce():
    from celery._state import _task_stack

    from apps.prosopography.tasks import pulizia_notturna_schede as compito
    assert not c._in_un_lavoro()
    _task_stack.push(compito)
    try:
        for sul_posto in (False, True):                                        # sul posto: come nel collaudo e nel web
            compito.push_request(is_eager=sul_posto)
            assert c._in_un_lavoro() is not sul_posto
            compito.pop_request()
    finally:
        _task_stack.pop()
