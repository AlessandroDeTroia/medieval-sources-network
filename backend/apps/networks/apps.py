from django.apps import AppConfig


class NetworksConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.networks"
    verbose_name = "Reti"

    def ready(self):
        from apps.networks.cache import collega
        collega()                       # le modifiche ai dati invalidano le esplorazioni in cache (REQ-NF-06)
