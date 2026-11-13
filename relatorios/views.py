from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from . import cache, export, metrics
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
        p = request.query_params
        return Response(cache.get_or_set("resumo", p, lambda: metrics.resumo(p)))


class ProdutividadeView(APIView):
    """Produtividade por especialista (S9-02). Restrito a GESTOR/ADMIN."""

    permission_classes = [IsAuthenticated, IsGestorOuAdmin]

    def get(self, request):
        p = request.query_params
        dados = cache.get_or_set("produtividade", p, lambda: metrics.produtividade(p))
        return Response({"profissionais": dados})


class SerieTemporalView(APIView):
    """Casos por mês (aberturas e encerramentos) para os gráficos (S9-05)."""

    permission_classes = [IsAuthenticated, IsGestorOuAdmin]

    def get(self, request):
        p = request.query_params
        dados = cache.get_or_set("temporal", p, lambda: metrics.serie_temporal(p))
        return Response({"meses": dados})


class GeograficoView(APIView):
    """
    Distribuição geográfica da demanda (GEO-B5): casos por município e por
    unidade de destino (com coordenadas, para o mapa). Mesmos filtros do
    resumo + `?municipio=`. Restrito a GESTOR/ADMIN.
    """

    permission_classes = [IsAuthenticated, IsGestorOuAdmin]

    def get(self, request):
        p = request.query_params
        return Response(
            cache.get_or_set("geografico", p, lambda: metrics.geografico(p))
        )


class CargaUnidadesView(APIView):
    """
    Carga por unidade de destino (heatmap): casos ativos por unidade e estado.
    Mesmos filtros do resumo. Restrito a GESTOR/ADMIN.
    """

    permission_classes = [IsAuthenticated, IsGestorOuAdmin]

    def get(self, request):
        p = request.query_params
        return Response(
            cache.get_or_set("carga_unidades", p, lambda: metrics.carga_unidades(p))
        )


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
