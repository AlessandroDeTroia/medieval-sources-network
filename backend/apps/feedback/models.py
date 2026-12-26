"""Suggerimenti di chi consulta il portale (REQ-UI-67): chi scrive, che cosa, e se un amministratore l'ha letto."""
from django.conf import settings
from django.db import models

TESTO_MAX = 5000


class Suggerimento(models.Model):
    """Un messaggio dalla pagina pubblica «Suggerimenti». Contiene dati personali: lo leggono solo gli amministratori,
    che lo cancellano quando non serve più. L'indirizzo IP non si conserva (docs/privacy.md)."""
    nome = models.CharField(max_length=100)
    cognome = models.CharField(max_length=100)
    email = models.EmailField()
    istituto = models.CharField(max_length=200, blank=True, help_text="Istituto di riferimento, facoltativo")
    testo = models.TextField(max_length=TESTO_MAX)
    creato_il = models.DateTimeField(auto_now_add=True)
    letto_da = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    letto_il = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-creato_il", "-pk"]
        verbose_name_plural = "suggerimenti"

    def __str__(self):
        return f"{self.nome} {self.cognome}, {self.creato_il:%d/%m/%Y}"
