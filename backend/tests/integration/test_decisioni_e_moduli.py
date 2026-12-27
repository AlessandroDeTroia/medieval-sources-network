"""Tutti i moduli tengono conto delle decisioni già prese, delle unioni e delle divisioni (REQ-ARR-38).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
import re
from datetime import date
from pathlib import Path

import pytest
from django.utils import timezone

from apps.factoids import citazioni
from apps.factoids.models import Factoid, Mention, PropostaMenzione, Provenance, ReviewStatus
from apps.prosopography import geonames, regesta, unioni
from apps.prosopography.confronto import confronta
from apps.prosopography.decisioni import Decisioni, togli_superate
from apps.prosopography.divisioni import DIVISA_DA
from apps.prosopography.models import Arricchimento, DatoEsterno, DecisionePersonale, Entity, ExternalId, Proposta
from apps.prosopography.tipo import cambia_tipo
from apps.prosopography.vista import applica_proposta, separa_comune
from apps.prosopography.wikidata import aggiorna, identificate
from apps.quality.models import Anomaly
from apps.quality.portal import duplicates
from apps.sources import non_marcate
from apps.sources.concordanze import _atti
from tests.integration.test_confronto_luoghi import due_fonti  # noqa: F401
from tests.integration.test_disambiguazione import avvia as disambigua
from tests.integration.test_disambiguazione import troia  # noqa: F401
from tests.integration.test_geonames import Finto, lancia, riga
from tests.integration.test_non_marcati import PASSO, lavoro, v1  # noqa: F401
from tests.integration.test_tipo_citazioni import avvia as controlla_tipi
from tests.integration.test_tipo_citazioni import proposta, saba, senza_rete  # noqa: F401
from tests.integration.test_wikidata import risposte
from tests.unit.test_wikidata import claim, elemento

pytestmark = [pytest.mark.django_db, pytest.mark.req("REQ-ARR-38")]
IN_ATTESA, RIFIUTATA = "in attesa", "rifiutata"


def scheda(label, kind="person", **kw):
    return Entity.objects.create(kind=kind, label=label, **kw)


def riunisci(variante, principale):
    unioni.riconduci(variante, principale, "admin", "stessa cosa")
    variante.refresh_from_db(), principale.refresh_from_db()


def confronto(fonte, chi):
    return confronta(Arricchimento.objects.create(modulo="confronto-fonte-schede", parametri={"fonte": fonte.pk}, avviato_da=chi))


def coppie():
    return {frozenset((p.entita.label, p.bersaglio.label)) for p in Proposta.objects.filter(tipo="unisci", stato=IN_ATTESA)}


# ------------------------------------------------------------------ le decisioni sulle schede
def test_un_rifiuto_vale_anche_dopo_un_unione(amministratore):
    a, b, c = scheda("A"), scheda("B"), scheda("C")
    Proposta.objects.create(autore=amministratore, entita=a, bersaglio=b, tipo="unisci", stato=RIFIUTATA)
    assert not Decisioni().gia_decisa(c.pk, b.pk)
    riunisci(a, c)
    assert Decisioni().tenute_distinte(c.pk, b.pk)
    riunisci(b, c)                                                     # deciso dopo: vale l'unione, ed è una scheda sola
    d = Decisioni()
    assert not d.distinte and d.gia_decisa(a.pk, b.pk)


@pytest.mark.parametrize("come", ["dalla scheda", "proposta", "proposta di prima", "anomalia"])
def test_ogni_separazione_si_ricorda(amministratore, come):
    a, b = scheda("Riccardo de Rebursa"), scheda("Riccardus de Rebursa")
    riunisci(a, b)
    if come == "dalla scheda":
        separa_comune(a, amministratore, "sono due")
    elif come == "anomalia":
        unioni.tieni_distinte(a, b, "admin", "sono due")
    else:
        applica_proposta(Proposta.objects.create(autore=amministratore, entita=a, tipo="separa"), amministratore, True, "")
        a.refresh_from_db()
        assert a.attrs["storia"][-1]["da_scheda"] == b.pk
        if come == "proposta di prima":                                # la storia non diceva ancora da quale scheda
            del a.attrs["storia"][-1]["da_scheda"]
            a.save()
    assert Decisioni().tenute_distinte(a.pk, b.pk)
    assert not duplicates({})


def test_le_decisioni_personali_contano_solo_per_chi_le_ha_prese(amministratore, studioso):
    a, b, c = scheda("A"), scheda("B"), scheda("C")
    DecisionePersonale.objects.create(utente=amministratore, entita=a, bersaglio=b, tipo="unisci", ambito="identita")
    DecisionePersonale.objects.create(utente=amministratore, entita=c, tipo="includi", ambito="reti")
    d = Decisioni(amministratore)
    assert d.gia_decisa(a.pk, b.pk) and not d.tenute_distinte(a.pk, b.pk) and d.esclusione_gia_decisa(c.pk)
    assert not Decisioni(studioso).gia_decisa(a.pk, b.pk) and not Decisioni().esclusione_gia_decisa(c.pk)


def test_dopo_un_unione_automatica_le_decisioni_seguono_la_principale():
    a, b, c = scheda("A"), scheda("B"), scheda("C")
    separata = {"storia": [{"tipo": "separa", "bersaglio": b.pk}]}
    Entity.objects.filter(pk=a.pk).update(attrs=separata)
    d = Decisioni()
    d.unite(a.pk, c.pk)
    assert d.tenute_distinte(c.pk, b.pk) and d.scheda(a.pk) == c.pk


def test_l_unione_automatica_non_rifa_cio_che_si_e_rifiutato(amministratore, monkeypatch):
    a, b = scheda("Riccardo de Rebursa"), scheda("Riccardus de Rebursa")
    monkeypatch.setattr("apps.sources.opzioni.valori", lambda *_: {
        "unione_automatica": True, "soglia_unione_automatica": .9, "verso_unione": ["anzianita"]})
    trovata = Anomaly(rule="duplicato_candidato", evidence={"entita": [a.pk, b.pk], "etichette": [a.label, b.label], "probabilita": .97})
    p = Proposta.objects.create(autore=amministratore, entita=a, bersaglio=b, tipo="unisci", stato=RIFIUTATA)
    assert unioni.unioni_automatiche([trovata]) == []
    p.delete()
    assert len(unioni.unioni_automatiche([trovata])) == 1


# ------------------------------------------------------------------ confronto di una fonte con le schede
def test_confronto(amministratore, fonte, due_fonti):  # noqa: F811
    s = due_fonti
    esculum = scheda("Asculum vetus", "place")
    # Ascoli ed Esculum rifiutate quando Esculum era un'altra scheda; Lucera e Luceria separate a mano
    Proposta.objects.create(autore=amministratore, entita=s["Ascoli"], bersaglio=esculum, tipo="unisci", stato=RIFIUTATA)
    riunisci(esculum, s["Esculum"])
    riunisci(s["Luceria"], s["Lucera"])
    separa_comune(s["Luceria"], amministratore, "altro luogo")
    esito = confronto(fonte, amministratore)
    assert coppie() == {frozenset(("milites Lucerie", "milites Luceriae"))}
    assert esito["luoghi_e_gruppi_gia_proposti_o_decisi"] == 2


def test_confronto_non_propone_di_escludere_chi_si_e_tenuto(amministratore, fonte, versione):
    from apps.sources.models import Segment
    seg = Segment.objects.filter(document__version=versione).first()
    schede = {n: scheda(n) for n in ("Theutonicus", "Italicus", "Universitas", "Cisterciensis")}
    for n, e in schede.items():
        Mention.objects.create(segment=seg, entity=e, start=0, end=3, surface=n, provenance=Provenance.EDITION, resp="x")
    variante = scheda("variante")
    riunisci(variante, schede["Theutonicus"])
    Proposta.objects.create(autore=amministratore, entita=variante, tipo="escludi", stato=RIFIUTATA)
    Proposta.objects.create(autore=amministratore, entita=schede["Italicus"], tipo="includi", stato="accettata")
    Anomaly.objects.create(code="A1", level="edizione", rule="marcatura_tipo_sospetto", target=f"entita-{schede['Universitas'].pk}",
                           message="m", decision="accettare", decision_status="rivista", version=versione)
    confronto(fonte, amministratore)
    assert [p.entita.label for p in Proposta.objects.filter(tipo="escludi", stato=IN_ATTESA)] == ["Cisterciensis"]


# ------------------------------------------------------------------ gruppi, luoghi e persone nelle citazioni
def test_tipo_citazioni_usa_il_gruppo_a_cui_il_nuovo_e_stato_unito(amministratore, fonte, saba):  # noqa: F811
    controlla_tipi(fonte, amministratore)
    citazioni.decidi(proposta(saba, 0, "Gallicorum"), amministratore, True)
    francesi = Entity.objects.get(label="Francesi")
    riunisci(francesi, saba["franchi"])
    esito = controlla_tipi(fonte, amministratore)
    assert esito["gruppi_nuovi_proposti"] == 0 and proposta(saba, 3, "Gallicos").entita == saba["franchi"]


def test_tipo_citazioni_non_rimette_in_discussione_il_tipo_deciso(amministratore, fonte, saba):  # noqa: F811
    francia = saba["francia"]
    Entity.objects.filter(pk=francia.pk).update(kind="group")
    cambia_tipo(francia, "place", amministratore, "è il regno, sempre")
    esito = controlla_tipi(fonte, amministratore)
    assert proposta(saba, 0, "Gallicorum") is None and proposta(saba, 3, "Gallicos") is None
    assert esito["gia_proposte_o_rifiutate"] == 2 and "da_guardare" not in esito


def test_tipo_citazioni_non_ripropone_la_marcatura_rifiutata(amministratore, fonte, saba):  # noqa: F811
    m = saba[2, "Franciam"]                                            # il gruppo, che il modulo vuole ricondurre al luogo
    Mention.objects.create(segment=m.segment, entity=saba["francia"], start=m.start, end=m.end, surface=m.surface,
                           provenance=Provenance.INFERENCE, resp="modulo", status=ReviewStatus.REJECTED)
    controlla_tipi(fonte, amministratore)
    assert proposta(saba, 2, "Franciam") is None and proposta(saba, 0, "Gallicorum") is not None


# ------------------------------------------------------------------ menzioni tra schede omonime
def test_disambiguazione_non_sposta_le_citazioni_di_schede_divise(amministratore, fonte, troia):  # noqa: F811
    assert disambigua(fonte, amministratore)["di_cui_correzioni"] == 1
    Entity.objects.filter(pk=troia["asia"].pk).update(attrs={DIVISA_DA: troia["puglia"].pk})
    esito = disambigua(fonte, amministratore)
    assert esito["di_cui_correzioni"] == 0 and esito["gia_proposte_o_rifiutate"] == 1


def test_disambiguazione_non_ripropone_la_menzione_rifiutata(amministratore, fonte, troia):  # noqa: F811
    a = troia["nudo"].text.index("Troie")
    assert disambigua(fonte, amministratore) and PropostaMenzione.objects.filter(segmento=troia["nudo"], start=a).exists()
    Mention.objects.create(segment=troia["nudo"], entity=troia["puglia"], start=a, end=a + 5, surface="Troie",
                           provenance=Provenance.INFERENCE, resp="non-marcati 1", status=ReviewStatus.REJECTED)
    disambigua(fonte, amministratore)
    assert not PropostaMenzione.objects.filter(segmento=troia["nudo"], start=a).exists()


# ------------------------------------------------------------------ nomi non marcati
def test_non_marcati_rispetta_una_proposta_rifiutata(amministratore, fonte, v1):  # noqa: F811
    seg = v1.documents.order_by("pk").first().segments.get(index=999)
    gervasio, altra = Entity.objects.get(label="Gervasio de Matino"), scheda("Gervasius")
    a = PASSO.index("Gervasio")
    p = citazioni.proponi(amministratore, seg, a, a + len("Gervasio de Matino"), altra)
    citazioni.decidi(p, amministratore, False, "non è quel Gervasio")
    riunisci(altra, gervasio)                                          # la scheda rifiutata ora è questa
    non_marcate.cerca(lavoro(fonte, amministratore))
    assert not Mention.objects.filter(segment=seg, entity=gervasio).exists()


def test_una_marcatura_rifiutata_non_insegna_una_forma(v1):  # noqa: F811
    m = Mention.objects.filter(entity__label="Gervasio de Matino").first()
    altra = Mention.objects.create(segment=m.segment, entity=m.entity, start=0, end=4, surface="Forma Sbagliata",
                                   provenance=Provenance.EDITION, resp="x")
    assert "Forma Sbagliata" in non_marcate.forme_note()[m.entity_id][1]
    Mention.objects.filter(pk=altra.pk).update(status=ReviewStatus.REJECTED)
    assert "Forma Sbagliata" not in non_marcate.forme_note()[m.entity_id][1]


# ------------------------------------------------------------------ archivi esterni
def test_wikidata_segue_le_unioni(amministratore):
    a, b, madre = scheda("Manfredi"), scheda("Manfredus"), scheda("Bianca")
    for e, q in ((b, "Q10"), (madre, "Q20")):
        ExternalId.objects.create(entity=e, scheme="wikidata", value=q)
    dati = risposte({"Q10": elemento(P25=[claim("P25", {"id": "Q20"})], P214=[claim("P214", "123")]), "Q20": elemento()})
    aggiorna(dati, 0)
    riunisci(b, a)
    assert identificate() == {"Q10": a.pk, "Q20": madre.pk}
    aggiorna(dati, 0)
    assert not DatoEsterno.objects.filter(entita=b).exists()           # niente doppioni rimasti sulla variante
    viaf = DatoEsterno.objects.get(tipo="identificativo")
    assert viaf.entita == a and viaf.stato == "proposta"
    viaf.stato, viaf.elemento = "rifiutato", "Q99"                     # rifiutato quando si leggeva da un altro elemento
    viaf.save()
    assert aggiorna(dati, 0)["gia_decisi"] == 1
    riunisci(madre, a)                                                 # due elementi, una scheda: nessuno è figlio di sé stesso
    aggiorna(dati, 0)
    assert not DatoEsterno.objects.filter(stato="proposta").exists()
    ExternalId.objects.filter(value="Q10").update(ignored=True)
    assert "Q10" not in identificate()


def test_geonames_non_ripropone_il_codice_messo_da_parte(versione):
    from apps.sources.models import Segment
    seg = Segment.objects.filter(document__version=versione).first()
    t = scheda("Troia", "place")
    for e in (t, scheda("Foggia", "place", latitude=41.46, longitude=15.54), scheda("Lucera", "place", latitude=41.51, longitude=15.33)):
        Mention.objects.create(segment=seg, entity=e, surface=e.label, start=0, end=1)
    f = Finto(riga(3165071, "Troia", 41.36, 15.31))
    x = ExternalId.objects.create(entity=t, scheme="geonames", value="https://sws.geonames.org/3165071/", ignored=True)
    assert lancia(f)["proposte"] == 0
    x.delete()
    assert lancia(f, rileggi=True)["proposte"] == 1
    variante = scheda("Troja", "place", merged_into=t)                 # identificata dalla scheda unita: si legge quella
    ExternalId.objects.create(entity=variante, scheme="geonames", value="3165071")
    assert lancia(f)["con_coordinate"] == 1 and geonames.MODULO in Entity.objects.get(pk=t.pk).attrs["coordinate"]["modulo"]


def test_geonames_da_wikidata_non_riprende_il_codice_scartato():
    napoli = scheda("Napoli", "place")
    ExternalId.objects.create(entity=napoli, scheme="wikidata", value="Q2634")
    valori = [{"rank": "normal", "mainsnak": {"datavalue": {"value": v}}} for v in ("1", "2", "3")]

    def fetch(ids):
        return {"entities": {"Q2634": {"claims": {"P1566": valori}}}}
    regesta.collega_geonames(fetch=fetch, pause=0, today=date(2026, 12, 27))
    ExternalId.objects.filter(entity=napoli, value="1").update(ignored=True)
    DatoEsterno.objects.create(entita=napoli, archivio="geonames", elemento="2", letto_il=timezone.now(), proprieta="geonameId",
                               tipo="luogo", stato="rifiutato")
    for _ in range(2):
        regesta.collega_geonames(fetch=fetch, pause=0, today=date(2026, 12, 27))
        assert sorted(napoli.external_ids.filter(scheme="geonames").values_list("value", "ignored")) == [("1", True), ("3", False)]


# ------------------------------------------------------------------ concordanze e relazioni
def test_concordanze_con_le_schede_unite(versione):
    m = Mention.objects.filter(segment__document__version=versione, entity__kind="person").first()
    principale = scheda("Theobaldus de Prova")
    riunisci(m.entity, principale)

    def persone():
        return next(a for a in _atti([versione.pk]) if a.id == m.segment.document_id).persone
    from rfm import abbinamento
    chiave = abbinamento.analizza(principale.label).chiave
    assert chiave in persone()
    Mention.objects.filter(entity=m.entity).update(status=ReviewStatus.REJECTED)
    assert chiave not in persone()


def test_relazioni_tra_schede_unite(v1, client_amministratore):  # noqa: F811
    from apps.factoids.relazioni import applica
    from config.coda import da_decidere
    applica(v1)
    r = Factoid.objects.filter(kind="relazione", obj__kind="person").select_related("subject", "obj").first()
    prima, chiave = da_decidere()["relazioni"], f"relazione:{r.pk}"

    def in_coda():
        return {v["voce"] for v in client_amministratore.get("/api/proposte/coda/?tipi=relazione&quante=100").json()["risultati"]}
    assert chiave in in_coda()
    riunisci(r.subject, r.obj)
    assert chiave not in in_coda() and da_decidere()["relazioni"] < prima
    unioni.tieni_distinte(r.subject, r.obj, "admin", "no")
    assert chiave in in_coda()                                         # annullata l'unione, la relazione si decide di nuovo
    s, o = Entity.objects.get(pk=r.subject_id), Entity.objects.get(pk=r.obj_id)
    riunisci(s, o)
    applica(v1)
    assert not Factoid.objects.filter(pk=r.pk).exists()
    assert not [f for f in Factoid.objects.filter(kind="relazione") if Decisioni().scheda(f.subject_id) == Decisioni().scheda(f.obj_id)]


# ------------------------------------------------------------------ la casella: escono le proposte superate
def proponi(chi, a, b, modulo=True):
    return Proposta.objects.create(autore=chi, entita=a, bersaglio=b, tipo="unisci",
                                   avvisi=[{"modulo": "confronto-fonte-schede"}] if modulo else [])


def test_una_decisione_toglie_le_proposte_superate(amministratore, client_amministratore):
    a, b, c = scheda("A"), scheda("B"), scheda("C")
    prima, stessa, resta = proponi(amministratore, a, b), proponi(amministratore, c, b), proponi(amministratore, a, c)
    mia = proponi(amministratore, b, a, modulo=False)
    r = client_amministratore.post("/api/proposte/coda/decidi/", {"voci": [f"scheda:{prima.pk}"], "esito": "accetta"}, format="json").json()
    # A è B: «C con B» e «A con C» sono la stessa domanda, ne resta una; quella scritta da una persona non si tocca
    assert r["chiuse"] == [f"scheda:{resta.pk}"]
    assert set(Proposta.objects.filter(stato=IN_ATTESA).values_list("pk", flat=True)) == {stessa.pk, mia.pk}


def test_accettare_una_proposta_vecchia_non_disfa_un_unione(amministratore):
    a, b, c = scheda("A"), scheda("B"), scheda("C")
    p = proponi(amministratore, a, b)
    riunisci(a, c)
    applica_proposta(p, amministratore, True, "")
    for e in (a, b, c):
        e.refresh_from_db()
    assert a.merged_into == c and c.merged_into == b                   # si uniscono le due schede principali


def test_separare_dalla_scheda_pulisce_la_casella(amministratore, client_amministratore):
    a, b, c = scheda("A"), scheda("B"), scheda("C")
    riunisci(a, b)
    altra = proponi(amministratore, a, c)
    assert client_amministratore.post(f"/api/entita/{a.pk}/separa/", {"motivo": "due"}, format="json").status_code == 200
    assert Proposta.objects.filter(pk=altra.pk).exists()
    p = proponi(amministratore, a, b)
    assert togli_superate() == {"scheda": [p.pk]}


def test_citazioni_superate(amministratore, fonte, saba, client_amministratore):  # noqa: F811
    controlla_tipi(fonte, amministratore)
    gallici, gallos = proposta(saba, 0, "Gallicorum"), proposta(saba, 3, "Gallicos")
    assert togli_superate() == {}
    Mention.objects.filter(pk=saba[0, "Gallicorum"].pk).update(status=ReviewStatus.VALIDATED)
    assert togli_superate() == {"citazione": [gallici.pk]}
    r = client_amministratore.post(f"/api/entita/{saba['francia'].pk}/tipo/", {"tipo": "group", "motivo": "sono i Francesi"}, format="json")
    assert r.status_code == 200 and not PropostaMenzione.objects.filter(pk=gallos.pk).exists()


def test_parentela_superata_resta_da_leggere(amministratore):
    a, b, figlio = scheda("A"), scheda("B"), scheda("F")
    d = {"archivio": "wikidata", "elemento": "Q1", "letto_il": timezone.now(), "tipo": "parentela", "stato": "proposta"}
    con_se = DatoEsterno.objects.create(entita=a, oggetto=b, proprieta="P3373", rapporto="fratello o sorella", **d)
    nota = DatoEsterno.objects.create(entita=figlio, oggetto=a, proprieta="P22", rapporto="padre", **d)
    assert togli_superate() == {}
    riunisci(a, b)
    assert togli_superate() == {"wikidata": [con_se.pk]}
    con_se.refresh_from_db(), nota.refresh_from_db()
    assert con_se.stato == "informativo" and nota.stato == "proposta"


# ------------------------------------------------------------------ la regola vale anche per i moduli futuri
def test_i_moduli_creano_proposte_solo_dal_punto_comune():
    """Chi scrive un modulo nuovo passa da ``Decisioni.proponi_…`` o da ``DecisioniSulPasso.salva``: qui si vede se non lo fa."""
    ammessi = {"prosopography/decisioni.py", "sources/decisioni.py",           # il punto comune
               "factoids/citazioni.py", "sources/conservazione.py"}           # proposte di una persona, e il loro trasferimento
    app = Path(__file__).resolve().parents[2] / "apps"
    crea = re.compile(r"\bProposta(Menzione)?\.objects\.(bulk_create|create|get_or_create|update_or_create)\(")
    fuori = {str(f.relative_to(app)) for f in app.rglob("*.py") if crea.search(f.read_text(encoding="utf-8"))} - ammessi
    assert not fuori, f"proposte create senza guardare le decisioni già prese: {sorted(fuori)}"
