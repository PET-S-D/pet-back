"""
Autenticação JWT no handshake do WebSocket (S5-02).

O token de acesso é passado na query string (`?token=<access>`), pois o
navegador não permite cabeçalhos customizados na abertura de um WebSocket.
"""

from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken

User = get_user_model()


@database_sync_to_async
def _usuario_do_token(token):
    try:
        access = AccessToken(token)
        return User.objects.get(id=access["user_id"])
    except (TokenError, User.DoesNotExist, KeyError):
        return AnonymousUser()


class JWTAuthMiddleware(BaseMiddleware):
    """Popula `scope['user']` a partir do token JWT na query string."""

    async def __call__(self, scope, receive, send):
        query = parse_qs(scope.get("query_string", b"").decode())
        token = (query.get("token") or [None])[0]
        scope["user"] = await _usuario_do_token(token) if token else AnonymousUser()
        return await super().__call__(scope, receive, send)
