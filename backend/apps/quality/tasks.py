"""Lavori in coda per i controlli.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from celery import shared_task
from django.db import transaction

from apps.quality.models import ValidationRun


@shared_task(atomico=True)
def run_checks(trigger: str = ValidationRun.Trigger.SCHEDULED, user_id: int | None = None,
               versions: bool = True, portal: bool = True) -> list[int]:
    from django.contrib.auth import get_user_model
    from apps.quality.controls import run_all
    user = get_user_model().objects.filter(pk=user_id).first() if user_id else None
    return [r.pk for r in run_all(trigger, user, versions=versions, portal=portal)]


@shared_task(atomico=True)
def decidi_selezione(ids: list[int], decisione: str, motivo: str, user_id: int) -> dict:
    """Una decisione su molte anomalie scelte nella revisione (REQ-UI-35): in coda, seguibile e interrompibile;
    tutto in una transazione, quindi un'interruzione non lascia decisioni a metà."""
    from django.contrib.auth import get_user_model
    from apps.quality.effetti import decidi_molte
    utente = get_user_model().objects.get(pk=user_id)
    return decidi_molte(ids, decisione, motivo, utente)


def altre_importazioni(task_id: str = "") -> bool:
    """C'è un'importazione dopo questa, in coda o partita più tardi? Allora i controlli li farà lei.

    Così cinquanta importazioni di fila fanno i controlli sull'intera base una volta sola, alla fine, invece di
    cinquanta (REQ-UI-31). L'importazione partita per ultima li fa sempre: non restano mai senza controlli."""
    from django.utils import timezone

    from apps.notifications.models import Attivita
    S = Attivita.Stato
    mia = Attivita.objects.filter(task_id=task_id).first() if task_id else None
    quando = mia.creata_il if mia else timezone.now()
    altre = Attivita.objects.filter(tipo__in=["importazione", "aggiornamento notturno"]).exclude(task_id=task_id or None)
    return (altre.filter(stato=S.IN_CODA).exists()
            or altre.filter(stato=S.IN_CORSO, creata_il__gt=quando).exists())


def controlli_dopo_importazione(task_id: str = "") -> dict:
    """La parte finale di ogni importazione (non più un'attività a sé): controlli sull'intera base, in una
    transazione, poi l'esplorazione di partenza pronta nella cache (REQ-NF-06). Rimandati se segue un'altra
    importazione."""
    from apps.networks.explore import ScopeError, explore
    from apps.quality.controls import validate_portal
    from rfm.avanzamento import passo
    if altre_importazioni(task_id):
        return {"controlli": "rimandati all'ultima importazione"}
    passo("controlli sull'intera base")
    with transaction.atomic():
        run = validate_portal(ValidationRun.Trigger.IMPORT)
    passo("esplorazione di partenza")
    try:
        explore({})
    except ScopeError:
        pass
    return {"controlli": run.pk}


@shared_task(bind=True)
def portal_checks_after_import(self) -> dict:
    """Solo per i messaggi già in coda prima che i controlli diventassero parte dell'importazione."""
    return controlli_dopo_importazione(self.request.id or "")
