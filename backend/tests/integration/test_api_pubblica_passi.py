"""API pubblica: rete attorno a una persona, passi comuni e ricerca nei testi (REQ-NF-16).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest
from django.core.cache import cache
from django.db import connection
from rest_framework.test import APIClient

from apps.factoids.models import Mention
from apps.networks import explore
from apps.networks.livelli import passi_insieme
from apps.prosopography.models import Entity
from apps.publicapi import chiavi, passi
from apps.sources.models import Concordanza, Document, Segment, Source, SourceVersion

V1 = "/api/pubblica/v1/"


@pytest.fixture(autouse=True)
def cache_vuota():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def esterno(amministratore):
    _, chiave = chiavi.rilascia(amministratore, responsabile="Ada Prova", indirizzo="ada@example.org")
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {chiave}")
    return c


@pytest.fixture
def base(db):
    """Tre documenti, cinque persone, un luogo: con una variante, un'inferenza, una persona esclusa e una concordanza
    che lega due documenti attraverso un terzo che cita solo un'altra persona."""
    f = Source.objects.create(slug="f", title="Fonte", portal="Textor", connector="textor", kind="narrativa")
    v = SourceVersion.objects.create(source=f, sha256="x", file_path="x")
    p = {n: Entity.objects.create(kind="person", label=n) for n in ("Anna", "Bruno", "Carlo", "Dina", "Elio", "Nemo")}
    p["Annetta"] = Entity.objects.create(kind="person", label="Annetta", merged_into=p["Anna"])
    p["Bari"] = Entity.objects.create(kind="place", label="Bari")
    p["Fuori"] = Entity.objects.create(kind="person", label="Fuori", attrs={"escluso_dalle_reti": True})
    docs = [Document.objects.create(version=v, xml_id=f"d{i}", title=f"Atto {i}", date_not_before=f"{1200 + 10 * i}-01-01",
                                    date_not_after=f"{1200 + 10 * i}-12-31") for i in range(4)]
    frasi = [(0, "Anna et Bruno et Carlo in Bari"), (0, "Annetta cum Bruno"), (1, "Anna Bruno Fuori"), (1, "Carlo Dina"),
             (2, "Bruno Carlo Elio"), (3, "Nemo hic nominatur")]
    for i, (d, testo) in enumerate(frasi):
        s = Segment.objects.create(document=docs[d], index=i, text=testo, riferimento={"testo": "ed/1", "ref": f"I.{i}"})
        for nome in testo.split():
            if nome in p:
                Mention.objects.create(segment=s, entity=p[nome], start=testo.index(nome), end=testo.index(nome) + len(nome),
                                       surface=nome, resp="x",
                                       provenance="prov-inference" if nome == "Elio" else "prov-edition")
    for a, b in ((0, 3), (1, 3)):
        Concordanza.objects.create(documento_a=docs[a], documento_b=docs[b], relazione="copia",
                                   stato=Concordanza.Stato.ACCETTATA)
    return p


@pytest.mark.req("REQ-NF-16")
def test_senza_chiave_non_si_legge(base, anonimo, esterno):
    a, b = base["Anna"].pk, base["Bruno"].pk
    for percorso in (f"schede/{a}/rete/", f"schede/{a}/insieme/{b}/", "passi/?q=bruno"):
        assert anonimo.get(V1 + percorso).status_code == 401
        assert esterno.post(V1 + percorso).status_code == 405
        assert esterno.get(V1 + percorso).status_code == 200


@pytest.mark.req("REQ-NF-16")
@pytest.mark.parametrize("periodo", [{}, {"dal": "1205", "al": "1215"}, {"al": "1200"}])
def test_la_rete_e_quella_di_esplora(base, esterno, periodo):
    for nome in ("Anna", "Bruno", "Carlo", "Dina"):
        pk = base[nome].pk
        r = esterno.get(f"{V1}schede/{pk}/rete/", periodo).json()
        e = explore.explore({"persona": str(pk), **periodo})
        if pk not in [n[0] for n in e["nodes"]]:
            assert r["nodi"] == [] == r["legami"]
            continue
        assert sorted((n["id"], n["nome"], n["menzioni"]) for n in r["nodi"]) == sorted(tuple(n[:3]) for n in e["nodes"])
        assert sorted([x["a"], x["b"], x["peso"]] for x in r["legami"]) == e["edges"]
        assert r["nodi"][0]["id"] == pk and r["nodi_totali"] == len(r["nodi"])
    r = esterno.get(f"{V1}schede/{base['Annetta'].pk}/rete/").json()       # una variante porta alla scheda principale
    assert r["persona"] == {"id": base["Anna"].pk, "nome": "Anna"}


@pytest.mark.req("REQ-NF-16")
def test_la_rete_grande_si_riduce_e_lo_dice(base, esterno, monkeypatch):
    monkeypatch.setattr(passi, "MASSIMO_NODI", 2)
    r = esterno.get(f"{V1}schede/{base['Bruno'].pk}/rete/").json()
    assert len(r["nodi"]) == 2 and r["nodi_totali"] == 3 and r["legami_totali"] > len(r["legami"])
    assert r["nodi"][0]["id"] == base["Bruno"].pk
    assert esterno.get(f"{V1}schede/{base['Bari'].pk}/rete/").status_code == 400
    assert esterno.get(f"{V1}schede/{base['Fuori'].pk}/rete/").json()["nodi"] == []


@pytest.mark.req("REQ-NF-16")
def test_passi_comuni_a_due_schede(base, esterno):
    a, b = base["Anna"].pk, base["Bruno"].pk
    r = esterno.get(f"{V1}schede/{a}/insieme/{b}/").json()
    assert r["totale"] == passi_insieme({"a": a, "b": b})["totale"] == 3
    primo = r["passi"][0]
    assert primo["estratto"] == "Anna et Bruno et Carlo in Bari"
    assert primo["riferimento"] == {"testo": "ed/1", "unita": "I.0"}
    assert primo["documento"]["codice"] == "d0" and primo["documento"]["non_prima"] == "1200-01-01"
    assert esterno.get(f"{V1}schede/{a}/insieme/{b}/?dal=1205").json()["totale"] == 1
    assert esterno.get(f"{V1}schede/{a}/insieme/{b}/?fonte=999999").json()["totale"] == 0
    assert esterno.get(f"{V1}schede/{a}/insieme/{base['Annetta'].pk}/").status_code == 400     # la stessa persona
    assert esterno.get(f"{V1}schede/{a}/insieme/999999/").status_code == 404
    assert esterno.get(f"{V1}schede/{a}/insieme/{b}/?dal=1300&al=1200").status_code == 400


@pytest.mark.req("REQ-NF-16")
@pytest.mark.parametrize("q, attesi", [
    ("bruno", 4), ("BRUNO carlo", 2), ("brun*", 4), ("brun", 0), ('"Carlo Dina"', 1), ('"Dina Carlo"', 0),
    ("nominatur | bruno", 0), ("bruno & !carlo", 2), ("carlo:*)", 3), ("carlo') OR 1=1", 0), ("b_runo", 0),
])
def test_ricerca_per_parola(base, esterno, q, attesi):
    r = esterno.get(V1 + "passi/", {"q": q})
    assert r.status_code == 200, r.json()
    assert r.json()["totale"] == attesi and r.json()["altri"] is False


@pytest.mark.req("REQ-NF-16")
def test_ricerca_filtri_pagine_ed_errori(base, esterno, monkeypatch):
    tutti = esterno.get(V1 + "passi/?q=bruno").json()["risultati"]
    seconda = esterno.get(V1 + "passi/?q=bruno&per_pagina=1&pagina=2").json()
    assert seconda["risultati"] == tutti[1:2] and seconda["pagine"] == 4
    assert esterno.get(V1 + "passi/?q=bruno&dal=1205&al=1215").json()["totale"] == 1
    assert esterno.get(V1 + "passi/?q=bruno&fonte=999999").json()["totale"] == 0
    for q in ("", "ab", "et in", "br*", "***", '""', "a b c d e f g h abc", "x" * 101):
        assert esterno.get(V1 + "passi/", {"q": q}).status_code == 400, q
    monkeypatch.setattr(passi, "MASSIMO_PASSI", 2)
    cache.clear()
    r = esterno.get(V1 + "passi/?q=bruno").json()
    assert r["totale"] == 2 == len(r["risultati"]) and r["altri"] is True


@pytest.mark.req("REQ-NF-16")
def test_una_fonte_disattivata_esce_dalla_ricerca(base, esterno):
    assert esterno.get(V1 + "passi/?q=bruno").json()["totale"] == 4
    f = Source.objects.get()
    f.attiva = False
    f.save()
    assert esterno.get(V1 + "passi/?q=bruno").json()["totale"] == 0
    assert esterno.get(f"{V1}schede/{base['Anna'].pk}/rete/").status_code == 404


@pytest.mark.req("REQ-NF-16")
def test_la_ricerca_troppo_lunga_si_ferma(base, esterno, monkeypatch):
    from django.db import OperationalError
    from psycopg.errors import QueryCanceled

    class Lenta:
        def __enter__(self):
            raise OperationalError("tempo scaduto") from QueryCanceled()

        def __exit__(self, *a):
            return False
    monkeypatch.setattr(passi.transaction, "atomic", lambda: Lenta())
    r = esterno.get(V1 + "passi/?q=bruno")
    assert r.status_code == 503 and "aggiungere" in r.json()["detail"]


@pytest.mark.req("REQ-NF-16")
def test_estratti_brevi_intorno_alla_parola():
    testo = "verbum " * 100 + "Manfredus " + "aliud " * 100
    e = passi._estratto(testo, testo.index("Manfredus"))
    assert "Manfredus" in e and len(e) <= passi.ESTRATTO and e.startswith("…verbum") and e.endswith("aliud…")
    assert passi._estratto(testo).startswith("verbum") and len(passi._estratto(testo)) <= passi.ESTRATTO
    fine = testo + "finis"
    assert passi._estratto(fine, len(fine) - 5).endswith("finis")
    assert len(passi._estratto("x" * 1000, 500)) <= passi.ESTRATTO
    assert passi._estratto("breve") == "breve"


@pytest.mark.req("REQ-NF-16")
def test_la_ricerca_usa_l_indice(base):
    ricerca, _ = passi.leggi_ricerca("bruno")
    from django.contrib.postgres.search import SearchQuery, SearchVector
    qs = (Segment.objects.annotate(parole=SearchVector("text", config="simple"))
          .filter(parole=SearchQuery(ricerca, config="simple", search_type="raw")))
    with connection.cursor() as c:
        c.execute("SET LOCAL enable_seqscan = off")
    assert "segmento_parole" in qs.explain()
