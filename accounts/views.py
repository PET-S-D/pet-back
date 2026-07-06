from drf_spectacular.utils import extend_schema
from rest_framework import viewsets, filters
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from .models import Unidade, User
from .serializers import UnidadeSerializer, UserSerializer
from .permissions import IsAdminPerfil


class UserMeView(APIView):
    """Retorna os dados do usuário autenticado no momento."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses=UserSerializer)
    def get(self, request):
        serializer = UserSerializer(request.user)
        return Response(serializer.data)


class UserViewSet(viewsets.ModelViewSet):
    """CRUD de usuários — restrito a ADMIN (S1-03)."""

    serializer_class = UserSerializer
    permission_classes = [IsAdminPerfil]
    filter_backends = [filters.SearchFilter]
    search_fields = ["first_name", "last_name", "email", "username"]

    def get_queryset(self):
        qs = User.objects.select_related("unidade").order_by("first_name", "last_name")
        perfil = self.request.query_params.get("perfil")
        is_active = self.request.query_params.get("is_active")
        if perfil:
            qs = qs.filter(perfil=perfil)
        if is_active is not None:
            qs = qs.filter(is_active=is_active.lower() in ("true", "1"))
        return qs


class UnidadeViewSet(viewsets.ReadOnlyModelViewSet):
    """Listagem de unidades — qualquer autenticado."""

    queryset = Unidade.objects.all()
    serializer_class = UnidadeSerializer
    permission_classes = [IsAuthenticated]
