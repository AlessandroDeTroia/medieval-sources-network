"""Indicatori di qualità ed esito del corpus."""
import json

import pytest

from rfm import plugins
from rfm.diagnosis import diagnose
from rfm.plugins import CONFIG_DIR
from rfm.quality import ACCETTATO, QUARANTENA, RISERVA, compute_indicators, evaluate, load_thresholds
from rfm.validation import Validator


@pytest.fixture
def indicatori(fixture_path):
    corpus = plugins.get("connector", "textor").factory().load(fixture_path, "prova")
    v = Validator(CONFIG_DIR / "policy.json").run(corpus)
    return compute_indicators(corpus, v, diagnose(corpus, str(fixture_path)))


def soglia(code, direction="min", attention=0.8, critical=0.5, **kw):
    return {"code": code, "label": code, "direction": direction, "attention": attention, "critical": critical, **kw}


@pytest.mark.req("REQ-QUA-01")
def test_indicatori_rapporto_tra_zero_e_uno(indicatori):
    ratios = ["tracciabilita", "integrita", "persone_identificate", "luoghi_identificati",
              "copertura_profilo", "duplicati_sospetti", "decisioni_riviste", "metadati_fair"]
    for k in ratios:
        assert indicatori[k] is None or 0 <= indicatori[k] <= 1, k
    assert indicatori["tracciabilita"] == 1 and indicatori["integrita"] == 1


@pytest.mark.req("REQ-QUA-01", "REQ-VAL-31")
def test_identificativi_ignorati_non_contano_come_identificazione(indicatori):
    # 6 persone; Davide è escluso dalle reti e non conta: 5. Senza identificativo: Gervasio → 4 su 5
    assert indicatori["persone_identificate"] == 0.8
    assert indicatori["luoghi_identificati"] == 0.5


@pytest.mark.req("REQ-QUA-01")
def test_indicatori_non_ancora_misurati_valgono_none(indicatori):
    assert indicatori["precisione_moduli"] is None and indicatori["conformita_schema"] is None


@pytest.mark.req("REQ-QUA-03")
def test_esito_accettato_riserva_quarantena():
    t = [soglia("x")]
    assert evaluate({"x": 0.9}, t)["esito"] == ACCETTATO
    assert evaluate({"x": 0.7}, t)["esito"] == RISERVA
    assert evaluate({"x": 0.4}, t)["esito"] == QUARANTENA


@pytest.mark.req("REQ-QUA-03")
def test_direzione_massima():
    t = [soglia("anomalie", direction="max", attention=1, critical=5)]
    assert evaluate({"anomalie": 0.5}, t)["esito"] == ACCETTATO
    assert evaluate({"anomalie": 6}, t)["esito"] == QUARANTENA


@pytest.mark.req("REQ-QUA-03")
def test_il_sistema_non_rifiuta_mai_da_solo():
    t = [soglia("x", critical=0.99)]
    assert evaluate({"x": 0.0}, t)["esito"] != "rifiutato"


@pytest.mark.req("REQ-QUA-06")
def test_indicatori_informativi_e_solo_pubblicazione_non_cambiano_l_esito():
    t = [soglia("info", informative=True), soglia("pub", publication_only=True)]
    out = evaluate({"info": 0.0, "pub": 0.0}, t)
    assert out["esito"] == ACCETTATO
    assert out["pubblicabile"] is False
    livelli = {d["code"]: d["livello"] for d in out["indicatori"]}
    assert livelli == {"info": "informativo", "pub": "attenzione"}


@pytest.mark.req("REQ-QUA-06")
def test_non_misurato_non_incide():
    out = evaluate({"x": None}, [soglia("x")])
    assert out["esito"] == ACCETTATO and out["indicatori"][0]["livello"] == "non misurato"


@pytest.mark.req("REQ-QUA-02")
def test_soglie_di_sistema_dichiarate_per_ogni_indicatore():
    t = load_thresholds(CONFIG_DIR / "thresholds.json")
    assert len(t) == 13
    for row in t:
        if row.get("informative"):
            continue                                   # senza soglia per definizione
        assert row["direction"] in ("min", "max")
        assert "attention" in row
    raw = json.loads((CONFIG_DIR / "thresholds.json").read_text(encoding="utf-8"))
    assert raw["indicators"] == t
