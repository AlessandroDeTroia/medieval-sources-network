"""Riferimento DTS dei passi Textor salvato all'importazione e riempito per le versioni importate prima (REQ-CON-10).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest
from django.core.management import call_command

from apps.sources.models import Segment
from apps.sources.riferimenti import riempi


@pytest.mark.req("REQ-CON-10")
def test_l_importazione_salva_il_riferimento_di_ogni_passo(versione):
    passi = list(Segment.objects.filter(document__version=versione).order_by("index"))
    assert passi and all(p.riferimento.get("ref") for p in passi)
    assert {p.riferimento["testo"] for p in passi} == {"testo"}
    assert [p.riferimento["ref"] for p in passi] == ["1", "1", "1", "2", "2"]


@pytest.mark.req("REQ-CON-10")
def test_riempie_le_versioni_importate_prima_senza_toccare_i_passi_diversi(versione, capsys):
    passi = Segment.objects.filter(document__version=versione)
    attesi = {p.pk: p.riferimento for p in passi}
    passi.update(riferimento={})
    cambiato = passi.order_by("index").first()
    cambiato.text = "testo letto in un altro modo"
    cambiato.save()

    e = riempi()

    assert e["versioni_lette"] == 1 and e["passi_aggiornati"] == len(attesi) - 1 and e["passi_diversi"] == 1
    for p in Segment.objects.filter(document__version=versione):
        assert p.riferimento == ({} if p.pk == cambiato.pk else attesi[p.pk])
    # la versione resta da completare: con --rifai si rilegge, senza nulla da cambiare
    assert riempi(fonte=versione.source.slug, rifai=True)["passi_aggiornati"] == 0
    call_command("riferimenti_dei_passi")
    assert "passi con testo diverso (da rielaborare): 1" in capsys.readouterr().out


@pytest.mark.req("REQ-CON-10")
def test_originale_mancante_si_dice_e_si_va_avanti(versione, settings, tmp_path):
    Segment.objects.filter(document__version=versione).update(riferimento={})
    settings.SOURCE_STORE = tmp_path / "vuoto"
    e = riempi()
    assert e["versioni_illeggibili"] == 1 and versione.source.slug in e["errori"][0]
