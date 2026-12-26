"""Esportazione delle correzioni per i curatori della fonte (REQ-ARR-06): solo ciò che una persona ha deciso, sul passo
a cui si riferisce, senza i nomi di chi ha deciso.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import csv
import io
from datetime import date

import pytest

from apps.factoids import citazioni
from apps.factoids.models import Conflitto, Factoid, Mention, Provenance, RelationType, ReviewStatus
from apps.factoids.relazioni import DALLA_FONTE
from apps.prosopography.models import Entity, ExternalId
from apps.prosopography.tipo import cambia_tipo
from apps.prosopography.unioni import unisci
from apps.quality.effetti import decidi
from apps.quality.models import Anomaly
from apps.sources import correzioni
from apps.sources.models import DataNelTesto, Edizione, InvioTextor, Segment, VoceTextor

pytestmark = pytest.mark.req("REQ-ARR-06")


def _entita(ref):
    return ExternalId.objects.get(scheme="source", value=f"cronaca-prova#{ref}").entity


def _righe(v, tipo=None):
    return [c for c in correzioni.raccogli(v)[0] if tipo in (None, c.tipo)]


def _passo(v, parola):
    s = next(x for x in Segment.objects.filter(document__version=v).select_related("document").order_by("index") if parola in x.text)
    return s, s.text.index(parola)


@pytest.fixture
def pulita(versione):
    """La cronaca senza le anomalie riviste: di suo non ha correzioni."""
    assert _righe(versione) == []
    return versione


def _inferita(v, parola, entita, stato=ReviewStatus.VALIDATED):
    s, i = _passo(v, parola)
    return Mention.objects.create(segment=s, entity=entita, start=i, end=i + len(parola), surface=parola, cert="medium",
                                  provenance=Provenance.INFERENCE, resp="non-marcati v0.3", status=stato)


def test_nomi_marcati_dal_portale(pulita, studioso, amministratore):
    rex = _inferita(pulita, "rex", _entita("persona-4"))
    _inferita(pulita, "venit", _entita("persona-1"), ReviewStatus.UNREVIEWED)
    _inferita(pulita, "contra", _entita("persona-1"), ReviewStatus.REJECTED)
    _inferita(pulita, "scripsit", _entita("persona-1"), ReviewStatus.DEFERRED)
    s, i = _passo(pulita, "Manfredus cum Galvano")
    p = citazioni.proponi(studioso, s, i, i + len("Manfredus cum"), _entita("persona-2"), nota="nota mia")
    citazioni.decidi(p, amministratore, True, "si legge Galvano")
    a, b = _righe(pulita)
    assert (a.chiave, a.parole, a.motivo) == (f"citazione:{p.pk}", "Manfredus cum", "si legge Galvano")
    assert a.nell_edizione == "«Manfredus» marcato come Manfredi di Svevia (persona)"
    assert a.proposta == "Galvano Lancia (persona; voce #persona-2; Wikidata Q9000002)" and a.passo == "1" and a.decisa_il
    assert (b.chiave, b.parole, b.nell_edizione, b.certezza) == (f"menzione:{rex.pk}", "rex", "non marcato", "media")
    testo = b"".join(correzioni.esporta(pulita.source, f)[0] for f in ("csv", "html")).decode()
    assert "studioso," not in testo and "di studioso" not in testo and "admin" not in testo


def test_marcature_della_fonte_rifiutate_e_corrette(pulita):
    m = Mention.objects.filter(segment__document__version=pulita, surface="Galvano").first()
    m.status = ReviewStatus.REJECTED
    m.save()
    r, = _righe(pulita)
    assert r.tipo == "togliere" and "Galvano Lancia" in r.nell_edizione
    m.status, m.entity = ReviewStatus.CORRECTED, _entita("persona-3")
    m.save()
    r, = _righe(pulita)
    assert r.tipo == "marcatura" and "Galvano Lancia" in r.nell_edizione and r.proposta.startswith("Gervasio de Matino")


def test_date_e_conflitti_aperti(pulita, amministratore):
    s, i = _passo(pulita, "venit")
    d = DataNelTesto.objects.create(segmento=s, start=i, end=i + 5, testo="venit", not_before=date(1255, 1, 1),
                                    not_after=date(1255, 12, 31), precisione="anno", certezza="high", resp="date v0.1",
                                    stato=DataNelTesto.Stato.ACCETTATA, motivazione="anno dell'assedio", decisa_da=amministratore)
    r, = _righe(pulita)
    assert (r.tipo, r.proposta, r.certezza) == ("data", "1255-01-01 – 1255-12-31 (precisione: anno)", "alta")
    Conflitto.objects.create(versione=pulita, tipo="data", caso="testo", vale="decisione", descrizione="x", data=d, segmento=s)
    assert correzioni.raccogli(pulita) == ([], 1)                     # non si sa ancora se la decisione vale


def test_unioni_solo_se_decise_da_una_persona(pulita):
    # Rinaldo «vd.» Alessandro IV: lo dice l'edizione, non è una correzione
    assert _entita("persona-6").merged_into_id == _entita("persona-5").pk
    unisci(_entita("persona-1"), _entita("persona-2"), "regola", "unione automatica")
    assert _righe(pulita) == []
    altra = Entity.objects.create(kind="person", label="Gervasio di Matino")
    ExternalId.objects.create(entity=altra, scheme="wikidata", value="https://www.wikidata.org/wiki/Q9000077")
    unisci(_entita("persona-3"), altra, "admin", "stesso feudo")
    r, = _righe(pulita)
    assert r.tipo == "identificazione" and r.proposta.endswith("https://www.wikidata.org/wiki/Q9000077")
    assert r.motivo == "stesso feudo" and "voce #persona-3" in r.nell_edizione and r.parole
    unisci(_entita("persona-4"), _entita("persona-5"), "admin", "prova")
    cinque, sei = _righe(pulita, "unione")                             # con lui viene anche chi l'edizione gli riconduce
    assert "#persona-5" in cinque.nell_edizione and "#persona-6" in sei.nell_edizione
    assert cinque.proposta == sei.proposta == "una voce sola: Davide (voce #persona-4)" and cinque.motivo == "prova"


def test_nome_senza_voce_identificato_con_una_voce(pulita):
    nome = _entita("persona-3")
    ExternalId.objects.filter(entity=nome, scheme="source").update(value="cronaca-prova#nome/gervasius|matino")
    assert _righe(pulita) == []
    unisci(nome, _entita("persona-4"), "admin", "è lui")
    r, = _righe(pulita)
    assert r.tipo == "identificazione" and "senza voce dell'indice" in r.nell_edizione and r.proposta == "Davide (voce #persona-4)"


def test_tipo_sbagliato(pulita, amministratore):
    cambia_tipo(_entita("persona-3"), "place", amministratore, "è un casale")
    r, = _righe(pulita)
    assert (r.tipo, r.proposta, r.motivo) == ("tipo", "luogo", "è un casale")
    cambia_tipo(_entita("persona-3"), "person", amministratore, "no, persona")
    assert _righe(pulita) == []


def test_relazioni_della_fonte(pulita, amministratore):
    s, _ = _passo(pulita, "Manfredus")
    figlio, fratello = (RelationType.objects.get_or_create(code=c, defaults={"label": n, "core_category": "parentela"})[0]
                        for c, n in (("figlio-prova", "figlio di"), ("fratello-prova", "fratello di")))
    comune = dict(kind="relazione", segment=s, subject=_entita("persona-1"), obj=_entita("persona-2"), resp="x",
                  provenance=Provenance.EDITION, relation_type=fratello, nota="Nella fonte: «brother»")
    Factoid.objects.create(**comune, role=DALLA_FONTE, status=ReviewStatus.CORRECTED, tipo_proposto=figlio)
    Factoid.objects.create(**comune, role=DALLA_FONTE)                # non rivista
    Factoid.objects.create(**comune, status=ReviewStatus.REJECTED)     # non la marca la fonte
    r, = _righe(pulita)
    assert r.nell_edizione == "Manfredi di Svevia – figlio di – Galvano Lancia" and " fratello di " in r.proposta and r.motivo == ""


def test_anomalie_riviste(pulita, amministratore):
    doc = Segment.objects.filter(document__version=pulita).first().document
    doc.date_not_before = doc.date_not_after = date(1300, 1, 1)
    doc.save()

    def nuova(regola, bersaglio, **prove):
        return Anomaly.objects.create(version=pulita, code="A", level="edizione", rule=regola, severity="media", target=bersaglio,
                                      message=f"messaggio {regola}.", evidence=prove, decision="rinviare")
    data = nuova("indizione_discordante", doc.xml_id)
    rotto = nuova("relazione_incompleta", "cronaca-prova", relazioni=["a → ?", "b → ?"])
    storica = nuova("figura_non_storica", "cronaca-prova#persona-1")
    assert _righe(pulita) == []                                       # nessuno le ha riviste
    decidi(data, "accettare", "torna", amministratore)
    assert _righe(pulita) == []                                       # la data va bene: nulla da correggere
    decidi(data, "rinviare", "non so", amministratore)
    assert _righe(pulita) == []
    decidi(data, "rifiutare", "dalla versione 3: indizione XIII", amministratore)
    decidi(rotto, "accettare", "visto", amministratore)
    decidi(storica, "rifiutare", "mitologica", amministratore)        # scelta del portale, non un errore dell'edizione
    per = {r.chiave: r for r in _righe(pulita)}
    assert set(per) == {f"anomalia:{data.pk}", f"anomalia:{rotto.pk}"}
    r = per[f"anomalia:{data.pk}"]
    assert r.documento == doc.xml_id and "1300-01-01" in r.nell_edizione and r.motivo == "indizione XIII"
    assert "Casi: a → ?; b → ?." in per[f"anomalia:{rotto.pk}"].nell_edizione


def test_gia_inviata_a_textor(pulita, amministratore):
    from django.utils import timezone
    m = _inferita(pulita, "rex", _entita("persona-4"))
    Edizione.objects.create(portale="textor", codice="cronaca", titolo="C", url="https://example.org/c", fonte=pulita.source)
    invio = InvioTextor.objects.create(edizione="cronaca", id_esterno="msn-1", richiesta={}, stato="inviato", inviato_il=timezone.now())
    VoceTextor.objects.create(invio=invio, edizione="cronaca", posizione=0, origine="menzione", origine_id=m.pk, tipo="markup",
                              voce={}, esito="applied")
    assert _righe(pulita)[0].textor.endswith(": applied")


def test_api_solo_amministratori(pulita, client_amministratore, client_studioso, anonimo):
    _inferita(pulita, "rex", _entita("persona-4"))
    url = f"/api/fonti/{pulita.source_id}/correzioni/"
    assert anonimo.get(url).status_code in (401, 403) and client_studioso.get(url).status_code == 403
    d = client_amministratore.get(url).json()
    assert d == {"totale": 1, "in_conflitto": 0, "inviate_a_textor": 0,
                 "per_tipo": [{"tipo": "marcatura", "nome": "Nomi da marcare o da marcare in un altro modo", "n": 1}]}
    r = client_amministratore.get(url, {"formato": "csv"})
    assert r["Content-Disposition"] == f'attachment; filename="msn-correzioni-cronaca-prova-{pulita.pk}.csv"'
    riga, = csv.DictReader(io.StringIO(r.content.decode("utf-8-sig")))
    assert riga["parole"] == "rex" and riga["edizione"] == "Cronaca di prova"
    assert "<mark>rex</mark>" in client_amministratore.get(url, {"formato": "html"}).content.decode()
    assert client_amministratore.get(url, {"formato": "pdf"}).status_code == 400
