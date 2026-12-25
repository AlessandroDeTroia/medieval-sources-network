"""Periodo coperto e redazione delle fonti dai connettori, con l'origine e le regole di precedenza (REQ-ARR-30).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
from datetime import date as D

import pytest
from django.contrib.admin.sites import AdminSite
from django.core.management import call_command

from apps.sources import datazione as dz
from apps.sources.admin import SourceAdmin
from apps.sources.models import Edizione, Source, SourceVersion
from apps.sources.services import import_version

from ..conftest import FIXTURES


def _tei(tmp_path, nome="t.xml", setting=("1258", "1266"), creazione="1285"):
    s = (FIXTURES / "textor_minimo.xml").read_text(encoding="utf-8")
    pd = ""
    if creazione:
        pd += f'<creation><date when="{creazione}"/></creation>'
    if setting:
        pd += f'<settingDesc><setting><date from="{setting[0]}" to="{setting[1]}"/></setting></settingDesc>'
    s = s.replace("<sourceDesc><p/></sourceDesc></fileDesc></teiHeader>",
                  f"<sourceDesc><p/></sourceDesc></fileDesc><profileDesc>{pd}</profileDesc></teiHeader>", 1)
    p = tmp_path / nome
    p.write_text(s, encoding="utf-8")
    return p


def P(da, a, origine, nota="x"):
    return {"da": da, "a": a, "origine": origine, "nota": nota}


@pytest.mark.req("REQ-ARR-30")
def test_importazione_riempie_e_registra_l_origine(fonte, tmp_path):
    v = import_version(fonte, _tei(tmp_path))
    fonte.refresh_from_db()
    assert (fonte.copertura_da, fonte.copertura_a, fonte.copertura_origine) == (D(1258, 1, 1), D(1266, 12, 31), "tei")
    assert (fonte.redazione_da, fonte.redazione_origine) == (D(1285, 1, 1), "tei")
    assert fonte.datazione_nota.splitlines() == [
        "Periodo coperto (intestazione TEI): data dell'ambientazione (settingDesc) nell'intestazione TEI",
        "Redazione (intestazione TEI): data di creazione dell'opera (creation) nell'intestazione TEI"]
    assert v.meta["datazione"]["copertura"]["origine"] == "tei"
    # una nuova versione con un'ambientazione più larga aggiorna (stessa origine)
    import_version(fonte, _tei(tmp_path, "t2.xml", setting=("1250", "1268")))
    fonte.refresh_from_db()
    assert (fonte.copertura_da, fonte.copertura_a) == (D(1250, 1, 1), D(1268, 12, 31))
    # una versione fissata più vecchia non cambia nulla se si rielabora un'altra versione
    nuova = import_version(fonte, _tei(tmp_path, "t3.xml", setting=("1240", "1270")))
    Source.objects.filter(pk=fonte.pk).update(versione_in_uso=v)
    fonte.refresh_from_db()
    assert dz.dalla_versione(nuova) == [] and fonte.copertura_a == D(1270, 12, 31)
    # panoramica: le origini si vedono
    from apps.sources.gruppi import panoramica
    riga = next(r for r in panoramica()["fonti"] if r["id"] == fonte.pk)
    assert riga["datazione"]["copertura"] == "tei" and riga["datazione"]["redazione"] == "tei"


@pytest.mark.req("REQ-ARR-30")
def test_regole_di_precedenza(fonte):
    fonte.copertura_da = fonte.copertura_a = None
    fonte.datazione_nota = "Nota scritta a mano"
    fonte.save()
    assert dz.applica(fonte, None) == [] and dz.applica(fonte, {"copertura": None}) == []
    assert dz.applica(fonte, {"copertura": P("1260-01-01", "1262-12-31", "testo")})
    assert fonte.copertura_origine == "testo" and fonte.datazione_nota.splitlines()[0] == "Nota scritta a mano"
    assert dz.applica(fonte, {"copertura": P("1260-01-01", "1262-12-31", "testo")}) == []          # già così
    assert dz.applica(fonte, {"copertura": P("1259-01-01", "1263-12-31", "documenti")})
    assert fonte.copertura_origine == "documenti" and fonte.datazione_nota.count("Periodo coperto") == 1
    assert dz.applica(fonte, {"copertura": P("1200-01-01", "1300-12-31", "testo")}) == []          # meno affidabile
    Edizione.objects.create(portale="textor", codice="c", titolo="C", url="https://x/c", periodo="1255-1265", fonte=fonte)
    assert dz.coperture_dal_catalogo() == {"aggiornate": 1}
    fonte.refresh_from_db()
    assert (fonte.copertura_da, fonte.copertura_origine) == (D(1255, 1, 1), "catalogo")
    assert "«1255-1265» dichiarato nel catalogo" in fonte.datazione_nota
    assert dz.applica(fonte, {"copertura": P("1258-01-01", "1266-12-31", "tei", "dal TEI")})
    assert dz.coperture_dal_catalogo() == {"gia_presenti": 1}                                     # il TEI resta
    fonte.refresh_from_db()
    assert fonte.copertura_origine == "tei" and "catalogo" not in fonte.datazione_nota
    assert fonte.datazione_nota.splitlines() == ["Nota scritta a mano", "Periodo coperto (intestazione TEI): dal TEI"]
    fonte.copertura_origine = "manuale"
    fonte.save()
    assert dz.applica(fonte, {"copertura": P("1250-01-01", "1250-12-31", "tei")}) == []           # a mano: mai


@pytest.mark.req("REQ-ARR-30")
def test_admin_scritte_a_mano_e_ritorno_all_automatico(fonte, rf, amministratore):
    adm = SourceAdmin(Source, AdminSite())
    richiesta = rf.post("/")
    richiesta.user = amministratore

    class Modulo:
        changed_data = ["copertura_da"]
    fonte.copertura_origine = "tei"
    adm.save_model(richiesta, fonte, Modulo(), True)
    assert Source.objects.get(pk=fonte.pk).copertura_origine == "manuale"
    Modulo.changed_data = ["redazione_a", "redazione_origine"]
    fonte.redazione_origine = ""
    adm.save_model(richiesta, fonte, Modulo(), True)
    assert Source.objects.get(pk=fonte.pk).redazione_origine == ""                                 # scelta esplicita


@pytest.mark.req("REQ-ARR-30")
def test_comando_rilegge_le_versioni_gia_importate(fonte, tmp_path, settings):
    v = import_version(fonte, _tei(tmp_path))
    SourceVersion.objects.filter(pk=v.pk).update(meta={"file": "t.xml"})                            # importata prima
    Source.objects.filter(pk=fonte.pk).update(copertura_da=None, copertura_a=None, copertura_origine="",
                                              redazione_da=None, redazione_a=None, redazione_origine="")
    assert dz.dalle_versioni_in_uso() == {"rilette": 1, "aggiornate": 1}
    assert SourceVersion.objects.get(pk=v.pk).meta["datazione"]["copertura"]["origine"] == "tei"
    assert dz.dalle_versioni_in_uso() == {"invariate": 1}
    assert dz.dalle_versioni_in_uso(rileggi=True) == {"rilette": 1, "invariate": 1}
    SourceVersion.objects.filter(pk=v.pk).update(file_path="manca/file.xml")
    esito = dz.dalle_versioni_in_uso(rileggi=True)
    assert esito["file_non_leggibili"] == 1 and esito["errori"][0].startswith(fonte.slug)
    call_command("aggiorna_coperture")


@pytest.mark.req("REQ-MOD-06")
def test_la_certezza_della_redazione_segue_la_sua_data(fonte):
    dz.applica(fonte, {"redazione": {**P("1285-01-01", "1285-12-31", "tei"), "certezza": "medium"}})
    fonte.refresh_from_db()
    assert fonte.redazione_cert == "medium"
    assert "redazione_cert" in dz.applica(fonte, {"redazione": {**P("1285-01-01", "1285-12-31", "tei"), "certezza": "high"}})
    from apps.sources.gruppi import panoramica
    assert next(r for r in panoramica()["fonti"] if r["id"] == fonte.pk)["datazione"]["redazione_certezza"] == "high"

    class Modulo:
        changed_data = ["redazione_cert"]
    fonte.redazione_cert = "low"                                  # cambiata nel pannello: ora è scritta a mano
    SourceAdmin(Source, AdminSite()).save_model(None, fonte, Modulo(), True)
    assert dz.applica(fonte, {"redazione": {**P("1285-01-01", "1285-12-31", "tei"), "certezza": "high"}}) == []
    fonte.refresh_from_db()
    assert (fonte.redazione_cert, fonte.redazione_origine) == ("low", "manuale")
