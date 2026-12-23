"""Lavori in coda per le schede: moduli di arricchimento avviati dal pannello (REQ-ARR-25).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from celery import shared_task


@shared_task(bind=True)
def esegui_arricchimento(self, lavoro_id: int) -> dict:
    from apps.prosopography.arricchimenti import esegui
    from apps.prosopography.models import Arricchimento
    lavoro = esegui(Arricchimento.objects.get(pk=lavoro_id), self.request.id or "")
    return {"stato": lavoro.stato, "esito": lavoro.esito, "errore": lavoro.errore}


@shared_task(bind=True)
def pulizia_notturna_schede(self) -> dict:
    """Elimina le schede che nessuna fonte cita e su cui nessuno ha lavorato (REQ-AGG-11), poi rifà i controlli."""
    from django.conf import settings
    from apps.prosopography.pulizia import pulisci
    if not settings.CLEANUP_ENABLED:
        return {"saltata": "spenta con MSN_PULIZIA_SCHEDE"}
    return pulisci(self.request.id or "")
