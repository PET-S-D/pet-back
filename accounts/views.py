from drf_spectacular.utils import extend_schema
from rest_framework import viewsets, filters
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from .models import Unidade, User
from .serializers import UnidadeSerializer, UserSerializer
from .permissions import IsAdminOuGestorOuLeitura, IsAdminPerfil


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


class UnidadeViewSet(viewsets.ModelViewSet):
    """
    Diretório de unidades de saúde (GEO-A2/A3).

    Leitura liberada a qualquer autenticado (alimenta seletores do app e a
    página de Diretório). Escrita restrita a ADMIN/GESTOR, que abastecem os
    dados de localização manualmente.

    Filtros por query param:
        ?tipo=CAPS          — filtra por tipo de unidade
        ?municipio=Maceio   — filtra por município (case-insensitive)
        ?ativa=true|false   — filtra por situação
        ?search=texto       — busca em nome, município e endereço
    """

    serializer_class = UnidadeSerializer
    permission_classes = [IsAdminOuGestorOuLeitura]
    filter_backends = [filters.SearchFilter]
    search_fields = ["nome", "municipio", "endereco"]

    def get_queryset(self):
        qs = Unidade.objects.all()
        params = self.request.query_params
        tipo = params.get("tipo")
        municipio = params.get("municipio")
        ativa = params.get("ativa")
        if tipo:
            qs = qs.filter(tipo=tipo)
        if municipio:
            qs = qs.filter(municipio__icontains=municipio)
        if ativa is not None:
            qs = qs.filter(ativa=ativa.lower() in ("true", "1"))
        return qs
