"""La documentazione accanto alla rete, dai dati dell'ambito (REQ-CMP-13, REQ-QUA-10).

Due edizioni: gli atti di un monastero, addensati nel secondo periodo, e un codice senza archivio dichiarato.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from datetime import date

import pytest

from apps.factoids.models import Mention, Provenance
from apps.prosopography.models import Entity
from apps.sources.models import Concordanza, Document, Segment, Source, SourceVersion

pytestmark = pytest.mark.django_db
URL = "/api/esplora/documentazione/"
MONTEVERGINE = "Archivio di Montevergine"


@pytest.fixture
def fondi(db):
    p = {n: Entity.objects.create(kind="person", label=n) for n in ("Abate", "Notaio", "Priore", "Conte", "Giudice", "Vescovo")}
    v = {}
    for slug, titolo in (("mv", "Pergamene di Montevergine"), ("cod", "Codice di prova")):
        s = Source.objects.create(slug=slug, title=titolo, portal="Mezzogiorno medievale", connector="mezzogiorno",
                                  kind=Source.Kind.DOCUMENTARIA)
        v[slug] = SourceVersion.objects.create(source=s, sha256=slug.ljust(64, "0"), file_path="x")
    docs = {}

    def atto(slug, xml_id, anno, nomi, tipo="charta", archivio=None, fino=None):
        d = Document.objects.create(version=v[slug], xml_id=xml_id, doc_type=tipo,
                                    date_not_before=anno and date(anno, 1, 1), date_not_after=anno and date(fino or anno, 12, 31),
                                    attrs={"tradizione": {"archivio": [archivio] if archivio else []}})
        s = Segment.objects.create(document=d, index=0, text="…")
        for n in nomi:
            Mention.objects.create(segment=s, entity=p[n], start=0, end=1, surface=n, provenance=Provenance.EDITION, resp="prova")
        docs[xml_id] = d
    for i in range(6):                                              # 1200-1209: codice, due persone per atto
        atto("cod", f"c{i}", 1200 + i, ["Conte", "Giudice"], tipo="notitia")
    for i in range(12):                                             # 1210-1219: quasi solo il monastero
        atto("mv", f"m{i}", 1210 + i % 9, ["Abate", "Notaio", "Priore"], archivio=f"{MONTEVERGINE}, I, {i}")
    atto("cod", "c9", 1219, ["Conte", "Vescovo", "Abate"])
    atto("cod", "senza", None, ["Conte", "Vescovo"])
    return {"p": p, "v": v, "docs": docs}


@pytest.mark.req("REQ-CMP-13")
def test_documentazione_e_rete_per_periodo(fondi, anonimo):
    r = anonimo.get(URL, {"confini": "1210"}).json()
    a, b = r["periodi"]
    assert (a["dal"], a["al"], a["anni"], a["atti"]) == (1200, 1209, 10, 6)
    assert (b["dal"], b["al"], b["anni"], b["atti"]) == (1210, 1219, 10, 13)
    assert a["tipi"] == {"notitia": 6} and b["tipi"] == {"charta": 13}
    assert (a["persone_per_atto"], b["persone_per_atto"]) == (2, 3)
    assert a["fondi"] == [{"nome": "Codice di prova", "origine": "edizione", "atti": 6, "quota": 1, "quota_legami": 1}]
    assert [(f["nome"], f["origine"], f["atti"], f["quota_legami"]) for f in b["fondi"]] == \
        [(MONTEVERGINE, "archivio", 12, 0.923), ("Codice di prova", "edizione", 1, 0.077)]
    assert (a["nodi"], a["legami"], b["nodi"], b["legami"]) == (2, 1, 5, 6)
    assert r["confronti"][0]["esito"] == "documentazione"           # cambiano tipi e archivio quanto la rete
    assert r["non_datati"] == 1


@pytest.mark.req("REQ-CMP-13")
def test_i_confini_si_spostano_e_il_periodo_scelto_vale(fondi, anonimo):
    assert [(x["dal"], x["al"]) for x in anonimo.get(URL).json()["periodi"]] == [(1200, 1209), (1210, 1212), (1213, 1219)]
    r = anonimo.get(URL, {"dal": 1203, "al": 1214, "confini": "1206,1300"}).json()
    assert [(x["dal"], x["al"]) for x in r["periodi"]] == [(1203, 1205), (1206, 1214)]
    assert r["insieme"]["atti"] == sum(x["atti"] for x in r["periodi"])
    assert anonimo.get(URL, {"confini": "x"}).status_code == 400
    assert anonimo.get(URL, {"confini": "1,2,3,4,5,6"}).status_code == 400
    assert anonimo.get(URL, {"fonti": 999999}).status_code == 400


@pytest.mark.req("REQ-CMP-13")
def test_un_atto_a_cavallo_si_ripartisce(fondi, anonimo):
    d = fondi["docs"]["c5"]
    d.date_not_before, d.date_not_after = date(1209, 1, 1), date(1210, 12, 31)
    d.save()
    a, b = anonimo.get(URL, {"confini": "1210"}).json()["periodi"]
    assert (a["atti"], b["atti"]) == (5.5, 13.5)


@pytest.mark.req("REQ-QUA-10")
def test_dipendenza_dal_fondo_principale(fondi, anonimo):
    p = fondi["p"]
    c = anonimo.get(URL, {"dal": 1210, "al": 1219}).json()["concentrazione"]
    assert c["fondo"]["nome"] == MONTEVERGINE and c["fondo"]["quota"] == 0.923 and c["nido"] is True and c["fondi"] == 2
    assert c["quota_legami"] == 0.923                                # 12 atti su 13, tutti con tre persone
    per = {x["id"]: x for x in c["persone"]}
    abate, notaio, conte = per[p["Abate"].pk], per[p["Notaio"].pk], per[p["Conte"].pk]
    assert abate["posto"] == 1 and abate["dipende"] and abate["posto_senza"] is not None
    assert (notaio["fondo"]["nome"], notaio["quota"]) == (MONTEVERGINE, 1) and notaio["posto_senza"] is None and notaio["grado_senza"] == 0
    assert (conte["fondo"]["nome"], conte["quota"], conte["dipende"]) == ("Codice di prova", 1, True)      # da un altro fondo
    assert conte["posto_senza"] is not None
    assert c["senza"]["nodi"] == 3 and c["senza"]["legami"] == 3


@pytest.mark.req("REQ-QUA-10")
def test_atti_concordanti_contano_una_volta_con_il_fondo_noto(fondi, anonimo):
    docs = fondi["docs"]
    Concordanza.objects.create(documento_a=docs["c9"], documento_b=docs["m8"], origine=Concordanza.Origine.values[0],
                               stato=Concordanza.Stato.ACCETTATA)
    q = {"dal": 1210, "al": 1219}
    r = anonimo.get(URL, q).json()["insieme"]
    assert r["atti"] == 12 and [f["nome"] for f in r["fondi"]] == [MONTEVERGINE]
    assert anonimo.get(URL, {**q, "concordanze": "separate"}).json()["insieme"]["atti"] == 13


@pytest.mark.req("REQ-CMP-13", "REQ-QUA-10")
def test_rete_intorno_a_una_persona_e_date_ereditate(fondi, anonimo):
    p, v = fondi["p"], fondi["v"]
    r = anonimo.get(URL, {"persona": p["Vescovo"].pk}).json()
    assert r["insieme"]["atti"] == 2 and r["insieme"]["tipi"] == {"charta": 2}
    s = v["cod"].source
    s.copertura_da, s.copertura_a = date(1200, 1, 1), date(1219, 12, 31)
    s.save()
    r = anonimo.get(URL, {"confini": "1210", "date": "ereditate"}).json()
    assert r["non_datati"] == 0 and sum(x["atti"] for x in r["periodi"]) == pytest.approx(20, abs=0.02)


@pytest.mark.req("REQ-CMP-13")
def test_fonte_senza_date(fondi, anonimo):
    Document.objects.update(date_not_before=None, date_not_after=None)
    r = anonimo.get(URL).json()
    assert r["periodi"] == [] and r["confronti"] == [] and r["insieme"]["atti"] == 20
    Document.objects.all().delete()
    r = anonimo.get(URL).json()
    assert r["concentrazione"] is None and r["insieme"]["atti"] == 0
