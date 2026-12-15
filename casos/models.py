from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from .fields import EncryptedTextField


class Caso(models.Model):
    """
    Caso de matriciamento (RF05).

    Representa a solicitação de apoio que um profissional da Atenção
    Primária (APS) abre para uma unidade de Atenção Especializada. O caso
    percorre uma máquina de estados (ver `Estado`) do momento em que é
    aberto até o encerramento ou recusa.

    LGPD: o campo `prontuario` guarda apenas o identificador do prontuário
    do paciente (referência), não dados clínicos ou pessoais diretos. A
    descrição clínica deve evitar dados identificáveis sempre que possível.
    """

    class Estado(models.TextChoices):
        ABERTO = "ABERTO", "Aberto"
        EM_DISCUSSAO = "EM_DISCUSSAO", "Em discussão"
        AGUARDANDO_REUNIAO = "AGUARDANDO_REUNIAO", "Aguardando reunião"
        AGUARDANDO_COMPLEMENTO = (
            "AGUARDANDO_COMPLEMENTO",
            "Aguardando complemento",
        )
        ENCERRADO = "ENCERRADO", "Encerrado"
        RECUSADO = "RECUSADO", "Recusado"

    class Desfecho(models.TextChoices):
        """Resultado do matriciamento, registrado no encerramento.

        É o insumo do indicador de resolutividade: % de casos resolvidos na
        própria APS (apoio matricial suficiente) versus encaminhados para a
        atenção especializada.
        """

        RESOLVIDO_APS = "RESOLVIDO_APS", "Resolvido na APS"
        ENCAMINHADO = "ENCAMINHADO", "Encaminhado para a especializada"
        OUTRO = "OUTRO", "Outro"

    # Estados "ativos" (em andamento): tudo que não é encerrado/recusado.
    # Fonte única usada por listagem, pendências, relatórios e heatmap.
    ESTADOS_ATIVOS = (
        Estado.ABERTO,
        Estado.EM_DISCUSSAO,
        Estado.AGUARDANDO_REUNIAO,
        Estado.AGUARDANDO_COMPLEMENTO,
    )

    # Identificador do caso = CPF do paciente (armazenado só com dígitos).
    # Mantém o nome interno `prontuario` por compatibilidade histórica.
    prontuario = models.CharField(
        max_length=14,
        verbose_name="CPF",
        help_text="CPF do paciente (identificador do caso).",
    )

    descricao = EncryptedTextField(
        verbose_name="Descrição",
        help_text="Descrição clínica do caso para discussão com o especialista.",
    )

    unidade_origem = models.ForeignKey(
        "accounts.Unidade",
        on_delete=models.PROTECT,
        related_name="casos_originados",
        verbose_name="Unidade de origem",
        help_text="Unidade da APS que abriu o caso.",
    )

    unidade_destino = models.ForeignKey(
        "accounts.Unidade",
        on_delete=models.PROTECT,
        related_name="casos_recebidos",
        verbose_name="Unidade de destino",
        help_text="Unidade especializada que recebe o caso.",
    )

    criador = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="casos_criados",
        verbose_name="Criador",
        help_text="Profissional APS que abriu o caso.",
    )

    estado = models.CharField(
        max_length=25,
        choices=Estado.choices,
        default=Estado.ABERTO,
        verbose_name="Estado",
        help_text="Etapa atual do caso na máquina de estados.",
    )

    especialidade = models.ForeignKey(
        "accounts.Especialidade",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="casos",
        verbose_name="Especialidade necessária",
        help_text="Área de atuação requerida — usada no match de encaminhamento.",
    )

    parecer_final = EncryptedTextField(
        blank=True,
        verbose_name="Parecer final",
        help_text="Laudo/parecer do especialista, obrigatório no encerramento (S8-01).",
    )

    # Desfecho do caso (resolutividade). Preenchido no encerramento.
    desfecho = models.CharField(
        max_length=15,
        choices=Desfecho.choices,
        blank=True,
        default="",
        verbose_name="Desfecho",
        help_text="Resultado do matriciamento, base do indicador de resolutividade.",
    )

    # Devolutiva estruturada da especializada para a APS (fecha o ciclo do
    # matriciamento). Preenchida no encerramento, junto do parecer.
    conduta = EncryptedTextField(
        blank=True,
        verbose_name="Conduta proposta à APS",
        help_text="Orientação de conduta para a equipe da APS conduzir o caso.",
    )
    plano_acompanhamento = EncryptedTextField(
        blank=True,
        verbose_name="Plano de acompanhamento",
        help_text="Como e quando a APS deve acompanhar o paciente.",
    )
    sinais_alerta = EncryptedTextField(
        blank=True,
        verbose_name="Sinais de alerta",
        help_text="Sinais que indicam necessidade de reavaliação/reencaminhamento.",
    )

    # Especialista do destino que assumiu a condução do caso (quando a unidade
    # tem vários especialistas). Opcional — o caso continua visível a toda a
    # equipe; o responsável só sinaliza quem está tocando.
    responsavel = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="casos_responsavel",
        verbose_name="Responsável",
    )

    # Profissionais convidados para a discussão (além do criador e da equipe
    # especializada do destino). Participam como "pleno": veem, comentam e
    # usam o chat — mas não fazem transições de estado.
    participantes_extra = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name="casos_participando",
        verbose_name="Participantes convidados",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Criado em",
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Atualizado em",
    )

    # LGPD (S11-02): marca casos cujos dados sensíveis já foram anonimizados
    # pela política de retenção. Mantém os metadados para estatísticas.
    anonimizado = models.BooleanField(
        default=False,
        verbose_name="Anonimizado",
        help_text="Dados sensíveis removidos pela política de retenção (LGPD).",
    )
    anonimizado_em = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Anonimizado em",
    )

    class Meta:
        verbose_name = "Caso"
        verbose_name_plural = "Casos"
        ordering = ["-created_at"]
        indexes = [
            # Filtros mais frequentes: escopo por unidade de destino, estado e
            # reincidência/auditoria por prontuário (CPF).
            models.Index(fields=["unidade_destino", "estado"]),
            models.Index(fields=["estado"]),
            models.Index(fields=["prontuario"]),
            models.Index(fields=["created_at"]),
        ]

    def __str__(self):
        return f"Caso #{self.pk} — {self.get_estado_display()}"

    def anonimizar(self, salvar=True):
        """
        Remove os dados sensíveis do caso, preservando os metadados usados
        em estatísticas (estado, unidades, datas). Idempotente (S11-02).
        """
        from django.utils import timezone

        if self.anonimizado:
            return
        self.prontuario = f"ANON-{self.pk}"
        self.descricao = "[removido por política de retenção]"
        self.parecer_final = ""
        self.conduta = ""
        self.plano_acompanhamento = ""
        self.sinais_alerta = ""
        self.anonimizado = True
        self.anonimizado_em = timezone.now()
        if salvar:
            # Evita disparar a trilha de auditoria/estado — é uma operação
            # administrativa, não uma transição de caso.
            self.save(
                update_fields=[
                    "prontuario",
                    "descricao",
                    "parecer_final",
                    "conduta",
                    "plano_acompanhamento",
                    "sinais_alerta",
                    "anonimizado",
                    "anonimizado_em",
                    "updated_at",
                ]
            )


class CasoHistorico(models.Model):
    """
    Registro de auditoria das mudanças de estado de um caso (RF05 / LGPD).

    Cada linha guarda a transição (estado anterior → novo), quem realizou a
    ação e quando. É criado automaticamente por signals sempre que um Caso é
    aberto ou muda de estado — nunca manualmente pela API.
    """

    caso = models.ForeignKey(
        "casos.Caso",
        on_delete=models.CASCADE,
        related_name="historico",
        verbose_name="Caso",
    )

    estado_anterior = models.CharField(
        max_length=25,
        choices=Caso.Estado.choices,
        blank=True,
        verbose_name="Estado anterior",
        help_text="Vazio quando o caso é aberto (não há estado anterior).",
    )

    estado_novo = models.CharField(
        max_length=25,
        choices=Caso.Estado.choices,
        verbose_name="Estado novo",
    )

    motivo = models.TextField(
        blank=True,
        verbose_name="Motivo",
        help_text="Justificativa da ação (obrigatória em recusa e pedido de complemento).",
    )

    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="acoes_historico",
        verbose_name="Autor",
        help_text="Profissional que realizou a ação (nulo se automática).",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Registrado em",
    )

    class Meta:
        verbose_name = "Histórico de caso"
        verbose_name_plural = "Históricos de casos"
        ordering = ["created_at"]

    def __str__(self):
        origem = self.estado_anterior or "∅"
        return f"Caso #{self.caso_id}: {origem} → {self.estado_novo}"


class Comentario(models.Model):
    """
    Comentário de discussão em um caso (S3-02).

    Registra a conversa entre a APS e o especialista ao longo do caso. Não
    substitui o histórico de estados (CasoHistorico) — é a camada de diálogo.
    """

    caso = models.ForeignKey(
        "casos.Caso",
        on_delete=models.CASCADE,
        related_name="comentarios",
        verbose_name="Caso",
    )

    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="comentarios",
        verbose_name="Autor",
    )

    texto = models.TextField(verbose_name="Texto")

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Comentado em",
    )

    class Meta:
        verbose_name = "Comentário"
        verbose_name_plural = "Comentários"
        ordering = ["created_at"]

    def __str__(self):
        return f"Comentário de {self.autor} no caso #{self.caso_id}"


class Mensagem(models.Model):
    """
    Mensagem de chat vinculada a um caso (S5-01).

    Diferente do Comentario (registro de discussão assíncrona), a Mensagem é a
    conversa em tempo real entre os participantes do caso. `lida_por` registra
    quem já visualizou cada mensagem, para o indicador de não lidas.
    """

    caso = models.ForeignKey(
        "casos.Caso",
        on_delete=models.CASCADE,
        related_name="mensagens",
        verbose_name="Caso",
    )

    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="mensagens",
        verbose_name="Autor",
    )

    texto = models.TextField(verbose_name="Texto")

    lida_por = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name="mensagens_lidas",
        verbose_name="Lida por",
    )

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Enviada em")

    class Meta:
        verbose_name = "Mensagem"
        verbose_name_plural = "Mensagens"
        ordering = ["created_at"]

    def __str__(self):
        return f"Mensagem de {self.autor} no caso #{self.caso_id}"


class Feedback(models.Model):
    """
    Avaliação da APS após o encerramento do caso (S8-02).

    A APS que abriu o caso dá uma nota (1–5) e um comentário opcional sobre o
    matriciamento recebido. Uma avaliação por caso.
    """

    caso = models.OneToOneField(
        "casos.Caso",
        on_delete=models.CASCADE,
        related_name="feedback",
        verbose_name="Caso",
    )

    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="feedbacks",
        verbose_name="Autor",
    )

    nota = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        verbose_name="Nota (1 a 5)",
    )

    comentario = models.TextField(blank=True, verbose_name="Comentário")

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Avaliado em")

    class Meta:
        verbose_name = "Feedback"
        verbose_name_plural = "Feedbacks"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Feedback do caso #{self.caso_id}: {self.nota}/5"


def _anexo_upload_path(instance, filename):
    """Guarda em anexos/caso_<id>/<arquivo> (nome original preservado em `nome`)."""
    return f"anexos/caso_{instance.caso_id}/{filename}"


class Anexo(models.Model):
    """
    Arquivo anexado a um caso de matriciamento (exames, laudos, imagens).

    Visível a quem enxerga o caso; enviado/removido pelos participantes
    (criador APS ou especialista do destino) ou por gestor/admin.
    """

    caso = models.ForeignKey(
        "casos.Caso",
        on_delete=models.CASCADE,
        related_name="anexos",
        verbose_name="Caso",
    )
    arquivo = models.FileField(
        upload_to=_anexo_upload_path,
        verbose_name="Arquivo",
    )
    nome = models.CharField(
        max_length=255,
        verbose_name="Nome do arquivo",
        help_text="Nome original do arquivo enviado.",
    )
    content_type = models.CharField(
        max_length=120,
        blank=True,
        verbose_name="Tipo (MIME)",
    )
    tamanho = models.PositiveIntegerField(
        default=0,
        verbose_name="Tamanho (bytes)",
    )
    enviado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="anexos_enviados",
        verbose_name="Enviado por",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Enviado em")

    class Meta:
        verbose_name = "Anexo"
        verbose_name_plural = "Anexos"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.nome} (caso #{self.caso_id})"


class AcessoCaso(models.Model):
    """
    Registro de auditoria: quem acessou (abriu) um caso e quando.

    Importante porque o caso contém dado sensível (CPF + dados clínicos).
    Alimentado no retrieve do caso; consultável por gestor/admin.
    """

    caso = models.ForeignKey(
        "casos.Caso",
        on_delete=models.CASCADE,
        related_name="acessos",
        verbose_name="Caso",
    )
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="acessos_casos",
        verbose_name="Usuário",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Acessado em")

    class Meta:
        verbose_name = "Acesso ao caso"
        verbose_name_plural = "Acessos ao caso"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["caso", "-created_at"])]

    def __str__(self):
        return f"{self.usuario_id} acessou caso #{self.caso_id} em {self.created_at:%d/%m %H:%M}"
