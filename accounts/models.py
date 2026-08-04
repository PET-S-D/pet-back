# Create your models here.
from django.contrib.auth.models import AbstractUser
from django.db import models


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
