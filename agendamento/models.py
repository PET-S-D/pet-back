from datetime import timedelta

from django.conf import settings
from django.db import models


class Reuniao(models.Model):
    """
    Reunião de matriciamento vinculada a um caso (S6-01).

    Agrupa os participantes (APS e especialistas) em um horário. Pode ter um
    link externo de videochamada. Os lembretes automáticos (S6-06) usam
    `data_hora` para agendar as tarefas.
    """

    caso = models.ForeignKey(
        "casos.Caso",
        on_delete=models.CASCADE,
        related_name="reunioes",
        verbose_name="Caso",
    )

    class Modalidade(models.TextChoices):
        ONLINE = "ONLINE", "Online"
        PRESENCIAL = "PRESENCIAL", "Presencial"

    modalidade = models.CharField(
        max_length=12,
        choices=Modalidade.choices,
        default=Modalidade.ONLINE,
        verbose_name="Modalidade",
    )

    data_hora = models.DateTimeField(verbose_name="Data e hora")

    duracao_minutos = models.PositiveIntegerField(
        default=30, verbose_name="Duração (min)"
    )

    link = models.URLField(blank=True, verbose_name="Link da reunião")

    endereco = models.CharField(
        max_length=255,
        blank=True,
        verbose_name="Endereço",
        help_text="Local do encontro, quando a reunião é presencial.",
    )

    local_maps_url = models.URLField(
        max_length=500,
        blank=True,
        verbose_name="Link do Maps do local",
        help_text="Link do Maps do ponto de encontro (reunião presencial).",
    )

    pauta = models.TextField(blank=True, verbose_name="Pauta")

    participantes = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name="reunioes",
        verbose_name="Participantes",
    )

    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="reunioes_criadas",
        verbose_name="Criado por",
    )

    lembrete_24h_enviado = models.BooleanField(
        default=False, verbose_name="Lembrete de 24h enviado"
    )
    lembrete_1h_enviado = models.BooleanField(
        default=False, verbose_name="Lembrete de 1h enviado"
    )

    google_event_id = models.CharField(
        max_length=1024,
        blank=True,
        verbose_name="ID do evento no Google Calendar",
    )

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Criada em")

    class Meta:
        verbose_name = "Reunião"
        verbose_name_plural = "Reuniões"
        ordering = ["data_hora"]

    def __str__(self):
        return f"Reunião do caso #{self.caso_id} em {self.data_hora:%d/%m/%Y %H:%M}"

    @property
    def fim(self):
        return self.data_hora + timedelta(minutes=self.duracao_minutos)


class GoogleCredential(models.Model):
    """
    Credencial OAuth do Google de um usuário (S7-01).

    Guarda o refresh_token para acessar o Google Calendar em nome do usuário.
    O access_token (`token`) é renovado sob demanda a partir do refresh_token.
    """

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="google_credential",
        verbose_name="Usuário",
    )

    refresh_token = models.TextField(verbose_name="Refresh token")
    token = models.TextField(blank=True, verbose_name="Access token")
    token_uri = models.CharField(
        max_length=255,
        default="https://oauth2.googleapis.com/token",
        verbose_name="Token URI",
    )
    scopes = models.TextField(blank=True, verbose_name="Escopos (separados por espaço)")
    expiry = models.DateTimeField(null=True, blank=True, verbose_name="Expira em")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Credencial Google"
        verbose_name_plural = "Credenciais Google"

    def __str__(self):
        return f"Google ({self.usuario})"
