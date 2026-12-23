"""Fermare qualsiasi lavoro in coda o in corso, uno alla volta o tutti insieme (REQ-UI-31).

Ogni lavoro del portale nasce da :class:`Compito`, la classe di base dei compiti Celery (``config/celery.py``):

- prima di partire guarda se qualcuno ne ha chiesto l'interruzione mentre era in coda, e in quel caso non fa nulla;
- segue l'avanzamento (:mod:`rfm.avanzamento`), così l'interruzione arriva anche ai lavori che lo segnalano;
- i compiti con ``atomico = True`` girano in una sola transazione: se si fermano, non resta nulla di ciò che avevano
  scritto. Gli altri (importazioni, arricchimenti, eliminazioni) hanno già transazioni proprie, un passo alla volta.

Fermare un lavoro (:func:`interrompi`):

- **in coda**: non parte più (revoca al worker e, se il messaggio arriva lo stesso, il controllo all'avvio);
- **in corso**: per gli arricchimenti, che segnalano l'avanzamento spesso, prima la richiesta gentile; per gli altri
  il worker termina il processo, e PostgreSQL annulla la transazione aperta perché la connessione si chiude;
- **senza notizie** da ore (il worker è stato riavviato e il lavoro non c'è più): si chiude la voce.

:func:`ferma_tutto` fa lo stesso con tutto ciò che è in coda o in corso e svuota la coda: è il «reset».

Poter fermare un'azione lunga è uno dei controlli che l'utente deve avere (Nielsen e Molich 1990,
doi:10.1145/97243.97281).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

from celery import Task
from celery.signals import task_revoked


class Compito(Task):
    """Base di tutti i compiti del portale: interruzione, avanzamento e, se ``atomico``, una sola transazione."""

    atomico = False

    def __call__(self, *args, **kwargs):
        from django.db import transaction

        from apps.networks.cache import chiudi_sospesi
        from apps.notifications import avanzamento as av
        from rfm import avanzamento

        tid = getattr(self.request, "id", None) or ""
        if tid and av.interruzione_chiesta(tid):          # fermato mentre era in coda: non parte
            return {"stato": "interrotto"}
        try:
            with avanzamento.segui(av.registro(tid)):
                if not self.atomico:
                    return super().__call__(*args, **kwargs)
                with transaction.atomic():
                    risultato = super().__call__(*args, **kwargs)
                    avanzamento.controlla()                # l'ultima occasione prima di confermare
                    return risultato
        except avanzamento.Interrotto:
            return {"stato": "interrotto"}
        finally:                                           # ciò che ha scritto si vede appena finisce (REQ-NF-20)
            chiudi_sospesi()


def _eager() -> bool:
    from celery import current_app
    return bool(current_app.conf.task_always_eager)


def _al_worker(metodo: str, *args, **kwargs):
    """Un comando al worker (revoca, svuotamento della coda); senza worker, come nel collaudo, non serve."""
    if _eager():
        return None
    from celery import current_app
    try:
        return getattr(current_app.control, metodo)(*args, **kwargs)
    except Exception:                    # broker irraggiungibile: restano il controllo all'avvio e la voce chiusa
        return None


def _chiudi(a, esito: str) -> None:
    from django.utils import timezone
    from apps.notifications.models import Attivita
    Attivita.objects.filter(pk=a.pk, stato__in=[Attivita.Stato.IN_CODA, Attivita.Stato.IN_CORSO]).update(
        stato=Attivita.Stato.INTERROTTA, finita_il=timezone.now(), esito=esito[:1000])


def interrompi(a, forza: bool = False) -> str:
    """Ferma un'attività; restituisce che cosa è successo: «in coda», «richiesta», «terminata», «chiusa», «già finita»."""
    from apps.notifications import attivita as att
    from apps.notifications import avanzamento as av
    from apps.notifications.models import Attivita
    S = Attivita.Stato

    if a.stato not in (S.IN_CODA, S.IN_CORSO):
        return "già finita"
    if a.task_id:
        av.chiedi_interruzione(a.task_id)
    arricchimento = a.tipo == "arricchimento" and a.oggetto.startswith("arricchimento:")
    if arricchimento:
        _chiudi_arricchimento(a)
    if att.senza_notizie(a):
        _chiudi(a, "Chiusa: nessuna notizia da ore, il lavoro non c'era più (probabilmente un riavvio del worker)")
        return "chiusa"
    if a.stato == S.IN_CODA:
        if a.task_id:
            _al_worker("revoke", a.task_id)
        _chiudi(a, "Annullata prima di partire")
        return "in coda"
    if arricchimento and not forza:                     # si ferma da sé alla segnalazione successiva
        return "richiesta"
    if a.task_id:
        _al_worker("revoke", a.task_id, terminate=True, signal="SIGTERM")
    _chiudi(a, "Interrotta da un amministratore: le modifiche del passo in corso sono state annullate")
    return "terminata"


def _chiudi_arricchimento(a) -> None:
    from apps.prosopography.arricchimenti import interrompi as ferma
    from apps.prosopography.models import Arricchimento
    lavoro = Arricchimento.objects.filter(pk=a.oggetto.partition(":")[2] or 0).first()
    if lavoro is None:
        return
    if not lavoro.task_id and a.task_id:
        lavoro.task_id = a.task_id
    ferma(lavoro)


def ferma_tutto(user=None) -> dict:
    """Il «reset»: svuota la coda e ferma tutto ciò che è in coda o in corso, annullando le modifiche in corso."""
    from django.utils import timezone

    from apps.notifications.models import Attivita
    from apps.prosopography.models import Arricchimento
    S = Attivita.Stato
    conti = {"in coda": 0, "terminata": 0, "richiesta": 0, "chiusa": 0, "già finita": 0}
    svuotata = _al_worker("purge")
    for a in list(Attivita.objects.filter(stato__in=[S.IN_CODA, S.IN_CORSO]).order_by("creata_il")):
        conti[interrompi(a, forza=True)] += 1
    # registri degli arricchimenti rimasti aperti senza un'attività (per esempio dopo un riavvio)
    orfani = Arricchimento.objects.filter(stato__in=[Arricchimento.Stato.IN_CODA, Arricchimento.Stato.IN_CORSO]).update(
        stato=Arricchimento.Stato.INTERROTTO, finito_il=timezone.now(),
        errore="Interrotto con «Ferma tutto»: tutte le modifiche del modulo sono state annullate.")
    if any(conti[k] for k in ("in coda", "terminata", "chiusa")) or orfani:
        from apps.notifications.servizi import ad_amministratori
        chi = user.get_username() if getattr(user, "is_authenticated", False) else "il sistema"
        ad_amministratori("attivita", "Fermate tutte le attività",
                          testo=f"{chi}: {conti['in coda']} in coda annullate, {conti['terminata']} in corso interrotte, "
                                f"{conti['chiusa']} senza notizie chiuse", collegamento="/amministrazione?scheda=attivita",
                          escludi=user)
    return {"annullate_in_coda": conti["in coda"], "interrotte_in_corso": conti["terminata"] + conti["richiesta"],
            "chiuse_senza_notizie": conti["chiusa"], "arricchimenti_chiusi": orfani,
            "messaggi_tolti_dalla_coda": svuotata if isinstance(svuotata, int) else None}


@task_revoked.connect
def _revocata(request=None, terminated=None, **kw):
    """Una revoca fatta da fuori (o il termine del processo): la voce si chiude come interrotta."""
    from apps.notifications.models import Attivita
    tid = getattr(request, "id", None)
    a = Attivita.objects.filter(task_id=tid).first() if tid else None
    if a:
        _chiudi(a, "Interrotta: le modifiche del passo in corso sono state annullate" if terminated
                else "Annullata prima di partire")
