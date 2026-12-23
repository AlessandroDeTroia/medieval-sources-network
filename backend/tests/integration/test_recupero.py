"""Il recupero delle decisioni rimaste indietro (REQ-ARR-05), con la prova che non scrive.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from datetime import date

import pytest
from django.core.management import call_command

from apps.factoids.models import Mention, ReviewStatus
from apps.sources import verso_textor
from apps.sources.models import DataNelTesto, Edizione, InvioTextor, Segment, SourceVersion, VoceTextor
from apps.sources.services import import_version
from tests.conftest import FIXTURES

A = DataNelTesto.Stato.ACCETTATA
CAMPI = ("segmento", "start", "end", "testo", "not_before", "not_after", "precisione", "certezza", "metodo", "resp", "stato",
         "motivazione")


@pytest.fixture(autouse=True)
def _cache_pulita():
    from django.core.cache import cache
    cache.clear()


def esegui(capsys, *args):
    call_command("recupera_decisioni", *args)
    return capsys.readouterr().out


def data(s, parole, inizio=None, fine=date(1255, 12, 31), **k):
    i = s.text.index(parole) if inizio is None else inizio
    return DataNelTesto.objects.create(**{**dict(
        segmento=s, start=i, end=i + len(parole), testo=parole, not_before=date(1255, 1, 1), not_after=fine,
        precisione="anno", certezza="medium", metodo="anno (in cifre)", resp="non-marcati 0.1", stato=A,
        motivazione="anno dell'assedio."), **k})


def invia_e_perdi(*date_):
    """Le voci come le scrive l'invio vero; poi una rilettura di prima cancella le date."""
    ctx = verso_textor.Contesto()
    invio = InvioTextor.objects.create(edizione="cronaca", id_esterno="msn-prova", richiesta={})
    voci = []
    for c in verso_textor.elenca(ctx, ["data"]):
        voce, _ = verso_textor.costruisci(ctx, c)
        voci.append(VoceTextor.objects.create(invio=invio, edizione="cronaca", posizione=len(voci), origine="data",
                                              origine_id=c.origine_id, tipo=voce["type"], voce=voce, descrizione=c.descrizione))
    assert len(voci) == len(date_)
    prima = [{x: getattr(d, x) for x in CAMPI} for d in date_]
    DataNelTesto.objects.all().delete()
    Segment.objects.update(date_not_before=None, date_not_after=None)
    return voci, prima


@pytest.fixture
def passi(versione):
    Edizione.objects.create(portale="textor", codice="cronaca", titolo="Cronaca", url="https://example.org/c", fonte=versione.source)
    return list(Segment.objects.filter(document__version=versione).order_by("index"))


@pytest.mark.req("REQ-ARR-05", "REQ-ARR-32", "REQ-CON-11")
def test_le_date_inviate_si_ricostruiscono_e_non_si_ripropongono(passi, capsys):
    uno = data(passi[0], "venit")
    due = data(passi[1], "consilium", fine=date(1255, 1, 1), evidenza={"proposta": {}}, motivazione="", metodo="")
    voci, prima = invia_e_perdi(uno, due)

    out = esegui(capsys)
    assert "ricostruita: 2" in out and "non è stato scritto nulla" in out
    assert not DataNelTesto.objects.exists() and not Segment.objects.filter(date_not_before__isnull=False).exists()
    voci[0].refresh_from_db()
    assert voci[0].origine_id == uno.pk

    esegui(capsys, "--scrivi")
    nuove = []
    for v, p in zip(voci, prima):
        v.refresh_from_db()
        d = DataNelTesto.objects.get(pk=v.origine_id)
        nuove.append(d)
        assert {x: getattr(d, x) for x in CAMPI} == p
        assert d.evidenza["ricostruita_da"] == "invio a Textor msn-prova"
        assert (d.segmento.date_not_before, d.segmento.date_not_after) == (d.not_before, d.not_after)
    assert verso_textor.elenca(verso_textor.Contesto(), ["data"]) == []     # Textor le ha già
    assert "nessuna" in esegui(capsys, "--scrivi").split("Textor")[1]
    assert DataNelTesto.objects.count() == 2


@pytest.mark.req("REQ-ARR-05", "REQ-ARR-32")
def test_una_data_gia_rifatta_a_mano_si_collega_soltanto(passi, capsys):
    voci, _ = invia_e_perdi(data(passi[0], "venit"), data(passi[1], "consilium"))
    rifatta = data(passi[0], "venit", motivazione="rifatta")
    proposta = data(passi[1], "consilium", stato=DataNelTesto.Stato.PROPOSTA)
    out = esegui(capsys, "--scrivi")
    assert "collegata: 1" in out and "ricostruita: 1" in out
    [v.refresh_from_db() for v in voci]
    rifatta.refresh_from_db()
    assert voci[0].origine_id == rifatta.pk and rifatta.motivazione == "rifatta"
    assert not DataNelTesto.objects.filter(pk=proposta.pk).exists() and DataNelTesto.objects.count() == 2


@pytest.mark.req("REQ-ARR-05", "REQ-ARR-32")
def test_ciò_che_non_è_certo_resta_da_rifare(passi, capsys):
    voci, _ = invia_e_perdi(data(passi[0], "venit"), data(passi[1], "consilium"))
    data(passi[0], passi[0].text[:3], motivazione="un'altra")
    Segment.objects.filter(pk=passi[1].pk).update(text="Testo rifatto.")
    out = esegui(capsys, "--scrivi")
    assert "un'altra data accettata" in out and "non sono più nel passo" in out and "da rifare: 2" in out
    assert DataNelTesto.objects.count() == 1


@pytest.mark.req("REQ-ARR-05", "REQ-ARR-32")
def test_tra_parole_ripetute_vale_l_occorrenza_inviata(passi, capsys):
    s = next(s for s in passi if s.text.startswith("Rainaldus et princeps Manfredus in"))
    i = s.text.index(" in ") + 1                     # «in» c'è anche in due nomi marcati
    invia_e_perdi(data(s, "in", inizio=i))
    assert "ricostruita: 1" in esegui(capsys, "--scrivi")
    assert DataNelTesto.objects.get().start == i
    DataNelTesto.objects.all().delete()
    voce = VoceTextor.objects.get()
    del voce.voce["find"], voce.voce["occurrence"]   # senza il conto non si sceglie a caso
    voce.save()
    assert "ci sono più volte" in esegui(capsys, "--scrivi") and not DataNelTesto.objects.exists()


@pytest.mark.req("REQ-ARR-05", "REQ-ARR-17")
def test_le_decisioni_su_versioni_vecchie_passano_a_quella_in_uso(fonte, tmp_path, capsys):
    """Tre versioni: dove le due vecchie non concordano vale la più recente; ciò che è deciso su quella in uso resta."""
    testo = (FIXTURES / "textor_relazioni.xml").read_text(encoding="utf-8")
    vv = []
    for i in range(3):
        p = tmp_path / f"{i}.xml"
        p.write_text(testo.replace("</teiCorpus>", f"<!-- {i} --></teiCorpus>"), encoding="utf-8")
        vv.append(import_version(fonte, p))
    S = ReviewStatus

    def menzioni(v):
        return list(Mention.objects.filter(segment__document__version=v).order_by("segment__index", "start"))

    def segna(v, *stati):
        for m, st in zip(menzioni(v), stati):
            Mention.objects.filter(pk=m.pk).update(status=st)
    segna(vv[0], S.VALIDATED, S.VALIDATED, S.VALIDATED)
    segna(vv[1], S.UNREVIEWED, S.REJECTED, S.REJECTED)
    segna(vv[2], S.UNREVIEWED, S.UNREVIEWED, S.VALIDATED)
    meta = SourceVersion.objects.get(pk=vv[2].pk).meta
    out = esegui(capsys)
    assert f"dalla versione {vv[0].pk} alla {vv[2].pk}, 1 riportate" in out
    assert f"dalla versione {vv[1].pk} alla {vv[2].pk}, 1 riportate" in out
    assert [m.status for m in menzioni(vv[2])][:3] == [S.UNREVIEWED, S.UNREVIEWED, S.VALIDATED]
    assert SourceVersion.objects.get(pk=vv[2].pk).meta == meta
    esegui(capsys, "--scrivi")
    assert [m.status for m in menzioni(vv[2])][:3] == [S.VALIDATED, S.REJECTED, S.VALIDATED]
    assert "nessuna da riportare" in esegui(capsys)


@pytest.mark.req("REQ-ARR-05", "REQ-ARR-32")
def test_di_una_data_corretta_si_ritrova_anche_la_lettura_del_modulo(passi, capsys):
    """Così il modulo, rilanciato, non ripropone la data che chi amministra ha corretto."""
    from apps.sources.non_marcate import date as cerca_date
    voci, _ = invia_e_perdi(data(passi[1], "consilium", evidenza={"proposta": {"start": 0, "end": 1}}))
    s, voce = passi[1], voci[0]
    assert ", corretta e accettata" in voce.voce["note"]
    Segment.objects.filter(pk=s.pk).update(text="Factum est anno Domini 1255, consilium.")
    voce.voce["note"] = voce.voce["note"].replace("«consilium» = 1255-01-01 – 1255-12-31", "«1255, consilium» = 1256-01-01 – 1256-12-31")
    voce.save()
    esegui(capsys, "--scrivi")
    d = DataNelTesto.objects.get()
    assert (d.testo, d.not_before) == ("1255, consilium", date(1256, 1, 1))
    assert d.evidenza["proposta"]["not_before"] == "1255-01-01" and "ricostruita_da" in d.evidenza
    v = passi[1].document.version
    assert cerca_date(v, list(Segment.objects.filter(pk=s.pk).values_list("pk", "text")), 900, 1500, "bizantina")["date_proposte"] == 0
