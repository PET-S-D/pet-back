from django.urls import path

from .views import ProdutividadeView, ResumoView

urlpatterns = [
    path("relatorios/resumo/", ResumoView.as_view(), name="relatorios-resumo"),
    path(
        "relatorios/produtividade/",
        ProdutividadeView.as_view(),
        name="relatorios-produtividade",
    ),
]
