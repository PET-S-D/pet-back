from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .google_views import (
    GoogleAuthUrlView,
    GoogleCallbackView,
    GoogleDisconnectView,
    GoogleStatusView,
)
from .views import ReuniaoViewSet

router = DefaultRouter()
router.register("reunioes", ReuniaoViewSet, basename="reuniao")

urlpatterns = [
    path("", include(router.urls)),
    path("google/status/", GoogleStatusView.as_view(), name="google-status"),
    path("google/auth-url/", GoogleAuthUrlView.as_view(), name="google-auth-url"),
    path("google/callback/", GoogleCallbackView.as_view(), name="google-callback"),
    path(
        "google/disconnect/",
        GoogleDisconnectView.as_view(),
        name="google-disconnect",
    ),
]
