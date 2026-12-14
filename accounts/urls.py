from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    EquipeMembroAtivoView,
    EquipeUnidadeView,
    SolicitacaoDecidirView,
    SolicitacaoDesativacaoView,
    EspecialidadeViewSet,
    LoginView,
    MinhaDisponibilidadeView,
    TerritorioViewSet,
    UserMeView,
    UserViewSet,
    UnidadeViewSet,
)

router = DefaultRouter()
router.register("users", UserViewSet, basename="user")
router.register("unidades", UnidadeViewSet, basename="unidade")
router.register("especialidades", EspecialidadeViewSet, basename="especialidade")
router.register("territorios", TerritorioViewSet, basename="territorio")

urlpatterns = [
    path("login/", LoginView.as_view(), name="token_obtain_pair"),
    path("refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("me/", UserMeView.as_view(), name="user_me"),
    path("equipe/", EquipeUnidadeView.as_view(), name="equipe_unidade"),
    path(
        "equipe/<int:user_id>/ativo/",
        EquipeMembroAtivoView.as_view(),
        name="equipe_membro_ativo",
    ),
    path(
        "solicitacoes-desativacao/",
        SolicitacaoDesativacaoView.as_view(),
        name="solicitacoes_desativacao",
    ),
    path(
        "solicitacoes-desativacao/<int:pk>/decidir/",
        SolicitacaoDecidirView.as_view(),
        name="solicitacao_decidir",
    ),
    path(
        "me/disponibilidade/",
        MinhaDisponibilidadeView.as_view(),
        name="minha_disponibilidade",
    ),
    path("", include(router.urls)),
]
