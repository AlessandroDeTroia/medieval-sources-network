"""Punto d'ingresso WSGI (gunicorn). In produzione rifiuta di partire con una chiave segreta debole."""
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
application = get_wsgi_application()

from config.sicurezza import verifica_avvio  # noqa: E402 – dopo il caricamento delle impostazioni

verifica_avvio()
