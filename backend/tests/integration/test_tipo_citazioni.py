"""Il modulo «tipo-citazioni»: gruppi, luoghi e persone, citazione per citazione (REQ-ARR-36).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import pytest

from apps.factoids.models import Mention, PropostaMenzione, Provenance, ReviewStatus
from apps.notifications.models import Notifica
from apps.prosopography.models import Arricchimento, Entity, ExternalId
from apps.sources import opzioni, tipo_citazioni
from apps.sources.models import Document, Segment, SourceVersion

pytestmark = pytest.mark.req("REQ-ARR-36")
WIKIDATA = {"Q142": ("Q3624078", True, "francesi"), "Q43482": ("Q4204501", False, ""), "Q1": ("Q41710", False, "")}
PASSI = ["Multitudo Gallicorum venit", "rex Francie et rex Francorum", "gressus in Franciam properat", "contra Gallicos pugnant",
         "Franciam petit", "super Manfredi dextrarium", "Manfredus obiit"]


def elementi(ids, props):
    def voce(q):
        classe, coordinate, abitanti = WIKIDATA[q]
        c = {"P31": [{"mainsnak": {"datavalue": {"value": {"id": classe}}}}]}
        if coordinate:
            c["P625"] = [{"mainsnak": {"datavalue": {"value": {"latitude": 46, "longitude": 2}}}}]
        if abitanti:
            c["P1549"] = [{"mainsnak": {"datavalue": {"value": {"language": "it", "text": abitanti}}},
                           "qualifiers": {"P518": [{"datavalue": {"value": {"id": "Q146786"}}}]}}]
        return {"claims": c}
    return {"entities": {q: voce(q) if q in WIKIDATA else {"missing": ""} for q in ids}}


@pytest.fixture(autouse=True)
def senza_rete(monkeypatch):
    monkeypatch.setattr(tipo_citazioni, "http_fetch", elementi)


@pytest.fixture
def saba(fonte):
    """Come in Saba Malaspina: «Gallicorum» è il luogo Francia, «Franciam» il gruppo dei Franchi."""
    v = SourceVersion.objects.create(source=fonte, sha256="a" * 64, file_path="x.xml")
    s = {"versione": v}
    for nome, kind, label, q in (("francia", "place", "Francia", "Q142"), ("franchi", "group", "Franci", "Q43482"),
                                 ("finto", "place", "Manfreds", ""), ("manfredi", "person", "Manfredi", "")):
        s[nome] = Entity.objects.create(kind=kind, label=label)
        if q:
            ExternalId.objects.create(entity=s[nome], scheme="wikidata", value=f"https://www.wikidata.org/wiki/{q}")
    doc = Document.objects.create(version=v, xml_id="d1")
    s["passi"] = [Segment.objects.create(document=doc, index=i, text=t) for i, t in enumerate(PASSI)]
    for i, forma, chi in ((0, "Gallicorum", "francia"), (1, "Francie", "francia"), (1, "Francorum", "francia"),
                          (2, "Franciam", "franchi"), (3, "Gallicos", "francia"), (4, "Franciam", "francia"),
                          (5, "Manfredi", "finto"), (6, "Manfredus", "manfredi")):
        a = PASSI[i].index(forma)
        s[i, forma] = Mention.objects.create(segment=s["passi"][i], entity=s[chi], start=a, end=a + len(forma), surface=forma,
                                             provenance=Provenance.EDITION, resp="edizione")
    Mention.objects.create(segment=s["passi"][6], entity=s["manfredi"], start=0, end=8, surface="Manfredi",
                           provenance=Provenance.EDITION, resp="edizione")
    return s


def avvia(fonte, chi):
    return tipo_citazioni.controlla(Arricchimento.objects.create(modulo="tipo-citazioni", parametri={"fonte": fonte.pk}, avviato_da=chi))


def proposta(s, i, forma):
    return PropostaMenzione.objects.filter(segmento=s["passi"][i], testo=forma).first()


@pytest.mark.req("REQ-MOD-13")
def test_corregge_solo_le_citazioni_sbagliate(amministratore, fonte, saba, client_amministratore):
    prima = list(Mention.objects.order_by("pk").values_list("pk", "entity_id"))
    esito = avvia(fonte, amministratore)
    assert list(Mention.objects.order_by("pk").values_list("pk", "entity_id")) == prima
    assert not Notifica.objects.filter(tipo=Notifica.Tipo.PROPOSTA).exists()
    assert esito["proposte"] == 4 and esito["popoli_in_un_titolo"] == 1 and esito["gruppi_nuovi_proposti"] == 1
    assert esito["proposte_per_passaggio"] == {"da luogo a gruppo": 2, "da gruppo a luogo": 1, "da luogo a persona": 1}
    assert esito["wikidata"] == "2 elementi letti su 2"
    popolo = proposta(saba, 0, "Gallicorum")
    assert (popolo.entita, popolo.nuova_label, popolo.nuova_kind) == (None, "Francesi", "group")
    assert popolo.avvisi[0]["wikidata"] == [{"id": "Q142", "scheda": "Francia", "tipo": "place"}]
    assert "indica un popolo, non un luogo" in popolo.nota and "abitanti in Wikidata" in popolo.nota
    assert proposta(saba, 2, "Franciam").entita == saba["francia"]
    assert proposta(saba, 5, "Manfredi").entita == saba["manfredi"]
    # «Francie» e «Franciam» marcati come la Francia erano giusti, e il titolo non si tocca
    assert not any(proposta(saba, i, f) for i, f in ((1, "Francie"), (1, "Francorum"), (4, "Franciam")))
    voce = next(v for v in client_amministratore.get("/api/proposte/coda/", {"tipi": "citazione"}).json()["risultati"] if v["id"] == popolo.pk)
    assert voce["avvisi"] == [] and voce["dettaglio"]["avvisi"][0]["certezza"] == "high"


def test_cento_citazioni_un_gruppo_solo(amministratore, fonte, saba, client_amministratore):
    avvia(fonte, amministratore)
    a, b = proposta(saba, 0, "Gallicorum"), proposta(saba, 3, "Gallicos")
    r = client_amministratore.post("/api/proposte/coda/decidi/", {"voci": [f"citazione:{a.pk}", f"citazione:{b.pk}"], "esito": "accetta"},
                                   content_type="application/json")
    assert r.status_code == 200 and len(r.json()["decise"]) == 2
    gruppo = Entity.objects.get(kind="group", label="Francesi")
    assert set(Mention.objects.filter(entity=gruppo).values_list("surface", flat=True)) == {"Gallicorum", "Gallicos"}
    assert gruppo.attrs["popolo_di"] == saba["francia"].pk
    # una citazione che arriva dopo va alla stessa scheda
    testo = "omnes Gallicos"
    seg = Segment.objects.create(document=saba["passi"][0].document, index=9, text=testo)
    Mention.objects.create(segment=seg, entity=saba["francia"], start=6, end=14, surface="Gallicos", provenance=Provenance.EDITION, resp="edizione")
    avvia(fonte, amministratore)
    assert PropostaMenzione.objects.get(segmento=seg).entita == gruppo


@pytest.mark.req("REQ-ARR-05")
def test_si_riesegue_e_rispetta_le_decisioni(amministratore, fonte, saba):
    avvia(fonte, amministratore)
    PropostaMenzione.objects.filter(pk=proposta(saba, 0, "Gallicorum").pk).update(stato=PropostaMenzione.Stato.RIFIUTATA)
    Mention.objects.filter(pk=saba[3, "Gallicos"].pk).update(status=ReviewStatus.VALIDATED)
    esito = avvia(fonte, amministratore)
    assert esito["proposte"] == 2 and esito["proposte_rifatte"] == 3 and esito["gia_proposte_o_rifiutate"] == 1
    opzioni.salva("enricher", "tipo-citazioni", {"certezza_minima": "high", "titoli": True}, amministratore)
    esito = avvia(fonte, amministratore)
    assert esito["incerte"] == 1                                       # Manfredi: certezza media
    assert proposta(saba, 1, "Francorum").entita == saba["franchi"]    # il gruppo che si chiama già così


def test_se_e_la_scheda_ad_avere_il_tipo_sbagliato_lo_dice(amministratore, fonte, saba):
    ExternalId.objects.filter(entity=saba["francia"]).update(value="Q1")          # un popolo, per Wikidata
    esito = avvia(fonte, amministratore)
    assert proposta(saba, 0, "Gallicorum") is None
    assert esito["schede_con_un_altro_tipo_in_wikidata"] == 1
    assert "Francia (qui un luogo, in Wikidata un gruppo)" in esito["da_guardare"]


def test_senza_wikidata_vale_il_testo(amministratore, fonte, saba, monkeypatch):
    def rotta(ids, props):
        raise OSError("429")
    monkeypatch.setattr(tipo_citazioni, "http_fetch", rotta)
    esito = avvia(fonte, amministratore)
    assert "non ha risposto (429)" in esito["wikidata"] and proposta(saba, 0, "Gallicorum").nuova_label == "Gallici"
    opzioni.salva("enricher", "tipo-citazioni", {"wikidata": False}, amministratore)
    assert avvia(fonte, amministratore)["wikidata"] == "non letto"


def test_due_luoghi_con_lo_stesso_popolo_restano_distinti(amministratore, fonte):
    """I Romani di Roma e quelli dell'Impero bizantino."""
    v = SourceVersion.objects.create(source=fonte, sha256="c" * 64, file_path="z.xml")
    doc = Document.objects.create(version=v, xml_id="d1")
    for i, (label, q) in enumerate((("Roma", "Q220"), ("Impero bizantino", "Q12544"))):
        e = Entity.objects.create(kind="place", label=label)
        ExternalId.objects.create(entity=e, scheme="wikidata", value=q)
        seg = Segment.objects.create(document=doc, index=i, text="contra Romanos")
        Mention.objects.create(segment=seg, entity=e, start=7, end=14, surface="Romanos", provenance=Provenance.EDITION, resp="edizione")
    avvia(fonte, amministratore)
    assert set(PropostaMenzione.objects.values_list("nuova_label", flat=True)) == {"Romani", "Romani (Impero bizantino)"}


@pytest.mark.req("REQ-ARR-25")
def test_dal_pannello(fonte, saba, client_amministratore, client_studioso):
    m = next(x for x in client_amministratore.get("/api/arricchimenti/moduli/").json() if x["nome"] == "tipo-citazioni")
    assert m["documentazione"] == "docs/tipo-citazioni.md"
    assert client_studioso.post("/api/arricchimenti/", {"modulo": "tipo-citazioni", "fonte": fonte.pk}).status_code == 403
    r = client_amministratore.post("/api/arricchimenti/", {"modulo": "tipo-citazioni", "fonte": fonte.pk})
    lavoro = Arricchimento.objects.get(pk=r.json()["id"])
    assert lavoro.stato == "finito" and lavoro.esito["proposte"] == 4, lavoro.errore


# ------------------------------------------------------------------ la causa, nell'importazione (REQ-ARR-37)
def _voce(kind, chiave="edizione#greci"):
    from types import SimpleNamespace
    return SimpleNamespace(id=chiave, kind=kind, label="Greci (Bizantini)", attrs={},
                           external_ids=["https://www.wikidata.org/wiki/Q12544"])


@pytest.mark.req("REQ-ARR-37")
@pytest.mark.parametrize("nel_portale,nella_fonte,riusa", [
    ("place", "group", False), ("group", "place", False), ("person", "group", False), ("place", "person", False),
    ("place", "place", True), ("group", "group", True), ("institution", "place", True), ("group", "institution", True)])
def test_lo_stesso_wikidata_non_unisce_tipi_diversi(db, nel_portale, nella_fonte, riusa):
    from apps.sources.services import _resolve_entity
    scheda = Entity.objects.create(kind=nel_portale, label="Impero bizantino")
    voce = _voce(nella_fonte)
    trovata, nuova = _resolve_entity(voce, "textor", {}, {voce.external_ids[0]: [scheda]}, set())
    assert nuova is not riusa and (trovata == scheda) is riusa
    assert trovata.kind == (nel_portale if riusa else nella_fonte)


@pytest.mark.req("REQ-ARR-37")
def test_si_preferisce_la_scheda_dello_stesso_tipo(db):
    from apps.sources.services import _resolve_entity
    curia, greci = (Entity.objects.create(kind=k, label=k) for k in ("institution", "group"))
    voce = _voce("group")
    assert _resolve_entity(voce, "textor", {}, {voce.external_ids[0]: [curia, greci]}, set()) == (greci, False)


@pytest.mark.req("REQ-ARR-37")
def test_una_rilettura_non_divide_le_schede_gia_unite(db):
    """La voce della fonte resta legata alla scheda che ha già: si corregge con le proposte, non da sé."""
    from apps.sources.services import _resolve_entity
    impero = Entity.objects.create(kind="place", label="Impero bizantino")
    voce = _voce("group")
    assert _resolve_entity(voce, "textor", {voce.id: impero}, {voce.external_ids[0]: [impero]}, set()) == (impero, False)
