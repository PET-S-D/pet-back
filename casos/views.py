from django.contrib.auth import get_user_model
from django.db.models import Count, OuterRef, Q, Subquery
from django.http import HttpResponse
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import AcessoCaso, Anexo, Caso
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
from .transitions import (
    ESPECIALISTA_DESTINO,
    ESTADOS_QUE_EXIGEM_MOTIVO,
    papel_no_caso,
    pode_transicionar,
)

User = get_user_model()

# Limite de tamanho por anexo (bytes).
ANEXO_TAMANHO_MAX = 20 * 1024 * 1024  # 20 MB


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
        # casos destinados à sua unidade; convidados veem os casos em que foram
        # adicionados; gestor de unidade (GESTOR com unidade) vê só os casos da
        # própria unidade; gestor geral (GESTOR sem unidade) e ADMIN veem todos.
        perfil = getattr(user, "perfil", None)
        if perfil == User.Perfil.APS:
            qs = qs.filter(Q(criador=user) | Q(participantes_extra=user)).distinct()
        elif perfil == User.Perfil.ESPECIALIZADO:
            qs = qs.filter(
                Q(unidade_destino=user.unidade) | Q(participantes_extra=user)
            ).distinct()
        elif perfil == User.Perfil.GESTOR and user.unidade_id:
            qs = qs.filter(unidade_destino=user.unidade)

        params = self.request.query_params

        estado = params.get("estado")
        if estado:
            qs = qs.filter(estado=estado)

        # Filtro por desfecho (drill-down da resolutividade: ver quais casos
        # foram resolvidos na APS, encaminhados etc.).
        desfecho = params.get("desfecho")
        if desfecho:
            qs = qs.filter(desfecho=desfecho)

        # `ativos`: só casos em andamento (não encerrados/recusados). Usado pelo
        # painel do gestor para ver os casos ativos da unidade no momento.
        if params.get("ativos") in ("1", "true", "True"):
            qs = qs.filter(estado__in=Caso.ESTADOS_ATIVOS)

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

    def retrieve(self, request, *args, **kwargs):
        """Detalhe do caso + registro de auditoria de acesso (dado sensível)."""
        instance = self.get_object()
        self._registrar_acesso(instance, request.user)
        serializer = self.get_serializer(instance)
        return Response(serializer.data)

    @staticmethod
    def _registrar_acesso(caso, user):
        from datetime import timedelta

        from django.utils import timezone

        # Dedupe: evita muitas linhas em refresh/polling (1 por usuário/caso/10min).
        recente = AcessoCaso.objects.filter(
            caso=caso,
            usuario=user,
            created_at__gte=timezone.now() - timedelta(minutes=10),
        ).exists()
        if not recente:
            AcessoCaso.objects.create(caso=caso, usuario=user)

    @action(detail=False, methods=["get"], url_path="acessos-paciente")
    def acessos_paciente(self, request):
        """
        Auditoria de acessos por paciente (direito LGPD de saber quem acessou).

        Agrega todos os acessos aos casos de um CPF, respeitando o escopo do
        usuário (gestor vê só a própria unidade). Restrito a gestor/admin.
        """
        if request.user.perfil not in (User.Perfil.GESTOR, User.Perfil.ADMIN):
            raise PermissionDenied(
                "Apenas gestor/admin podem ver a auditoria de acesso."
            )
        cpf = "".join(ch for ch in request.query_params.get("cpf", "") if ch.isdigit())
        if not cpf:
            raise ValidationError({"cpf": "Informe o CPF do paciente."})

        # Escopo: casos que o usuário já enxerga (get_queryset aplica o perfil).
        casos_ids = (
            self.get_queryset().filter(prontuario=cpf).values_list("id", flat=True)
        )
        registros = (
            AcessoCaso.objects.filter(caso_id__in=list(casos_ids))
            .select_related("usuario", "caso")
            .order_by("-created_at")[:300]
        )

        def _nome(a):
            if not a.usuario:
                return "—"
            return a.usuario.get_full_name() or a.usuario.get_username()

        # Exportação CSV: relatório que o titular pode receber (LGPD).
        if request.query_params.get("formato") == "csv":
            import csv

            from django.http import HttpResponse
            from django.utils import timezone as _tz

            resp = HttpResponse(content_type="text/csv; charset=utf-8")
            resp["Content-Disposition"] = f'attachment; filename="acessos-{cpf}.csv"'
            # BOM UTF-8: Excel (pt-BR) interpreta acentos corretamente.
            resp.write("﻿")
            writer = csv.writer(resp)
            writer.writerow(["caso_id", "usuario", "perfil", "quando"])
            for a in registros:
                writer.writerow(
                    [
                        a.caso_id,
                        _nome(a),
                        a.usuario.perfil if a.usuario else "",
                        _tz.localtime(a.created_at).strftime("%d/%m/%Y %H:%M"),
                    ]
                )
            return resp

        return Response(
            {
                "cpf": cpf,
                "casos": len(casos_ids),
                "acessos": [
                    {
                        "id": a.id,
                        "caso_id": a.caso_id,
                        "usuario": _nome(a),
                        "perfil": a.usuario.perfil if a.usuario else None,
                        "quando": a.created_at,
                    }
                    for a in registros
                ],
            }
        )

    @action(detail=True, methods=["get"], url_path="acessos")
    def acessos(self, request, pk=None):
        """Auditoria: quem acessou o caso. Restrito a gestor/admin."""
        caso = self.get_object()
        if request.user.perfil not in (User.Perfil.GESTOR, User.Perfil.ADMIN):
            raise PermissionDenied(
                "Apenas gestor/admin podem ver a auditoria de acesso."
            )
        registros = caso.acessos.select_related("usuario")[:100]
        return Response(
            [
                {
                    "id": a.id,
                    "usuario": (
                        a.usuario.get_full_name() or a.usuario.get_username()
                        if a.usuario
                        else "—"
                    ),
                    "perfil": a.usuario.perfil if a.usuario else None,
                    "quando": a.created_at,
                }
                for a in registros
            ]
        )

    @action(detail=False, methods=["get"], url_path="painel")
    def painel(self, request):
        """
        Pendentes hoje: casos que aguardam ação do usuário (pelo papel), ou,
        para gestor/admin, os casos com SLA vencido — ordenados por escore de
        risco (maior primeiro). Não paginado (lista enxuta de trabalho).
        """
        from .prioridade import escore, precisa_acao, sla_status

        qs = self._base_scoped_qs(request.user).filter(estado__in=Caso.ESTADOS_ATIVOS)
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
            desfecho = serializer.validated_data.get("desfecho", "")
            if not desfecho:
                raise ValidationError(
                    {"desfecho": "Informe o desfecho do caso para encerrar."}
                )
            caso.parecer_final = parecer
            caso.desfecho = desfecho
            caso.conduta = serializer.validated_data.get("conduta", "").strip()
            caso.plano_acompanhamento = serializer.validated_data.get(
                "plano_acompanhamento", ""
            ).strip()
            caso.sinais_alerta = serializer.validated_data.get(
                "sinais_alerta", ""
            ).strip()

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

    def _pode_gerir_participantes(self, user, caso):
        return papel_no_caso(user, caso) is not None or getattr(
            user, "perfil", None
        ) in (User.Perfil.GESTOR, User.Perfil.ADMIN)

    @staticmethod
    def _user_min(u, papel):
        return {
            "id": u.id,
            "nome": u.get_full_name() or u.get_username(),
            "perfil": u.perfil,
            "papel": papel,
        }

    def _participantes_payload(self, caso):
        equipe = []
        if caso.criador_id:
            equipe.append(self._user_min(caso.criador, "criador"))
        if caso.unidade_destino_id:
            especialistas = User.objects.filter(
                perfil=User.Perfil.ESPECIALIZADO, unidade=caso.unidade_destino
            )
            for u in especialistas:
                equipe.append(self._user_min(u, "especialista"))
        convidados = [
            self._user_min(u, "convidado") for u in caso.participantes_extra.all()
        ]
        return {"equipe": equipe, "convidados": convidados}

    @action(detail=True, methods=["get", "post"], url_path="participantes")
    def participantes(self, request, pk=None):
        """
        Participantes da discussão do caso.

        GET lista a equipe (criador + especialistas do destino) e os convidados.
        POST adiciona um convidado (campo `usuario`=<id>) — restrito a quem já
        participa do caso ou a gestor/admin. O convidado passa a ver, comentar e
        usar o chat (participante pleno), mas não faz transições de estado.
        """
        caso = self.get_object()
        if request.method == "GET":
            return Response(self._participantes_payload(caso))

        if not self._pode_gerir_participantes(request.user, caso):
            raise PermissionDenied(
                "Apenas participantes do caso podem adicionar pessoas."
            )
        uid = request.data.get("usuario")
        usuario = User.objects.filter(id=uid, is_active=True).first()
        if not usuario:
            raise ValidationError({"usuario": "Profissional não encontrado."})
        ja_participava = caso.participantes_extra.filter(id=usuario.id).exists()
        caso.participantes_extra.add(usuario)

        if not ja_participava:
            from django.utils import timezone
            from notificacoes.models import Notificacao

            # Entra nas reuniões já agendadas (futuras) do caso.
            for r in caso.reunioes.filter(data_hora__gte=timezone.now()):
                r.participantes.add(usuario)

            # Notifica o convidado (in-app; e-mail via post_save, se aplicável).
            Notificacao.objects.create(
                destinatario=usuario,
                tipo=Notificacao.Tipo.CONVIDADO,
                payload={"caso_id": caso.id, "prontuario": caso.prontuario},
            )

        return Response(
            self._participantes_payload(caso), status=status.HTTP_201_CREATED
        )

    @action(
        detail=True,
        methods=["delete"],
        url_path=r"participantes/(?P<usuario_id>[0-9]+)",
    )
    def participante_detail(self, request, pk=None, usuario_id=None):
        """Remove um convidado da discussão (participante ou gestor/admin)."""
        caso = self.get_object()
        if not self._pode_gerir_participantes(request.user, caso):
            raise PermissionDenied(
                "Apenas participantes do caso podem remover pessoas."
            )
        caso.participantes_extra.remove(usuario_id)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["get"], url_path="participantes-disponiveis")
    def participantes_disponiveis(self, request, pk=None):
        """
        Profissionais que podem ser convidados (busca por nome/e-mail via `q`),
        excluindo quem já participa do caso.
        """
        caso = self.get_object()
        if not self._pode_gerir_participantes(request.user, caso):
            raise PermissionDenied("Apenas participantes do caso podem convidar.")

        ja = {p["id"] for p in self._participantes_payload(caso)["equipe"]}
        ja |= set(caso.participantes_extra.values_list("id", flat=True))

        qs = User.objects.filter(is_active=True).exclude(id__in=ja)
        termo = (request.query_params.get("q") or "").strip()
        if termo:
            qs = qs.filter(
                Q(first_name__icontains=termo)
                | Q(last_name__icontains=termo)
                | Q(email__icontains=termo)
            )
        qs = qs.order_by("first_name", "last_name")[:20]
        return Response([self._user_min(u, None) for u in qs])

    @action(detail=True, methods=["post"], url_path="assumir")
    def assumir(self, request, pk=None):
        """
        Um especialista do destino assume a condução do caso (responsável).
        Só especialista da unidade de destino; substitui o responsável anterior.
        """
        caso = self.get_object()
        if papel_no_caso(request.user, caso) != ESPECIALISTA_DESTINO:
            raise PermissionDenied(
                "Apenas especialistas da unidade de destino podem assumir o caso."
            )
        caso.responsavel = request.user
        caso.save(update_fields=["responsavel", "updated_at"])
        return Response(CasoDetailSerializer(caso, context={"request": request}).data)

    @action(detail=True, methods=["post"], url_path="liberar")
    def liberar(self, request, pk=None):
        """Libera o caso (remove o responsável). Só o responsável ou gestor/admin."""
        caso = self.get_object()
        eh_responsavel = caso.responsavel_id == request.user.id
        eh_gestor = request.user.perfil in (User.Perfil.GESTOR, User.Perfil.ADMIN)
        if not (eh_responsavel or eh_gestor):
            raise PermissionDenied(
                "Apenas o responsável atual ou um gestor podem liberar o caso."
            )
        caso.responsavel = None
        caso.save(update_fields=["responsavel", "updated_at"])
        return Response(CasoDetailSerializer(caso, context={"request": request}).data)

    def _pode_alocar(self, user, caso):
        """Gestor da unidade de destino ou admin podem alocar médicos."""
        if user.perfil == User.Perfil.ADMIN:
            return True
        return (
            user.perfil == User.Perfil.GESTOR
            and user.unidade_id == caso.unidade_destino_id
        )

    @action(detail=True, methods=["post"], url_path="alocar")
    def alocar(self, request, pk=None):
        """
        Gestor da unidade aloca/realoca o especialista responsável pelo caso.
        Corpo: `usuario`=<id de um especialista da unidade de destino>.
        """
        caso = self.get_object()
        if not self._pode_alocar(request.user, caso):
            raise PermissionDenied(
                "Apenas o gestor da unidade de destino pode alocar médicos."
            )
        uid = request.data.get("usuario")
        especialista = User.objects.filter(
            id=uid,
            is_active=True,
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=caso.unidade_destino,
        ).first()
        if not especialista:
            raise ValidationError(
                {"usuario": "Selecione um especialista da unidade de destino."}
            )

        # Admin aloca direto; gestor abre solicitação para aprovação do admin.
        if request.user.perfil == User.Perfil.ADMIN:
            caso.responsavel = especialista
            caso.save(update_fields=["responsavel", "updated_at"])
            return Response(
                CasoDetailSerializer(caso, context={"request": request}).data
            )

        from accounts.models import SolicitacaoDesativacao

        if SolicitacaoDesativacao.objects.filter(
            tipo=SolicitacaoDesativacao.Tipo.ALOCACAO,
            status=SolicitacaoDesativacao.Status.PENDENTE,
            dados__caso_id=caso.id,
        ).exists():
            raise ValidationError(
                {"usuario": "Já há uma solicitação de alocação pendente para o caso."}
            )
        s = SolicitacaoDesativacao.objects.create(
            tipo=SolicitacaoDesativacao.Tipo.ALOCACAO,
            solicitante=request.user,
            unidade=caso.unidade_destino,
            dados={
                "caso_id": caso.id,
                "caso_prontuario": caso.prontuario,
                "especialista_id": especialista.id,
                "especialista_nome": especialista.get_full_name()
                or especialista.get_username(),
            },
        )
        from accounts.views import _solicitacao_payload

        return Response(_solicitacao_payload(s), status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], url_path="especialistas-unidade")
    def especialistas_unidade(self, request, pk=None):
        """Especialistas da unidade de destino (para o gestor alocar)."""
        caso = self.get_object()
        if not self._pode_alocar(request.user, caso):
            raise PermissionDenied("Apenas o gestor da unidade pode ver a lista.")
        esp = User.objects.filter(
            perfil=User.Perfil.ESPECIALIZADO,
            unidade=caso.unidade_destino,
            is_active=True,
        ).order_by("first_name", "last_name")
        return Response(
            [
                {
                    "id": u.id,
                    "nome": u.get_full_name() or u.get_username(),
                    "responsavel": u.id == caso.responsavel_id,
                }
                for u in esp
            ]
        )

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
