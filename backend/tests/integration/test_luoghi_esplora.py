"""Legami persona–luogo per tipo nella mappa di Esplora (REQ-ARR-23, REQ-UI-15, REQ-ANA-04).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest
from django.core.cache import cache
from django.utils import timezone

from apps.factoids.models import Mention, Provenance
from apps.factoids.relazioni import applica
from apps.prosopography.models import DatoEsterno, Entity
from apps.sources.services import import_version
from tests.conftest import FIXTURES


@pytest.fixture
def base(fonte):
    v = import_version(fonte, FIXTURES / "textor_relazioni.xml")
    applica(v)                                    # uffici, signorie e origine dalle formule: inferenze da rivedere
    return v


def legami(client, **q):
    r = client.get("/api/esplora/", q)
    assert r.status_code == 200, r.content
    return r.json()["legami_luoghi"]


def data_documenti(v, anno):
    from datetime import date
    v.documents.update(date_not_before=date(anno, 1, 1), date_not_after=date(anno, 12, 31))
    cache.clear()                                  # update() non passa dai segnali che svuotano la cache


def presenza(sovrano, luogo, da, stato=DatoEsterno.Stato.INFORMATIVO, elemento="RI V,1,1 n. 1"):
    return DatoEsterno.objects.create(
        entita=sovrano, archivio="regesta-imperii", elemento=elemento, letto_il=timezone.now(), proprieta="emissione",
        tipo=DatoEsterno.Tipo.PRESENZA, rapporto="luogo di emissione", oggetto=luogo, etichetta=luogo.label if luogo else "x",
        anno_da=int(da[:4]), anno_a=int(da[:4]), tempo={"da": da, "a": da, "precisione": "giorno"}, stato=stato)


@pytest.mark.req("REQ-ARR-23", "REQ-UI-15")
def test_tipi_con_significato_e_legami_dalle_formule(base, anonimo):
    n = {e.label: e.pk for e in Entity.objects.all()}
    senza = legami(anonimo)
    per = {t["codice"]: t for t in senza["tipi"]}
    assert list(per) == ["ufficio-in", "signore-di", "origine-da", "possesso-di", "presenza-in", "presenza"]
    assert all(t["significato"] for t in senza["tipi"])                       # il significato è sempre scritto
    assert "non dice che vi abitasse" in per["origine-da"]["significato"]
    assert per["presenza"]["origine"] == "esterno" and per["ufficio-in"]["origine"] == "fonte"
    # inferenze del modulo non ancora riviste: fuori, se non si chiedono (REQ-RET-03)
    assert senza["legami"] == [] and senza["fuori"]["inferenze_non_riviste"] == 3

    con = legami(anonimo, inferenze=1)
    gervasio, tommaso = n["Gervasio de Matino"], n["Tommaso conte di Acerra"]
    assert sorted(x[:5] for x in con["legami"]) == sorted([
        [gervasio, n["Lucera"], "ufficio-in", 1, 0], [gervasio, n["Foggia"], "origine-da", 1, 0],
        [tommaso, n["Acerra"], "signore-di", 1, 0]])
    assert all(x[5][0].startswith("f") for x in con["legami"])                # la prova: il fattoide del passo
    assert con["persone"] == {str(gervasio): "Gervasio de Matino", str(tommaso): "Tommaso conte di Acerra"}
    assert {t["codice"]: t["coppie"] for t in con["tipi"]} == {"ufficio-in": 1, "signore-di": 1, "origine-da": 1,
                                                              "possesso-di": 0, "presenza-in": 0, "presenza": 0}
    # senza coordinate i luoghi non vanno sulla mappa, e lo si conta; con le coordinate ci vanno
    assert con["luoghi"] == [] and con["senza_coordinate"] == 3
    for label, lat, lon in (("Foggia", 41.46, 15.55), ("Lucera", 41.5, 15.33)):
        e = Entity.objects.get(label=label)
        e.latitude, e.longitude = lat, lon
        e.save()                                                              # salvare una scheda svuota la cache
    con = legami(anonimo, inferenze=1)
    assert [x["label"] for x in con["luoghi"]] == ["Foggia", "Lucera"] and con["senza_coordinate"] == 1
    # una scheda esclusa dalle reti resta fuori anche dalla mappa
    e = Entity.objects.get(pk=tommaso)
    e.attrs = {**e.attrs, "escluso_dalle_reti": True}
    e.save()
    assert [x for x in legami(anonimo, inferenze=1)["legami"] if x[0] == tommaso] == []


@pytest.mark.req("REQ-ARR-23", "REQ-ANA-04")
def test_presenze_dei_regesta_come_nella_scheda(base, anonimo):
    manfredi = Entity.objects.get(label="Manfredi di Svevia")
    lucera, foggia = Entity.objects.get(label="Lucera"), Entity.objects.get(label="Foggia")
    estraneo = Entity.objects.create(kind="person", label="Ottone IV")      # mai citato nelle fonti scelte
    presenza(manfredi, lucera, "1255-03-01", elemento="a")
    presenza(manfredi, lucera, "1258-08-10", stato=DatoEsterno.Stato.ACCETTATO, elemento="b")
    presenza(manfredi, foggia, "1256-01-01", stato=DatoEsterno.Stato.RIFIUTATO, elemento="c")   # rifiutata: no
    presenza(manfredi, None, "1256-01-01", elemento="d")                                      # luogo non collegato: no
    presenza(estraneo, lucera, "1256-01-01", elemento="e")
    r = legami(anonimo)
    pres = [x for x in r["legami"] if x[2] == "presenza"]
    assert [x[:5] for x in pres] == [[manfredi.pk, lucera.pk, "presenza", 2, 1]]       # due presenze, una accettata
    assert sorted(pres[0][5]) == sorted(f"e{d.pk}" for d in DatoEsterno.objects.filter(elemento__in=["a", "b"]))
    assert {t["codice"]: t["coppie"] for t in r["tipi"]}["presenza"] == 1
    # il periodo filtra le presenze per data, tra le persone che la rete conta in quel periodo
    data_documenti(base, 1258)
    r = legami(anonimo, dal=1257, al=1260)
    assert [x[3] for x in r["legami"] if x[2] == "presenza"] == [1] and r["fuori"]["presenze_fuori_periodo"] == 1


@pytest.mark.req("REQ-ANA-33")
def test_la_mappa_ha_gli_stessi_filtri_della_rete(base, anonimo):
    """Le presenze di chi la rete lascia fuori, per il periodo o perché inferito, non restano sulla mappa."""
    manfredi, lucera = Entity.objects.get(label="Manfredi di Svevia"), Entity.objects.get(label="Lucera")
    presenza(manfredi, lucera, "1258-08-10")

    def presenze(**q):
        return [x[0] for x in legami(anonimo, **q)["legami"] if x[2] == "presenza"]
    assert presenze() == [manfredi.pk]
    assert presenze(dal=1257, al=1260) == []               # documenti senza data: fuori dal periodo, come nella rete
    data_documenti(base, 1220)
    assert presenze(dal=1257, al=1260) == []               # citato, ma in un altro periodo
    data_documenti(base, 1258)
    assert presenze(dal=1257, al=1260) == [manfredi.pk]
    # i legami da rivedere si contano solo nel periodo
    assert legami(anonimo, dal=1257, al=1260)["fuori"]["inferenze_non_riviste"] == 3
    assert "inferenze_non_riviste" not in legami(anonimo, dal=1300, al=1310)["fuori"]
    # solo menzioni inferite: fuori dalla rete finché non si chiedono, e così dalla mappa
    Mention.objects.filter(entity=manfredi).update(provenance=Provenance.INFERENCE)
    cache.clear()
    assert presenze() == [] and presenze(inferenze=1) == [manfredi.pk]
