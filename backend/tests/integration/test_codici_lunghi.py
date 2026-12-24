"""Edizioni con un codice più lungo di 50 caratteri, senza rete (REQ-CON-08).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import pytest

from apps.sources.catalogo import importa_edizione
from apps.sources.models import Edizione
from rfm.portali import TEXTOR_BASE

from ..conftest import FIXTURES


@pytest.mark.req("REQ-CON-08")
def test_importa_un_edizione_con_il_codice_lungo(db):
    """Caso vero (dicembre 2026): 464 edizioni di Textor superano i 50 caratteri, fino a 77, e non si importavano."""
    codice = "auctor-incertus-di-prova-" + "opera-dal-titolo-lungo-" * 2 + "783c3c"
    assert len(codice) == 77
    ed = Edizione.objects.create(portale="textor", codice=codice, titolo="Opera di prova", url=f"{TEXTOR_BASE}{codice}",
                                 tipo="narrativa")
    versione, nuova = importa_edizione(ed, fetch=lambda url: (FIXTURES / "textor_minimo.xml").read_bytes())
    assert nuova and versione.source.slug == codice and versione.stored_path.is_file()
    versione, nuova = importa_edizione(ed, fetch=lambda url: (FIXTURES / "textor_minimo.xml").read_bytes())
    assert not nuova
