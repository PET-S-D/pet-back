from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from . import metrics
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
