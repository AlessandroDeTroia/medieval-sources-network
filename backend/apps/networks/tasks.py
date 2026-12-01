"""Lavori in coda per il calcolo delle reti."""
from celery import shared_task

from apps.networks.models import NetworkSpec
from apps.networks.services import compute


@shared_task
def compute_network(spec_id: int, version_ids: list[int]) -> int:
    return compute(NetworkSpec.objects.get(pk=spec_id), version_ids).pk


@shared_task
def verify_network(run_id: int, samples: int = 100, seed: int = 42) -> list[int]:
    from apps.networks.checks import verify
    from apps.networks.models import NetworkRun
    return [c.pk for c in verify(NetworkRun.objects.get(pk=run_id), samples, seed)]
