from django.conf import settings
from django.db import models


class Notificacao(models.Model):
    """
    Notificação entregue a um usuário (S4-01).

    O `payload` guarda os dados necessários para a UI montar a mensagem e o
    link (ex.: id do caso, prontuário, autor). Notificações são geradas
    automaticamente por eventos de caso (S4-02).
    """

    class Tipo(models.TextChoices):
        CASO_CRIADO = "CASO_CRIADO", "Caso criado"
        TRANSICAO = "TRANSICAO", "Mudança de estado"
        COMENTARIO = "COMENTARIO", "Novo comentário"
        LEMBRETE_REUNIAO = "LEMBRETE_REUNIAO", "Lembrete de reunião"
        REUNIAO_AGENDADA = "REUNIAO_AGENDADA", "Reunião agendada"
        REUNIAO_CANCELADA = "REUNIAO_CANCELADA", "Reunião cancelada"
        FEEDBACK = "FEEDBACK", "Solicitação de avaliação"
        CONVIDADO = "CONVIDADO", "Adicionado à discussão"
        DECISAO_DESATIVACAO = "DECISAO_DESATIVACAO", "Decisão de desativação"
        DECISAO_CADASTRO = "DECISAO_CADASTRO", "Decisão de cadastro"
        DECISAO_ALOCACAO = "DECISAO_ALOCACAO", "Decisão de alocação"

    destinatario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notificacoes",
        verbose_name="Destinatário",
    )

    tipo = models.CharField(
        max_length=20,
        choices=Tipo.choices,
        verbose_name="Tipo",
    )

    payload = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="Dados",
        help_text="Dados para a UI montar a mensagem e o link (ex.: caso_id).",
    )

    lida = models.BooleanField(default=False, verbose_name="Lida")

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Criada em")

    class Meta:
        verbose_name = "Notificação"
        verbose_name_plural = "Notificações"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_tipo_display()} para {self.destinatario} ({'lida' if self.lida else 'nova'})"
