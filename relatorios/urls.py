from django.urls import path

from .views import (
    ExportCasosView,
    ProdutividadeView,
    ResumoView,
    SerieTemporalView,
)

urlpatterns = [
    path("relatorios/resumo/", ResumoView.as_view(), name="relatorios-resumo"),
    path(
        "relatorios/produtividade/",
        ProdutividadeView.as_view(),
        name="relatorios-produtividade",
    ),
    path(
        "relatorios/temporal/",
        SerieTemporalView.as_view(),
        name="relatorios-temporal",
    ),
    path(
        "relatorios/casos/export/",
        ExportCasosView.as_view(),
        name="relatorios-export",
    ),
]
