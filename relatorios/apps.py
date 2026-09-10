from django.apps import AppConfig


class RelatoriosConfig(AppConfig):
    name = "relatorios"
    verbose_name = "Relatórios"

    def ready(self):
        from . import signals  # noqa: F401
