"""Applicazione Celery: importazioni, validazione, calcolo delle reti."""
import os

from celery import Celery
from celery.signals import beat_init, worker_init

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
app = Celery("msn")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()


@worker_init.connect
@beat_init.connect
def _verifica_avvio(**kwargs):
    """Anche worker e beat rifiutano di partire in produzione con una chiave segreta debole."""
    from config.sicurezza import verifica_avvio
    verifica_avvio()
