from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework import mixins, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated

from .models import Caso
from .permissions import IsAPS
from .serializers import CasoDetailSerializer, CasoSerializer

User = get_user_model()


class CasoViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """
    Endpoints de casos de matriciamento.

    - `POST /api/casos/` (S2-02): cria caso — apenas perfil APS.
    - `GET /api/casos/` (S2-03): lista casos com escopo por perfil,
      filtros (estado, unidade, data) e paginação.
    - `GET /api/casos/{id}/` (S2-07): detalhe do caso com timeline de
      histórico. O escopo por perfil vale aqui também (fora do escopo → 404).
    """

    serializer_class = CasoSerializer

    def get_serializer_class(self):
        if self.action == "retrieve":
            return CasoDetailSerializer
        return CasoSerializer

    def get_permissions(self):
        # Criar exige perfil APS; listar/detalhar basta estar autenticado (o
        # escopo por perfil é aplicado no queryset).
        if self.action == "create":
            return [IsAuthenticated(), IsAPS()]
        return [IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        qs = Caso.objects.select_related("unidade_origem", "unidade_destino", "criador")

        if self.action == "retrieve":
            qs = qs.prefetch_related("historico", "historico__autor")

        # Escopo por perfil: APS vê os casos que criou; ESPECIALIZADO vê os
        # casos destinados à sua unidade; GESTOR/ADMIN veem todos.
        perfil = getattr(user, "perfil", None)
        if perfil == User.Perfil.APS:
            qs = qs.filter(criador=user)
        elif perfil == User.Perfil.ESPECIALIZADO:
            qs = qs.filter(unidade_destino=user.unidade)

        params = self.request.query_params

        estado = params.get("estado")
        if estado:
            qs = qs.filter(estado=estado)

        unidade = params.get("unidade")
        if unidade:
            qs = qs.filter(Q(unidade_origem=unidade) | Q(unidade_destino=unidade))

        data_inicio = params.get("data_inicio")
        if data_inicio:
            qs = qs.filter(created_at__date__gte=data_inicio)

        data_fim = params.get("data_fim")
        if data_fim:
            qs = qs.filter(created_at__date__lte=data_fim)

        return qs

    def perform_create(self, serializer):
        user = self.request.user
        if user.unidade is None:
            raise ValidationError(
                {"unidade_origem": "Seu usuário não possui unidade vinculada."}
            )
        # criador e unidade_origem vêm do usuário autenticado; estado inicial
        # é ABERTO (default do model), nunca do payload.
        serializer.save(criador=user, unidade_origem=user.unidade)
