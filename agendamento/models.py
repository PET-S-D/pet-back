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

    data_hora = models.DateTimeField(verbose_name="Data e hora")

    duracao_minutos = models.PositiveIntegerField(
        default=30, verbose_name="Duração (min)"
    )

    link = models.URLField(blank=True, verbose_name="Link da reunião")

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
