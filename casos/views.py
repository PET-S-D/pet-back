from rest_framework import mixins, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated

from .models import Caso
from .permissions import IsAPS
from .serializers import CasoSerializer


class CasoViewSet(mixins.CreateModelMixin, viewsets.GenericViewSet):
    """
    Endpoints de casos de matriciamento.

    S2-02: criação de caso (POST /api/casos/) — apenas perfil APS. A
    listagem (GET) será adicionada em S2-03.
    """

    serializer_class = CasoSerializer
    permission_classes = [IsAuthenticated, IsAPS]
    queryset = Caso.objects.all()

    def perform_create(self, serializer):
        user = self.request.user
        if user.unidade is None:
            raise ValidationError(
                {"unidade_origem": "Seu usuário não possui unidade vinculada."}
            )
        # criador e unidade_origem vêm do usuário autenticado; estado inicial
        # é ABERTO (default do model), nunca do payload.
        serializer.save(criador=user, unidade_origem=user.unidade)
