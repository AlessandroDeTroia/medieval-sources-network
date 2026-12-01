"""Diagnosi della marcatura: profilo di copertura dell'edizione."""
import pytest

from rfm import plugins
from rfm.diagnosis import ASSENTE, AUTOMATICO, PARZIALE, PRESENTE, diagnose

STATI = {PRESENTE, AUTOMATICO, PARZIALE, ASSENTE}


@pytest.fixture
def profilo(fixture_path):
    corpus = plugins.get("connector", "textor").factory().load(fixture_path, "prova")
    return {r["elemento"]: r for r in diagnose(corpus, str(fixture_path))}


@pytest.mark.req("REQ-CON-05")
def test_ogni_elemento_ha_uno_stato_ammesso_e_un_dettaglio(profilo):
    assert len(profilo) >= 10
    for row in profilo.values():
        assert row["stato"] in STATI
        assert row["dettaglio"]


@pytest.mark.req("REQ-CON-05")
def test_persone_parziali_se_non_tutte_identificate(profilo):
    # nella fixture «Gervasio de Matino» non ha identificativo
    assert profilo["Persone"]["stato"] == PARZIALE
    assert "6 persone, 5 con identificativo" in profilo["Persone"]["dettaglio"]


@pytest.mark.req("REQ-CON-05")
def test_elementi_assenti_segnalati(profilo):
    assert profilo["Istituzioni e gruppi"]["stato"] == ASSENTE
    assert profilo["Data di composizione"]["stato"] == ASSENTE
