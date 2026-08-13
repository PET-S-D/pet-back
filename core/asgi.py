"""
ASGI config for core project.

Roteia HTTP (Django) e WebSocket (Channels). As rotas de WebSocket são
adicionadas na S5-02 (consumer de chat); aqui fica a casca do ProtocolTypeRouter.
"""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")

# Inicializa o app HTTP do Django antes de importar qualquer coisa do Channels
# que dependa dos apps carregados.
django_asgi_app = get_asgi_application()

from channels.routing import ProtocolTypeRouter, URLRouter  # noqa: E402

application = ProtocolTypeRouter(
    {
        "http": django_asgi_app,
        # Rotas de WebSocket entram na S5-02.
        "websocket": URLRouter([]),
    }
)
