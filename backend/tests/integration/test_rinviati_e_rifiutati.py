"""Ciò che uno studioso rinvia o rifiuta resta fuori dalle reti, e rientra solo quando nessuno lo trattiene più
(REQ-VAL-D7).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
from datetime import date

import pytest

from apps.factoids.models import Factoid, Mention, ReviewStatus
from apps.factoids.relazioni import applica as applica_relazioni
from apps.networks import explore
from apps.networks.services import collect_units
from apps.prosopography.models import Entity
from apps.quality import effetti
from apps.quality.controls import Finding, revalidate_version, start_run, sync
from apps.quality.models import Anomaly, ValidationRun
from apps.sources.models import Document
from apps.sources.services import import_version, rielabora_versione

pytestmark = pytest.mark.req("REQ-VAL-D7")


def _anomalia(version, target, rule="prova", **kw):
    kw = {"decision": "accettare", "code": f"P{Anomaly.objects.count() + 1}", **kw}
    return Anomaly.objects.create(version=version, key=Anomaly.make_key(rule, target), level="edizione", rule=rule,
                                  severity="media", target=target, message="da guardare", **kw)


def _in_rete(versione, **filtri) -> set[str]:
    u = collect_units([versione.pk], ["person"], "sentence", True, filtri)
    return set(u.labels.values())


def _persona(versione):
    """Una persona che sta nella rete e a cui nessun'altra scheda è ricondotta."""
    in_rete = _in_rete(versione)
    return next(e for e in Entity.objects.filter(kind="person", merged_into=None).order_by("pk")
                if e.label in in_rete and not Entity.objects.filter(merged_into=e).exists())


# ------------------------------------------------------------------ schede
@pytest.mark.parametrize("decisione", ["rinviare", "rifiutare"])
def test_la_scheda_rinviata_o_rifiutata_esce_dalla_rete_e_rientra(versione, client_amministratore, decisione):
    e = _persona(versione)
    a = _anomalia(versione, f"entita-{e.pk}")
    r = client_amministratore.post(f"/api/anomalie/{a.pk}/decide/", {"decision": decisione, "reason": "non è chiaro"})
    assert r.status_code == 200 and r.json()["effetto"]["cambiati"] == 1
    assert e.label not in _in_rete(versione)
    trovate = client_amministratore.get("/api/anomalie/", {"decision": decisione, "decision_status": "rivista"}).json()
    assert [x["id"] for x in trovate["results"]] == [a.pk]                    # le rinviate si ritrovano
    r = client_amministratore.post(f"/api/anomalie/{a.pk}/decide/", {"decision": "accettare", "reason": "è lui"})
    assert r.json()["effetto"]["trattenuto_da"] == []
    assert e.label in _in_rete(versione)


def test_va_bene_rimette_in_rete_una_scheda_esclusa_all_importazione(versione, amministratore):
    a = Anomaly.objects.get(version=versione, rule="figura_non_storica")
    assert a.tiene_fuori and "Davide" not in _in_rete(versione)
    effetti.decidi(a, "accettare", "è un omonimo contemporaneo", amministratore)
    assert "Davide" in _in_rete(versione)
    revalidate_version(versione)                                 # il controllo notturno non cambia la scelta
    assert "Davide" in _in_rete(versione)
    rielabora_versione(versione, completa=True)                                 # e nemmeno una rielaborazione
    assert "Davide" in _in_rete(versione)


def test_con_due_anomalie_la_scheda_rientra_solo_quando_nessuna_la_trattiene(versione, amministratore):
    e = _persona(versione)
    a, b = _anomalia(versione, f"entita-{e.pk}", "una"), _anomalia(None, f"entita-{e.pk}", "due")
    effetti.decidi(a, "rifiutare", "omonimo", amministratore)
    effetti.decidi(b, "rinviare", "da vedere", amministratore)
    assert effetti.decidi(a, "accettare", "non era omonimo", amministratore)["trattenuto_da"] == [b.code]
    e.refresh_from_db()
    assert e.label not in _in_rete(versione)
    assert e.attrs["esclusa_da_anomalia"] == b.pk and "rinviata: da vedere" in e.attrs["motivo_esclusione"]
    assert effetti.decidi(b, "accettare", "visto", amministratore)["trattenuto_da"] == []
    assert e.label in _in_rete(versione)


def test_una_decisione_non_toglie_l_esclusione_di_una_proposta_accettata(versione, amministratore):
    e = _persona(versione)
    e.attrs.update(escluso_dalle_reti=True, motivo_esclusione="proposta 7: solo citato")
    e.save()
    a = _anomalia(versione, f"entita-{e.pk}")
    effetti.decidi(a, "rinviare", "da vedere", amministratore)
    effetti.decidi(a, "accettare", "visto", amministratore)
    e.refresh_from_db()
    assert e.attrs["motivo_esclusione"] == "proposta 7: solo citato" and e.label not in _in_rete(versione)


def test_esclusa_la_scheda_principale_restano_fuori_anche_le_sue_varianti(versione, amministratore):
    principale = Entity.objects.get(label="Alessandro IV papa")
    assert Entity.objects.filter(merged_into=principale, mentions__isnull=False).exists()
    assert principale.label in _in_rete(versione)
    effetti.decidi(_anomalia(versione, f"entita-{principale.pk}"), "rinviare", "da vedere", amministratore)
    assert principale.label not in _in_rete(versione)


def test_il_rinvio_passa_alla_versione_successiva(fonte, fixture_path, tmp_path, amministratore):
    v1 = import_version(fonte, fixture_path)
    a1 = Anomaly.objects.get(version=v1, rule="figura_non_storica")
    effetti.decidi(a1, "accettare", "è un omonimo", amministratore)
    e = _persona(v1)
    voce = Anomaly.objects.filter(version=v1, target__in=e.external_ids.filter(scheme="source").values("value")).first()
    if voce is None:
        voce = _anomalia(v1, e.external_ids.get(scheme="source").value, "prova")
    effetti.decidi(voce, "rinviare", "da vedere", amministratore)
    copia = tmp_path / "v2.xml"
    copia.write_text(fixture_path.read_text(encoding="utf-8").replace("consilium dederunt", "consilium dederunt ii"),
                     encoding="utf-8")
    v2 = import_version(fonte, copia)
    assert v2.pk != v1.pk
    assert "Davide" in _in_rete(v2) and e.label not in _in_rete(v2)


# ------------------------------------------------------------------ date dei documenti
def test_la_data_rientra_solo_quando_nessuna_anomalia_la_trattiene(versione, amministratore):
    d = Document.objects.filter(version=versione).first()
    d.date_not_before, d.date_not_after, d.date_cert = date(1266, 1, 1), date(1266, 12, 31), "high"
    d.save()
    periodo = {"dal": 1266, "al": 1266}
    assert _in_rete(versione, **periodo)
    a, b = _anomalia(versione, d.xml_id, "una"), _anomalia(versione, d.xml_id, "due")
    effetti.decidi(a, "rinviare", "indizione da vedere", amministratore)
    effetti.decidi(b, "rifiutare", "clausola sbagliata", amministratore)
    assert not _in_rete(versione, **periodo)
    assert effetti.decidi(a, "accettare", "torna", amministratore)["trattenuto_da"] == [b.code]
    assert not _in_rete(versione, **periodo)
    effetti.decidi(b, "accettare", "torna", amministratore)
    d.refresh_from_db()
    assert (d.date_not_before, d.date_not_after, d.date_cert) == (date(1266, 1, 1), date(1266, 12, 31), "high")
    assert _in_rete(versione, **periodo)


# ------------------------------------------------------------------ affermazioni e menzioni
@pytest.fixture
def relazione(fonte, fixture_path):
    v = import_version(fonte, fixture_path.parent / "textor_relazioni.xml")
    applica_relazioni(v)
    return Factoid.objects.filter(segment__document__version=v, kind=Factoid.Kind.RELATION, obj__kind="person").first()


def _dichiarata(f) -> bool:
    from apps.factoids.multilivello import dichiarate
    from apps.prosopography.vista import Vista
    versioni = [f.segment.document.version]
    legami, _ = dichiarate(versioni, ["person"], True, None, Vista.comune(), esterni="no")
    return any(x.prova == (f"f{f.pk}",) for x in legami)


def test_l_affermazione_rinviata_non_conta_e_resta_da_decidere(relazione, client_amministratore, amministratore):
    f = relazione
    assert _dichiarata(f)
    a, b = _anomalia(None, f"fattoide-{f.pk}", "una"), _anomalia(None, f"fattoide-{f.pk}", "due")
    prima = client_amministratore.get("/api/proposte/coda/", {"tipi": "relazione"}).json()["totale"]
    effetti.decidi(a, "rinviare", "da vedere", amministratore)
    f.refresh_from_db()
    assert f.status == ReviewStatus.DEFERRED and not _dichiarata(f)
    assert client_amministratore.get("/api/proposte/coda/", {"tipi": "relazione"}).json()["totale"] == prima
    effetti.decidi(b, "rifiutare", "non regge", amministratore)
    f.refresh_from_db()
    assert f.status == ReviewStatus.REJECTED                         # tra rinviata e rifiutata vale rifiutata
    assert effetti.decidi(b, "accettare", "regge", amministratore)["trattenuto_da"] == [a.code]
    f.refresh_from_db()
    assert f.status == ReviewStatus.DEFERRED and not _dichiarata(f)
    effetti.decidi(a, "accettare", "regge", amministratore)
    f.refresh_from_db()
    assert f.status == ReviewStatus.UNREVIEWED and _dichiarata(f)


def test_il_rifiuto_dato_nella_coda_non_si_annulla_da_un_anomalia(relazione, amministratore):
    Factoid.objects.filter(pk=relazione.pk).update(status=ReviewStatus.REJECTED)
    a = _anomalia(None, f"fattoide-{relazione.pk}")
    effetti.decidi(a, "rinviare", "da vedere", amministratore)
    effetti.decidi(a, "accettare", "visto", amministratore)
    relazione.refresh_from_db()
    assert relazione.status == ReviewStatus.REJECTED


def test_un_controllo_non_fa_scordare_come_annullare(relazione, amministratore):
    a = _anomalia(None, f"fattoide-{relazione.pk}")
    effetti.decidi(a, "rifiutare", "non regge", amministratore)
    sync(None, [Finding(rule=a.rule, level=a.level, target=a.target, message="nuovo testo", evidence={"x": 1})],
         start_run(ValidationRun.Scope.PORTAL, ValidationRun.Trigger.REQUEST))
    a.refresh_from_db()
    assert a.tiene_fuori and a.evidence == {"x": 1, "stato_precedente": ReviewStatus.UNREVIEWED}
    effetti.decidi(a, "accettare", "regge", amministratore)
    relazione.refresh_from_db()
    assert relazione.status == ReviewStatus.UNREVIEWED


def test_confermare_in_blocco_un_rinvio_mette_in_sospeso_l_affermazione(relazione, amministratore):
    a = _anomalia(None, f"fattoide-{relazione.pk}", decision="rinviare")
    altra = _anomalia(None, "schema:x", decision="rinviare")
    assert effetti.conferma(Anomaly.objects.filter(pk__in=[a.pk, altra.pk]), "confermo", amministratore) == 2
    relazione.refresh_from_db()
    assert relazione.status == ReviewStatus.DEFERRED
    assert not Anomaly.objects.filter(pk__in=[a.pk, altra.pk], decision_status=Anomaly.DecisionStatus.AUTO).exists()


def test_la_menzione_rifiutata_non_entra_nella_rete(versione):
    e = _persona(versione)
    Mention.objects.filter(entity=e).update(status=ReviewStatus.REJECTED)
    assert e.label not in _in_rete(versione)
    assert e.label not in {x["label"] for x in explore.search_persons({"q": e.label, "inferenze": "si"})}
