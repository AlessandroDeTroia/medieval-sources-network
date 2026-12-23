"""Chiavi dei servizi esterni cifrate nel database (REQ-CON-12).

Cifratura autenticata Fernet (AES-128 in CBC con HMAC-SHA256, specifica: https://github.com/fernet/spec), dalla
libreria ``cryptography``. La chiave di cifratura sta fuori dal database:

- ``MSN_CHIAVE_CIFRATURA``: una o più chiavi Fernet separate da virgole; la prima cifra, tutte decifrano, così la si
  cambia senza perdere ciò che è salvato;
- se manca, una chiave ricavata dalla ``DJANGO_SECRET_KEY`` con HKDF-SHA256 (RFC 5869). In questo caso, cambiare la
  SECRET_KEY rende illeggibili le chiavi salvate, che vanno reinserite.

Chi copia solo il database non legge le chiavi. La chiave in chiaro esce di qui solo verso il servizio a cui
appartiene (``leggi``): mai nelle risposte dell'API, nei registri o nei messaggi d'errore.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
import base64
import re

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from django.conf import settings
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables

from .models import ChiaveServizio
from rfm.errori import DatiNonValidi

LUNGHEZZA_MINIMA = 12
LUNGHEZZA_MASSIMA = 512
_FORMA = re.compile(r"[\x21-\x7e]+")             # ASCII stampabile, senza spazi: va in un'intestazione HTTP


class ChiaveNonValida(DatiNonValidi):
    """La chiave inserita non si può usare (vuota, troppo corta, con spazi o caratteri non ASCII)."""


class ChiaveIllegibile(RuntimeError):
    """La chiave salvata non si decifra più: è cambiata la chiave di cifratura (o la SECRET_KEY da cui deriva)."""


def _derivata() -> Fernet:
    hkdf = HKDF(algorithm=hashes.SHA256(), length=32, salt=b"msn-chiavi-servizi", info=b"fernet")
    return Fernet(base64.urlsafe_b64encode(hkdf.derive(settings.SECRET_KEY.encode())))


def cifratura() -> str:
    """«dedicata» se c'è MSN_CHIAVE_CIFRATURA, altrimenti «derivata» (dalla SECRET_KEY)."""
    return "dedicata" if _dedicate() else "derivata"


def _dedicate() -> list[str]:
    return [c.strip() for c in (settings.MSN_CHIAVE_CIFRATURA or "").split(",") if c.strip()]


def _cifrario() -> MultiFernet:
    # la derivata resta in fondo anche con una chiave dedicata: ciò che era stato salvato prima si legge ancora
    return MultiFernet([*(Fernet(c.encode()) for c in _dedicate()), _derivata()])


@sensitive_variables("chiave")
def indizio(chiave: str) -> str:
    """Inizio fino al trattino basso (al più 8 caratteri) e ultime quattro cifre: «txp_…9f3a»."""
    prefisso = chiave.split("_", 1)[0] + "_" if "_" in chiave[:8] else ""
    return f"{prefisso}…{chiave[-4:]}"


@sensitive_variables("chiave")
def controlla(chiave: str) -> tuple[str, list[str]]:
    """La chiave ripulita dagli spazi ai margini e gli avvisi; ChiaveNonValida se non si può usare."""
    chiave = (chiave or "").strip()
    if chiave.lower().startswith("bearer "):                 # incollata con l'intestazione intera
        chiave = chiave[7:].strip()
    if not chiave:
        raise ChiaveNonValida("La chiave è vuota.")
    if not _FORMA.fullmatch(chiave):
        raise ChiaveNonValida("La chiave contiene spazi o caratteri non ammessi: va copiata così come è stata data.")
    if not LUNGHEZZA_MINIMA <= len(chiave) <= LUNGHEZZA_MASSIMA:
        raise ChiaveNonValida(f"Una chiave è lunga tra {LUNGHEZZA_MINIMA} e {LUNGHEZZA_MASSIMA} caratteri.")
    avvisi = []
    if not chiave.startswith("txp_"):
        avvisi.append("Le chiavi di Textor cominciano di solito con «txp_»: controlla di aver copiato quella giusta.")
    return chiave, avvisi


@sensitive_variables("chiave")
def salva(servizio: str, chiave: str, utente) -> tuple[ChiaveServizio, list[str]]:
    """Cifra e salva la chiave (sostituisce la precedente); la verifica precedente non vale più."""
    chiave, avvisi = controlla(chiave)
    riga, _ = ChiaveServizio.objects.update_or_create(servizio=servizio, defaults={
        "cifrata": _cifrario().encrypt(chiave.encode()), "indizio": indizio(chiave), "salvata_da": utente,
        "salvata_il": timezone.now(), "verificata_il": None, "esito_verifica": "", "messaggio_verifica": ""})
    return riga, avvisi


def leggi(servizio: str) -> str | None:
    """La chiave in chiaro, solo per inviarla al servizio; None se non c'è."""
    riga = ChiaveServizio.objects.filter(servizio=servizio).first()
    if riga is None:
        return None
    try:
        return _cifrario().decrypt(bytes(riga.cifrata)).decode()
    except InvalidToken:
        raise ChiaveIllegibile("La chiave salvata non si decifra più: è cambiata la chiave di cifratura del server "
                               "(MSN_CHIAVE_CIFRATURA o DJANGO_SECRET_KEY). Va inserita di nuovo.") from None


def rimuovi(servizio: str) -> bool:
    return ChiaveServizio.objects.filter(servizio=servizio).delete()[0] > 0


def stato(servizio: str) -> dict:
    """Ciò che l'amministratore vede: se c'è, l'indizio, chi e quando, l'ultima verifica. Mai la chiave."""
    riga = ChiaveServizio.objects.filter(servizio=servizio).select_related("salvata_da").first()
    base = {"servizio": servizio, "cifratura": cifratura()}
    if riga is None:
        return {**base, "configurata": False}
    leggibile = True
    try:
        leggi(servizio)
    except ChiaveIllegibile:
        leggibile = False
    return {**base, "configurata": True, "leggibile": leggibile, "indizio": riga.indizio,
            "salvata_da": riga.salvata_da.get_username() if riga.salvata_da else None,
            "salvata_il": riga.salvata_il, "verificata_il": riga.verificata_il,
            "esito_verifica": riga.esito_verifica, "messaggio_verifica": riga.messaggio_verifica}
