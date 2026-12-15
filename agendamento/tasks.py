"""
Tarefas Celery de lembrete de reunião (S6-06).

`verificar_lembretes` roda periodicamente (beat, a cada 5 min): para cada
reunião que começa dentro da janela (24h e 1h) e ainda não teve o lembrete
correspondente enviado, cria uma notificação e um e-mail para os participantes
e marca a flag para não repetir.
"""

from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from notificacoes.models import Notificacao

from .models import Reuniao


def _enviar_lembrete(reuniao, horas):
    quando = timezone.localtime(reuniao.data_hora).strftime("%d/%m/%Y às %H:%M")
    payload = {
        "reuniao_id": reuniao.id,
        "caso_id": reuniao.caso_id,
        "prontuario": reuniao.caso.prontuario,
        "data_hora": reuniao.data_hora.isoformat(),
        "antecedencia_horas": horas,
    }
    participantes = list(reuniao.participantes.all())

    for usuario in participantes:
        Notificacao.objects.create(
            destinatario=usuario,
            tipo=Notificacao.Tipo.LEMBRETE_REUNIAO,
            payload=payload,
        )

    destinatarios_email = [
        u.email for u in participantes if u.receber_emails and u.email
    ]
    if destinatarios_email:
        antecedencia = "24 horas" if horas == 24 else "1 hora"
        # LGPD: não incluir CPF/prontuário do paciente no e-mail (canal externo).
        # Os detalhes do caso ficam na plataforma, acessíveis só a quem tem perfil.
        send_mail(
            subject=f"Lembrete: reunião de matriciamento em {antecedencia}",
            message=(
                f"Você tem uma reunião de matriciamento marcada para {quando}."
                " Acesse a plataforma para ver os detalhes do caso."
                + (f"\nLink: {reuniao.link}" if reuniao.link else "")
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=destinatarios_email,
            fail_silently=True,
        )


def _processar_janela(horas, campo):
    agora = timezone.now()
    limite = agora + timedelta(hours=horas)
    reunioes = Reuniao.objects.filter(
        data_hora__gt=agora, data_hora__lte=limite, **{campo: False}
    ).select_related("caso")
    total = 0
    for reuniao in reunioes:
        _enviar_lembrete(reuniao, horas)
        setattr(reuniao, campo, True)
        reuniao.save(update_fields=[campo])
        total += 1
    return total


@shared_task
def verificar_lembretes():
    """Envia os lembretes de 24h e 1h pendentes. Retorna quantos enviou."""
    enviados_24h = _processar_janela(24, "lembrete_24h_enviado")
    enviados_1h = _processar_janela(1, "lembrete_1h_enviado")
    return {"lembretes_24h": enviados_24h, "lembretes_1h": enviados_1h}
