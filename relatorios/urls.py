from django.urls import path

from .views import ExportCasosView, ProdutividadeView, ResumoView

urlpatterns = [
    path("relatorios/resumo/", ResumoView.as_view(), name="relatorios-resumo"),
    path(
        "relatorios/produtividade/",
        ProdutividadeView.as_view(),
        name="relatorios-produtividade",
    ),
    path(
        "relatorios/casos/export/",
        ExportCasosView.as_view(),
        name="relatorios-export",
    ),
]
