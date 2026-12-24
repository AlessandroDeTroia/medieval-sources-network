"""Il lettore HTTP dei portali: nuovi tentativi e risposte interrotte, senza rete (REQ-CON-07, REQ-CON-08).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
import http.client
import io
import urllib.error

import pytest

from rfm import portali
from rfm.portali import TEXTOR_BASE, ErrorePortale, http_fetch


class Risposta(io.BytesIO):
    def __init__(self, corpo: bytes, lunghezza: int | None = None):
        super().__init__(corpo)
        self.headers = {} if lunghezza is None else {"Content-Length": str(lunghezza)}


@pytest.fixture
def rete(monkeypatch):
    risposte, richieste = [], []

    def urlopen(req, timeout):
        richieste.append(req.full_url)
        r = risposte.pop(0)
        if isinstance(r, Exception):
            raise r
        return r
    monkeypatch.setattr(portali.time, "sleep", lambda s: None)
    monkeypatch.setattr(portali.urllib.request, "urlopen", urlopen)
    return risposte, richieste


@pytest.mark.req("REQ-CON-07", "REQ-CON-08")
def test_una_risposta_interrotta_si_richiede(rete):
    risposte, richieste = rete
    risposte += [Risposta(b"met", 6), ConnectionResetError("chiusa"), Risposta(b"intera", 6)]
    assert http_fetch(TEXTOR_BASE) == b"intera" and len(richieste) == 3
    risposte.append(Risposta(b"senza lunghezza"))
    assert http_fetch(TEXTOR_BASE) == b"senza lunghezza"


@pytest.mark.req("REQ-CON-07", "REQ-CON-08")
@pytest.mark.parametrize("guasto, errore", [
    (lambda: Risposta(b"met", 6), "risposta interrotta"),
    (lambda: TimeoutError("tempo scaduto"), "tempo scaduto"),
    (lambda: http.client.RemoteDisconnected("chiusa"), "chiusa"),
    (lambda: urllib.error.URLError("nome sconosciuto"), "nome sconosciuto"),
    (lambda: urllib.error.HTTPError(TEXTOR_BASE, 503, "x", {}, None), "HTTP 503")])
def test_dopo_tre_tentativi_e_un_errore_del_portale(rete, guasto, errore):
    risposte, richieste = rete
    risposte += [guasto() for _ in range(3)]
    with pytest.raises(ErrorePortale, match=errore):
        http_fetch(TEXTOR_BASE)
    assert len(richieste) == 3


@pytest.mark.req("REQ-CON-08")
def test_un_404_o_un_altro_indirizzo_non_si_ritentano(rete):
    risposte, richieste = rete
    risposte.append(urllib.error.HTTPError(TEXTOR_BASE, 404, "x", {}, None))
    with pytest.raises(ErrorePortale, match="HTTP 404"):
        http_fetch(TEXTOR_BASE)
    with pytest.raises(ErrorePortale, match="non ammesso"):
        http_fetch("https://altrove.example/")
    assert len(richieste) == 1
