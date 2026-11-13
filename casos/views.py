from django.contrib.auth import get_user_model
from django.db.models import Count, OuterRef, Q, Subquery
from django.http import HttpResponse
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Anexo, Caso
from .permissions import IsAPS
from .serializers import (
    AnexoSerializer,
    CasoDetailSerializer,
    CasoSerializer,
    ComentarioSerializer,
    FeedbackSerializer,
    MensagemSerializer,
    TransicaoSerializer,
)

# Limite de tamanho por anexo (bytes).
ANEXO_TAMANHO_MAX = 20 * 1024 * 1024  # 20 MB
from .transitions import ESTADOS_QUE_EXIGEM_MOTIVO, papel_no_caso, pode_transicionar

User = get_user_model()


class CasoViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """
    Endpoints de casos de matriciamento.

    - `POST /api/casos/` (S2-02): cria caso — apenas perfil APS.
    - `GET /api/casos/` (S2-03): lista casos com escopo por perfil,
      filtros (estado, unidade, data) e paginação.
    - `GET /api/casos/{id}/` (S2-07): detalhe do caso com timeline de
      histórico. O escopo por perfil vale aqui também (fora do escopo → 404).
    - `POST /api/casos/{id}/transicao/` (S3-01): muda o estado do caso
      respeitando a máquina de estados e o papel do usuário no caso.
    """

    serializer_class = CasoSerializer

    def get_serializer_class(self):
        if self.action == "retrieve":
            return CasoDetailSerializer
        return CasoSerializer

    def get_permissions(self):
        # Criar exige perfil APS; listar/detalhar basta estar autenticado (o
        # escopo por perfil é aplicado no queryset).
        if self.action == "create":
            return [IsAuthenticated(), IsAPS()]
        return [IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        qs = Caso.objects.select_related("unidade_origem", "unidade_destino", "criador")

        if self.action == "retrieve":
            qs = qs.prefetch_related("historico", "historico__autor")

        # Escopo por perfil: APS vê os casos que criou; ESPECIALIZADO vê os
        # casos destinados à sua unidade; GESTOR/ADMIN veem todos.
        perfil = getattr(user, "perfil", None)
        if perfil == User.Perfil.APS:
            qs = qs.filter(criador=user)
        elif perfil == User.Perfil.ESPECIALIZADO:
            qs = qs.filter(unidade_destino=user.unidade)

        params = self.request.query_params

        estado = params.get("estado")
        if estado:
            qs = qs.filter(estado=estado)

        unidade = params.get("unidade")
        if unidade:
            qs = qs.filter(Q(unidade_origem=unidade) | Q(unidade_destino=unidade))

        data_inicio = params.get("data_inicio")
        if data_inicio:
            qs = qs.filter(created_at__date__gte=data_inicio)

        data_fim = params.get("data_fim")
        if data_fim:
            qs = qs.filter(created_at__date__lte=data_fim)

        reincidencia = (
            Caso.objects.filter(prontuario=OuterRef("prontuario"))
            .values("prontuario")
            .annotate(n=Count("id"))
            .values("n")[:1]
        )
        return qs.annotate(reincidencia=Subquery(reincidencia))

    @action(detail=False, methods=["get"], url_path="painel")
    def painel(self, request):
        """
        Pendentes hoje: casos que aguardam ação do usuário (pelo papel), ou,
        para gestor/admin, os casos com SLA vencido — ordenados por escore de
        risco (maior primeiro). Não paginado (lista enxuta de trabalho).
        """
        from .prioridade import escore, precisa_acao, sla_status

        qs = self._base_scoped_qs(request.user).filter(
            estado__in=[
                Caso.Estado.ABERTO,
                Caso.Estado.EM_DISCUSSAO,
                Caso.Estado.AGUARDANDO_REUNIAO,
                Caso.Estado.AGUARDANDO_COMPLEMENTO,
            ]
        )
        perfil = getattr(request.user, "perfil", None)
        casos = list(qs)
        if perfil in (User.Perfil.APS, User.Perfil.ESPECIALIZADO):
            casos = [c for c in casos if precisa_acao(request.user, c)]
        else:
            # Gestor/Admin: foca nos que estão em atenção/vencidos.
            casos = [c for c in casos if sla_status(c) != "ok"]

        casos.sort(
            key=lambda c: escore(c, max(getattr(c, "reincidencia", 1) - 1, 0)),
            reverse=True,
        )
        casos = casos[:20]
        data = CasoSerializer(casos, many=True, context={"request": request}).data
        return Response(data)

    def _base_scoped_qs(self, user):
        """Casos no escopo do usuário, anotados com reincidência do prontuário."""
        qs = Caso.objects.select_related(
            "unidade_origem", "unidade_destino", "criador", "especialidade"
        )
        perfil = getattr(user, "perfil", None)
        if perfil == User.Perfil.APS:
            qs = qs.filter(criador=user)
        elif perfil == User.Perfil.ESPECIALIZADO:
            qs = qs.filter(unidade_destino=user.unidade)
        reincidencia = (
            Caso.objects.filter(prontuario=OuterRef("prontuario"))
            .values("prontuario")
            .annotate(n=Count("id"))
            .values("n")[:1]
        )
        return qs.annotate(reincidencia=Subquery(reincidencia))

    def perform_create(self, serializer):
        user = self.request.user
        if user.unidade is None:
            raise ValidationError(
                {"unidade_origem": "Seu usuário não possui unidade vinculada."}
            )
        # criador e unidade_origem vêm do usuário autenticado; estado inicial
        # é ABERTO (default do model), nunca do payload.
        serializer.save(criador=user, unidade_origem=user.unidade)

    @action(detail=True, methods=["post"], url_path="transicao")
    def transicao(self, request, pk=None):
        """
        Muda o estado do caso (S3-01).

        Valida a transição contra a máquina de estados e o papel do usuário
        no caso. Transição não permitida → 403. Estados de recusa e pedido de
        complemento exigem `motivo` → 400 se ausente. A mudança é auditada
        automaticamente (CasoHistorico) com autor e motivo.
        """
        caso = self.get_object()  # respeita o escopo por perfil (404 fora dele)

        serializer = TransicaoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        novo_estado = serializer.validated_data["estado"]
        motivo = serializer.validated_data.get("motivo", "").strip()
        parecer = serializer.validated_data.get("parecer", "").strip()

        if not pode_transicionar(request.user, caso, novo_estado):
            raise PermissionDenied(
                "Transição não permitida para o seu perfil ou o estado atual do caso."
            )

        if novo_estado in ESTADOS_QUE_EXIGEM_MOTIVO and not motivo:
            raise ValidationError({"motivo": "O motivo é obrigatório para esta ação."})

        # S8-01: encerrar exige o parecer/laudo final (somente ESPECIALIZADO
        # chega aqui, pois a matriz de transições já restringe ENCERRADO).
        if novo_estado == Caso.Estado.ENCERRADO:
            if not parecer:
                raise ValidationError(
                    {"parecer": "O parecer final é obrigatório para encerrar o caso."}
                )
            caso.parecer_final = parecer

        caso._autor = request.user
        caso._motivo = motivo
        caso.estado = novo_estado
        caso.save()

        caso = (
            self.get_queryset()
            .prefetch_related("historico", "historico__autor")
            .get(pk=caso.pk)
        )
        return Response(CasoDetailSerializer(caso).data)

    @action(detail=True, methods=["get", "post"], url_path="comentarios")
    def comentarios(self, request, pk=None):
        """
        Discussão do caso (S3-02).

        GET lista os comentários em ordem cronológica (quem enxerga o caso).
        POST adiciona um comentário — restrito aos participantes do caso
        (criador APS ou especialista da unidade de destino).
        """
        caso = self.get_object()  # respeita o escopo por perfil (404 fora dele)

        if request.method == "GET":
            comentarios = caso.comentarios.select_related("autor")
            return Response(ComentarioSerializer(comentarios, many=True).data)

        if papel_no_caso(request.user, caso) is None:
            raise PermissionDenied("Apenas os participantes do caso podem comentar.")

        serializer = ComentarioSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(caso=caso, autor=request.user)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get", "post"], url_path="mensagens")
    def mensagens(self, request, pk=None):
        """
        Chat do caso (S5-01).

        GET lista as mensagens em ordem cronológica; POST envia uma mensagem.
        Restrito aos participantes do caso (criador APS ou especialista do
        destino) — quem não participa recebe 403.
        """
        caso = self.get_object()  # respeita o escopo por perfil (404 fora dele)

        if papel_no_caso(request.user, caso) is None:
            raise PermissionDenied(
                "Apenas os participantes do caso podem acessar o chat."
            )

        if request.method == "GET":
            mensagens = caso.mensagens.select_related("autor").prefetch_related(
                "lida_por"
            )
            return Response(MensagemSerializer(mensagens, many=True).data)

        serializer = MensagemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        mensagem = serializer.save(caso=caso, autor=request.user)
        # O autor já leu a própria mensagem.
        mensagem.lida_por.add(request.user)
        return Response(
            MensagemSerializer(mensagem).data, status=status.HTTP_201_CREATED
        )

    @action(detail=True, methods=["post"], url_path="mensagens/marcar-lidas")
    def marcar_mensagens_lidas(self, request, pk=None):
        """Marca como lidas (pelo usuário atual) todas as mensagens do caso."""
        caso = self.get_object()
        if papel_no_caso(request.user, caso) is None:
            raise PermissionDenied(
                "Apenas os participantes do caso podem acessar o chat."
            )
        nao_lidas = list(caso.mensagens.exclude(lida_por=request.user))
        for mensagem in nao_lidas:
            mensagem.lida_por.add(request.user)
        return Response({"marcadas": len(nao_lidas)})

    @action(detail=True, methods=["get", "post"], url_path="feedback")
    def feedback(self, request, pk=None):
        """
        Avaliação do caso pela APS (S8-02).

        GET devolve a avaliação (ou vazio). POST registra a nota (1–5) e o
        comentário — só a APS que abriu o caso, só após o encerramento e uma
        única vez.
        """
        caso = self.get_object()

        if request.method == "GET":
            fb = getattr(caso, "feedback", None)
            return Response(FeedbackSerializer(fb).data if fb else {})

        if request.user.id != caso.criador_id:
            raise PermissionDenied("Apenas a APS que abriu o caso pode avaliá-lo.")
        if caso.estado != Caso.Estado.ENCERRADO:
            raise ValidationError(
                {"detail": "O caso precisa estar encerrado para ser avaliado."}
            )
        if hasattr(caso, "feedback"):
            raise ValidationError({"detail": "Este caso já foi avaliado."})

        serializer = FeedbackSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(caso=caso, autor=request.user)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(
        detail=True,
        methods=["get", "post"],
        url_path="anexos",
        parser_classes=[MultiPartParser, FormParser],
    )
    def anexos(self, request, pk=None):
        """
        Anexos do caso (exames, laudos, imagens).

        GET lista os anexos (quem enxerga o caso). POST envia um arquivo no
        campo `arquivo` — restrito aos participantes do caso (criador APS ou
        especialista do destino).
        """
        caso = self.get_object()  # respeita o escopo por perfil (404 fora dele)

        if request.method == "GET":
            anexos = caso.anexos.select_related("enviado_por")
            return Response(
                AnexoSerializer(anexos, many=True, context={"request": request}).data
            )

        if papel_no_caso(request.user, caso) is None:
            raise PermissionDenied(
                "Apenas os participantes do caso podem anexar arquivos."
            )

        arquivo = request.FILES.get("arquivo")
        if not arquivo:
            raise ValidationError({"arquivo": "Envie o arquivo no campo 'arquivo'."})
        if arquivo.size > ANEXO_TAMANHO_MAX:
            raise ValidationError(
                {"arquivo": "Arquivo muito grande (máximo de 20 MB)."}
            )

        anexo = Anexo.objects.create(
            caso=caso,
            arquivo=arquivo,
            nome=arquivo.name[:255],
            content_type=getattr(arquivo, "content_type", "") or "",
            tamanho=arquivo.size,
            enviado_por=request.user,
        )
        return Response(
            AnexoSerializer(anexo, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    @action(
        detail=True,
        methods=["delete"],
        url_path=r"anexos/(?P<anexo_id>[0-9]+)",
    )
    def anexo_detail(self, request, pk=None, anexo_id=None):
        """
        Remove um anexo do caso. Permitido a quem enviou o anexo ou a
        gestor/admin. O arquivo é apagado do storage.
        """
        caso = self.get_object()  # respeita o escopo por perfil (404 fora dele)
        try:
            anexo = caso.anexos.get(pk=anexo_id)
        except Anexo.DoesNotExist:
            raise NotFound("Anexo não encontrado.")

        eh_dono = anexo.enviado_por_id == request.user.id
        eh_gestor = request.user.perfil in ("GESTOR", "ADMIN")
        if not (eh_dono or eh_gestor):
            raise PermissionDenied(
                "Só quem enviou o anexo (ou um gestor) pode removê-lo."
            )

        anexo.arquivo.delete(save=False)  # remove o arquivo do storage
        anexo.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["get"], url_path="resumo")
    def resumo(self, request, pk=None):
        """Resumo automático (determinístico) do caso — texto + destaques."""
        from .resumo import resumo_caso

        caso = self.get_object()  # respeita o escopo por perfil (404 fora dele)
        return Response(resumo_caso(caso))

    @action(detail=True, methods=["get"], url_path="pdf")
    def pdf(self, request, pk=None):
        """Exporta o caso em PDF com identidade visual (S8-03)."""
        from .pdf import gerar_pdf_caso

        caso = self.get_object()  # respeita o escopo por perfil (404 fora dele)
        conteudo = gerar_pdf_caso(caso)
        resposta = HttpResponse(conteudo, content_type="application/pdf")
        resposta["Content-Disposition"] = (
            f'attachment; filename="caso-{caso.prontuario}.pdf"'
        )
        return resposta
