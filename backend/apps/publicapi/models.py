"""Chiavi dell'API pubblica delle schede (REQ-NF-15): chi ne risponde, chi l'ha rilasciata, fino a quando vale."""
from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class ChiaveApi(models.Model):
    """Una chiave rilasciata da un amministratore a un responsabile, con nome e indirizzo email.

    Della chiave si conserva solo l'impronta SHA-256: è una stringa casuale di 256 bit, quindi dall'impronta non si
    risale alla chiave e non serve una funzione lenta come per le password. L'indizio serve a riconoscerla.
    """
    impronta = models.CharField(max_length=64, unique=True, editable=False)
    indizio = models.CharField(max_length=20, editable=False)
    responsabile = models.CharField(max_length=200, help_text="Nome e cognome di chi risponde dell'uso della chiave")
    indirizzo = models.EmailField(help_text="Indirizzo email del responsabile")
    uso = models.CharField(max_length=300, blank=True, help_text="Progetto o ente, a che cosa serve")
    limite_minuto = models.PositiveIntegerField(null=True, blank=True, help_text="Vuoto: il limite predefinito")
    limite_giorno = models.PositiveIntegerField(null=True, blank=True, help_text="Vuoto: il limite predefinito")
    creata_da = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    creata_il = models.DateTimeField(auto_now_add=True)
    scade_il = models.DateField(null=True, blank=True, help_text="Ultimo giorno in cui vale; vuoto: senza scadenza")
    revocata_da = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="+")
    revocata_il = models.DateTimeField(null=True, blank=True)
    ultimo_uso = models.DateTimeField(null=True, blank=True, help_text="Aggiornato al più una volta all'ora")

    class Meta:
        ordering = ["-creata_il", "-pk"]
        verbose_name = "chiave dell'API"
        verbose_name_plural = "chiavi dell'API"
        constraints = [models.CheckConstraint(condition=~Q(responsabile="") & ~Q(indirizzo=""),
                                              name="chiave_api_con_responsabile")]

    @property
    def stato(self) -> str:
        if self.revocata_il:
            return "revocata"
        return "scaduta" if self.scade_il and self.scade_il < timezone.localdate() else "attiva"

    def __str__(self):
        return f"{self.indizio} ({self.responsabile})"
