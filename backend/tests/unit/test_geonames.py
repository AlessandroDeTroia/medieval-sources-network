"""Interrogazione diretta di GeoNames (REQ-ARR-16): richieste, errori, contesto e scelta tra omonimi."""
import io
import json
import urllib.error
import urllib.parse

import pytest

from rfm import geonames as gn

pytestmark = pytest.mark.req("REQ-ARR-16")

PUGLIA = gn.contesto([(41.46, 15.54), (41.51, 15.33), (41.63, 15.92)])       # Foggia, Lucera, Manfredonia


def riga(i, nome, lat, lon, fcl="P", fcode="PPL", altri=(), **kw):
    return {"geonameId": i, "name": nome, "toponymName": nome, "lat": str(lat), "lng": str(lon), "fcl": fcl,
            "fcode": fcode, "countryName": "Italia", "adminName2": "Provincia di Foggia",
            "alternateNames": [{"name": n, "lang": "la"} for n in altri], **kw}


def test_voce_nomi_etichetta_e_dati_incompleti():
    v = gn.voce({**riga(3165071, "Troia", 41.36, 15.31, altri=["Aecae"]),
                 "alternateNames": [{"name": "Aecae", "lang": "la"}, {"name": "https://x.org/Troia", "lang": "link"}]})
    assert (v.id, v.lat, v.lon, v.codice) == ("3165071", 41.36, 15.31, "PPL")
    assert v.nomi == {"troia", "aecae"} and v.etichetta == "Troia (Provincia di Foggia, Italia)"
    assert gn.voce({"geonameId": 1, "name": "senza coordinate"}) is None
    assert gn.uri("3165071") == "https://sws.geonames.org/3165071/"


def test_contesto_mediana_e_riquadro():
    assert gn.contesto([]) is None
    # un luogo lontano (Gerusalemme) non sposta il centro fuori dalla Puglia
    c = gn.contesto([(41.46, 15.54), (41.51, 15.33), (31.78, 35.23)])
    assert (c.lat, c.lon, c.luoghi) == (41.46, 15.54, 3)
    r = gn.riquadro(PUGLIA, 111)
    assert r["north"] - r["south"] == pytest.approx(2, abs=.01) and r["east"] - r["west"] > 2.5


def test_cerca_tiene_solo_il_nome_esatto_nel_raggio():
    chiamate = []

    def fetch(servizio, p):
        chiamate.append((servizio, p))
        return {"geonames": [riga(1, "Troia", 41.36, 15.31), riga(2, "Troina", 41.3, 15.3),
                             riga(3, "Troia", 43.9, 15.5), {"name": "rotta"}]}
    assert [v.id for v in gn.cerca("Troia", PUGLIA, 150, fetch)] == ["1"]
    servizio, p = chiamate[0]
    assert servizio == "searchJSON" and p["lang"] == "it" and p["name_equals"] == "Troia" and p["featureClass"] == ["P", "A"]
    assert {"north", "south", "east", "west"} <= set(p)


def test_scelta_comune_e_centro_abitato_sono_un_luogo_solo():
    voci = [gn.voce(riga(10, "Troia", 41.33, 15.29, "A", "ADM3")), gn.voce(riga(11, "Troia", 41.36, 15.31))]
    s = gn.scegli(voci, PUGLIA)
    assert (s.esito, s.voce.id, s.certezza, s.altre) == ("trovato", "11", "medium", [])
    assert gn.scegli(voci, gn.contesto([(41.46, 15.54)])).certezza == "low"
    assert gn.scegli([], PUGLIA).esito == "nessuno"


def test_omonimi_alla_pari_restano_ambigui():
    vicino, medio = gn.voce(riga(1, "San Lorenzo", 41.5, 15.6)), gn.voce(riga(2, "San Lorenzo", 41.3, 15.4))
    lontano = gn.voce(riga(3, "San Lorenzo", 42.4, 14.6))
    s = gn.scegli([vicino, medio], PUGLIA)
    assert s.esito == "ambiguo" and s.voce is None and len(s.altre) == 2
    s = gn.scegli([lontano, vicino], PUGLIA)
    assert s.voce.id == "1" and [v.id for v in s.altre] == ["3"]


def test_la_provincia_non_fa_concorrenza_alla_citta():
    # caso vero: per GeoNames la provincia di Napoli si chiama anche «Napoli», con il centro a più di 10 km dalla città
    citta = gn.voce(riga(3172394, "Napoli", 40.852, 14.268, fcode="PPLA"))
    provincia = gn.voce(riga(3172391, "Provincia di Napoli", 40.9, 14.45, "A", "ADM2", altri=["Napoli"]))
    assert gn.scegli([provincia, citta], PUGLIA).voce.id == "3172394"
    assert gn.scegli([provincia], PUGLIA).voce.id == "3172391"


@pytest.mark.parametrize("codice, atteso", [(10, gn.UtenteNonValido), (18, gn.Fermata), (19, gn.Fermata), (12, gn.Fermata)])
def test_errori_di_geonames(codice, atteso):
    with pytest.raises(atteso):
        gn.leggi("1", lambda s, p: {"status": {"value": codice, "message": "user prova ..."}})


def test_identificativo_inesistente():
    assert gn.leggi("1", lambda s, p: {"status": {"value": 11, "message": "x"}}) is None


# ------------------------------------------------------------------ il lettore HTTP
def test_senza_nome_utente(monkeypatch):
    monkeypatch.delenv(gn.VARIABILE, raising=False)
    with pytest.raises(gn.UtenteNonValido, match=gn.VARIABILE):
        gn.http_fetch("getJSON", {"geonameId": "1"})


@pytest.fixture
def rete(monkeypatch):
    monkeypatch.setenv(gn.VARIABILE, "prova")
    monkeypatch.setattr(gn.time, "sleep", lambda s: None)
    risposte, richieste = [], []

    def urlopen(req, timeout):
        richieste.append(req)
        r = risposte.pop(0)
        if isinstance(r, Exception):
            raise r
        return io.BytesIO(json.dumps(r).encode())
    monkeypatch.setattr(gn.urllib.request, "urlopen", urlopen)
    return risposte, richieste


def http(codice, corpo=b""):
    return urllib.error.HTTPError("https://secure.geonames.org/", codice, "x", {}, io.BytesIO(corpo))


def test_richiesta_https_con_nome_utente(rete):
    risposte, richieste = rete
    risposte.append({"geonames": []})
    assert gn.http_fetch("searchJSON", {"name_equals": "Lucera", "featureClass": ["P", "A"]}) == {"geonames": []}
    url = urllib.parse.urlsplit(richieste[0].full_url)
    q = urllib.parse.parse_qs(url.query)
    assert (url.scheme, url.netloc, url.path) == ("https", "secure.geonames.org", "/searchJSON")
    assert q["username"] == ["prova"] and q["featureClass"] == ["P", "A"]
    assert richieste[0].get_header("User-agent").startswith("MedievalSourcesNetwork")


def test_errori_http_e_nuovi_tentativi(rete):
    risposte, richieste = rete
    risposte += [http(503), {"status": {"value": 22}}, {"geonameId": 1}]
    assert gn.http_fetch("getJSON", {}) == {"geonameId": 1} and len(richieste) == 3
    risposte.append(http(401, b'{"status": {"value": 10, "message": "user does not exist."}}'))
    with pytest.raises(gn.UtenteNonValido):
        gn.controlla(gn.http_fetch("getJSON", {}))
    risposte.append(http(401))
    with pytest.raises(gn.UtenteNonValido):
        gn.controlla(gn.http_fetch("getJSON", {}))
    risposte += [urllib.error.URLError("x")] * 3
    with pytest.raises(gn.Fermata, match="non è raggiungibile") as e:
        gn.http_fetch("getJSON", {})
    assert "prova" not in str(e.value)
