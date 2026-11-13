from django.urls import path

from .views import (
    CargaUnidadesView,
    ExportCasosView,
    GeograficoView,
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
        "relatorios/geografico/",
        GeograficoView.as_view(),
        name="relatorios-geografico",
    ),
    path(
        "relatorios/carga-unidades/",
        CargaUnidadesView.as_view(),
        name="relatorios-carga-unidades",
    ),
    path(
        "relatorios/casos/export/",
        ExportCasosView.as_view(),
        name="relatorios-export",
    ),
]
