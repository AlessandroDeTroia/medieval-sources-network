"""Indirizzi dell'API pubblica (con chiave) e della gestione delle chiavi (amministratori)."""
from django.urls import path

from . import gestione, pubblica

urlpatterns = [
    path("pubblica/v1/", pubblica.indice, name="api-pubblica"),
    path("pubblica/v1/fonti/", pubblica.fonti, name="api-pubblica-fonti"),
    path("pubblica/v1/schede/", pubblica.elenco, name="api-pubblica-schede"),
    path("pubblica/v1/schede/<int:pk>/", pubblica.scheda, name="api-pubblica-scheda"),
    path("pubblica/v1/schede/<int:pk>/menzioni/", pubblica.menzioni, name="api-pubblica-menzioni"),
    path("chiavi-api/", gestione.elenco_chiavi, name="chiavi-api"),
    path("chiavi-api/<int:pk>/revoca/", gestione.revoca, name="chiavi-api-revoca"),
    path("chiavi-api/<int:pk>/", gestione.cancella, name="chiavi-api-cancella"),
]
