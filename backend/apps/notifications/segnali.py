"""Gli eventi che generano notifiche (REQ-UI-18), collegati ai modelli che li registrano.

- arricchimento finito o in errore → chi l'ha avviato (o gli amministratori);
- nuova versione di una fonte → amministratori; se la fonte ha una versione precedente fissata, anche l'avviso
  che ne esiste una più recente;
- nuova segnalazione su un'anomalia → amministratori, tranne chi l'ha scritta;
- nuova proposta sulle schede → amministratori; proposta decisa → chi l'aveva fatta.

Gli errori di importazione dal catalogo e le anomalie gravi nuove dopo un controllo si notificano dove nascono
(``apps.sources.catalogo``, ``apps.quality.controls``).

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from apps.notifications.models import Notifica
from apps.notifications.servizi import ad_amministratori, amministratori, notifica
from apps.factoids.models import PropostaMenzione
from apps.prosopography.models import Arricchimento, Proposta
from apps.quality.models import Segnalazione
from apps.sources.models import SourceVersion

T, E = Notifica.Tipo, Notifica.Esito


def _ricorda_stato(sender, instance, **kw):
    instance._stato_prima = (sender.objects.filter(pk=instance.pk).values_list("stato", flat=True).first()
                             if instance.pk else None)


pre_save.connect(_ricorda_stato, sender=Arricchimento, dispatch_uid="notifiche-arricchimento-prima")
pre_save.connect(_ricorda_stato, sender=Proposta, dispatch_uid="notifiche-proposta-prima")
pre_save.connect(_ricorda_stato, sender=PropostaMenzione, dispatch_uid="notifiche-proposta-menzione-prima")


@receiver(post_save, sender=Arricchimento, dispatch_uid="notifiche-arricchimento")
def arricchimento(sender, instance: Arricchimento, **kw):
    fine = (Arricchimento.Stato.FINITO, Arricchimento.Stato.ERRORE)
    if instance.stato not in fine or getattr(instance, "_stato_prima", None) in fine:
        return
    from apps.prosopography.arricchimenti import MODULI
    modulo = MODULI.get(instance.modulo)
    nome = modulo.titolo if modulo else instance.modulo
    errore = instance.stato == Arricchimento.Stato.ERRORE
    notifica([instance.avviato_da] if instance.avviato_da else amministratori(), T.ARRICCHIMENTO,
             f"{nome}: {'errore' if errore else 'finito'}",
             testo=instance.errore[:300] if errore else "", esito=E.ERRORE if errore else E.OK,
             collegamento="/amministrazione?scheda=arricchimenti", chiave=f"arricchimento:{instance.pk}")


@receiver(post_save, sender=SourceVersion, dispatch_uid="notifiche-versione")
def versione(sender, instance: SourceVersion, created, **kw):
    if not created:
        return
    fonte = instance.source
    ad_amministratori(T.IMPORTAZIONE, f"Nuova versione di «{fonte.title}»",
                      testo=f"Versione {instance.label or instance.pk}", collegamento="/fonti",
                      chiave=f"versione:{instance.pk}", esito=E.OK)
    if fonte.versione_in_uso_id and fonte.versione_in_uso_id != instance.pk:
        ad_amministratori(T.VERSIONE, f"«{fonte.title}»: c'è una versione più recente di quella in uso",
                          testo=f"In uso la versione fissata {fonte.versione_in_uso_id}: {fonte.versione_motivo}"[:300],
                          collegamento=f"/amministrazione?scheda=edizioni&fonte={fonte.pk}", chiave=f"superata:{fonte.pk}:{instance.pk}")


@receiver(post_save, sender=Segnalazione, dispatch_uid="notifiche-segnalazione")
def segnalazione(sender, instance: Segnalazione, created, **kw):
    if not created:
        return
    a = instance.anomaly
    notifica(amministratori(), T.SEGNALAZIONE,
             f"{instance.autore.get_username()} segnala: {instance.get_decision_display()}",
             testo=f"{a.rule} – {a.message}"[:300], collegamento=f"/revisione?versione={a.version_id}&segnalate=true" if a.version_id else "/revisione?segnalate=true",
             chiave=f"segnalazione:{instance.pk}", escludi=instance.autore)


@receiver(post_save, sender=Proposta, dispatch_uid="notifiche-proposta")
def proposta(sender, instance: Proposta, created, **kw):
    if created:
        notifica(amministratori(), T.PROPOSTA,
                 f"{instance.autore.get_username()} propone: {instance.get_tipo_display()} «{instance.entita.label}»",
                 testo=instance.nota[:300], collegamento="/amministrazione?scheda=proposte",
                 chiave=f"proposta:{instance.pk}", escludi=instance.autore)
    elif instance.stato != Proposta.Stato.IN_ATTESA and getattr(instance, "_stato_prima", None) == Proposta.Stato.IN_ATTESA:
        accettata = instance.stato == Proposta.Stato.ACCETTATA
        notifica([instance.autore], T.PROPOSTA,
                 f"La tua proposta su «{instance.entita.label}» è stata {'accettata' if accettata else 'rifiutata'}",
                 testo=instance.motivazione[:300], collegamento=f"/schede/{instance.entita_id}",
                 chiave=f"proposta-decisa:{instance.pk}", esito=E.OK if accettata else E.INFO,
                 escludi=instance.decisa_da)


@receiver(post_save, sender=PropostaMenzione, dispatch_uid="notifiche-proposta-menzione")
def proposta_menzione(sender, instance: PropostaMenzione, created, **kw):
    """Proposte sulla marcatura di un passo (REQ-MOD-13): agli amministratori quando arrivano, a chi le ha fatte
    quando sono decise, con il collegamento al passo nel lettore."""
    scheda = instance.entita.label if instance.entita_id else f"{instance.nuova_label} (scheda nuova)"
    if created:
        notifica(amministratori(), T.PROPOSTA, f"{instance.autore.get_username()} propone: «{instance.testo}» → {scheda}",
                 testo=instance.nota[:300], collegamento="/amministrazione?scheda=proposte",
                 chiave=f"proposta-menzione:{instance.pk}", escludi=instance.autore)
    elif instance.stato != PropostaMenzione.Stato.IN_ATTESA and getattr(instance, "_stato_prima", None) == PropostaMenzione.Stato.IN_ATTESA:
        accettata = instance.stato == PropostaMenzione.Stato.ACCETTATA
        doc = instance.segmento.document_id if instance.segmento_id else None
        notifica([instance.autore], T.PROPOSTA,
                 f"La tua proposta «{instance.testo}» → {scheda} è stata {'accettata' if accettata else 'rifiutata'}",
                 testo=instance.motivazione[:300],
                 collegamento=f"/lettore/{instance.versione_id}" + (f"?documento={doc}" if doc else ""),
                 chiave=f"proposta-menzione-decisa:{instance.pk}", esito=E.OK if accettata else E.INFO,
                 escludi=instance.decisa_da)
