"""Lavori in coda per le fonti."""
from celery import shared_task

from apps.quality.tasks import portal_checks_after_import
from apps.sources.models import Source
from apps.sources.services import import_version


@shared_task
def import_source_version(source_id: int, path: str) -> int:
    version = import_version(Source.objects.get(pk=source_id), path)
    portal_checks_after_import.delay()                  # controlli sull'intera base dopo l'importazione
    return version.pk
