"""Appartenenze ai gruppi ed eventi con più partecipanti: scritti da uno studioso, letti nelle schede (REQ-MOD-04).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest

from apps.factoids.attributi import fattoidi
from apps.factoids.models import Event, Factoid, Indizio, Mention, Provenance, ReviewStatus
from apps.factoids.relazioni import applica, tipo_del_vocabolario
from apps.prosopography.models import Entity, Membership
from apps.prosopography.schede import profilo
from apps.prosopography.tipo import problemi
from apps.sources.models import LavoroNonRitrovato
from apps.sources.services import import_version, rielabora_versione
from apps.sources.versioni import in_uso
from tests.conftest import FIXTURES

URL = "/api/appartenenze/"
EVENTI = "/api/eventi/"
pytestmark = pytest.mark.req("REQ-MOD-04")


@pytest.fixture
def v(fonte):
    v = import_version(fonte, FIXTURES / "textor_relazioni.xml")
    applica(v)
    return v


@pytest.fixture
def gervasio(v):
    return Entity.objects.get(label="Gervasio de Matino")


@pytest.fixture
def ordine(db):
    return Entity.objects.create(kind=Entity.Kind.GROUP, label="Ordine di prova")


def passi(e):
    return [m.segment for m in Mention.objects.filter(entity=e, segment__document__version__in=[in_uso(s) for s in _fonti()])
            .select_related("segment").order_by("segment__document", "segment__index")]


def _fonti():
    from apps.sources.models import Source
    return Source.objects.all()


def manda(client, url, atteso=200, metodo="post", **corpo):
    r = getattr(client, metodo)(url, corpo, format="json")
    assert r.status_code == atteso, r.content
    return r.json()


def nuova(client, persona, gruppo, atteso=201, tipo="titolo", n=0, **altro):
    return manda(client, URL, atteso, persona=persona.pk, gruppo=gruppo.pk, **{
        "indizio": {"segmento": passi(persona)[n].pk, "tipo": tipo, "nota": "come lo dice il passo"}, **altro})


def test_nessun_modulo_ne_crea(v):
    assert not Membership.objects.exists() and not Event.objects.filter(document=None).exists()


def test_una_appartenenza_ha_ruolo_periodo_passo_e_indizio(client_amministratore, gervasio, ordine):
    m = nuova(client_amministratore, gervasio, ordine, ruolo="guida", ruolo_nella_fonte="magister", da="1250", a="1266-02",
              periodo_nota="fino a Benevento", motivazione="il titolo torna")
    assert (m["ruolo_etichetta"], m["ruolo_nella_fonte"], m["certezza"]) == ("guida", "magister", "medium")
    assert m["periodo"] == {"da": "1250-01-01", "a": "1266-02-28", "origine": "studioso", "nota": "fino a Benevento"}
    assert (m["sostegno"], len(m["indizi"]), m["indizi"][0]["conta"]) == ("debole", 1, True)
    assert m["indizi"][0]["passo"] == passi(gervasio)[0].text and m["storia"][0]["che"] == "registrata"
    # si legge da tutt'e due le schede
    for e in (gervasio, ordine):
        assert [x["id"] for x in client_amministratore.get(URL, {"scheda": e.pk}).json()] == [m["id"]]


def test_periodo_aperto_e_periodo_dai_passi(client_amministratore, gervasio, ordine):
    m = nuova(client_amministratore, gervasio, ordine)
    doc = passi(gervasio)[0].document
    assert m["periodo"]["origine"] == "passi" and m["periodo"]["da"] == (doc.date_not_before and str(doc.date_not_before))
    m = manda(client_amministratore, f"{URL}{m['id']}/", metodo="patch", da="1250", a="", periodo_nota="non si sa la fine")
    assert (m["periodo"]["da"], m["periodo"]["a"]) == ("1250-01-01", None)


@pytest.mark.parametrize("cambio, dice", [
    ({"indizio": None}, "almeno un passo"),
    ({"indizio": {"tipo": "titolo", "nota": ""}}, "serve una nota"),
    ({"indizio": {"tipo": "copresenza", "nota": "insieme"}}, "tipo di indizio"),
    ({"certezza": "high"}, "non può essere alta"),
    ({"ruolo": "re"}, "ruolo sconosciuto"),
    ({"da": "1250"}, "per il periodo serve una nota"),
    ({"da": "1260", "a": "1250", "periodo_nota": "x"}, "prima dell'inizio"),
])
def test_che_cosa_non_si_registra(client_amministratore, gervasio, ordine, cambio, dice):
    if isinstance(cambio.get("indizio"), dict):
        cambio = {"indizio": {"segmento": passi(gervasio)[0].pk, **cambio["indizio"]}}
    assert dice in nuova(client_amministratore, gervasio, ordine, atteso=400, **cambio)["errore"]
    assert not Membership.objects.exists() and not Indizio.objects.exists()


def test_solo_persone_in_gruppi_e_solo_passi_che_li_citano(client_amministratore, gervasio, ordine):
    luogo = Entity.objects.filter(kind="place").first()
    assert "gruppo o a un'istituzione" in nuova(client_amministratore, gervasio, luogo, atteso=400)["errore"]
    altro = next(s for s in passi(Entity.objects.get(label="Corradino")) if s not in passi(gervasio))
    r = nuova(client_amministratore, gervasio, ordine, atteso=400, indizio={"segmento": altro.pk, "tipo": "titolo", "nota": "x"})
    assert "non cita né la persona né il gruppo" in r["errore"]


def test_la_certezza_alta_vuole_indizi_diversi_e_nessuno_contrario(client_amministratore, gervasio, ordine):
    m = nuova(client_amministratore, gervasio, ordine, tipo="giuramento")
    qui, p = f"{URL}{m['id']}/", passi(gervasio)
    assert len({s.pk for s in p}) >= 2
    altro = next(s for s in p if s.pk != p[0].pk)
    manda(client_amministratore, f"{qui}indizi/", segmento=altro.pk, tipo="giuramento", nota="lo ripete")
    manda(client_amministratore, qui, 400, "patch", certezza="high")
    m = manda(client_amministratore, f"{qui}indizi/", segmento=altro.pk, tipo="servizio", nota="combatte con loro")
    assert m["sostegno"] == "concordi"
    assert manda(client_amministratore, qui, metodo="patch", certezza="high")["certezza"] == "high"
    # togliere la prova che la regge non si può, finché la certezza è alta
    servizio = next(i for i in m["indizi"] if i["tipo"] == "servizio")
    manda(client_amministratore, f"{qui}togli-indizio/", 400, indizio=servizio["id"])
    # un passo contrario la abbassa, e si vede
    m = manda(client_amministratore, f"{qui}indizi/", segmento=p[0].pk, tipo="altro", nota="lo dice nemico", contrario=True)
    assert (m["certezza"], m["contrari"], m["sostegno"]) == ("medium", 1, "concordi")


def test_ritirata_resta_scritta_e_non_blocca_piu(client_amministratore, gervasio, ordine):
    m = nuova(client_amministratore, gervasio, ordine)
    qui = f"{URL}{m['id']}/"
    assert "c'è già" in nuova(client_amministratore, gervasio, ordine, atteso=400)["errore"]
    manda(client_amministratore, f"{qui}togli-indizio/", 400, indizio=m["indizi"][0]["id"])      # l'unico a favore
    assert problemi(gervasio, "place")
    manda(client_amministratore, f"{qui}ritira/", 400, motivo=" ")
    m = manda(client_amministratore, f"{qui}ritira/", motivo="è un omonimo")
    assert (m["stato"], m["storia"][-1]["motivo"]) == ("ritirata", "è un omonimo") and not problemi(gervasio, "place")
    manda(client_amministratore, qui, 400, "patch", ruolo="guida")
    assert manda(client_amministratore, f"{qui}ripristina/")["stato"] == "attiva"


def test_scrive_solo_un_amministratore(client_studioso, client_amministratore, gervasio, ordine):
    nuova(client_studioso, gervasio, ordine, atteso=403)
    m = nuova(client_amministratore, gervasio, ordine)
    assert client_studioso.get(URL, {"scheda": gervasio.pk}).json()[0]["id"] == m["id"]
    manda(client_studioso, f"{URL}{m['id']}/ritira/", 403, motivo="x")


@pytest.fixture
def relazione(gervasio, ordine):
    """Come la leggerebbe il modulo: un'inferenza da rivedere."""
    return Factoid.objects.create(kind=Factoid.Kind.RELATION, segment=passi(gervasio)[0], subject=gervasio, obj=ordine,
                                  relation_type=tipo_del_vocabolario("membro-di"), provenance=Provenance.INFERENCE, resp="prova")


def test_una_relazione_letta_si_propone_e_non_diventa_appartenenza_da_se(client_amministratore, gervasio, ordine, relazione):
    p = client_amministratore.get(f"{URL}possibili/", {"scheda": ordine.pk}).json()
    assert [(x["fattoide"], x["ruolo"]) for x in p] == [(relazione.pk, "membro")] and not Membership.objects.exists()
    m = nuova(client_amministratore, gervasio, ordine, indizio={"fattoide": relazione.pk})
    relazione.refresh_from_db()
    assert (m["sostegno"], relazione.status) == ("dichiarata", ReviewStatus.VALIDATED)
    assert client_amministratore.get(f"{URL}possibili/", {"scheda": ordine.pk}).json() == []
    # rifiutata la relazione, l'indizio non conta più
    Factoid.objects.filter(pk=relazione.pk).update(status=ReviewStatus.REJECTED)
    m = client_amministratore.get(URL, {"scheda": ordine.pk}).json()[0]
    assert (m["sostegno"], m["indizi"][0]["conta"]) == ("senza", False)


def test_chi_visita_legge_le_attive_senza_note_ne_nomi(client_amministratore, gervasio, ordine):
    Mention.objects.create(segment=passi(gervasio)[0], entity=ordine, start=0, end=3, surface="ord", provenance="prov-edition", resp="x")
    m = nuova(client_amministratore, gervasio, ordine, motivazione="appunto")
    pubblica = profilo(gervasio, senza_rifiutate=True)["appartenenze"][0]
    assert (pubblica["motivazione"], pubblica["indizi"][0]["nota"]) == ("", "")
    assert not {"storia", "creata_da"} & set(pubblica) and "da_chi" not in pubblica["indizi"][0]
    manda(client_amministratore, f"{URL}{m['id']}/ritira/", motivo="no")
    assert profilo(gervasio, senza_rifiutate=True)["appartenenze"] == [] and len(profilo(gervasio)["appartenenze"]) == 1


# ------------------------------------------------------------------ eventi
@pytest.fixture
def battaglia(client_amministratore, gervasio):
    s = passi(gervasio)[0]
    altri = Mention.objects.filter(segment=s).exclude(entity=gervasio).exclude(entity__kind="place")
    voci = [{"scheda": gervasio.pk, "ruolo": "guida", "parte": "Svevi"}, *({"scheda": m.entity_id, "parte": "Svevi"} for m in altri)]
    return manda(client_amministratore, EVENTI, 201, tipo="battaglia", nome="Battaglia di prova", segmento=s.pk, da="1266-02-26",
                 partecipanti=voci)


def test_un_evento_raccoglie_partecipanti_da_piu_passi(client_amministratore, battaglia, gervasio):
    assert battaglia["periodo"] == {"da": "1266-02-26", "a": "1266-02-26", "origine": "studioso"}
    corrado = Entity.objects.get(label="Corrado Capece")
    qui, s = f"{EVENTI}{battaglia['id']}/", passi(corrado)[0]
    e = manda(client_amministratore, f"{qui}partecipanti/", segmento=s.pk, partecipanti=[{"scheda": corrado.pk, "ruolo": "vittima", "parte": "Angioini"}])
    assert {(p["scheda"]["label"], p["ruolo"], p["parte"]) for p in e["partecipanti"]} >= {
        ("Gervasio de Matino", "guida", "Svevi"), ("Corrado Capece", "vittima", "Angioini")}
    assert [x["id"] for x in client_amministratore.get(EVENTI, {"scheda": corrado.pk}).json()] == [battaglia["id"]]
    assert [x["id"] for x in client_amministratore.get(EVENTI, {"q": "di prova"}).json()] == [battaglia["id"]]
    # chi non è citato nel passo non vi si mette
    manda(client_amministratore, f"{qui}partecipanti/", 400, segmento=s.pk, partecipanti=[{"scheda": Entity.objects.get(label="Iacopo").pk}])


def test_gli_eventi_non_si_mescolano_agli_atti(v, client_amministratore, battaglia, gervasio):
    atti = fattoidi("partecipazione")
    assert atti.count() == 1 and atti.get().event.document_id
    p = profilo(gervasio)
    assert (p["atti_totale"], [e["nome"] for e in p["eventi"]]) == (1, ["Battaglia di prova"])
    quanti = Factoid.objects.filter(event_id=battaglia["id"]).count()
    applica(v)                                                          # il modulo rilanciato non li tocca
    assert Factoid.objects.filter(event_id=battaglia["id"]).count() == quanti


def test_tolto_l_ultimo_partecipante_l_evento_non_c_e_piu(client_amministratore, battaglia):
    qui = f"{EVENTI}{battaglia['id']}/togli-partecipante/"
    for p in battaglia["partecipanti"]:
        esito = manda(client_amministratore, qui, partecipazione=p["id"])
    assert esito == {"evento": None} and not Event.objects.filter(pk=battaglia["id"]).exists()


# ------------------------------------------------------------------ riletture e versioni nuove
def _altra_versione(fonte, tmp_path, cambia):
    f = tmp_path / "nuova.xml"
    f.write_text(cambia((FIXTURES / "textor_relazioni.xml").read_text(encoding="utf-8")).replace("2026-12-01", "2026-12-20"), encoding="utf-8")
    return import_version(fonte, f)


def test_indizi_ed_eventi_seguono_il_passo_in_una_rilettura(v, client_amministratore, gervasio, ordine, battaglia, relazione):
    m = nuova(client_amministratore, gervasio, ordine, indizio={"fattoide": relazione.pk})
    prima = Indizio.objects.get().segment_id
    rielabora_versione(v, completa=True)
    i = Indizio.objects.get()
    assert i.segment_id not in (None, prima) and i.fattoide.segment_id == i.segment_id
    ora = client_amministratore.get(URL, {"scheda": gervasio.pk}).json()[0]
    assert (ora["id"], ora["sostegno"]) == (m["id"], "dichiarata")
    e = client_amministratore.get(EVENTI, {"scheda": gervasio.pk}).json()
    assert [(x["id"], len(x["partecipanti"])) for x in e] == [(battaglia["id"], len(battaglia["partecipanti"]))]


@pytest.mark.parametrize("dove", [("heredes <persName", "heredes quidam <persName"), (" venit. Ibi", " venit subito. Ibi")],
                         ids=["documento uguale", "documento cambiato"])
def test_una_versione_nuova_non_raddoppia_ne_perde(dove, fonte, tmp_path, client_amministratore, gervasio, ordine, battaglia, relazione, v):
    # due eventi nello stesso passo, con la stessa persona e lo stesso ruolo, restano due
    s = passi(gervasio)[0]
    manda(client_amministratore, EVENTI, 201, tipo="assedio", nome="Assedio di prova", segmento=s.pk, partecipanti=[{"scheda": gervasio.pk, "ruolo": "guida", "parte": "Svevi"}])
    nuova(client_amministratore, gervasio, ordine, indizio={"fattoide": relazione.pk})
    v2 = _altra_versione(fonte, tmp_path, lambda t: t.replace(*dove))
    assert in_uso(fonte) == v2 and v2.pk != v.pk
    i = Indizio.objects.get()
    assert i.segment.document.version_id == v2.pk and i.fattoide.segment_id == i.segment_id
    e = client_amministratore.get(EVENTI, {"scheda": gervasio.pk}).json()
    assert sorted((x["nome"], len(x["partecipanti"])) for x in e) == [
        ("Assedio di prova", 1), ("Battaglia di prova", len(battaglia["partecipanti"]))]
    assert Event.objects.filter(document=None).count() == 2


def test_un_indizio_che_la_fonte_non_dice_piu_resta_scritto_e_non_conta(fonte, tmp_path, client_amministratore, gervasio, ordine, v):
    nuova(client_amministratore, gervasio, ordine)
    testo = Indizio.objects.get().passo
    v2 = _altra_versione(fonte, tmp_path, lambda t: t.replace(
        "Ibi <persName", "Omnino alia verba hic posita sunt, nihil de illo viro narrantur; ").replace(
            'key="Gervasio de Matino" ref="#persona-3">Gervasius</persName>, mil., castellanus castri', "finis et aliud castrum", 1))
    assert in_uso(fonte) == v2
    m = client_amministratore.get(URL, {"scheda": gervasio.pk}).json()[0]
    assert (m["sostegno"], m["indizi"][0]["conta"], m["indizi"][0]["passo"]) == ("senza", False, testo)
    assert LavoroNonRitrovato.objects.filter(versione=v2, tipo="indizio").count() == 1
    assert profilo(gervasio, senza_rifiutate=True)["appartenenze"] == []
