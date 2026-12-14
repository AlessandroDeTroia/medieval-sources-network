"""Comandi di gestione: importazione, coreferenza, calcolo delle reti, esportazione dimostrativa."""
import json

import pytest
from django.core.management import call_command

from apps.networks.models import NetworkRun, NetworkSpec
from apps.sources.models import SourceVersion

from ..conftest import FIXTURES


@pytest.mark.req("REQ-CON-01", "REQ-MOD-07")
def test_importa_fonte(db, fixture_path, capsys):
    call_command("importa_fonte", "cronaca", str(fixture_path), "--titolo", "Cronaca", "--corpus", "comuni")
    v = SourceVersion.objects.get()
    assert v.source.title == "Cronaca" and v.source.corpora.get().slug == "comuni"
    assert "esito" in capsys.readouterr().out


@pytest.mark.req("REQ-ARR-10", "REQ-RET-01", "REQ-RET-05")
def test_coreferenza_e_reti_da_riga_di_comando(versione, settings, tmp_path, capsys):
    regola = tmp_path / "regola.json"
    regola.write_text(json.dumps({"module": "t", "version": "1", "pattern": r"\b(cum)\b",
                                  "target_key": "Manfredi di Svevia", "divisions": ["book 1"],
                                  "cert": "low", "provenance": "prov-inference"}))
    settings.RFM_CONFIG_DIR = tmp_path
    call_command("applica_coreferenza", str(versione.pk), "regola.json")
    call_command("calcola_rete", "Con inferenze", str(versione.pk), "--inferenze", "--unita", "paragraph",
                 "--tipi", "person", "place")
    spec = NetworkSpec.objects.get()
    assert (spec.include_inferred, spec.unit, spec.kinds) == (True, "paragraph", ["person", "place"])
    call_command("calcola_rete", "Con inferenze", str(versione.pk))          # parametri diversi: si avvisa
    out = capsys.readouterr()
    assert "1 menzioni inferite" in out.out and "esiste già" in out.err
    assert NetworkRun.objects.count() == 2


@pytest.mark.req("REQ-ESP-05")
def test_esportazione_per_la_versione_dimostrativa(versione, settings, tmp_path):
    from apps.networks.services import compute
    compute(NetworkSpec.objects.create(name="Persone", kinds=["person"]), [versione.pk])
    settings.REST_FRAMEWORK = {**settings.REST_FRAMEWORK, "PAGE_SIZE": 2}     # più pagine da unire
    call_command("esporta_demo", str(tmp_path / "demo"))  # REQ-ESP-05, anche per Esplora
    files = {p.name for p in (tmp_path / "demo").iterdir()}
    assert {"progetto.json", "entita.json", "menzioni.json", f"testo-{versione.pk}-1.json", f"indice-{versione.pk}.json", "reti.json",
            "revisione-edizioni.json", f"statistiche-{versione.pk}.json", "esterni.json", "versioni-in-uso.json"} <= files
    entita = json.loads((tmp_path / "demo" / "entita.json").read_text())
    assert isinstance(entita, list) and len(entita) == 8
    menzioni = json.loads((tmp_path / "demo" / "menzioni.json").read_text())
    alessandro = next(e["id"] for e in entita if e["label"] == "Alessandro IV papa")
    assert len(menzioni[str(alessandro)]) == 2                    # comprese quelle di Rinaldo, ricondotto
    # Esplora precalcolata: indice delle combinazioni e un file per chiave, con lo stesso hash dell'interfaccia
    from apps.sources.management.commands.esporta_demo import canonical, fnv1a, key_of
    assert fnv1a("") == "811c9dc5" and fnv1a("a") == "e40c292c"           # vettori anche in frontend/tests/api.test.ts
    indice = json.loads((tmp_path / "demo" / "esplora-indice.json").read_text())
    chiavi = {e["k"] for e in indice}
    assert "" in chiavi and f"portale=Textor" in chiavi and f"fonti={versione.source_id}&unita=document" in chiavi
    assert any("persona=" in k and "raggio=2" in k for k in chiavi)
    assert {p.name for p in (tmp_path / "demo" / "esplora").iterdir()} == {f"{fnv1a(k)[0]}.json" for k in chiavi}
    shard = lambda k: json.loads((tmp_path / "demo" / "esplora" / f"{fnv1a(k)[0]}.json").read_text())
    assert all(fnv1a(k) in shard(k) for k in chiavi)
    tutto = shard("")[fnv1a("")]
    assert tutto["disponibili"]["edizioni"][0]["id"] == versione.source_id
    assert canonical({"tipi": "person", "unita": "sentence", "inferenze": True, "raggio": 2, "dal": 1250}) == {"dal": "1250", "inferenze": "1"}
    assert key_of({"b": "2", "a": "1"}) == "a=1&b=2"


@pytest.mark.req("REQ-ESP-05", "REQ-RET-06")
def test_demo_ambiti_con_le_stesse_edizioni_hanno_la_loro_impronta(db, tmp_path, fixture_path):
    """Portale, tipo ed edizione con le stesse edizioni si calcolano una volta, ma ognuno ha l'impronta del server."""
    from apps.networks import explore as exploration
    from apps.sources.management.commands.esporta_demo import fnv1a
    from apps.sources.models import Source
    from apps.sources.services import import_version
    fonte = Source.objects.create(slug="cronaca", title="Cronaca", portal="Textor", connector="textor", kind="narrativa")
    import_version(fonte, fixture_path)
    call_command("esporta_demo", str(tmp_path / "demo"))
    cartella = tmp_path / "demo" / "esplora"
    for chiave, query in (("portale=Textor", {"portale": "Textor"}), (f"fonti={fonte.pk}", {"fonti": str(fonte.pk)})):
        h = fnv1a(chiave)
        dati = json.loads((cartella / f"{h[0]}.json").read_text())[h]
        assert dati["sha256"] == exploration.explore(query)["sha256"]


@pytest.mark.req("REQ-NF-07")
def test_dati_di_prova_in_un_installazione_nuova(db, capsys):
    from apps.sources.models import Source
    call_command("carica_dati_di_prova")
    call_command("carica_dati_di_prova", "--senza-reti")                   # ripetibile: nessun duplicato
    assert sorted(Source.objects.values_list("slug", flat=True)) == ["prova-mezzogiorno", "prova-textor"]
    assert SourceVersion.objects.count() == 2
    assert all(v.documents.exists() or v.source.connector == "textor" for v in SourceVersion.objects.all())
    mm = SourceVersion.objects.get(source__slug="prova-mezzogiorno")
    companion = mm.stored_path.parent / f"{mm.stored_path.name}-autorita"
    assert (companion / "luoghi.xml").read_bytes() == (FIXTURES / "mezzogiorno" / "luoghi.xml").read_bytes()
    run = NetworkRun.objects.get()
    assert run.spec.name == "[prova] Persone" and run.stats["nodi"] > 0
    assert "Dati di prova caricati" in capsys.readouterr().out
