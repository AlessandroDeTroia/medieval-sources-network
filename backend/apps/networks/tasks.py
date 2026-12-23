"""Lavori in coda per il calcolo delle reti."""
from celery import shared_task

from apps.networks.models import NetworkSpec
from apps.networks.services import compute


@shared_task(atomico=True)
def compute_network(spec_id: int, version_ids: list[int]) -> int:
    return compute(NetworkSpec.objects.get(pk=spec_id), version_ids).pk


@shared_task(atomico=True)
def verify_network(run_id: int, samples: int = 100, seed: int = 42) -> list[int]:
    from apps.networks.checks import verify
    from apps.networks.models import NetworkRun
    return [c.pk for c in verify(NetworkRun.objects.get(pk=run_id), samples, seed)]


@shared_task
def scalda_esplorazione() -> dict:
    """Calcola in anticipo l'esplorazione di partenza (tutto il portale, persone, frase) perché chi apre Esplora
    dopo un'importazione la trovi pronta nella cache (REQ-NF-06)."""
    from apps.networks.explore import ScopeError, explore
    try:
        r = explore({})
    except ScopeError as exc:
        return {"esito": exc.messaggio}
    return {"nodi": r["stats"].get("nodi", 0), "ridotta": bool(r.get("ridotta")), "dalla_cache": r["dalla_cache"]}
