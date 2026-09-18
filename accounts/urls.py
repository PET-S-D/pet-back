from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .views import UserMeView, UserViewSet, UnidadeViewSet

router = DefaultRouter()
router.register("users", UserViewSet, basename="user")
router.register("unidades", UnidadeViewSet, basename="unidade")

urlpatterns = [
    path("login/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("me/", UserMeView.as_view(), name="user_me"),
    path("", include(router.urls)),
]
