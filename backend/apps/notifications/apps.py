from django.apps import AppConfig


class NotificationsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.notifications"
    verbose_name = "Notifiche"

    def ready(self):
        from apps.notifications import attivita, segnali  # noqa: F401 – collega i segnali (anche quelli di Celery)
