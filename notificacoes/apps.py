from django.apps import AppConfig


class NotificacoesConfig(AppConfig):
    name = "notificacoes"
    verbose_name = "Notificações"

    def ready(self):
        from . import signals  # noqa: F401
        from . import emails  # noqa: F401
