"""Pulizia notturna delle schede senza menzioni (REQ-AGG-11).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
from datetime import timedelta
from io import StringIO

import pytest
from django.conf import settings as impostazioni
from django.contrib.admin.models import CHANGE, LogEntry
from django.contrib.contenttypes.models import ContentType
from django.core.management import CommandError, call_command
from django.utils import timezone

from apps.factoids.models import Event, Factoid, Mention, PropostaMenzione
from apps.networks.models import NetworkSpec
from apps.notifications.models import Attivita, Notifica
from apps.prosopography import pulizia
from apps.prosopography.models import (DatoEsterno, DecisionePersonale, Entity, ExternalId, NameVariant, Proposta,
                                       SchedaEliminata)
from apps.prosopography.tasks import pulizia_notturna_schede
from apps.quality.models import Anomaly, MappingRule, Segnalazione, ValidationRun
from apps.sources.models import Document, Segment, Source
from apps.sources.services import import_version, rielabora_versione
from apps.sources.versioni import attiva, fissa
from tests.conftest import FIXTURES

pytestmark = pytest.mark.req("REQ-AGG-11")


def scheda(label="Inutile", kind="person", **kw):
    return Entity.objects.create(kind=kind, label=label, **kw)


def esistono(*schede):
    return [Entity.objects.filter(pk=e.pk).exists() for e in schede]


def test_elimina_solo_chi_non_e_citato(versione, amministratore):
    pulizia.elimina_inutili()                                            # le voci dell'indice della fonte di prova
    prima = set(Entity.objects.values_list("pk", flat=True))
    menzioni = Mention.objects.count()
    a = scheda(attrs={"note": "x"}, latitude=41.4, longitude=15.5)
    ExternalId.objects.create(entity=a, scheme="wikidata", value="Q1")
    NameVariant.objects.create(entity=a, form="Inutilis", lang="la")
    esito = pulizia_notturna_schede.delay().get()
    assert esito["eliminate"] == 1 and set(Entity.objects.values_list("pk", flat=True)) == prima
    assert Mention.objects.count() == menzioni
    r = SchedaEliminata.objects.get(scheda=a.pk)
    assert r.label == "Inutile" and r.dati["identificativi"][0]["value"] == "Q1" and r.dati["latitude"] == 41.4
    assert Notifica.objects.filter(destinatario=amministratore, titolo="Eliminata 1 scheda senza menzioni").count() == 1
    assert ValidationRun.objects.get(pk=esito["controlli"]).trigger == "pianificata"
    att = Attivita.objects.get(tipo="pulizia")
    assert att.stato == "finita" and att.esito.startswith("1 schede eliminate") and "controlli" in att.esito
    runs = ValidationRun.objects.count()
    assert pulizia_notturna_schede.delay().get()["eliminate"] == 0       # la notte dopo non c'è altro da fare
    assert ValidationRun.objects.count() == runs and Notifica.objects.count() == 1


def test_restano_quelle_di_versioni_superate_e_fonti_scollegate(fonte, fixture_path):
    v1 = import_version(fonte, FIXTURES / "textor_relazioni.xml")
    citate = set(Mention.objects.values_list("entity_id", flat=True))
    import_version(fonte, fixture_path)                                  # la nuova non cita più alcune schede
    pulizia.elimina_inutili()
    assert citate <= set(Entity.objects.values_list("pk", flat=True))
    fissa(fonte, v1, "prova")                                            # si può tornare indietro senza perdite
    assert set(Mention.objects.filter(segment__document__version=v1).values_list("entity_id", flat=True)) == citate
    attiva(fonte, False, "da ricontrollare")
    pulizia.elimina_inutili()
    assert citate <= set(Entity.objects.values_list("pk", flat=True))
    Source.objects.get(pk=fonte.pk).delete()                             # cancellata dal pannello di Django
    pulizia.elimina_inutili()
    assert not Entity.objects.filter(pk__in=citate, attrs__storia__isnull=True).exists()


def test_restano_quelle_su_cui_qualcuno_ha_lavorato(versione, amministratore, studioso):
    seg = Segment.objects.first()
    citata = Mention.objects.first().entity
    n = [scheda(f"Tenuta {i}") for i in range(17)]
    Factoid.objects.create(kind="relazione", segment=seg, subject=citata, obj=n[0], provenance="prov-edition", resp="x")
    Event.objects.create(event_type="atto", place=n[1])
    Document.objects.filter(pk=seg.document_id).update(attrs={"luogo": n[2].pk})
    Entity.objects.filter(pk=n[3].pk).update(provisional=False)
    Entity.objects.filter(pk=n[4].pk).update(attrs={"storia": [{"cambia-tipo": True}]})
    Entity.objects.filter(pk=n[5].pk).update(attrs={"escluso_dalle_reti": True, "motivo_esclusione": "non storica"})
    DecisionePersonale.objects.create(utente=studioso, entita=citata, tipo="unisci", bersaglio=n[6])
    Proposta.objects.create(autore=studioso, entita=n[7], tipo="escludi", stato="rifiutata")
    PropostaMenzione.objects.create(autore=studioso, versione=versione, documento_xml_id="x", indice_segmento=0,
                                    start=0, end=1, testo="x", entita=n[8])
    DatoEsterno.objects.create(entita=n[9], elemento="Q1", letto_il=timezone.now(), proprieta="P569", tipo="nascita")
    MappingRule.objects.create(connector="textor", source_key="k", entity=n[10])
    LogEntry.objects.create(user=amministratore, content_type=ContentType.objects.get_for_model(Entity),
                            object_id=str(n[11].pk), object_repr="x", action_flag=CHANGE)
    base = dict(level="portale", rule="duplicato", severity="media", message="x", decision="tenere entrambi")
    Anomaly.objects.create(code="D1", target="due", evidence={"entita": [n[12].pk, citata.pk]}, decision_status="rivista", **base)
    a = Anomaly.objects.create(code="D2", target=f"entita-{n[13].pk}", **base)
    Segnalazione.objects.create(anomaly=a, autore=studioso, decision="accettare")
    NetworkSpec.objects.create(name="uno", filters={"persona": n[14].pk})
    NetworkSpec.objects.create(name="molte", filters={"persona": [n[15].pk, citata.pk]})
    NetworkSpec.objects.create(name="senza", filters={})
    Anomaly.objects.create(code="D3", target=f"entita-{n[16].pk}", **base)  # automatica, non rivista: non trattiene
    pulizia.elimina_inutili()
    assert esistono(*n) == [True] * 16 + [False]


def test_un_gruppo_di_schede_unite_resta_o_si_elimina_intero(versione):
    citata = Mention.objects.first().entity
    variante = scheda("Variante", merged_into=citata)
    madre = scheda("Principale")
    altra = Mention.objects.exclude(entity=citata).first().entity
    Entity.objects.filter(pk=altra.pk).update(merged_into=madre)
    nonna = scheda("Nonna")
    Entity.objects.filter(pk=madre.pk).update(merged_into=nonna)
    sola = scheda("Sola")
    figlia = scheda("Figlia", merged_into=sola)
    pulizia.elimina_inutili()
    assert esistono(variante, madre, nonna, sola, figlia) == [True, True, True, False, False]


def test_non_si_pulisce_mentre_altri_lavori_cambiano_i_dati(db, settings):
    a = scheda()
    lavoro = Attivita.objects.create(tipo="importazione", compito="x", titolo="Importazione di prova", stato="in corso",
                                     iniziata_il=timezone.now())
    assert "Importazione di prova" in pulizia_notturna_schede.delay().get()["saltata"]
    assert esistono(a) == [True]
    assert Attivita.objects.get(tipo="pulizia").esito.startswith("Non fatta")
    with pytest.raises(CommandError, match="Importazione di prova"):
        call_command("pulisci_schede")
    settings.CLEANUP_ENABLED = False
    assert "MSN_PULIZIA_SCHEDE" in pulizia_notturna_schede.delay().get()["saltata"]
    settings.CLEANUP_ENABLED = True
    Attivita.objects.filter(pk=lavoro.pk).update(iniziata_il=timezone.now() - timedelta(hours=9))   # morto da ore
    assert pulizia_notturna_schede.delay().get()["eliminate"] == 1


def test_prova_e_ripristino_dal_terminale(db):
    madre = scheda("Madre")
    a = scheda("Da riavere", attrs={"forme": ["Riavuta"]}, merged_into=madre)
    ExternalId.objects.create(entity=a, scheme="source", value="fonte#p1")
    NameVariant.objects.create(entity=a, form="Riavuta")
    out = StringIO()
    call_command("pulisci_schede", "--prova", stdout=out)
    assert "Da riavere" in out.getvalue() and "Da eliminare: 2" in out.getvalue() and esistono(a, madre) == [True, True]
    call_command("pulisci_schede", stdout=out)
    assert "Eliminate: 2" in out.getvalue() and esistono(a, madre) == [False, False]
    nuova = scheda("Nuova")
    assert nuova.pk > a.pk                                               # un numero eliminato non passa ad altri
    call_command("pulisci_schede", "--ripristina", str(madre.pk), str(a.pk), stdout=out)
    r = Entity.objects.get(pk=a.pk)
    assert r.label == "Da riavere" and r.merged_into_id == madre.pk and r.attrs["forme"] == ["Riavuta"]
    assert r.external_ids.get().value == "fonte#p1" and r.variants.get().form == "Riavuta"
    assert not SchedaEliminata.objects.filter(scheda=a.pk).exists()
    pulizia.elimina_inutili()
    assert esistono(a, madre, nuova) == [True, True, False]              # ripristinata a mano: non si toglie più
    with pytest.raises(CommandError, match="non è tra quelle eliminate"):
        call_command("pulisci_schede", "--ripristina", "999999")
    SchedaEliminata.objects.create(scheda=a.pk, kind="person", label="x")
    with pytest.raises(CommandError, match="esiste già"):
        call_command("pulisci_schede", "--ripristina", str(a.pk))
    SchedaEliminata.objects.create(scheda=888888, kind="person", label="x",
                                   dati={"identificativi": [{"scheme": "source", "value": "fonte#p1"}]})
    with pytest.raises(CommandError, match="scheda nuova"):
        call_command("pulisci_schede", "--ripristina", "888888")


def test_la_rielaborazione_e_una_transazione_sola(versione, monkeypatch):
    """Rielaborando si tolgono e si rifanno tutte le menzioni: se si ferma a metà deve restare tutto com'era,
    altrimenti le schede sembrerebbero senza menzioni e la pulizia le toglierebbe."""
    from apps.sources import services
    prima = Mention.objects.count()

    def guasto(*a, **k):
        raise RuntimeError("guasto")
    monkeypatch.setattr(services, "_costruisci", guasto)
    with pytest.raises(RuntimeError):
        rielabora_versione(versione, completa=True)
    assert Mention.objects.count() == prima > 0


def test_ogni_notte_dopo_i_controlli():
    voce = impostazioni.CELERY_BEAT_SCHEDULE["pulizia-schede"]
    assert voce["task"] == pulizia_notturna_schede.name
    assert min(voce["schedule"].hour) > min(impostazioni.CELERY_BEAT_SCHEDULE["controlli-notturni"]["schedule"].hour)
