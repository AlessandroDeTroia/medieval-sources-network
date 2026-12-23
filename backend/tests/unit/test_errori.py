"""Messaggi d'errore dell'API: escono solo quelli scritti per l'utente (REQ-NF-17)."""
import logging

import pytest

from rfm.errori import GENERICO, DatiNonValidi, ErrorePubblico, messaggio


@pytest.mark.req("REQ-NF-17")
def test_esce_il_messaggio_scritto_per_l_utente():
    assert messaggio(DatiNonValidi("serve il motivo")) == "serve il motivo"
    assert isinstance(DatiNonValidi("x"), ValueError)            # chi intercetta ValueError continua a funzionare
    assert isinstance(DatiNonValidi("x"), ErrorePubblico)


@pytest.mark.req("REQ-NF-17")
def test_un_errore_qualsiasi_resta_nei_registri(caplog):
    with caplog.at_level(logging.WARNING, logger="rfm.errori"):
        assert messaggio(OSError("/srv/archivio/segreto.xml")) == GENERICO
        assert messaggio(OSError("/srv/archivio/segreto.xml"), "non riuscito") == "non riuscito"
    assert "/srv/archivio/segreto.xml" in caplog.text
