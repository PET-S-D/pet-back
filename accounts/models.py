# Create your models here.
from django.contrib.auth.models import AbstractUser
from django.db import models


class Territorio(models.Model):
    """
    Território de referência que agrupa unidades (USFs) de uma mesma região.

    Guarda a descrição dos serviços de referência comuns (urgência, CAPS,
    assistência social, conselho tutelar etc.), exibida junto da área de
    cobertura de cada unidade do território.
    """

    nome = models.CharField(max_length=120, unique=True, verbose_name="Nome")
    servicos_referencia = models.TextField(
        blank=True,
        verbose_name="Serviços de referência",
        help_text="Serviços de referência do território (texto livre).",
    )

    class Meta:
        verbose_name = "Território"
        verbose_name_plural = "Territórios"
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class Especialidade(models.Model):
    """
    Área de atuação de uma unidade especializada (ex.: Transtornos de humor,
    Dependência química, Saúde mental infantil). Usada no match de
    encaminhamento: o caso indica a especialidade necessária e o sistema
    recomenda as unidades que a atendem.
    """

    nome = models.CharField(max_length=120, unique=True, verbose_name="Nome")

    class Meta:
        verbose_name = "Especialidade"
        verbose_name_plural = "Especialidades"
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class Unidade(models.Model):
    """Unidade de saúde à qual os profissionais são vinculados (RF03)."""

    class Tipo(models.TextChoices):
        APS = "APS", "Atenção Primária à Saúde"
        CAPS = "CAPS", "Centro de Atenção Psicossocial"
        AMBULATORIO = "AMBULATORIO", "Ambulatório"

    nome = models.CharField(max_length=200, verbose_name="Nome")
    tipo = models.CharField(
        max_length=20,
        choices=Tipo.choices,
        verbose_name="Tipo",
    )
    municipio = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="Município",
    )

    # ── Georreferenciamento (GEO-A1) ────────────────────────────────────
    # Dados abastecidos manualmente por ADMIN/GESTOR. Nesta etapa usamos
    # apenas o link do Maps (colado à mão); latitude/longitude ficam
    # opcionais para habilitar mapa e cálculo de proximidade no futuro
    # (GEO-B), degradando de forma graciosa quando não preenchidos.
    endereco = models.CharField(
        max_length=255,
        blank=True,
        verbose_name="Endereço",
        help_text="Logradouro, número e bairro.",
    )
    uf = models.CharField(
        max_length=2,
        blank=True,
        verbose_name="UF",
        help_text="Sigla do estado (ex.: AL).",
    )
    cep = models.CharField(
        max_length=9,
        blank=True,
        verbose_name="CEP",
        help_text="Formato 00000-000.",
    )
    maps_url = models.URLField(
        max_length=500,
        blank=True,
        verbose_name="Link do Maps",
        help_text="Link da localização (Google Maps ou OpenStreetMap).",
    )
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        verbose_name="Latitude",
        help_text="Opcional — habilita mapa e proximidade (GEO-B).",
    )
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        verbose_name="Longitude",
        help_text="Opcional — habilita mapa e proximidade (GEO-B).",
    )
    telefone = models.CharField(
        max_length=20,
        blank=True,
        verbose_name="Telefone",
    )
    horario = models.CharField(
        max_length=120,
        blank=True,
        verbose_name="Horário de funcionamento",
        help_text="Ex.: Seg a Sex, 7h–17h.",
    )
    ativa = models.BooleanField(
        default=True,
        verbose_name="Ativa",
        help_text="Desmarque para ocultar sem apagar o histórico.",
    )

    especialidades = models.ManyToManyField(
        "accounts.Especialidade",
        blank=True,
        related_name="unidades",
        verbose_name="Especialidades atendidas",
    )

    # ── Área de cobertura (USF/APS) ─────────────────────────────────────
    territorio = models.ForeignKey(
        "accounts.Territorio",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="unidades",
        verbose_name="Território",
    )
    mapa_cobertura = models.ImageField(
        upload_to="cobertura/",
        null=True,
        blank=True,
        verbose_name="Mapa de cobertura",
        help_text="Imagem (PNG/JPG) da área de cobertura da unidade.",
    )
    area_abrangencia = models.TextField(
        blank=True,
        verbose_name="Área de abrangência",
        help_text="Bairros/ruas cobertos pela unidade (texto livre).",
    )

    class Meta:
        verbose_name = "Unidade"
        verbose_name_plural = "Unidades"
        ordering = ["nome"]

    def __str__(self):
        return f"{self.nome} ({self.get_tipo_display()})"


class User(AbstractUser):
    """
    Modelo de usuário customizado do Matrici@mente.

    Estende o AbstractUser do Django adicionando o campo `perfil`,
    que determina as permissões e o fluxo de cada profissional
    dentro da plataforma.

    Perfis disponíveis (conforme Requisitos v1.2, Seção 3):
        APS          — Profissional da Atenção Primária à Saúde.
                       Pode abrir e acompanhar casos de matriciamento.
        ESPECIALIZADO — Profissional da Atenção Especializada (CAPS, ambulatório).
                       Recebe, conduz e encerra casos.
        GESTOR       — Coordenador/supervisor. Acessa apenas relatórios gerenciais.
        ADMIN        — Administrador do sistema. Gerencia usuários e unidades.
    """

    class Perfil(models.TextChoices):
        APS = "APS", "Profissional APS"
        ESPECIALIZADO = "ESPECIALIZADO", "Profissional Especializado"
        GESTOR = "GESTOR", "Gestor / Supervisor"
        ADMIN = "ADMIN", "Administrador do Sistema"

    # O campo username é herdado do AbstractUser mas usamos email como
    # identificador principal no login (RF02).
    email = models.EmailField(
        unique=True,
        verbose_name="E-mail",
        help_text="Usado como identificador de login.",
    )

    perfil = models.CharField(
        max_length=20,
        choices=Perfil.choices,
        verbose_name="Perfil de acesso",
        help_text="Define as permissões e o fluxo do profissional na plataforma.",
    )

    unidade = models.ForeignKey(
        "accounts.Unidade",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="profissionais",
        verbose_name="Unidade de vínculo",
        help_text="Unidade de saúde à qual o profissional está vinculado (RF03).",
    )

    receber_emails = models.BooleanField(
        default=False,
        verbose_name="Receber e-mails de eventos críticos",
        help_text=(
            "Opt-in: quando marcado, o profissional recebe e-mails de eventos "
            "críticos (caso criado e recusa/encerramento de caso) (S4-06)."
        ),
    )

    # Segundo fator (TOTP) — oferecido a admin/gestor (S11-03). O segredo só é
    # efetivado em `otp_enabled` após o usuário confirmar um código válido.
    otp_secret = models.CharField(
        max_length=64,
        blank=True,
        default="",
        verbose_name="Segredo TOTP",
    )
    otp_enabled = models.BooleanField(
        default=False,
        verbose_name="2FA ativo",
    )

    # Campo obrigatório para login via email
    USERNAME_FIELD = "email"
    # Remove email dos REQUIRED_FIELDS pois já é USERNAME_FIELD
    REQUIRED_FIELDS = ["username", "first_name", "last_name", "perfil"]

    class Meta:
        verbose_name = "Usuário"
        verbose_name_plural = "Usuários"
        ordering = ["first_name", "last_name"]

    def __str__(self):
        return f"{self.get_full_name()} ({self.get_perfil_display()})"

    # ── Helpers de perfil ────────────────────────────────────────────────

    @property
    def is_aps(self) -> bool:
        """Retorna True se o usuário é um Profissional APS."""
        return self.perfil == self.Perfil.APS

    @property
    def is_especializado(self) -> bool:
        """Retorna True se o usuário é um Profissional Especializado."""
        return self.perfil == self.Perfil.ESPECIALIZADO

    @property
    def is_gestor(self) -> bool:
        """Retorna True se o usuário é Gestor/Supervisor."""
        return self.perfil == self.Perfil.GESTOR

    @property
    def is_admin_sistema(self) -> bool:
        """
        Retorna True se o usuário é Administrador do Sistema.
        Usa nome diferente de is_admin para não conflitar com is_staff do Django.
        """
        return self.perfil == self.Perfil.ADMIN


class Disponibilidade(models.Model):
    """
    Bloco de disponibilidade semanal autodeclarado pelo profissional.

    Cada linha é um intervalo livre recorrente em um dia da semana (ex.: seg
    09:00–12:00). O profissional edita a própria tabela no perfil; o sistema
    usa esses blocos para sugerir o horário ideal de reunião e avisar quando
    uma reunião cai fora da disponibilidade de alguém (negociação).
    """

    class DiaSemana(models.IntegerChoices):
        SEGUNDA = 0, "Segunda-feira"
        TERCA = 1, "Terça-feira"
        QUARTA = 2, "Quarta-feira"
        QUINTA = 3, "Quinta-feira"
        SEXTA = 4, "Sexta-feira"
        SABADO = 5, "Sábado"
        DOMINGO = 6, "Domingo"

    usuario = models.ForeignKey(
        "accounts.User",
        on_delete=models.CASCADE,
        related_name="disponibilidades",
        verbose_name="Profissional",
    )
    dia_semana = models.IntegerField(
        choices=DiaSemana.choices, verbose_name="Dia da semana"
    )
    hora_inicio = models.TimeField(verbose_name="Início")
    hora_fim = models.TimeField(verbose_name="Fim")

    class Meta:
        verbose_name = "Disponibilidade"
        verbose_name_plural = "Disponibilidades"
        ordering = ["dia_semana", "hora_inicio"]

    def __str__(self):
        return (
            f"{self.usuario_id} — {self.get_dia_semana_display()} "
            f"{self.hora_inicio:%H:%M}–{self.hora_fim:%H:%M}"
        )


class SolicitacaoDesativacao(models.Model):
    """
    Solicitação de um gestor de unidade que precisa da aprovação de um
    administrador: desativar um profissional (DESATIVACAO) ou cadastrar um novo
    especialista (CADASTRO, dados do novo em `dados`).
    """

    class Status(models.TextChoices):
        PENDENTE = "PENDENTE", "Pendente"
        ACEITA = "ACEITA", "Aceita"
        RECUSADA = "RECUSADA", "Recusada"

    class Tipo(models.TextChoices):
        DESATIVACAO = "DESATIVACAO", "Desativação"
        CADASTRO = "CADASTRO", "Cadastro de especialista"
        ALOCACAO = "ALOCACAO", "Alocação de médico"

    tipo = models.CharField(
        max_length=12,
        choices=Tipo.choices,
        default=Tipo.DESATIVACAO,
        verbose_name="Tipo",
    )
    dados = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="Dados",
        help_text="Dados do novo especialista (quando tipo=CADASTRO).",
    )
    alvo = models.ForeignKey(
        "accounts.User",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="solicitacoes_desativacao",
        verbose_name="Profissional",
    )
    solicitante = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        related_name="solicitacoes_feitas",
        verbose_name="Solicitante",
    )
    unidade = models.ForeignKey(
        "accounts.Unidade",
        on_delete=models.SET_NULL,
        null=True,
        related_name="solicitacoes_desativacao",
        verbose_name="Unidade",
    )
    motivo = models.TextField(blank=True, verbose_name="Motivo")
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDENTE,
        verbose_name="Status",
    )
    decidido_por = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="solicitacoes_decididas",
        verbose_name="Decidido por",
    )
    motivo_decisao = models.TextField(blank=True, verbose_name="Motivo da decisão")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Criada em")
    decidido_em = models.DateTimeField(
        null=True, blank=True, verbose_name="Decidida em"
    )

    class Meta:
        verbose_name = "Solicitação de desativação"
        verbose_name_plural = "Solicitações de desativação"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Desativar {self.alvo_id} ({self.status})"
