"""
Sincronização best-effort das reuniões com o Google Calendar (S7-02).

Toda operação é tolerante a falha: se a integração não estiver configurada, o
usuário não tiver conta conectada, ou a API do Google falhar, o agendamento na
plataforma continua funcionando (o Google é um "plus", não um bloqueio).
"""

import logging

from django.conf import settings

from . import google_calendar
from .models import GoogleCredential

logger = logging.getLogger(__name__)


def _credencial(user):
    if not settings.GOOGLE_CALENDAR_ENABLED:
        return None
    return GoogleCredential.objects.filter(usuario=user).first()


def sincronizar_criacao(reuniao, user):
    cred = _credencial(user)
    if not cred:
        return
    try:
        event_id, meet_link = google_calendar.criar_evento(cred, reuniao)
        campos = []
        if event_id:
            reuniao.google_event_id = event_id
            campos.append("google_event_id")
        if meet_link and not reuniao.link:
            reuniao.link = meet_link
            campos.append("link")
        if campos:
            reuniao.save(update_fields=campos)
    except Exception:  # noqa: BLE001 — best-effort
        logger.warning("Falha ao criar evento no Google Calendar", exc_info=True)


def sincronizar_atualizacao(reuniao, user):
    cred = _credencial(user)
    if not cred or not reuniao.google_event_id:
        return
    try:
        google_calendar.atualizar_evento(cred, reuniao)
    except Exception:  # noqa: BLE001
        logger.warning("Falha ao atualizar evento no Google Calendar", exc_info=True)


def sincronizar_cancelamento(event_id, user):
    cred = _credencial(user)
    if not cred or not event_id:
        return
    try:
        google_calendar.cancelar_evento(cred, event_id)
    except Exception:  # noqa: BLE001
        logger.warning("Falha ao cancelar evento no Google Calendar", exc_info=True)
