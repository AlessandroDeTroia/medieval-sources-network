"""Collegamento alle proposte di Textor (https://www.cesura.info/textor/api): la chiave e la sua verifica (REQ-CON-12).

Textor documenta che una chiave mancante o ritirata dà 401 e una chiave scaduta, sospesa o non abilitata dà 403,
«con la spiegazione». La verifica chiede le proprie proposte dal giorno corrente (``GET /proposals?since=``), che
non cambia nulla in Textor. Non si ripete da sola: un rifiuto si mostra all'amministratore con la spiegazione di
Textor. Una chiave può essere abilitata alla sola consultazione: l'abilitazione all'invio si vedrà solo al primo
invio vero (REQ-CON-11).

La chiave va solo verso l'indirizzo di Textor configurato (``MSN_TEXTOR_API``) e mai dietro un reindirizzamento,
che porterebbe l'intestazione Authorization altrove.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
import json
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables

from . import chiavi
from .models import ChiaveServizio
from rfm.errori import ErrorePubblico

SERVIZIO = ChiaveServizio.Servizio.TEXTOR
AGENTE = "MedievalSourcesNetwork/1 (proposte verso Textor)"
ATTESA_SECONDI = 20

SPIEGAZIONI = {
    "valida": "Textor accetta la chiave e risponde alla consultazione delle proposte. L'abilitazione all'invio si vede "
              "al primo invio: una chiave può essere abilitata alla sola consultazione.",
    "rifiutata": "Textor non riconosce la chiave (401: mancante o ritirata). Controlla di averla copiata intera, o "
                 "chiedine una nuova alla redazione di CESURA.",
    "non abilitata": "Textor riconosce la chiave ma non la accetta (403: scaduta, sospesa o non abilitata a questa "
                     "funzione). Il rinnovo, secondo Textor, non cambia la chiave: basta chiederlo alla redazione.",
    "irraggiungibile": "Textor non risponde: riprova più tardi. La chiave non è stata messa in dubbio.",
    "errore": "Textor ha dato una risposta inattesa: riprova più tardi.",
    "illeggibile": "La chiave salvata non si decifra più: è cambiata la chiave di cifratura del server "
                   "(MSN_CHIAVE_CIFRATURA o DJANGO_SECRET_KEY). Va inserita di nuovo.",
}


class SenzaChiave(ErrorePubblico, RuntimeError):
    """Nessuna chiave di Textor salvata."""


class _NessunReindirizzamento(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None                        # la risposta 3xx resta un errore: la chiave non segue il reindirizzamento


_apri = urllib.request.build_opener(_NessunReindirizzamento).open


def _json(corpo: bytes):
    try:
        return json.loads(corpo.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None


@sensitive_variables("chiave")
def richiesta(metodo: str, percorso: str, params: dict | None = None, corpo: dict | None = None) -> tuple[int, object]:
    """Una richiesta all'API di Textor con la chiave salvata: (codice HTTP, JSON o None).

    SenzaChiave se non c'è chiave, ChiaveIllegibile se non si decifra, OSError se Textor non si raggiunge."""
    chiave = chiavi.leggi(SERVIZIO)
    if chiave is None:
        raise SenzaChiave("Nessuna chiave di Textor salvata.")
    url = f"{settings.MSN_TEXTOR_API}/{percorso.lstrip('/')}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    dati = json.dumps(corpo).encode() if corpo is not None else None
    req = urllib.request.Request(url, data=dati, method=metodo, headers={
        "Authorization": f"Bearer {chiave}", "Accept": "application/json", "User-Agent": AGENTE,
        **({"Content-Type": "application/json"} if dati is not None else {})})
    try:
        with _apri(req, timeout=ATTESA_SECONDI) as r:
            return r.status, _json(r.read())
    except urllib.error.HTTPError as e:
        return e.code, _json(e.read() or b"")


def _messaggio_di_textor(dati) -> str:
    testo = dati.get("error") if isinstance(dati, dict) else None
    return str(testo)[:500] if testo else ""


def verifica() -> dict:
    """Prova la chiave salvata e registra l'esito; restituisce lo stato della chiave (mai la chiave)."""
    riga = ChiaveServizio.objects.filter(servizio=SERVIZIO).first()
    if riga is None:
        raise SenzaChiave("Nessuna chiave di Textor salvata.")
    dettaglio = ""
    try:
        codice, dati = richiesta("GET", "proposals", {"since": timezone.localdate().isoformat()})
        esito = {200: "valida", 401: "rifiutata", 403: "non abilitata"}.get(codice, "errore")
        dettaglio = _messaggio_di_textor(dati)
        if esito == "errore":
            dettaglio = dettaglio or f"Codice HTTP {codice}."
    except chiavi.ChiaveIllegibile:
        esito = "illeggibile"
    except OSError:                                           # rete, DNS, attesa scaduta
        esito = "irraggiungibile"
    messaggio = SPIEGAZIONI[esito] + (f" Textor: «{dettaglio}»" if dettaglio and esito != "valida" else "")
    ChiaveServizio.objects.filter(pk=riga.pk).update(verificata_il=timezone.now(), esito_verifica=esito,
                                                     messaggio_verifica=messaggio)
    return chiavi.stato(SERVIZIO)
