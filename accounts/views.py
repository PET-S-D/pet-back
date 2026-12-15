from django.http import HttpResponse
from drf_spectacular.utils import (
    extend_schema,
    inline_serializer,
    OpenApiResponse,
)
from rest_framework import serializers, viewsets, filters
from rest_framework.decorators import action
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework_simplejwt.views import TokenObtainPairView
from django.db.models import Count

from rest_framework.parsers import FormParser, MultiPartParser

from .geo import haversine_km, tem_coordenadas
from .models import (
    Disponibilidade,
    Especialidade,
    SolicitacaoDesativacao,
    Territorio,
    Unidade,
    User,
)
from .pdf_unidades import gerar_pdf_unidades
from .serializers import (
    DisponibilidadeSerializer,
    EspecialidadeSerializer,
    LoginComOTPSerializer,
    TerritorioSerializer,
    UnidadeSerializer,
    UserSerializer,
)
from .permissions import IsAdminOuGestorOuLeitura, IsAdminPerfil
from . import totp


class LoginView(TokenObtainPairView):
    """
    Login (obtenção de tokens) com rate limiting dedicado (S11-03).

    Usa um escopo de throttle próprio ("login") para conter tentativas de
    força-bruta de credenciais sem afetar os demais endpoints. Quando o usuário
    tem 2FA ativo, o serializer também exige o código TOTP.
    """

    serializer_class = LoginComOTPSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"


class _CodigoSerializer(serializers.Serializer):
    """Entrada dos endpoints de confirmação/desativação de 2FA."""

    codigo = serializers.CharField(help_text="Código de 6 dígitos do autenticador.")


@extend_schema(
    request=None,
    responses=inline_serializer(
        "TwoFactorSetup",
        {
            "secret": serializers.CharField(),
            "otpauth_uri": serializers.CharField(),
        },
    ),
)
class TwoFactorSetupView(APIView):
    """Inicia a configuração de 2FA (TOTP). Restrito a admin/gestor."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        if request.user.perfil not in (User.Perfil.ADMIN, User.Perfil.GESTOR):
            raise PermissionDenied("2FA disponível apenas para admin e gestor.")
        secret = totp.gerar_secret()
        request.user.otp_secret = secret
        request.user.otp_enabled = False
        request.user.save(update_fields=["otp_secret", "otp_enabled"])
        return Response(
            {
                "secret": secret,
                "otpauth_uri": totp.otpauth_uri(secret, request.user.email),
            }
        )


@extend_schema(request=_CodigoSerializer, responses=_CodigoSerializer)
class TwoFactorConfirmView(APIView):
    """Confirma o 2FA validando o primeiro código do autenticador."""

    serializer_class = _CodigoSerializer
    permission_classes = [IsAuthenticated]

    def post(self, request):
        codigo = request.data.get("codigo", "")
        if not request.user.otp_secret:
            raise ValidationError({"detail": "Inicie a configuração do 2FA antes."})
        if not totp.verificar(request.user.otp_secret, codigo):
            raise ValidationError({"codigo": "Código inválido."})
        request.user.otp_enabled = True
        request.user.save(update_fields=["otp_enabled"])
        return Response({"otp_enabled": True})


@extend_schema(request=_CodigoSerializer, responses=_CodigoSerializer)
class TwoFactorDisableView(APIView):
    """Desativa o 2FA (exige um código válido para evitar desativação indevida)."""

    serializer_class = _CodigoSerializer
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if not request.user.otp_enabled:
            return Response({"otp_enabled": False})
        codigo = request.data.get("codigo", "")
        if not totp.verificar(request.user.otp_secret, codigo):
            raise ValidationError({"codigo": "Código inválido."})
        request.user.otp_enabled = False
        request.user.otp_secret = ""
        request.user.save(update_fields=["otp_enabled", "otp_secret"])
        return Response({"otp_enabled": False})


class MinhaDisponibilidadeView(APIView):
    """
    Disponibilidade semanal do próprio profissional.

    GET  — lista os blocos atuais.
    PUT  — substitui todos os blocos pelos enviados (lista). Validação por
           bloco (fim > início) no serializer.
    """

    permission_classes = [IsAuthenticated]

    @extend_schema(responses=DisponibilidadeSerializer(many=True))
    def get(self, request):
        qs = request.user.disponibilidades.all()
        return Response(DisponibilidadeSerializer(qs, many=True).data)

    @extend_schema(
        request=DisponibilidadeSerializer(many=True),
        responses=DisponibilidadeSerializer(many=True),
    )
    def put(self, request):
        serializer = DisponibilidadeSerializer(data=request.data, many=True)
        serializer.is_valid(raise_exception=True)
        # Substitui o conjunto inteiro (operação idempotente de "salvar tabela").
        request.user.disponibilidades.all().delete()
        Disponibilidade.objects.bulk_create(
            [
                Disponibilidade(usuario=request.user, **bloco)
                for bloco in serializer.validated_data
            ]
        )
        qs = request.user.disponibilidades.all()
        return Response(DisponibilidadeSerializer(qs, many=True).data)


class UserMeView(APIView):
    """Retorna os dados do usuário autenticado no momento."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses=UserSerializer)
    def get(self, request):
        serializer = UserSerializer(request.user)
        return Response(serializer.data)

    @extend_schema(
        request=inline_serializer(
            "AtualizarPreferencias",
            {"receber_emails": serializers.BooleanField()},
        ),
        responses=UserSerializer,
    )
    def patch(self, request):
        """Permite ao próprio usuário ajustar suas preferências.

        Whitelist explícita: só `receber_emails` (nunca perfil/unidade/status,
        para não permitir escalonamento de privilégio).
        """
        if "receber_emails" in request.data:
            # BooleanField parseia true/false/1/0/"true"/"false" (form ou JSON).
            valor = serializers.BooleanField().to_internal_value(
                request.data["receber_emails"]
            )
            request.user.receber_emails = valor
            request.user.save(update_fields=["receber_emails"])
        return Response(UserSerializer(request.user).data)


class UserViewSet(viewsets.ModelViewSet):
    """CRUD de usuários — restrito a ADMIN (S1-03)."""

    serializer_class = UserSerializer
    permission_classes = [IsAdminPerfil]
    filter_backends = [filters.SearchFilter]
    search_fields = ["first_name", "last_name", "email", "username"]

    def get_queryset(self):
        qs = User.objects.select_related("unidade").order_by("first_name", "last_name")
        perfil = self.request.query_params.get("perfil")
        is_active = self.request.query_params.get("is_active")
        if perfil:
            qs = qs.filter(perfil=perfil)
        if is_active is not None:
            qs = qs.filter(is_active=is_active.lower() in ("true", "1"))
        return qs


def _unidade_do_gestor(request):
    """Unidade que o usuário pode gerir: a própria (gestor) ou ?unidade (admin)."""
    u = request.user
    if u.perfil == User.Perfil.ADMIN:
        uid = request.query_params.get("unidade") or request.data.get("unidade")
        return int(uid) if uid else None
    if u.perfil == User.Perfil.GESTOR and u.unidade_id:
        return u.unidade_id
    return None


def _membro_payload(u, carga):
    return {
        "id": u.id,
        "nome": u.get_full_name() or u.get_username(),
        "email": u.email,
        "perfil": u.perfil,
        "is_active": u.is_active,
        "casos_ativos": carga.get(u.id, 0),
    }


@extend_schema(
    responses=OpenApiResponse(
        description="Lista de profissionais da unidade (GET) ou solicitação/"
        "usuário criado (POST)."
    )
)
class EquipeUnidadeView(APIView):
    """
    Profissionais (especialistas) da unidade, com a carga de casos ativos que
    cada um conduz. Gestor de unidade vê a própria; admin usa ?unidade=<id>.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        unidade_id = _unidade_do_gestor(request)
        if unidade_id is None:
            raise PermissionDenied(
                "Apenas gestor de unidade (ou admin com ?unidade) pode ver a equipe."
            )
        from casos.models import Caso
        from relatorios.metrics import ESTADOS_ABERTOS

        membros = User.objects.filter(
            perfil=User.Perfil.ESPECIALIZADO, unidade_id=unidade_id
        ).order_by("first_name", "last_name")
        carga = {
            r["responsavel"]: r["n"]
            for r in Caso.objects.filter(
                responsavel__in=membros, estado__in=ESTADOS_ABERTOS
            )
            .values("responsavel")
            .annotate(n=Count("id"))
        }
        return Response([_membro_payload(u, carga) for u in membros])

    def post(self, request):
        """
        Solicita o cadastro de um especialista na unidade (gestor) — criado só
        após aprovação do admin. Admin pode criar direto.
        """
        from django.contrib.auth.hashers import make_password

        unidade_id = _unidade_do_gestor(request)
        if unidade_id is None:
            raise PermissionDenied(
                "Apenas gestor de unidade (ou admin com ?unidade) pode cadastrar."
            )
        d = request.data
        email = (d.get("email") or "").strip().lower()
        first = (d.get("first_name") or "").strip()
        last = (d.get("last_name") or "").strip()
        senha = d.get("senha") or ""
        erros = {}
        if not email:
            erros["email"] = "Informe o e-mail."
        elif User.objects.filter(email__iexact=email).exists():
            erros["email"] = "Já existe um usuário com este e-mail."
        elif SolicitacaoDesativacao.objects.filter(
            tipo=SolicitacaoDesativacao.Tipo.CADASTRO,
            status=SolicitacaoDesativacao.Status.PENDENTE,
            dados__email=email,
        ).exists():
            erros["email"] = "Já existe uma solicitação pendente para este e-mail."
        if not first:
            erros["first_name"] = "Informe o nome."
        if len(senha) < 8:
            erros["senha"] = "A senha deve ter ao menos 8 caracteres."
        if erros:
            raise ValidationError(erros)

        dados = {
            "first_name": first,
            "last_name": last,
            "email": email,
            "senha_hash": make_password(senha),
        }

        # Admin cria direto; gestor abre solicitação para aprovação.
        if request.user.perfil == User.Perfil.ADMIN:
            usuario = User(
                username=email,
                email=email,
                first_name=first,
                last_name=last,
                perfil=User.Perfil.ESPECIALIZADO,
                unidade_id=unidade_id,
                is_active=True,
            )
            usuario.password = dados["senha_hash"]
            usuario.save()
            return Response(_membro_payload(usuario, {}), status=201)

        s = SolicitacaoDesativacao.objects.create(
            tipo=SolicitacaoDesativacao.Tipo.CADASTRO,
            solicitante=request.user,
            unidade_id=unidade_id,
            dados=dados,
        )
        return Response(_solicitacao_payload(s), status=201)


@extend_schema(
    request=inline_serializer(
        "EquipeMembroAtivo", {"is_active": serializers.BooleanField()}
    ),
    responses=OpenApiResponse(description="Status atualizado do profissional."),
)
class EquipeMembroAtivoView(APIView):
    """Ativa/desativa um profissional da unidade (gestor da unidade ou admin)."""

    permission_classes = [IsAuthenticated]

    def patch(self, request, user_id):
        # Ativar/desativar diretamente é só do ADMIN. O gestor de unidade
        # precisa SOLICITAR a desativação (fluxo de aprovação).
        if request.user.perfil != User.Perfil.ADMIN:
            raise PermissionDenied(
                "Apenas um administrador altera o status direto. O gestor deve "
                "solicitar a desativação."
            )
        alvo = User.objects.filter(id=user_id).first()
        if not alvo:
            raise NotFound("Profissional não encontrado.")
        ativo = request.data.get("is_active")
        if ativo is None:
            raise ValidationError({"is_active": "Informe is_active (true/false)."})
        alvo.is_active = str(ativo).lower() in ("1", "true", "yes", "on", "sim")
        alvo.save(update_fields=["is_active"])
        from casos.models import Caso
        from relatorios.metrics import ESTADOS_ABERTOS

        n = Caso.objects.filter(responsavel=alvo, estado__in=ESTADOS_ABERTOS).count()
        return Response(_membro_payload(alvo, {alvo.id: n}))


def _solicitacao_payload(s):
    def nome(u):
        return (u.get_full_name() or u.get_username()) if u else None

    d = s.dados or {}
    if s.tipo == SolicitacaoDesativacao.Tipo.CADASTRO:
        alvo_nome = (
            f"{d.get('first_name', '')} {d.get('last_name', '')}".strip()
            or d.get("email")
        )
    elif s.tipo == SolicitacaoDesativacao.Tipo.ALOCACAO:
        alvo_nome = d.get("especialista_nome")
    else:
        alvo_nome = nome(s.alvo)

    return {
        "id": s.id,
        "tipo": s.tipo,
        "alvo": s.alvo_id,
        "alvo_nome": alvo_nome,
        "alvo_email": d.get("email"),
        "caso_prontuario": d.get("caso_prontuario"),
        "unidade_nome": s.unidade.nome if s.unidade else None,
        "solicitante_nome": nome(s.solicitante),
        "motivo": s.motivo,
        "status": s.status,
        "motivo_decisao": s.motivo_decisao,
        "created_at": s.created_at,
        "decidido_em": s.decidido_em,
    }


@extend_schema(
    request=inline_serializer(
        "SolicitacaoDesativacao",
        {
            "alvo": serializers.IntegerField(),
            "motivo": serializers.CharField(required=False),
        },
    ),
    responses=OpenApiResponse(description="Solicitações (GET) ou a criada (POST)."),
)
class SolicitacaoDesativacaoView(APIView):
    """
    Pedidos de desativação de profissional.

    GET: admin vê os pendentes (ou ?status=); gestor vê os próprios.
    POST: gestor de unidade solicita desativar um especialista da sua unidade.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        u = request.user
        qs = SolicitacaoDesativacao.objects.select_related(
            "alvo", "solicitante", "unidade"
        )
        if u.perfil == User.Perfil.ADMIN:
            status_q = request.query_params.get("status", "PENDENTE")
            if status_q:
                qs = qs.filter(status=status_q)
        elif u.perfil == User.Perfil.GESTOR:
            qs = qs.filter(solicitante=u)
        else:
            raise PermissionDenied("Sem acesso às solicitações.")
        return Response([_solicitacao_payload(s) for s in qs])

    def post(self, request):
        u = request.user
        if u.perfil != User.Perfil.GESTOR or not u.unidade_id:
            raise PermissionDenied(
                "Apenas gestor de unidade pode solicitar desativação."
            )
        alvo = User.objects.filter(
            id=request.data.get("usuario"),
            perfil=User.Perfil.ESPECIALIZADO,
            unidade_id=u.unidade_id,
            is_active=True,
        ).first()
        if not alvo:
            raise ValidationError(
                {"usuario": "Selecione um profissional ativo da sua unidade."}
            )
        if SolicitacaoDesativacao.objects.filter(
            tipo=SolicitacaoDesativacao.Tipo.DESATIVACAO,
            alvo=alvo,
            status=SolicitacaoDesativacao.Status.PENDENTE,
        ).exists():
            raise ValidationError(
                {
                    "usuario": "Já existe uma solicitação pendente para este profissional."
                }
            )
        s = SolicitacaoDesativacao.objects.create(
            alvo=alvo,
            solicitante=u,
            unidade_id=u.unidade_id,
            motivo=(request.data.get("motivo") or "").strip(),
        )
        return Response(_solicitacao_payload(s), status=201)


@extend_schema(
    request=inline_serializer(
        "SolicitacaoDecidir",
        {
            "acao": serializers.ChoiceField(choices=["aceitar", "recusar"]),
            "motivo": serializers.CharField(required=False),
        },
    ),
    responses=OpenApiResponse(description="Solicitação decidida."),
)
class SolicitacaoDecidirView(APIView):
    """Admin aceita ou recusa uma solicitação de desativação."""

    permission_classes = [IsAuthenticated, IsAdminPerfil]

    def post(self, request, pk):
        from django.utils import timezone

        s = SolicitacaoDesativacao.objects.filter(id=pk).first()
        if not s:
            raise NotFound("Solicitação não encontrada.")
        if s.status != SolicitacaoDesativacao.Status.PENDENTE:
            raise ValidationError({"status": "Solicitação já decidida."})
        acao = (request.data.get("acao") or "").lower()
        if acao not in ("aceitar", "recusar"):
            raise ValidationError({"acao": "Use 'aceitar' ou 'recusar'."})
        if acao == "aceitar":
            s.status = SolicitacaoDesativacao.Status.ACEITA
            if s.tipo == SolicitacaoDesativacao.Tipo.DESATIVACAO and s.alvo:
                s.alvo.is_active = False
                s.alvo.save(update_fields=["is_active"])
            elif s.tipo == SolicitacaoDesativacao.Tipo.CADASTRO:
                d = s.dados or {}
                email = d.get("email")
                if email and not User.objects.filter(email__iexact=email).exists():
                    novo = User(
                        username=email,
                        email=email,
                        first_name=d.get("first_name", ""),
                        last_name=d.get("last_name", ""),
                        perfil=User.Perfil.ESPECIALIZADO,
                        unidade_id=s.unidade_id,
                        is_active=True,
                    )
                    novo.password = d.get("senha_hash", "")
                    novo.save()
            elif s.tipo == SolicitacaoDesativacao.Tipo.ALOCACAO:
                from casos.models import Caso

                d = s.dados or {}
                caso = Caso.objects.filter(id=d.get("caso_id")).first()
                esp = User.objects.filter(
                    id=d.get("especialista_id"),
                    perfil=User.Perfil.ESPECIALIZADO,
                    is_active=True,
                ).first()
                if caso and esp and esp.unidade_id == caso.unidade_destino_id:
                    caso.responsavel = esp
                    caso.save(update_fields=["responsavel", "updated_at"])
        else:
            s.status = SolicitacaoDesativacao.Status.RECUSADA
        s.decidido_por = request.user
        s.decidido_em = timezone.now()
        s.motivo_decisao = (request.data.get("motivo") or "").strip()
        s.save(
            update_fields=["status", "decidido_por", "decidido_em", "motivo_decisao"]
        )

        # Notifica o gestor que solicitou.
        if s.solicitante_id:
            from notificacoes.models import Notificacao

            payload = _solicitacao_payload(s)
            tipo_notif = {
                SolicitacaoDesativacao.Tipo.CADASTRO: Notificacao.Tipo.DECISAO_CADASTRO,
                SolicitacaoDesativacao.Tipo.ALOCACAO: Notificacao.Tipo.DECISAO_ALOCACAO,
            }.get(s.tipo, Notificacao.Tipo.DECISAO_DESATIVACAO)
            Notificacao.objects.create(
                destinatario=s.solicitante,
                tipo=tipo_notif,
                payload={
                    "status": s.status,
                    "alvo_nome": payload["alvo_nome"] or "profissional",
                    "motivo": s.motivo_decisao,
                },
            )
        return Response(_solicitacao_payload(s))


class EspecialidadeViewSet(viewsets.ModelViewSet):
    """
    Especialidades atendidas (áreas de atuação). Leitura a qualquer
    autenticado (alimenta seletores); escrita restrita a ADMIN/GESTOR.
    """

    queryset = Especialidade.objects.all()
    serializer_class = EspecialidadeSerializer
    permission_classes = [IsAdminOuGestorOuLeitura]


class TerritorioViewSet(viewsets.ModelViewSet):
    """
    Territórios de referência (serviços comuns). Leitura aberta a
    autenticados; escrita restrita a ADMIN/GESTOR.
    """

    queryset = Territorio.objects.all()
    serializer_class = TerritorioSerializer
    permission_classes = [IsAdminOuGestorOuLeitura]


class UnidadeViewSet(viewsets.ModelViewSet):
    """
    Diretório de unidades de saúde (GEO-A2/A3).

    Leitura liberada a qualquer autenticado (alimenta seletores do app e a
    página de Diretório). Escrita restrita a ADMIN/GESTOR, que abastecem os
    dados de localização manualmente.

    Filtros por query param:
        ?tipo=CAPS          — filtra por tipo de unidade
        ?municipio=Maceio   — filtra por município (case-insensitive)
        ?ativa=true|false   — filtra por situação
        ?search=texto       — busca em nome, município e endereço
    """

    serializer_class = UnidadeSerializer
    permission_classes = [IsAdminOuGestorOuLeitura]
    filter_backends = [filters.SearchFilter]
    search_fields = [
        "nome",
        "municipio",
        "endereco",
        "territorio__nome",
        "area_abrangencia",
    ]

    def get_queryset(self):
        qs = Unidade.objects.all().prefetch_related("especialidades")
        params = self.request.query_params
        tipo = params.get("tipo")
        municipio = params.get("municipio")
        ativa = params.get("ativa")
        especialidade = params.get("especialidade")
        if tipo:
            qs = qs.filter(tipo=tipo)
        if municipio:
            qs = qs.filter(municipio__icontains=municipio)
        if ativa is not None:
            qs = qs.filter(ativa=ativa.lower() in ("true", "1"))
        if especialidade:
            qs = qs.filter(especialidades=especialidade)
        return qs

    @action(detail=False, methods=["get"], url_path="proximas")
    def proximas(self, request):
        """
        Unidades mais próximas de uma origem, ordenadas por distância (GEO-B2).

        Params:
            origem=<id>        — usa a lat/lng dessa unidade como ponto base; ou
            lat=&lon=          — ponto base explícito
            tipo=CAPS          — filtra por tipo (opcional)
            apenas_especializadas=true (padrão) — exclui unidades APS
            limite=5           — máximo de resultados

        Só considera unidades ativas e com coordenadas preenchidas. Se a origem
        não tiver coordenadas, retorna 400 com orientação.
        """
        params = request.query_params
        base = self._ponto_base(params)
        if base is None:
            return Response(
                {
                    "detail": (
                        "Informe uma origem com coordenadas cadastradas ou "
                        "os parâmetros lat e lon."
                    )
                },
                status=400,
            )
        lat0, lon0, origem_id = base

        candidatas = Unidade.objects.filter(
            ativa=True, latitude__isnull=False, longitude__isnull=False
        )
        if origem_id:
            candidatas = candidatas.exclude(pk=origem_id)
        tipo = params.get("tipo")
        if tipo:
            candidatas = candidatas.filter(tipo=tipo)
        elif params.get("apenas_especializadas", "true").lower() in ("true", "1"):
            candidatas = candidatas.exclude(tipo=Unidade.Tipo.APS)
        especialidade = params.get("especialidade")
        if especialidade:
            candidatas = candidatas.filter(especialidades=especialidade)

        try:
            limite = max(1, min(int(params.get("limite", 5)), 50))
        except (TypeError, ValueError):
            limite = 5

        ordenadas = sorted(
            (
                (haversine_km(lat0, lon0, u.latitude, u.longitude), u)
                for u in candidatas
            ),
            key=lambda item: item[0],
        )[:limite]

        dados = []
        for distancia, u in ordenadas:
            item = UnidadeSerializer(u).data
            item["distancia_km"] = distancia
            dados.append(item)
        return Response({"origem": origem_id, "resultados": dados})

    @action(detail=False, methods=["get"], url_path="sugeridas")
    def sugeridas(self, request):
        """
        Unidades de destino sugeridas para um caso, rankeadas por horário em
        comum com quem abre (o usuário autenticado).

        Params: `especialidade=<id>` (opcional) filtra por especialidade.
        Considera só unidades ativas e especializadas (não-APS). Cada item traz
        `blocos_comuns` e `minutos_comuns` entre a disponibilidade do usuário e
        a dos especialistas da unidade; ordena por mais horário em comum e, em
        empate, pelo nome.
        """
        from agendamento.sugestoes import overlap_disponibilidade

        candidatas = Unidade.objects.filter(ativa=True).exclude(tipo=Unidade.Tipo.APS)
        especialidade = request.query_params.get("especialidade")
        if especialidade:
            candidatas = candidatas.filter(especialidades=especialidade)
        candidatas = candidatas.prefetch_related("especialidades").distinct()

        meus_ids = [request.user.id]
        itens = []
        for u in candidatas:
            esp_ids = list(
                User.objects.filter(
                    perfil=User.Perfil.ESPECIALIZADO, unidade=u
                ).values_list("id", flat=True)
            )
            blocos, minutos = overlap_disponibilidade(meus_ids, esp_ids)
            dado = UnidadeSerializer(u, context={"request": request}).data
            dado["blocos_comuns"] = blocos
            dado["minutos_comuns"] = minutos
            itens.append(dado)

        itens.sort(key=lambda d: (-d["minutos_comuns"], d["nome"] or ""))
        return Response(itens)

    def _ponto_base(self, params):
        """Resolve o ponto de origem (lat, lon, origem_id) ou None."""
        origem_id = params.get("origem")
        if origem_id:
            origem = Unidade.objects.filter(pk=origem_id).first()
            if origem and tem_coordenadas(origem):
                return float(origem.latitude), float(origem.longitude), origem.pk
            return None
        lat, lon = params.get("lat"), params.get("lon")
        if lat and lon:
            try:
                return float(lat), float(lon), None
            except ValueError:
                return None
        return None

    @action(
        detail=True,
        methods=["post"],
        url_path="mapa-cobertura",
        parser_classes=[MultiPartParser, FormParser],
    )
    def mapa_cobertura(self, request, pk=None):
        """Faz upload do mapa de cobertura (imagem) da unidade (ADMIN/GESTOR)."""
        unidade = self.get_object()
        arquivo = request.FILES.get("mapa")
        if not arquivo:
            return Response({"detail": "Envie o arquivo em 'mapa'."}, status=400)
        unidade.mapa_cobertura = arquivo
        unidade.save(update_fields=["mapa_cobertura"])
        return Response(UnidadeSerializer(unidade, context={"request": request}).data)

    @action(detail=False, methods=["get"], url_path="export-pdf")
    def export_pdf(self, request):
        """Exporta o diretório (respeitando os filtros) em PDF (GEO-B7)."""
        unidades = self.filter_queryset(self.get_queryset())
        conteudo = gerar_pdf_unidades(list(unidades))
        resposta = HttpResponse(conteudo, content_type="application/pdf")
        resposta["Content-Disposition"] = 'attachment; filename="unidades.pdf"'
        return resposta
