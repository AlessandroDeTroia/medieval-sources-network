"""Indicatori di un insieme di edizioni: medie pesate, edizione peggiore, valori non misurati (REQ-QUA-08).

Numeri scritti per il test, non presi da fonti.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import json

import pytest

from rfm.aggregati import POPOLAZIONE, aggrega, media_pesata
from rfm.plugins import CONFIG_DIR
from rfm.quality import load_thresholds

pytestmark = pytest.mark.req("REQ-QUA-08")
SOGLIE = load_thresholds(CONFIG_DIR / "thresholds.json")


def edizione(pk, menzioni=0, persone=0, **indicatori):
    return {"id": pk, "titolo": f"Edizione {pk}", "indicatori": indicatori,
            "popolazioni": {"menzioni": menzioni, "persone": persone, "luoghi": 0, "schede": persone, "anomalie": 0}}


def per_codice(edizioni, soglie=SOGLIE):
    return {r["code"]: r for r in aggrega(edizioni, soglie)}


def test_ogni_edizione_pesa_per_cio_che_l_indicatore_conta():
    r = per_codice([edizione(1, persone=90, persone_identificate=0.8), edizione(2, persone=10, persone_identificate=0.1)])
    p = r["persone_identificate"]
    assert p["media"] == 0.73 and p["popolazione"] == "persone"          # non 0.45, la media delle due edizioni
    assert p["livello"] == "ok"
    assert p["peggiore"] == {"id": 2, "titolo": "Edizione 2", "valore": 0.1, "livello": "critico"}
    assert p["livelli"] == {"ok": 1, "critico": 1}


def test_la_media_buona_non_nasconde_l_edizione_peggiore_anche_quando_basso_e_buono():
    r = per_codice([edizione(1, menzioni=9000, anomalie_alte_per_mille=0), edizione(2, menzioni=1000, anomalie_alte_per_mille=6)])
    a = r["anomalie_alte_per_mille"]
    assert a["media"] == 0.6 and a["livello"] == "attenzione"
    assert a["peggiore"]["id"] == 2 and a["peggiore"]["livello"] == "critico"


def test_cio_che_manca_non_vale_zero_ne_a_posto():
    r = per_codice([edizione(1, conformita_schema=1.0), edizione(2, conformita_schema=None), edizione(3)])
    c = r["conformita_schema"]
    assert (c["media"], c["misurate"], c["non_misurate"], c["livelli"]) == (1.0, 1, 2, {"ok": 1})
    vuoto = r["precisione_moduli"]
    assert (vuoto["media"], vuoto["livello"], vuoto["peggiore"], vuoto["misurate"]) == (None, "non misurato", None, 0)


def test_a_pari_valore_l_edizione_che_pesa_di_piu_e_senza_edizioni_nessun_numero():
    r = per_codice([edizione(1, menzioni=5, tracciabilita=0.9), edizione(2, menzioni=50, tracciabilita=0.9)])
    assert r["tracciabilita"]["peggiore"]["id"] == 2
    assert all(x["media"] is None and x["misurate"] == 0 for x in aggrega([], SOGLIE))
    assert media_pesata([(0.2, 0), (0.4, 0)]) == 0.3                       # nessuna popolazione: media semplice


def test_ogni_popolazione_riguarda_un_indicatore_che_esiste():
    codici = {t["code"] for t in json.loads((CONFIG_DIR / "thresholds.json").read_text())["indicators"]}
    assert set(POPOLAZIONE) <= codici
