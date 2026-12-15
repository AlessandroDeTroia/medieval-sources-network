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


@shared_task
def importa_edizione_dal_portale(edizione_id: int) -> dict:
    """Importazione richiesta dall'interfaccia o dall'amministrazione; i controlli seguono se c'è una novità."""
    from apps.sources.catalogo import importa_edizione
    from apps.sources.models import Edizione
    versione, nuova = importa_edizione(Edizione.objects.get(pk=edizione_id))
    if nuova:
        portal_checks_after_import.delay()
    return {"versione": versione.pk, "nuova": nuova}


@shared_task
def aggiornamento_notturno_fonti() -> dict:
    """Catalogo dei portali, poi le edizioni seguite; dopo una novità, i controlli sull'intera base."""
    from apps.sources.catalogo import aggiorna_catalogo, aggiorna_seguite
    catalogo = aggiorna_catalogo()
    esiti = aggiorna_seguite()
    if any(e.get("nuova") for e in esiti):
        portal_checks_after_import.delay()
    return {"catalogo": catalogo, "edizioni": esiti}


@shared_task
def aggiorna_catalogo_dei_portali() -> dict:
    from apps.sources.catalogo import aggiorna_catalogo
    return aggiorna_catalogo()


@shared_task
def elimina_fonti(ids: list[int], user_id: int | None = None, gruppo: int | None = None) -> dict:
    """Elimina le fonti e ciò che viene da loro (REQ-AGG-10): un lavoro in coda, perché può essere lungo."""
    from django.contrib.auth import get_user_model
    from apps.sources.rimozione import elimina
    user = get_user_model().objects.filter(pk=user_id).first() if user_id else None
    return elimina(ids, user, gruppo)
