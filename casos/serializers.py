from rest_framework import serializers

from accounts.models import Unidade
from accounts.serializers import UnidadeSerializer

from .models import Anexo, Caso, CasoHistorico, Comentario, Feedback, Mensagem
from .validators import cpf_valido, validar_cpf


class CasoHistoricoSerializer(serializers.ModelSerializer):
    """Uma entrada da timeline de auditoria de um caso (S2-07)."""

    autor_nome = serializers.CharField(source="autor.get_full_name", read_only=True)
    estado_anterior_display = serializers.SerializerMethodField()
    estado_novo_display = serializers.CharField(
        source="get_estado_novo_display", read_only=True
    )

    class Meta:
        model = CasoHistorico
        fields = [
            "id",
            "estado_anterior",
            "estado_anterior_display",
            "estado_novo",
            "estado_novo_display",
            "motivo",
            "autor",
            "autor_nome",
            "created_at",
        ]

    def get_estado_anterior_display(self, obj) -> str:
        if not obj.estado_anterior:
            return ""
        return Caso.Estado(obj.estado_anterior).label


class CasoSerializer(serializers.ModelSerializer):
    """
    Serializer do Caso.

    Na criação (S2-02) o cliente informa apenas `prontuario`, `descricao` e
    `unidade_destino`. O `criador`, a `unidade_origem` e o `estado` inicial
    são definidos pela view/model — por isso são somente-leitura aqui.

    Os campos `*_detail`, `criador_nome` e `estado_display` são somente-leitura
    e existem para a listagem (S2-03) e as telas do front-end.
    """

    unidade_origem_detail = UnidadeSerializer(source="unidade_origem", read_only=True)
    unidade_destino_detail = UnidadeSerializer(source="unidade_destino", read_only=True)
    criador_nome = serializers.CharField(source="criador.get_full_name", read_only=True)
    responsavel_nome = serializers.CharField(
        source="responsavel.get_full_name", read_only=True, default=None
    )
    estado_display = serializers.CharField(source="get_estado_display", read_only=True)
    desfecho_display = serializers.CharField(
        source="get_desfecho_display", read_only=True, default=None
    )
    especialidade_nome = serializers.CharField(
        source="especialidade.nome", read_only=True, default=None
    )
    # Priorização (bloco de priorização): escore de risco + SLA.
    prioridade = serializers.SerializerMethodField()
    escore = serializers.SerializerMethodField()
    sla = serializers.SerializerMethodField()
    dias_parado = serializers.SerializerMethodField()

    class Meta:
        model = Caso
        fields = [
            "id",
            "prontuario",
            "descricao",
            "unidade_origem",
            "unidade_origem_detail",
            "unidade_destino",
            "unidade_destino_detail",
            "especialidade",
            "especialidade_nome",
            "criador",
            "criador_nome",
            "responsavel",
            "responsavel_nome",
            "estado",
            "estado_display",
            "parecer_final",
            "desfecho",
            "desfecho_display",
            "conduta",
            "plano_acompanhamento",
            "sinais_alerta",
            "prioridade",
            "escore",
            "sla",
            "dias_parado",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "unidade_origem",
            "criador",
            "responsavel",
            "estado",
            "parecer_final",
            "desfecho",
            "conduta",
            "plano_acompanhamento",
            "sinais_alerta",
            "created_at",
            "updated_at",
        ]

    def _resumo(self, obj):
        from .prioridade import resumo

        cache = getattr(obj, "_resumo_prio", None)
        if cache is None:
            # reincidencia anotada conta o próprio caso; subtrai 1.
            extra = max(getattr(obj, "reincidencia", 1) - 1, 0)
            cache = resumo(obj, extra)
            obj._resumo_prio = cache
        return cache

    def get_prioridade(self, obj) -> str:
        return self._resumo(obj)["prioridade"]

    def get_escore(self, obj) -> int:
        return self._resumo(obj)["escore"]

    def get_sla(self, obj) -> str:
        return self._resumo(obj)["sla"]

    def get_dias_parado(self, obj) -> int:
        return self._resumo(obj)["dias_parado"]

    def validate_unidade_destino(self, unidade):
        """A unidade de destino precisa ser especializada (não-APS)."""
        if unidade.tipo == Unidade.Tipo.APS:
            raise serializers.ValidationError(
                "A unidade de destino deve ser especializada (CAPS ou Ambulatório)."
            )
        return unidade

    def validate_prontuario(self, value):
        """O identificador do caso é o CPF do paciente (normalizado)."""
        if not cpf_valido(value):
            raise serializers.ValidationError("CPF inválido.")
        return validar_cpf(value)  # retorna só os 11 dígitos


class CasoDetailSerializer(CasoSerializer):
    """Caso com a timeline de histórico embutida (usado no retrieve)."""

    historico = CasoHistoricoSerializer(many=True, read_only=True)
    alocacao_pendente = serializers.SerializerMethodField()

    class Meta(CasoSerializer.Meta):
        fields = CasoSerializer.Meta.fields + ["historico", "alocacao_pendente"]

    def get_alocacao_pendente(self, obj):
        """
        Solicitação de alocação do gestor aguardando aprovação do admin.

        Quando o gestor escolhe um especialista, a troca não ocorre na hora:
        abre uma solicitação PENDENTE. Este campo deixa isso visível no front
        (badge "Alocação pendente"), evitando a impressão de que nada mudou.
        Retorna None quando não há solicitação em aberto para o caso.
        """
        from accounts.models import SolicitacaoDesativacao

        s = (
            SolicitacaoDesativacao.objects.filter(
                tipo=SolicitacaoDesativacao.Tipo.ALOCACAO,
                status=SolicitacaoDesativacao.Status.PENDENTE,
                dados__caso_id=obj.id,
            )
            .order_by("-created_at")
            .first()
        )
        if not s:
            return None
        return {
            "especialista_nome": s.dados.get("especialista_nome"),
            "solicitante_nome": (
                s.solicitante.get_full_name() if s.solicitante_id else None
            ),
            "created_at": s.created_at,
        }


class TransicaoSerializer(serializers.Serializer):
    """Entrada da ação de transição de estado (S3-01)."""

    estado = serializers.ChoiceField(choices=Caso.Estado.choices)
    motivo = serializers.CharField(required=False, allow_blank=True, default="")
    # Parecer/laudo — obrigatório ao encerrar (S8-01).
    parecer = serializers.CharField(required=False, allow_blank=True, default="")
    # Desfecho + devolutiva estruturada — obrigatórios/registrados ao encerrar.
    desfecho = serializers.ChoiceField(
        choices=Caso.Desfecho.choices, required=False, allow_blank=True, default=""
    )
    conduta = serializers.CharField(required=False, allow_blank=True, default="")
    plano_acompanhamento = serializers.CharField(
        required=False, allow_blank=True, default=""
    )
    sinais_alerta = serializers.CharField(required=False, allow_blank=True, default="")


class ComentarioSerializer(serializers.ModelSerializer):
    """Comentário de discussão de um caso (S3-02)."""

    autor_nome = serializers.CharField(source="autor.get_full_name", read_only=True)

    class Meta:
        model = Comentario
        fields = ["id", "texto", "autor", "autor_nome", "created_at"]
        read_only_fields = ["autor", "created_at"]

    def validate_texto(self, value):
        if not value.strip():
            raise serializers.ValidationError("O comentário não pode estar vazio.")
        return value


class MensagemSerializer(serializers.ModelSerializer):
    """Mensagem de chat de um caso (S5-01)."""

    autor_nome = serializers.CharField(source="autor.get_full_name", read_only=True)
    lida_por = serializers.PrimaryKeyRelatedField(many=True, read_only=True)

    class Meta:
        model = Mensagem
        fields = [
            "id",
            "texto",
            "autor",
            "autor_nome",
            "lida_por",
            "created_at",
        ]
        read_only_fields = ["autor", "lida_por", "created_at"]

    def validate_texto(self, value):
        if not value.strip():
            raise serializers.ValidationError("A mensagem não pode estar vazia.")
        return value


class FeedbackSerializer(serializers.ModelSerializer):
    """Avaliação da APS após o encerramento (S8-02)."""

    autor_nome = serializers.CharField(source="autor.get_full_name", read_only=True)

    class Meta:
        model = Feedback
        fields = ["id", "nota", "comentario", "autor", "autor_nome", "created_at"]
        read_only_fields = ["autor", "created_at"]


class AnexoSerializer(serializers.ModelSerializer):
    """Arquivo anexado a um caso. `arquivo` sai como URL (somente leitura)."""

    arquivo = serializers.FileField(read_only=True)
    enviado_por_nome = serializers.CharField(
        source="enviado_por.get_full_name", read_only=True
    )

    class Meta:
        model = Anexo
        fields = [
            "id",
            "arquivo",
            "nome",
            "content_type",
            "tamanho",
            "enviado_por",
            "enviado_por_nome",
            "created_at",
        ]
        read_only_fields = fields
