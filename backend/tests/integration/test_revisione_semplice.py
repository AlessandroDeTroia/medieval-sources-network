"""Revisione ripensata: cancello delle versioni (REQ-VAL-G8), decisioni con effetto (REQ-VAL-G9), elenco delle
edizioni con le attive per prime (REQ-UI-34).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
from datetime import date

import pytest

from apps.factoids.models import Factoid, ReviewStatus
from apps.notifications.models import Notifica
from apps.prosopography.models import Entity
from apps.quality import effetti
from apps.quality.models import Anomaly
from apps.sources import versioni
from apps.sources.models import Document, GruppoFonti, Source, SourceVersion
from apps.sources.services import import_version

O = SourceVersion.Outcome


def _esito(v, esito):
    SourceVersion.objects.filter(pk=v.pk).update(outcome=esito)
    v.refresh_from_db()
    return v


def _importa(fonte, fixture_path, tmp_path, n):
    """Una versione nuova della fonte: testo cambiato di poco, perché l'importazione non riusi quella già letta."""
    if n == 1:
        return import_version(fonte, fixture_path)
    copia = tmp_path / f"versione-{fonte.slug}-{n}.xml"
    copia.write_text(fixture_path.read_text(encoding="utf-8").replace("consilium dederunt", f"consilium dederunt {'i' * n}"),
                     encoding="utf-8")
    return import_version(fonte, copia)


def _anomalia(version, target, rule="prova", severity="media", **kw):
    return Anomaly.objects.create(version=version, code=f"A{Anomaly.objects.count() + 1}", level="edizione", rule=rule,
                                  severity=severity, target=target, message="da guardare", decision="accettare", **kw)


# ------------------------------------------------------------------ cancello delle versioni
@pytest.mark.req("REQ-VAL-G8")
def test_la_versione_trattenuta_non_sostituisce_quella_ammessa(fonte, fixture_path, tmp_path, amministratore):
    v1 = _esito(_importa(fonte, fixture_path, tmp_path, 1), O.ACCETTATO)
    v2 = _esito(_importa(fonte, fixture_path, tmp_path, 2), O.QUARANTENA)
    assert versioni.in_uso(fonte) == v1 and versioni.trattenute(fonte) == [v2]
    assert [v.pk for v in versioni.versioni_in_uso([fonte])] == [v1.pk]
    _esito(v2, O.RISERVA)                                   # ammessa con riserva: ora vale lei
    assert versioni.in_uso(fonte) == v2 and versioni.trattenute(fonte) == []
    _esito(v2, O.RIFIUTATO)                                 # rifiutata: torna la precedente, non entra mai
    assert versioni.in_uso(fonte) == v1


@pytest.mark.req("REQ-VAL-G8")
def test_prima_versione_entra_comunque_e_la_fissata_vince(fonte, fixture_path, tmp_path):
    v1 = _esito(_importa(fonte, fixture_path, tmp_path, 1), O.QUARANTENA)
    assert versioni.in_uso(fonte) == v1                    # nessuna ammessa: la più recente non rifiutata
    _esito(v1, O.RIFIUTATO)
    assert versioni.in_uso(fonte) is None
    v2 = _esito(_importa(fonte, fixture_path, tmp_path, 2), O.ACCETTATO)
    v3 = _esito(_importa(fonte, fixture_path, tmp_path, 3), O.ACCETTATO)
    fonte.versione_in_uso = v2
    fonte.save()
    assert versioni.in_uso(fonte) == v2 and versioni.automatica(fonte) == v3


@pytest.mark.req("REQ-VAL-G8")
def test_avviso_agli_amministratori_per_la_versione_trattenuta(fonte, fixture_path, tmp_path, amministratore):
    from apps.sources.services import _avvisa_se_trattenuta
    v1 = _esito(_importa(fonte, fixture_path, tmp_path, 1), O.ACCETTATO)
    v2 = _esito(_importa(fonte, fixture_path, tmp_path, 2), O.QUARANTENA)
    Notifica.objects.all().delete()
    _avvisa_se_trattenuta(v2)
    n = Notifica.objects.get(titolo__contains="trattenuta")
    assert n.collegamento == f"/revisione?versione={v2.pk}" and "Cronaca di prova" in n.titolo
    _avvisa_se_trattenuta(v1)                              # quella in uso non si segnala
    assert Notifica.objects.filter(titolo__contains="trattenuta").count() == 1


# ------------------------------------------------------------------ decisioni con effetto
@pytest.mark.req("REQ-VAL-G9")
def test_escludi_e_va_bene_su_una_scheda(versione, client_amministratore):
    e = Entity.objects.filter(mentions__segment__document__version=versione).distinct().first()
    a = _anomalia(versione, f"entita-{e.pk}")
    dati = client_amministratore.get(f"/api/anomalie/{a.pk}/").json()
    assert dati["oggetto"] == {"tipo": "scheda", "ids": [e.pk]}
    assert [x["decisione"] for x in dati["scelte"]] == ["accettare", "rinviare", "rifiutare"]
    assert all(x["effetto"] for x in dati["scelte"])
    r = client_amministratore.post(f"/api/anomalie/{a.pk}/decide/", {"decision": "rifiutare", "reason": "omonimo"})
    assert r.status_code == 200 and r.json()["effetto"]["cambiati"] == 1
    e.refresh_from_db()
    assert e.attrs["escluso_dalle_reti"] is True and e.attrs["esclusa_da_anomalia"] == a.pk
    client_amministratore.post(f"/api/anomalie/{a.pk}/decide/", {"decision": "accettare", "reason": "ripensato"})
    e.refresh_from_db()
    assert "escluso_dalle_reti" not in e.attrs                              # l'effetto si annulla


@pytest.mark.req("REQ-VAL-G9")
def test_escludi_la_data_di_un_documento_e_rimetterla(versione, amministratore):
    d = Document.objects.filter(version=versione).first()
    d.date_not_before, d.date_not_after, d.date_cert = date(1266, 1, 1), date(1266, 12, 31), "alta"
    d.save()
    a = _anomalia(versione, d.xml_id, rule="data_fuori_periodo")
    assert effetti.oggetto(a) == {"tipo": "documento", "ids": [d.pk]}
    effetti.decidi(a, "rifiutare", "data sbagliata", amministratore)
    d.refresh_from_db()
    assert d.date_not_before is None and d.attrs["date_originali"] == ["1266-01-01", "1266-12-31"]
    effetti.decidi(a, "accettare", "era giusta", amministratore)
    d.refresh_from_db()
    assert (d.date_not_before, d.date_not_after, d.date_cert) == (date(1266, 1, 1), date(1266, 12, 31), "alta")
    assert a.decided_by == amministratore and a.decision_status == Anomaly.DecisionStatus.REVIEWED


@pytest.mark.req("REQ-VAL-G9")
def test_escludi_un_affermazione_e_osservazioni_senza_oggetto(versione, amministratore):
    f = Factoid.objects.filter(segment__document__version=versione).first()
    if f is None:
        from apps.sources.models import Segment
        seg = Segment.objects.filter(document__version=versione).first()
        e = Entity.objects.filter(mentions__segment__document__version=versione).first()
        f = Factoid.objects.create(kind=Factoid.Kind.values[0], segment=seg, subject=e,
                                   provenance=Factoid._meta.get_field("provenance").choices[0][0])
    prima = f.status
    a = _anomalia(versione, f"fattoide-{f.pk}")
    effetti.decidi(a, "rifiutare", "non regge", amministratore)
    f.refresh_from_db()
    assert f.status == ReviewStatus.REJECTED
    effetti.decidi(a, "accettare", "regge", amministratore)
    f.refresh_from_db()
    assert f.status == prima
    nulla = _anomalia(versione, "schema:tei_all")
    assert effetti.scelte(nulla) == ["accettare"]
    with pytest.raises(ValueError):
        effetti.applica(nulla, "rifiutare", "x")


@pytest.mark.req("REQ-VAL-G9")
def test_le_decisioni_passano_alla_versione_successiva(fonte, fixture_path, tmp_path, amministratore):
    v1 = _importa(fonte, fixture_path, tmp_path, 1)
    e = Entity.objects.filter(mentions__segment__document__version=v1).distinct().first()
    a1 = _anomalia(v1, f"entita-{e.pk}", key="prova:entita")
    effetti.decidi(a1, "rifiutare", "omonimo", amministratore)
    v2 = _importa(fonte, fixture_path, tmp_path, 2)
    a2 = Anomaly.objects.filter(version=v2, key="prova:entita").first() or _anomalia(v2, f"entita-{e.pk}", key="prova:entita")
    if a2.decision_status == Anomaly.DecisionStatus.AUTO:
        assert effetti.eredita(v2) >= 1
        a2.refresh_from_db()
    assert a2.decision == "rifiutare" and a2.decision_status == Anomaly.DecisionStatus.REVIEWED
    assert "dalla versione" in a2.reason
    assert effetti.eredita(None) == 0


@pytest.mark.req("REQ-VAL-G9")
def test_in_blocco_salta_quelle_che_non_si_possono_escludere(versione, client_amministratore):
    Anomaly.objects.filter(version=versione).delete()
    e = Entity.objects.filter(mentions__segment__document__version=versione).distinct().first()
    _anomalia(versione, f"entita-{e.pk}")
    _anomalia(versione, "schema:tei_all")
    r = client_amministratore.post("/api/anomalie/decidi-in-blocco/", {"version": versione.pk, "decision": "rifiutare",
                                                                       "reason": "fuori"})
    assert r.json() == {"decise": 1, "saltate": 1, "edizioni": 1}


# ------------------------------------------------------------------ elenco delle edizioni
@pytest.fixture
def molte(fonte, fixture_path, tmp_path, corpus_mezzogiorno):
    """Una fonte con versione in uso e una trattenuta, una scollegata, una in un gruppo con una segnalazione."""
    v1 = _esito(_importa(fonte, fixture_path, tmp_path, 1), O.ACCETTATO)
    v2 = _esito(_importa(fonte, fixture_path, tmp_path, 2), O.QUARANTENA)
    spenta = Source.objects.create(slug="spenta", title="Annali spenti", portal="Textor", connector="textor",
                                   kind=Source.Kind.NARRATIVA, attiva=False)
    vs = _esito(import_version(spenta, fixture_path), O.ACCETTATO)
    g = GruppoFonti.objects.create(nome="Registri")
    reg = Source.objects.create(slug="registri-iv", title="Registri IV", portal="Mezzogiorno medievale",
                                connector="textor", kind=Source.Kind.DOCUMENTARIA, gruppo=g)
    vr = _esito(import_version(reg, fixture_path), O.ACCETTATO)
    return v1, v2, vs, vr, g


@pytest.mark.req("REQ-UI-34")
def test_elenco_per_anomalie_da_rivedere_le_attive_per_prime(molte, anonimo, studioso):
    v1, v2, vs, vr, g = molte
    Anomaly.objects.filter(version=v1).update(decision_status=Anomaly.DecisionStatus.REVIEWED)
    a = _anomalia(vr, "schema:x")
    a.segnalazioni.create(autore=studioso, decision="accettare", reason="va bene")
    r = anonimo.get("/api/versioni/revisione/").json()
    ids = [e["id"] for e in r["results"]]
    quante = [e["anomalie"]["da_rivedere"] for e in r["results"]]
    assert quante == sorted(quante, reverse=True) and quante[0] > quante[-1] == 0    # prima chi ne ha di più
    assert set(ids) == {v1.pk, v2.pk, vr.pk}                            # niente scollegate né precedenti
    assert ids[-1] == v1.pk                                             # tutte riviste: in fondo
    per_id = {e["id"]: e for e in r["results"]}
    assert per_id[v2.pk]["stato"] == "trattenuta" and per_id[v2.pk]["in_uso"]["id"] == v1.pk
    assert per_id[v1.pk]["stato"] == "in uso" and per_id[v1.pk]["in_uso"] is None
    assert r["riepilogo"]["attive"] == 3 and r["riepilogo"]["trattenute"] == 1 and r["riepilogo"]["tutte"] == 4
    assert r["riepilogo"]["segnalate"] == 1
    assert r["gruppi"] == [{"id": g.pk, "nome": "Registri", "edizioni": 1, "da_rivedere": per_id[vr.pk]["anomalie"]["da_rivedere"],
                            "segnalate": 1, "trattenute": 0}]
    tutte = {e["id"]: e["stato"] for e in anonimo.get("/api/versioni/revisione/", {"stato": "tutte"}).json()["results"]}
    assert tutte[vs.pk] == "scollegata" and list(tutte)[-1] == vs.pk


@pytest.mark.req("REQ-UI-34")
def test_elenco_filtri_ricerca_gruppo_e_pagine(molte, anonimo, monkeypatch):
    v1, v2, vs, vr, g = molte
    trattenute = anonimo.get("/api/versioni/revisione/", {"stato": "trattenute"}).json()
    assert [e["id"] for e in trattenute["results"]] == [v2.pk]
    assert [e["id"] for e in anonimo.get("/api/versioni/revisione/", {"q": "registri"}).json()["results"]] == [vr.pk]
    assert [e["id"] for e in anonimo.get("/api/versioni/revisione/", {"q": "mezzogiorno"}).json()["results"]] == [vr.pk]
    assert [e["id"] for e in anonimo.get("/api/versioni/revisione/", {"gruppo": g.pk}).json()["results"]] == [vr.pk]
    assert anonimo.get("/api/versioni/revisione/", {"stato": "boh"}).status_code == 400
    _esito(v2, O.RIFIUTATO)
    stati = {e["id"]: e["stato"] for e in anonimo.get("/api/versioni/revisione/", {"stato": "tutte"}).json()["results"]}
    assert stati[v2.pk] == "rifiutata"
    from config.api import SourceVersionViewSet
    monkeypatch.setattr(SourceVersionViewSet, "REVISIONE_PAGINA", 1)
    p2 = anonimo.get("/api/versioni/revisione/", {"pagina": 2}).json()
    assert p2["pagina"] == 2 and p2["pagine"] == p2["count"] == 2 and len(p2["results"]) == 1
    assert anonimo.get("/api/versioni/revisione/", {"pagina": "x"}).json()["pagina"] == 1
    oltre = anonimo.get("/api/versioni/revisione/", {"pagina": 9}).json()
    assert oltre["pagina"] == 2 and oltre["results"] == p2["results"]           # oltre l'ultima: l'ultima


@pytest.mark.req("REQ-UI-34")
def test_una_edizione_dall_indirizzo_e_anomalie_solo_in_uso(molte, anonimo):
    v1, v2, vs, vr, g = molte
    e = anonimo.get(f"/api/versioni/{v2.pk}/revisione/").json()
    assert e["stato"] == "trattenuta" and e["in_uso"]["id"] == v1.pk and e["fissata"] is False
    assert anonimo.get(f"/api/versioni/{v1.pk}/revisione/").json()["stato"] == "in uso"
    assert anonimo.get(f"/api/versioni/{vs.pk}/revisione/").json()["stato"] == "scollegata"
    x = _anomalia(vs, "schema:spenta")
    y = _anomalia(v1, "schema:usata")
    cerca = lambda **p: {a["id"] for a in anonimo.get("/api/anomalie/", {"rule": "prova", **p}).json()["results"]}
    assert cerca() == {x.pk, y.pk}
    assert cerca(in_uso="true") == {y.pk}                       # la fonte scollegata non c'è
    assert cerca(q="usata") == {y.pk}


@pytest.mark.req("REQ-UI-34", "REQ-VAL-G8")
def test_ammettere_la_trattenuta_la_mette_in_uso(molte, client_amministratore):
    v1, v2, *_ = molte
    r = client_amministratore.post(f"/api/versioni/{v2.pk}/esito/", {"esito": "accettato", "motivazione": "controllata"})
    assert r.status_code == 200
    e = client_amministratore.get(f"/api/versioni/{v2.pk}/revisione/").json()
    assert e["stato"] == "in uso"
    assert client_amministratore.get(f"/api/versioni/{v1.pk}/revisione/").json()["stato"] == "precedente"
