from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from . import export, metrics
from .metrics import _casos_filtrados
from .permissions import IsGestorOuAdmin


class ResumoView(APIView):
    """
    Resumo gerencial (S9-01): totais, casos por estado, por unidade de destino
    e tempo médio de encerramento. Filtros: `?de=`, `?ate=`, `?unidade=`,
    `?perfil=`. Restrito a GESTOR/ADMIN.
    """

    permission_classes = [IsAuthenticated, IsGestorOuAdmin]

    def get(self, request):
        return Response(metrics.resumo(request.query_params))


class ProdutividadeView(APIView):
    """Produtividade por especialista (S9-02). Restrito a GESTOR/ADMIN."""

    permission_classes = [IsAuthenticated, IsGestorOuAdmin]

    def get(self, request):
        return Response({"profissionais": metrics.produtividade(request.query_params)})


class SerieTemporalView(APIView):
    """Casos por mês (aberturas e encerramentos) para os gráficos (S9-05)."""

    permission_classes = [IsAuthenticated, IsGestorOuAdmin]

    def get(self, request):
        return Response({"meses": metrics.serie_temporal(request.query_params)})


class ExportCasosView(APIView):
    """
    Exporta os casos filtrados em CSV (padrão) ou XLSX (S9-03).
    `?formato=csv|xlsx` + os mesmos filtros do resumo. GESTOR/ADMIN.
    """

    permission_classes = [IsAuthenticated, IsGestorOuAdmin]

    def get(self, request):
        qs = _casos_filtrados(request.query_params).order_by("created_at")
        formato = request.query_params.get("formato", "csv").lower()
        if formato == "xlsx":
            return export.exportar_xlsx(qs)
        return export.exportar_csv(qs)
