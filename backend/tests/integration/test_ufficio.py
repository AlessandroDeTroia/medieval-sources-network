"""Presenze d'ufficio in Esplora: riconoscerle, toglierle con un comando, la rete con e senza (REQ-RET-13).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from datetime import date

import pytest
from django.http import QueryDict

from apps.factoids.models import Event, Factoid, Mention, Provenance, ReviewStatus
from apps.factoids.relazioni import assicura_vocabolario
from apps.networks import explore
from apps.networks.services import compute
from apps.prosopography.models import Entity
from apps.sources.models import Document, Segment, Source, SourceVersion
from rfm import relazioni

pytestmark = [pytest.mark.django_db, pytest.mark.req("REQ-RET-13")]
URL = "/api/esplora/ufficio/"


@pytest.fixture
def carte(db):
    """Venti atti: il notaio Dragone li scrive quasi tutti, ognuno con due contadini diversi che si ritrovano nell'atto
    dopo; Rogerio è testimone in otto. Una cronaca nomina Dragone e il Conte in ogni capitolo."""
    p = {n: Entity.objects.create(kind="person", label=n) for n in ("Dragone", "Rogerio", "Conte", *(f"C{i:02}" for i in range(21)))}
    p["Troia"] = Entity.objects.create(kind="place", label="Troia", latitude=41.4, longitude=15.3)
    v, segmenti = {}, []
    for slug, tipo in (("carte", Source.Kind.DOCUMENTARIA), ("cronaca", Source.Kind.NARRATIVA)):
        s = Source.objects.create(slug=slug, title=slug.capitalize(), portal="Prova", connector="textor", kind=tipo)
        v[slug] = SourceVersion.objects.create(source=s, sha256=slug.ljust(64, "0"), file_path="x")

    def scrivi(slug, i, anno, nomi, ruoli=()):
        d = Document.objects.create(version=v[slug], xml_id=f"{slug}{i}", date_not_before=date(anno, 1, 1), date_not_after=date(anno, 12, 31))
        s = Segment.objects.create(document=d, index=0, text="…")
        for n in nomi:
            Mention.objects.create(segment=s, entity=p[n], start=0, end=1, surface=n, provenance=Provenance.EDITION)
        atto = Event.objects.create(document=d) if slug == "carte" else None
        for n, ruolo in ruoli:
            Factoid.objects.create(kind=Factoid.Kind.PARTICIPATION, segment=s, subject=p[n], event=atto, role=ruolo,
                                   provenance=Provenance.INFERENCE)
        return s
    for i in range(20):
        ruoli = [("Dragone", "scrittore")] * (i < 9) + [("Rogerio", "testimone")] * (i < 8)
        segmenti.append(scrivi("carte", i, 1200 + i, [f"C{i:02}", f"C{i + 1:02}"] + ["Dragone"] * (i < 9) + ["Rogerio"] * (i < 8), ruoli))
    for i in range(25):
        scrivi("cronaca", i, 1250, ["Dragone", "Conte"])
    return {**p, "v": v, "segmenti": segmenti}


def esplora(q=""):
    return explore.explore(QueryDict(q))


def nomi(r):
    return {n[1] for n in r["nodes"]}


def test_di_norma_la_rete_non_cambia(carte):
    r = esplora()
    assert {"Dragone", "Rogerio", "Conte"} <= nomi(r)
    assert r["ufficio"] == {"attivo": False, "persone": []} and "ufficio" not in r["params"]["filtri"]      # impronte di prima invariate


def test_il_comando_toglie_chi_ha_una_funzione_e_dice_perche(carte):
    r = esplora("ufficio=senza")
    assert "Dragone" not in nomi(r) and {"Rogerio", "Conte"} <= nomi(r)              # il testimone resta; nella cronaca non ci sono uffici
    x, = r["ufficio"]["persone"]
    assert (x["label"], x["segno"], x["ruolo"], x["atti"], x["documenti"], x["su"], x["edizione"], x["stato"]) == \
        ("Dragone", "ruolo", "scrittore", 9, 9, 20, "Carte", "tolta")
    assert r["params"]["filtri"]["ufficio"]["tolte"] == [carte["Dragone"].pk]          # scritto nella rete, non in silenzio
    assert "ruoli" not in r["ufficio"] and r["sha256"] != esplora()["sha256"]


def test_solo_nel_periodo_in_cui_ha_quella_funzione(carte):
    assert [x["label"] for x in esplora("ufficio=senza&dal=1200&al=1208")["ufficio"]["persone"]] == ["Dragone"]
    assert esplora("ufficio=senza&dal=1207&al=1219")["ufficio"]["persone"] == []       # due atti soli


def test_i_ruoli_rifiutati_non_contano(carte):
    Factoid.objects.filter(role="scrittore").update(status=ReviewStatus.REJECTED)
    assert esplora("ufficio=senza")["ufficio"]["persone"] == []


def test_tenere_togliere_a_mano_e_persone_scelte(carte):
    d, rog = carte["Dragone"].pk, carte["Rogerio"].pk
    r = esplora(f"ufficio=senza&ufficio_tieni={d}&ufficio_togli={rog}")
    assert "Dragone" in nomi(r) and "Rogerio" not in nomi(r)
    assert [(x["label"], x["segno"], x["stato"]) for x in r["ufficio"]["persone"]] == [("Dragone", "ruolo", "tenuta"), ("Rogerio", "mano", "tolta")]
    f = r["params"]["filtri"]["ufficio"]
    assert (f["tolte"], f["a_mano"], f["tenute"]) == ([rog], [rog], [d])
    r = esplora(f"ufficio=senza&persona={d}")
    assert "Dragone" in nomi(r) and r["ufficio"]["persone"][0]["stato"] == "scelta"    # chi si è scelto non sparisce


def test_escono_anche_relazioni_e_legami_con_i_luoghi(carte):
    vocabolario = assicura_vocabolario(relazioni.carica())
    s = carte["segmenti"][0]
    for tipo, a, b in (("fratello-di", "Dragone", "C00"), ("fratello-di", "C00", "C01"), ("signore-di", "Dragone", "Troia"), ("signore-di", "C00", "Troia")):
        Factoid.objects.create(kind=Factoid.Kind.RELATION, segment=s, subject=carte[a], obj=carte[b], relation_type=vocabolario[tipo],
                               provenance=Provenance.EDITION, not_before=date(1200, 1, 1), not_after=date(1200, 12, 31))
    for q, attesi in (("", {"Dragone", "C00"}), ("&ufficio=senza", {"C00"})):
        r = esplora("livelli=parentela" + q)
        assert {r["legami_luoghi"]["persone"][str(x[0])] for x in r["legami_luoghi"]["legami"]} == attesi
        coppie = {x["codice"]: x["coppie"] for x in r["livelli"]["disponibili"]}
        assert coppie["parentela"] == len(attesi)
        assert ("Dragone" in nomi(r)) == (not q)


def test_la_rete_salvata_ricorda_chi_ha_tolto(carte):
    spec, versioni = explore.save(QueryDict("ufficio=senza"), "senza uffici")
    prima = compute(spec, versioni)
    assert prima.sha256 == esplora("ufficio=senza")["sha256"]
    Factoid.objects.filter(role="scrittore").update(status=ReviewStatus.REJECTED)      # i ruoli cambiano, la rete salvata no
    assert compute(spec, versioni).sha256 == prima.sha256


def test_il_confronto_con_e_senza(carte, anonimo):
    r = anonimo.get(URL, {"unita": "document"}).json()                                 # comando spento: si vede prima di decidere
    assert [x["label"] for x in r["persone"]] == ["Dragone"] and (r["narrative"], r["edizioni"]) == (1, 2)
    assert r["soglie"]["atti_minimi"] == 3
    c = r["confronto"]
    assert (c["con"]["nodi"], c["senza"]["nodi"]) == (24, 23)
    assert c["con"]["legami"] - c["senza"]["legami"] == 10 + 1 + 1                     # dieci contadini, Rogerio e il Conte
    primo = c["persone"][0]
    assert (primo["label"], primo["tolta"], primo["con"]["posto"], primo["senza"]) == ("Dragone", True, 1, None)
    rogerio = next(x for x in c["persone"] if x["label"] == "Rogerio")
    assert (rogerio["con"]["posto"], rogerio["senza"]["posto"], rogerio["con"]["legami"] - rogerio["senza"]["legami"]) == (2, 1, 1)
    assert c["soli"] == 1 and c["stima"] is False                                      # il Conte era legato solo a lui
    acceso = anonimo.get(URL, {"unita": "document", "ufficio": "senza"}).json()
    assert acceso["confronto"] == c
    r = anonimo.get(URL, {"ufficio": "senza", "ufficio_tieni": carte["Dragone"].pk}).json()
    assert r["confronto"] is None


def test_parametri_sbagliati_e_ambito_senza_atti(carte, anonimo):
    assert anonimo.get(URL, {"ufficio": "x"}).status_code == 400
    assert anonimo.get(URL, {"ufficio_tieni": "a"}).status_code == 400
    assert anonimo.get(URL, {"ufficio_togli": ",".join(map(str, range(1, 203)))}).status_code == 400
    r = anonimo.get(URL, {"tipo_fonte": "narrativa"}).json()
    assert r["persone"] == [] and r["confronto"] is None and (r["narrative"], r["edizioni"]) == (1, 1)
