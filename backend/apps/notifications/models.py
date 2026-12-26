"""Notifiche per chi usa il portale (REQ-UI-18).

Una notifica dice che è successo qualcosa che l'utente probabilmente vuole sapere, e dove guardare. Non interrompe:
compare come numero sulla campanella e in un elenco, senza finestre che si aprono da sole, perché le interruzioni
costano tempo e concentrazione (Mark et al. 2008, doi:10.1145/1357054.1357072) e chi riceve avvisi vuole poterli
filtrare per tipo (Iqbal e Horvitz 2010, doi:10.1145/1718918.1718926): ogni tipo si può spegnere.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from django.conf import settings
from django.db import models


class Notifica(models.Model):
    class Tipo(models.TextChoices):
        ARRICCHIMENTO = "arricchimento", "Arricchimenti"
        IMPORTAZIONE = "importazione", "Importazioni"
        SEGNALAZIONE = "segnalazione", "Segnalazioni"
        ANOMALIE = "anomalie", "Anomalie gravi"
        PROPOSTA = "proposta", "Proposte sulle schede"
        VERSIONE = "versione", "Versioni"
        ATTIVITA = "attivita", "Attività fermate"
        SUGGERIMENTO = "suggerimento", "Suggerimenti di chi consulta il portale"

    class Esito(models.TextChoices):
        INFO = "info"
        OK = "ok"
        ERRORE = "errore"

    destinatario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifiche")
    tipo = models.CharField(max_length=20, choices=Tipo.choices)
    esito = models.CharField(max_length=10, choices=Esito.choices, default=Esito.INFO)
    titolo = models.CharField(max_length=300)
    testo = models.TextField(blank=True)
    collegamento = models.CharField(max_length=300, blank=True, help_text="Percorso dell'interfaccia, es. /revisione")
    chiave = models.CharField(max_length=200, blank=True, help_text="Evita doppioni dello stesso evento")
    creata_il = models.DateTimeField(auto_now_add=True)
    letta_il = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-creata_il", "-pk"]
        indexes = [models.Index(fields=["destinatario", "letta_il"])]
        constraints = [models.UniqueConstraint(fields=["destinatario", "chiave"], condition=~models.Q(chiave=""),
                                               name="notifica_unica_per_chiave")]
        verbose_name_plural = "notifiche"

    def __str__(self):
        return f"{self.destinatario} · {self.titolo}"


class PreferenzeNotifiche(models.Model):
    utente = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="preferenze_notifiche")
    spenti = models.JSONField(default=list, blank=True, help_text="Tipi di notifica che l'utente non vuole ricevere")

    class Meta:
        verbose_name_plural = "preferenze delle notifiche"


class Attivita(models.Model):
    """Un lavoro in coda o in corso: importazioni, catalogo, aggiornamento notturno, controlli, arricchimenti, reti
    (REQ-UI-29). Si registra da sé dai lavori in coda (``apps.notifications.attivita``), perché chi amministra sappia
    che cosa sta girando, da quanto e com'è finito, e se può passare ad altro (stato del sistema visibile: Nielsen,
    Molich 1990, doi:10.1145/97243.97281; avanzamento mostrato: Myers 1985, doi:10.1145/317456.317459)."""

    class Stato(models.TextChoices):
        IN_CODA = "in coda"
        IN_CORSO = "in corso"
        FINITA = "finita"
        ERRORE = "errore"
        INTERROTTA = "interrotta"

    tipo = models.CharField(max_length=30)
    compito = models.CharField(max_length=200, help_text="Nome del lavoro in coda")
    task_id = models.CharField(max_length=100, blank=True, db_index=True)
    titolo = models.CharField(max_length=300)
    oggetto = models.CharField(max_length=100, blank=True, help_text="A che cosa si riferisce, es. edizione:12")
    collegamento = models.CharField(max_length=300, blank=True)
    stato = models.CharField(max_length=10, choices=Stato.choices, default=Stato.IN_CODA)
    esito = models.TextField(blank=True)
    avviata_da = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    creata_il = models.DateTimeField(auto_now_add=True)
    iniziata_il = models.DateTimeField(null=True, blank=True)
    finita_il = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-creata_il", "-pk"]
        verbose_name = "attività"
        verbose_name_plural = "attività"

    def __str__(self):
        return f"{self.titolo} ({self.stato})"
