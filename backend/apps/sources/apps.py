from django.apps import AppConfig


class SourcesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.sources"
    verbose_name = "Fonti e corpus"

    def ready(self):
        import config.sicurezza  # noqa: F401 – registra il controllo della chiave segreta (check --deploy)
        import config.accesso  # noqa: F401 – registra il controllo di MSN_SEZIONI_PUBBLICHE
