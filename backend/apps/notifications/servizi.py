"""Creare notifiche: a chi, di che tipo, una sola volta per evento.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction

from apps.notifications.models import Notifica, PreferenzeNotifiche

TENERE = 200            # notifiche conservate per utente: le più vecchie lette si cancellano


def amministratori():
    return get_user_model().objects.filter(is_staff=True, is_active=True)


def spenti(utente) -> set[str]:
    p = PreferenzeNotifiche.objects.filter(utente=utente).first()
    return set(p.spenti) if p else set()


def notifica(destinatari, tipo: str, titolo: str, testo: str = "", collegamento: str = "", chiave: str = "",
             esito: str = Notifica.Esito.INFO, escludi=None) -> list[Notifica]:
    """Una notifica per ciascun destinatario attivo che non ha spento il tipo; con ``chiave``, una sola per evento."""
    fatte = []
    for u in destinatari:
        if u is None or not getattr(u, "is_active", False) or (escludi is not None and u.pk == escludi.pk):
            continue
        if tipo in spenti(u):
            continue
        try:
            with transaction.atomic():
                fatte.append(Notifica.objects.create(destinatario=u, tipo=tipo, esito=esito, titolo=titolo[:300],
                                                     testo=testo, collegamento=collegamento[:300], chiave=chiave[:200]))
        except IntegrityError:                       # stesso evento già notificato
            continue
        vecchie = (Notifica.objects.filter(destinatario=u, letta_il__isnull=False)
                   .values_list("pk", flat=True)[TENERE:])
        if vecchie:
            Notifica.objects.filter(pk__in=list(vecchie)).delete()
    return fatte


def ad_amministratori(tipo: str, titolo: str, **kw) -> list[Notifica]:
    return notifica(amministratori(), tipo, titolo, **kw)
