"""Lavori in coda per i controlli.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
"""
from celery import shared_task

from apps.quality.models import ValidationRun


@shared_task
def run_checks(trigger: str = ValidationRun.Trigger.SCHEDULED, user_id: int | None = None,
               versions: bool = True, portal: bool = True) -> list[int]:
    from django.contrib.auth import get_user_model
    from apps.quality.controls import run_all
    user = get_user_model().objects.filter(pk=user_id).first() if user_id else None
    return [r.pk for r in run_all(trigger, user, versions=versions, portal=portal)]


@shared_task
def portal_checks_after_import() -> int:
    from apps.quality.controls import validate_portal
    return validate_portal(ValidationRun.Trigger.IMPORT).pk
