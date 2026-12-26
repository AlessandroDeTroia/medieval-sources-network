"""Indirizzi dei suggerimenti: «prova» e «invia» sono aperti a tutti (config.accesso), «ricevuti» agli amministratori."""
from django.urls import path

from . import api

urlpatterns = [
    path("suggerimenti/prova/", api.prova, name="suggerimenti-prova"),
    path("suggerimenti/invia/", api.invia, name="suggerimenti-invia"),
    path("suggerimenti/ricevuti/", api.ricevuti, name="suggerimenti-ricevuti"),
    path("suggerimenti/ricevuti/<int:pk>/", api.ricevuto, name="suggerimento"),
]
