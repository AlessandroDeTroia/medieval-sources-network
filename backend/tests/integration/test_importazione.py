"""Importazione: archivio delle fonti, entità, soglie, deroghe e regole di mappatura."""
import hashlib
from pathlib import Path

import pytest
from django.core.exceptions import ValidationError

from apps.prosopography.models import Entity, ExternalId
from apps.quality.models import Anomaly, MappingRule, Threshold, ThresholdProfile
from apps.sources.models import Corpus, Document, Segment, Source, SourceVersion
from apps.sources.services import current_thresholds, import_version


@pytest.mark.req("REQ-CON-01", "REQ-CON-04")
def test_originale_conservato_intatto_con_la_sua_impronta(versione, fixture_path):
    sha = hashlib.sha256(fixture_path.read_bytes()).hexdigest()
    stored = versione.stored_path
    assert not Path(versione.file_path).is_absolute()               # la base di dati si sposta tra installazioni
    assert stored.name == f"{sha}.xml" and versione.meta["sha256"] == sha        # originale: impronta del file
    from rfm.connectors.textor import TextorConnector
    assert versione.sha256 == TextorConnector.content_fingerprint(fixture_path)  # versione: impronta del contenuto
    assert stored.read_bytes() == fixture_path.read_bytes()
    assert versione.meta["sha256"] == sha


@pytest.mark.req("REQ-CON-05")
def test_profilo_di_copertura_salvato_con_la_versione(versione):
    elementi = {r["elemento"] for r in versione.diagnosis}
    assert {"Segmentazione", "Persone", "Luoghi"} <= elementi


@pytest.mark.req("REQ-CON-04")
def test_documenti_e_segmenti_puntano_alle_sezioni_della_fonte(versione):
    assert list(versione.documents.values_list("xml_id", flat=True).order_by("pk")) == ["book 1", "book 2"]
    assert Segment.objects.filter(document__version=versione).count() >= 4


@pytest.mark.req("REQ-VAL-D2", "REQ-VAL-D3", "REQ-VAL-D6")
def test_anomalie_salvate_con_decisione_predefinita_non_rivista(versione):
    qs = Anomaly.objects.filter(version=versione)
    assert qs.exists()
    assert set(qs.values_list("decision_status", flat=True)) == {"automatica, non rivista"}
    assert set(qs.values_list("decision", flat=True)) <= set(Anomaly.Decision.values)


@pytest.mark.req("REQ-MOD-07")
def test_la_fonte_appartiene_ai_suoi_corpora(versione, corpus_mezzogiorno):
    assert list(versione.source.corpora.all()) == [corpus_mezzogiorno]


@pytest.mark.req("REQ-QUA-02")
def test_soglia_di_sistema_modificata_cambia_l_esito(fonte, fixture_path):
    profilo = ThresholdProfile.objects.create(name="esplorazione", is_default=True)
    # nessuna soglia sotto attenzione: tutto 0, tranne quelle massime messe alte
    for t in current_thresholds():
        if t.get("informative") or "attention" not in t:
            continue
        low = t["direction"] == "min"
        Threshold.objects.create(profile=profilo, indicator=t["code"], attention=0 if low else 1e9,
                                 critical=0 if low else 1e9)
    v = import_version(fonte, fixture_path)
    assert v.outcome == SourceVersion.Outcome.ACCETTATO


@pytest.mark.req("REQ-QUA-04")
def test_deroga_vale_solo_per_il_suo_corpus(corpus_mezzogiorno):
    profilo = ThresholdProfile.objects.create(name="esplorazione", is_default=True)
    altro = Corpus.objects.create(slug="comuni", name="Comuni")
    Threshold.objects.create(profile=profilo, indicator="persone_identificate", corpus=corpus_mezzogiorno,
                             attention=0.1, critical=0.05, reason="Le cronache identificano meno persone")
    by_code = lambda rows: {t["code"]: t for t in rows}
    assert by_code(current_thresholds([corpus_mezzogiorno.pk]))["persone_identificate"]["attention"] == 0.1
    assert by_code(current_thresholds([altro.pk]))["persone_identificate"]["attention"] == 0.7   # valore di sistema


@pytest.mark.req("REQ-QUA-04")
def test_deroga_senza_motivazione_rifiutata(corpus_mezzogiorno):
    profilo = ThresholdProfile.objects.create(name="esplorazione")
    t = Threshold(profile=profilo, indicator="x", corpus=corpus_mezzogiorno, attention=0.1)
    with pytest.raises(ValidationError, match="motivazione"):
        t.full_clean()
    Threshold(profile=profilo, indicator="x", attention=0.1).full_clean()     # soglia di sistema: nessun obbligo


@pytest.mark.req("REQ-VAL-41", "REQ-VAL-31")
def test_regola_di_mappatura_riconduce_una_voce_a_un_entita_esistente(fonte, fixture_path):
    esistente = Entity.objects.create(kind="person", label="Gervasio de Matino, giustiziere")
    MappingRule.objects.create(connector="textor", source_key="cronaca-prova#persona-3", entity=esistente)
    import_version(fonte, fixture_path)
    assert not Entity.objects.filter(label="Gervasio de Matino").exists()
    assert esistente.mentions.count() == 1


@pytest.mark.req("REQ-VAL-13", "REQ-VAL-31")
def test_identificativo_condiviso_ignorato_le_persone_restano_distinte(db, tmp_path, fixture_path, corpus_mezzogiorno):
    xml = fixture_path.read_text(encoding="utf-8").replace(
        "Rinaldo di Ostia vd. Alessandro IV papa</persName>", "Rinaldo di Ostia</persName>")
    file = tmp_path / "variante.xml"
    file.write_text(xml, encoding="utf-8")
    fonte = Source.objects.create(slug="variante", title="Variante", portal="Textor", connector="textor",
                                  kind=Source.Kind.NARRATIVA)
    import_version(fonte, file)
    rinaldo = Entity.objects.get(label="Rinaldo di Ostia")
    alessandro = Entity.objects.get(label="Alessandro IV papa")
    assert rinaldo.merged_into is None and rinaldo != alessandro
    assert ExternalId.objects.get(entity=rinaldo, scheme="wikidata").ignored is True
    assert Anomaly.objects.get(rule="identificativo_condiviso_persone").decision == "rinviare"


def test_rappresentazioni_testuali(versione):
    assert str(versione.source) and str(Corpus.objects.first())
    assert str(Document.objects.first()).endswith("book 1")
    assert str(Entity.objects.first())


@pytest.mark.req("REQ-CON-01")
def test_esportazione_rigenerata_non_crea_una_versione_nuova(fonte, fixture_path, tmp_path):
    prima = import_version(fonte, fixture_path)
    assert prima.label == "stato del 2026-12-01"
    testo = fixture_path.read_text(encoding="utf-8")
    rigenerato = tmp_path / "rigenerato.xml"
    rigenerato.write_text(testo.replace("il 2026-12-01", "il 2026-12-02"), encoding="utf-8")
    assert import_version(fonte, rigenerato) == prima
    aggiornato = tmp_path / "aggiornato.xml"
    aggiornato.write_text(testo.replace("il 2026-12-01", "il 2026-12-03").replace("Manfredi di Svevia", "Manfredi re", 1),
                          encoding="utf-8")
    nuova = import_version(fonte, aggiornato)
    assert nuova != prima and nuova.label == "stato del 2026-12-03"
    assert SourceVersion.objects.filter(source=fonte).count() == 2


@pytest.mark.req("REQ-NF-09", "REQ-NF-03")
def test_migrazione_rende_relativi_i_percorsi_degli_originali(fonte):
    import importlib
    from django.apps import apps as registry
    v = SourceVersion.objects.create(source=fonte, sha256="c" * 64, file_path="/home/x/data/sources/cronaca/abc.xml")
    rel = SourceVersion.objects.create(source=fonte, sha256="d" * 64, file_path="cronaca/def.zip")
    importlib.import_module("apps.sources.migrations.0003_percorsi_relativi").relativi(registry, None)
    v.refresh_from_db(); rel.refresh_from_db()
    assert (v.file_path, rel.file_path) == ("cronaca/abc.xml", "cronaca/def.zip")
    from django.conf import settings
    assert v.stored_path == Path(settings.SOURCE_STORE) / "cronaca" / "abc.xml"


@pytest.mark.req("REQ-CON-02", "REQ-ARR-15")
def test_importazione_di_una_raccolta_textor(db):
    from apps.factoids.models import Mention
    from apps.sources.models import Source
    from apps.sources.services import import_version
    fonte = Source.objects.create(slug="raccolta", title="Raccolta", portal="Textor", connector="textor",
                                  kind="epistolare")
    from ..conftest import FIXTURES
    v = import_version(fonte, FIXTURES / "textor_raccolta.xml")
    ep7 = v.documents.get(xml_id="ep7")
    assert ep7.title == "II, 7" and ep7.date_not_before is None and str(ep7.date_not_after) == "1247-04-26"
    assert ep7.date_cert == "medium" and ep7.doc_type == "epistola"
    assert v.documents.count() == 3
    gruppi = Mention.objects.filter(segment__document__version=v, entity__kind="group")
    assert [m.surface for m in gruppi] == ["Saracenos"]
