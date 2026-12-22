"""Lavori in coda per le fonti.

I controlli sull'intera base fanno parte dell'importazione: sono la sua ultima fase, non un'attività a sé, e si
fanno una volta sola alla fine di una serie di importazioni (REQ-UI-31).
"""
from celery import shared_task

from apps.quality.tasks import controlli_dopo_importazione
from apps.sources.models import Source
from apps.sources.services import import_version
from rfm.avanzamento import fasi

FASI = ("importazione", "controlli sull'intera base", "esplorazione di partenza")


@shared_task(bind=True)
def import_source_version(self, source_id: int, path: str) -> dict:
    with fasi(*FASI, pesi=(3, 2, 1)) as fase:
        version = import_version(Source.objects.get(pk=source_id), path)
        fase(FASI[1])
        controlli = controlli_dopo_importazione(self.request.id or "")
    return {"versione": version.pk, "nuova": True, **controlli}


@shared_task(bind=True)
def importa_edizione_dal_portale(self, edizione_id: int) -> dict:
    """Importazione richiesta dall'interfaccia o dall'amministrazione; i controlli seguono se c'è una novità."""
    from apps.sources.catalogo import importa_edizione
    from apps.sources.models import Edizione
    with fasi(*FASI, pesi=(3, 2, 1)) as fase:
        versione, nuova = importa_edizione(Edizione.objects.get(pk=edizione_id))
        riletta = bool(getattr(versione, "riletta", None))
        fase(FASI[1])
        controlli = controlli_dopo_importazione(self.request.id or "") if nuova or riletta else {}
    return {"versione": versione.pk, "nuova": nuova, "riletta": riletta, **controlli}


@shared_task(bind=True)
def aggiornamento_notturno_fonti(self) -> dict:
    """Catalogo dei portali, poi le edizioni seguite; dopo una novità, i controlli sull'intera base."""
    from apps.sources.catalogo import aggiorna_catalogo, aggiorna_seguite
    with fasi("catalogo", "edizioni seguite", "controlli sull'intera base", pesi=(1, 6, 2)) as fase:
        catalogo = aggiorna_catalogo()
        fase("edizioni seguite")
        esiti = aggiorna_seguite()
        fase("controlli sull'intera base")
        controlli = controlli_dopo_importazione(self.request.id or "") if any(
            e.get("nuova") or e.get("riletta") for e in esiti) else {}
    return {"catalogo": catalogo, "edizioni": esiti, **controlli}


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


@shared_task
def stato_proposte_textor() -> dict:
    """Lettura periodica dello stato delle proposte inviate a Textor (REQ-CON-13). Non chiama Textor se non c'è
    una chiave o se nessuna voce aspetta ancora una decisione."""
    from apps.sources import chiavi, textor_proposte, verso_textor
    if not chiavi.stato(textor_proposte.SERVIZIO)["configurata"]:
        return {"saltata": "nessuna chiave"}
    try:
        return verso_textor.leggi_stato()
    except (OSError, RuntimeError, chiavi.ChiaveIllegibile) as exc:
        return {"errore": str(exc)}


@shared_task
def aggiorna_riferimenti_dei_passi(fonte: str | None = None) -> dict:
    """I riferimenti DTS dei passi Textor importati prima che il connettore li conservasse (REQ-CON-10), dalla scheda
    «Verso Textor»: lo stesso lavoro del comando ``riferimenti_dei_passi``."""
    from apps.sources.riferimenti import riempi
    return riempi(fonte)
