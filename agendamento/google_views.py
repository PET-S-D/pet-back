"""
Endpoints do fluxo OAuth do Google Calendar (S7-01).

- GET  /api/google/status/       — se a integração está habilitada e conectada
- GET  /api/google/auth-url/     — URL de autorização (redireciona ao Google)
- POST /api/google/callback/     — troca o `code` por credenciais e salva
- POST /api/google/disconnect/   — desconecta a conta
"""

from django.conf import settings
from django.utils import timezone
from drf_spectacular.utils import extend_schema, inline_serializer, OpenApiResponse
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from . import google_calendar
from .models import GoogleCredential


class GoogleStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        conectado = GoogleCredential.objects.filter(usuario=request.user).exists()
        return Response(
            {
                "habilitado": settings.GOOGLE_CALENDAR_ENABLED,
                "conectado": conectado,
            }
        )


@extend_schema(
    responses=inline_serializer("GoogleAuthUrl", {"url": serializers.CharField()})
)
class GoogleAuthUrlView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not settings.GOOGLE_CALENDAR_ENABLED:
            return Response(
                {"detail": "Integração com o Google Calendar não configurada."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response({"url": google_calendar.gerar_url_autorizacao()})


@extend_schema(
    request=inline_serializer("GoogleCallback", {"code": serializers.CharField()}),
    responses=OpenApiResponse(description="Conecta a conta Google do usuário."),
)
class GoogleCallbackView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if not settings.GOOGLE_CALENDAR_ENABLED:
            return Response(
                {"detail": "Integração com o Google Calendar não configurada."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        code = request.data.get("code")
        if not code:
            return Response(
                {"code": "Código de autorização ausente."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            cred = google_calendar.trocar_codigo_por_credencial(code)
        except Exception:  # noqa: BLE001
            return Response(
                {"detail": "Não foi possível autorizar com o Google. Tente de novo."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not cred.refresh_token:
            return Response(
                {
                    "detail": (
                        "O Google não devolveu um refresh token. Refaça a "
                        "autorização concedendo acesso offline."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        GoogleCredential.objects.update_or_create(
            usuario=request.user,
            defaults={
                "refresh_token": cred.refresh_token,
                "token": cred.token or "",
                "token_uri": cred.token_uri or "https://oauth2.googleapis.com/token",
                "scopes": " ".join(cred.scopes or []),
                "expiry": (
                    timezone.make_aware(cred.expiry)
                    if cred.expiry and timezone.is_naive(cred.expiry)
                    else cred.expiry
                ),
            },
        )
        return Response({"conectado": True})


@extend_schema(
    request=None,
    responses=inline_serializer(
        "GoogleDisconnect", {"conectado": serializers.BooleanField()}
    ),
)
class GoogleDisconnectView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        GoogleCredential.objects.filter(usuario=request.user).delete()
        return Response({"conectado": False})
