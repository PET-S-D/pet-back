from django.apps import AppConfig


class CasosConfig(AppConfig):
    name = "casos"
    verbose_name = "Casos de matriciamento"

    def ready(self):
        # Registra os signals de auditoria (CasoHistorico).
        from . import signals  # noqa: F401
