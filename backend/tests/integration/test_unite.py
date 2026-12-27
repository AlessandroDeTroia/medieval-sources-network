"""Più persone in una scheda sola, dal controllo alla divisione e al suo effetto sulla rete (REQ-VAL-22).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from collections import Counter
from datetime import date
from types import SimpleNamespace

import pytest

from apps.factoids.models import Factoid, Mention, PropostaMenzione
from apps.prosopography.decisioni import Decisioni
from apps.prosopography.divisioni import coppie_divise, dividi, riunisci
from apps.prosopography.models import DatoEsterno, Entity
from apps.quality import unite
from apps.quality.controls import validate_portal
from apps.quality.models import Anomaly
from apps.sources import opzioni
from apps.sources.models import Document, Segment, SourceVersion
from apps.sources.services import rielabora_versione

pytestmark = pytest.mark.req("REQ-VAL-22")
R = ("rule", "abbinamento-persone")


@pytest.fixture
def carte(fonte):
    """Un cartulario: ``carte(anno, nomi…)`` aggiunge un documento di una frase che cita quelle schede."""
    v = SourceVersion.objects.create(source=fonte, sha256="1" * 64, outcome="accettato", file_path="x")
    schede = {}

    def scheda(nome, tipo="person", **campi):
        if nome not in schede:
            schede[nome] = Entity.objects.create(kind=tipo, label=nome, **campi)
        return schede[nome]

    def carta(anno, *nomi, prima="", luoghi=()):
        n = Document.objects.count()
        d = Document.objects.create(version=v, xml_id=f"d{n}", title=f"carta {n}",
                                    date_not_before=date(anno, 1, 1) if anno else None,
                                    date_not_after=date(anno, 12, 31) if anno else None)
        testo = prima
        posti = []
        for nome, tipo in [*((x, "person") for x in nomi), *((x, "place") for x in luoghi)]:
            posti.append((scheda(nome, tipo), len(testo), len(testo) + len(nome)))
            testo += nome + " "
        s = Segment.objects.create(document=d, index=0, text=testo)
        for e, a, b in posti:
            Mention.objects.create(segment=s, entity=e, surface=testo[a:b], start=a, end=b, provenance="prov-edition", resp="prova")
        return s
    carta.scheda, carta.versione, carta.schede = scheda, v, schede
    # il resto del fondo: senza, chi compare in quattro carte comparirebbe in una parte larga della fonte
    for i in range(80):
        carta(1200, f"Testis{i} de Loco{i}")
    return carta


@pytest.fixture
def omonimi(carte):
    """Iohannes Citus nel 1152–1163 e nel 1232–1279: due ambienti che non si toccano."""
    prima = [carte(a, "Iohannes Citus", "Urso Barolitanus", "Leo de Porta") for a in (1152, 1163)]
    dopo = [carte(a, "Iohannes Citus", "Risus de Marra", "Eustasius de Cannis") for a in (1232, 1250, 1279)]
    return SimpleNamespace(scheda=carte.schede["Iohannes Citus"], prima=prima, dopo=dopo, carte=carte)


def _casi(**params):
    return {f.evidence["entita"]: f for f in unite.piu_persone(params)}


def test_dal_controllo_alla_divisione_e_ritorno(omonimi, client_amministratore):
    e = omonimi.scheda
    f = Factoid.objects.create(kind="relazione", segment=omonimi.prima[0], subject=e, provenance="prov-edition", resp="x",
                               obj=omonimi.carte.schede["Leo de Porta"])
    validate_portal()
    x = Anomaly.objects.get(rule="arco_oltre_una_vita")
    assert x.target == f"entita-{e.pk}" and (x.severity, x.decision) == ("media", "accettare")
    assert "almeno 127 anni" in x.message and "1152–1163 (2 documenti) e 1232–1279 (3 documenti)" in x.message
    url = f"/api/anomalie/{x.pk}/"
    assert [s["decisione"] for s in client_amministratore.get(url).data["scelte"]] == ["accettare", "dividere", "rinviare", "rifiutare"]
    assert client_amministratore.get(url + "effetto-rete/").status_code == 400          # niente ancora da misurare

    r = client_amministratore.post(url + "decide/", {"decision": "dividere", "reason": "due generazioni"}, format="json")
    assert r.status_code == 200, r.data
    nuova = Entity.objects.get(pk=r.data["evidence"]["divisione"]["nuove"][0]["scheda"])
    assert nuova.label == "Iohannes Citus (1152–1163)" and nuova.attrs["divisa_da"] == e.pk
    assert Counter(Mention.objects.filter(segment__in=omonimi.prima).values_list("entity__label", flat=True))[nuova.label] == 2
    assert set(nuova.mentions.values_list("status", flat=True)) == {"corretto"} and e.mentions.count() == 3
    f.refresh_from_db()
    assert f.subject == nuova                                                            # la relazione segue il passo

    effetto = client_amministratore.get(url + "effetto-rete/").data
    assert [s["grado"] for s in effetto["prima"]["schede"]] == [4]
    assert [(s["id"], s["grado"]) for s in effetto["dopo"]["schede"]] == [(e.pk, 2), (nuova.pk, 2)]
    assert effetto["prima"]["schede"][0]["posti"]["betweenness"] == 1 and effetto["dopo"]["schede"][0]["betweenness"] == 0
    assert effetto["comunita"]["insieme_dopo"] == 0 and not effetto["inferenze"]

    validate_portal()                                                                    # risolta, e non si ripropone di unirle
    x.refresh_from_db()
    assert not x.active and x.decision == "dividere" and x.evidence["divisione"]
    assert not Anomaly.objects.filter(rule__in=["duplicato_candidato", "doppione_stessa_fonte"], active=True).exists()
    assert Decisioni().gia_decisa(e.pk, nuova.pk) and frozenset((e.pk, nuova.pk)) in coppie_divise()

    effetti = {s["decisione"]: s["effetto"] for s in client_amministratore.get(url).data["scelte"]}
    assert "tornano una sola" in effetti["accettare"] and "tornano una sola" not in effetti["dividere"]
    r = client_amministratore.post(url + "decide/", {"decision": "accettare", "reason": "era lo stesso"}, format="json")
    assert r.status_code == 200 and "divisione" not in r.data["evidence"]
    nuova.refresh_from_db()
    assert nuova.merged_into == e and "divisa_da" not in nuova.attrs and not coppie_divise()
    validate_portal()                                                                    # di nuovo una: si può ridividere
    x.refresh_from_db()
    assert x.active
    r = client_amministratore.post(url + "decide/", {"decision": "dividere", "reason": "no, due"}, format="json")
    assert r.data["evidence"]["divisione"]["nuove"][0]["separate"] == [nuova.pk]          # la stessa scheda, non un'altra
    nuova.refresh_from_db()
    assert nuova.merged_into is None


def test_si_divide_solo_cio_che_si_e_visto(omonimi, client_amministratore):
    validate_portal()
    x = Anomaly.objects.get(rule="arco_oltre_una_vita")
    omonimi.carte(1280, "Iohannes Citus")
    r = client_amministratore.post(f"/api/anomalie/{x.pk}/decide/", {"decision": "dividere", "reason": "x"}, format="json")
    assert r.status_code == 400 and "rieseguire i controlli" in r.data["errore"]
    assert not coppie_divise()


def test_varianti_intere_tornano_schede_e_le_altre_menzioni_le_seguono(omonimi, amministratore):
    e, carte = omonimi.scheda, omonimi.carte
    a = carte.scheda("Iohannis Citi", merged_into=e)
    b = carte.scheda("Iohanne Cito", merged_into=e)
    carte(1155, "Iohannis Citi"), carte(1156, "Iohannis Citi"), carte(1157, "Iohanne Cito")
    caso = unite.caso_di(e.pk)
    gruppi = [{"da": g[0].da, "a": g[-1].a, "menzioni": [m for x in g for m in caso.menzioni[x.documento]]} for g in caso.esito.gruppi]
    assert [len(g["menzioni"]) for g in gruppi] == [5, 3]
    fatta = dividi(e, gruppi, "admin", "prova")                    # il gruppo più citato resta: l'altro va a una scheda nuova
    a.refresh_from_db(), b.refresh_from_db()
    assert a.merged_into == b.merged_into == e and fatta["nuove"][0]["separate"] == [] and fatta["nuove"][0]["da"] == 1232
    assert riunisci(fatta, "admin", "prova") == 1

    carte(1240, "Iohannes Citus"), carte(1241, "Iohannes Citus"), carte(1242, "Iohannes Citus")
    caso = unite.caso_di(e.pk)
    gruppi = [{"da": g[0].da, "a": g[-1].a, "menzioni": [m for x in g for m in caso.menzioni[x.documento]]} for g in caso.esito.gruppi]
    dividi(e, gruppi, "admin", "prova")                            # ora il gruppo antico esce, con le sue varianti
    a.refresh_from_db(), b.refresh_from_db()
    assert a.merged_into is None and b.merged_into == a and a.mentions.count() == 4 and b.mentions.count() == 1


def test_non_contano_defunti_vita_nota_schede_escluse_e_menzioni_rifiutate(carte):
    carte(1150, "Risus de Marra"), carte(1260, "Risus de Marra", prima="filius quondam ")
    assert not _casi()
    s = carte(1260, "Risus de Marra")
    e = carte.schede["Risus de Marra"]
    assert _casi()[e.pk].evidence["postume"] == 1
    s.mentions.update(status="rifiutato")
    assert not _casi()
    s.mentions.update(status="non verificato")
    morte = DatoEsterno.objects.create(entita=e, elemento="Q1", letto_il="2026-01-01T00:00:00Z", proprieta="P570", tipo="morte",
                                       anno_da=1190, anno_a=1190)
    assert not _casi()                                             # lo dice già «menzione_dopo_la_morte»
    morte.delete()
    e.attrs["escluso_dalle_reti"] = True
    e.save()
    assert not _casi()


def test_gruppi_separati_e_il_luogo_dentro_il_nome(carte):
    nome = "Robertus de Barulo"

    def con_luogo_nel_nome(s):
        m = s.mentions.get(surface=nome)
        Mention.objects.create(segment=s, entity=carte.scheda("Barletta", "place"), surface="Barulo", start=m.start + 12, end=m.end,
                               provenance="prov-edition", resp="prova")
    for anno, compagno in ((1200, "Leo de Porta"), (1202, "Leo de Porta"), (1240, "Risus de Marra"), (1243, "Risus de Marra")):
        con_luogo_nel_nome(carte(anno, nome, compagno))
    e = carte.schede[nome]
    f = _casi()[e.pk]                                              # Barletta è nel nome di ogni Roberto: non li unisce
    assert f.rule == "attestazioni_separate" and [g["accanto"] for g in f.evidence["gruppi"]] == [["Leo de Porta"], ["Risus de Marra"]]
    assert _casi(piu_persone="arco") == {} == _casi(piu_persone="no")
    s = Segment.objects.get(document__date_not_before=date(1243, 1, 1))
    Mention.objects.create(segment=s, entity=carte.schede["Leo de Porta"], surface="Leo", start=0, end=0, provenance="prov-edition", resp="x")
    assert _casi() == {}                                           # la stessa persona accanto nei due gruppi


def test_chi_sta_dappertutto_non_lega(carte):
    nome = "Robertus Scriba"
    for anno, compagno in ((1200, "Leo de Porta"), (1202, "Leo de Porta"), (1240, "Risus de Marra"), (1243, "Risus de Marra")):
        carte(anno, nome, compagno, "Rex Karolus")
    assert _casi() == {}
    for i in range(10):
        carte(1200, "Rex Karolus")
    assert carte.schede[nome].pk in _casi()


def test_un_documento_che_separa_molte_schede_ha_forse_la_data_sbagliata(carte):
    nomi = ["Risus de Marra", "Eustasius de Cannis", "Robertus de Cataldo"]
    for n in nomi:
        carte(1265, n)
    carte(1380, *nomi)
    casi = _casi()
    assert len(casi) == 3
    f = casi[carte.schede[nomi[0]].pk]
    assert "separa da solo 3 schede; forse è sbagliata la sua data" in f.message and f.evidence["data_dubbia"]["schede"] == 3
    assert f.severity == "bassa"


def test_opzione_dal_pannello(omonimi, amministratore):
    opzioni.salva(*R, {"piu_persone": "no"}, amministratore)
    validate_portal()
    assert not Anomaly.objects.filter(rule="arco_oltre_una_vita").exists()


def test_la_divisione_resta_dopo_una_rilettura(versione):
    m = Mention.objects.filter(entity__kind="person", entity__merged_into__isnull=True).exclude(provenance="prov-inference").order_by("pk").first()
    e, posto = m.entity, (m.segment.index, m.start, m.end)
    altra = Mention.objects.filter(entity=e).exclude(pk=m.pk).first() or Mention.objects.create(
        segment=m.segment, entity=e, surface="x", start=0, end=0, provenance="prov-edition", resp="x")
    d = dividi(e, [{"da": 1200, "a": 1200, "menzioni": [m.pk]}, {"da": 1300, "a": 1300, "menzioni": [altra.pk, 0]}], "admin", "prova")
    nuova = d["nuove"][0]["scheda"]
    rielabora_versione(versione, completa=True)
    assert Mention.objects.get(entity=nuova).segment.index == posto[0]
    assert Mention.objects.filter(entity=nuova, start=posto[1], end=posto[2], status="corretto").exists()


def test_effetto_di_un_unione_e_del_suo_annullamento(omonimi, client_amministratore, amministratore):
    e, carte = omonimi.scheda, omonimi.carte
    altra = carte.scheda("Iohannis Cici")
    variante = carte.scheda("Iohannis Cicci", merged_into=altra)
    carte(1235, "Iohannis Cici", "Galterius Longus"), carte(1236, "Iohannis Cicci", "Bona de Vico")
    x = Anomaly.objects.create(code="A1", key="k", level="base dati", rule="doppione_stessa_fonte", severity="media",
                               target=f"entita-{e.pk}, entita-{altra.pk}", message="m", decision="tenere entrambi")
    url = f"/api/anomalie/{x.pk}/"
    r = client_amministratore.post(url + "decide/", {"decision": "unire", "reason": "varianti"}, format="json")
    assert r.status_code == 200, r.data
    u = r.data["evidence"]["unione"]
    effetto = client_amministratore.get(url + "effetto-rete/").data
    assert {s["id"]: s["grado"] for s in effetto["prima"]["schede"]} == {e.pk: 4, altra.pk: 2}      # con la sua variante
    assert [s["grado"] for s in effetto["dopo"]["schede"]] == [6]
    assert u["spostate"] == ([variante.pk] if u["variante"] == altra.pk else [])
    client_amministratore.post(f"/api/entita/{u['variante']}/separa/", {"motivo": "no"}, format="json")
    r = client_amministratore.get(url + "effetto-rete/")
    assert r.status_code == 400 and "annullata" in r.data["errore"]


def test_una_proposta_accettata_segue_la_scheda_divisa(omonimi, amministratore):
    m = Mention.objects.get(segment=omonimi.prima[0], entity=omonimi.scheda)
    p = PropostaMenzione.objects.create(autore=amministratore, versione=omonimi.carte.versione, segmento=m.segment, documento_xml_id="d",
                                        indice_segmento=0, start=m.start, end=m.end, testo=m.surface, entita=omonimi.scheda,
                                        stato=PropostaMenzione.Stato.ACCETTATA, menzione_creata=m)
    altre = list(Mention.objects.filter(entity=omonimi.scheda).exclude(pk=m.pk).values_list("pk", flat=True))
    d = dividi(omonimi.scheda, [{"da": 1, "a": 1, "menzioni": [m.pk]}, {"da": 2, "a": 2, "menzioni": altre}], "admin", "prova")
    p.refresh_from_db()
    assert p.entita_id == d["nuove"][0]["scheda"]
