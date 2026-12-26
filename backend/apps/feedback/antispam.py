"""La prova che ferma gli invii automatici dei suggerimenti (REQ-UI-67).

Invece di un CAPTCHA con immagini da riconoscere, il browser risolve un piccolo calcolo prima di inviare («prova di
lavoro»: Dwork e Naor 1993, doi:10.1007/3-540-48071-4_10). Chi scrive non se ne accorge, chi spedisce migliaia di messaggi
sì. I CAPTCHA visivi sono spesso difficili anche per le persone (Bursztein et al. 2010, doi:10.1109/SP.2010.31) e
quelli dei grandi fornitori manderebbero loro i dati di chi consulta il portale: qui tutto resta sul server.

Il server sceglie un numero e ne dà l'impronta SHA-256 con un sale casuale; il browser prova i numeri uno per uno. Il
gettone firmato lega sale e impronta: il server non conserva nulla finché la prova non è usata, e ognuna vale una volta
sola e per poco. Un programma scritto apposta può comunque risolverla: per questo c'è anche un limite per indirizzo.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import hashlib
import secrets

from django.core import signing
from django.core.cache import cache

FIRMA = "suggerimenti.prova"
MASSIMO = 200_000           # numeri da provare al più: una frazione di secondo al computer, qualche secondo su un telefono lento
VALE_SECONDI = 600


def impronta(sale: str, numero: int) -> str:
    return hashlib.sha256(f"{sale}:{numero}".encode()).hexdigest()


def nuova() -> dict:
    sale = secrets.token_hex(12)
    attesa = impronta(sale, secrets.randbelow(MASSIMO))
    return {"sale": sale, "impronta": attesa, "massimo": MASSIMO,
            "gettone": signing.dumps([sale, attesa], salt=FIRMA)}


def superata(gettone, numero) -> bool:
    """La prova è del server, non è scaduta, è risolta e non è già stata usata. Da qui in poi risulta usata."""
    if not isinstance(gettone, str) or type(numero) is not int or not 0 <= numero < MASSIMO:
        return False
    try:
        sale, attesa = signing.loads(gettone, salt=FIRMA, max_age=VALE_SECONDI)
    except signing.BadSignature:                        # anche scaduta
        return False
    if not secrets.compare_digest(impronta(sale, numero), attesa):
        return False
    return cache.add(f"suggerimenti:usata:{sale}", 1, VALE_SECONDI)     # falso se c'è già
