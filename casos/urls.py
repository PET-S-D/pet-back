from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import CasoViewSet

router = DefaultRouter()
router.register("casos", CasoViewSet, basename="caso")

urlpatterns = [
    path("", include(router.urls)),
]
