from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Notificacao
from .serializers import NotificacaoSerializer


class NotificacaoViewSet(
    mixins.ListModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """
    Notificações do usuário autenticado (S4-01).

    - `GET /api/notificacoes/` — lista as próprias notificações (paginado,
      mais recentes primeiro). Filtro opcional `?lida=false`.
    - `PATCH /api/notificacoes/{id}/` — marca como lida.
    - `POST /api/notificacoes/marcar-todas-lidas/` — marca todas como lidas.
    """

    serializer_class = NotificacaoSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "patch", "post", "head", "options"]

    def get_queryset(self):
        qs = Notificacao.objects.filter(destinatario=self.request.user)
        lida = self.request.query_params.get("lida")
        if lida is not None:
            qs = qs.filter(lida=lida.lower() in ("true", "1"))
        return qs

    @action(detail=False, methods=["post"], url_path="marcar-todas-lidas")
    def marcar_todas_lidas(self, request):
        atualizadas = Notificacao.objects.filter(
            destinatario=request.user, lida=False
        ).update(lida=True)
        return Response({"atualizadas": atualizadas})
