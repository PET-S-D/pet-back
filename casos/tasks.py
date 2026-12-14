"""
Tarefas Celery de ciclo de vida do caso (LGPD — S11-02).

`anonimizar_casos_periodico` roda pelo beat (diário) e aplica a política de
retenção: anonimiza casos encerrados além do prazo. Reaproveita o management
command para manter uma única fonte de verdade da regra.
"""

from celery import shared_task
from django.core.management import call_command


@shared_task
def anonimizar_casos_periodico():
    """Anonimiza casos encerrados além do prazo de retenção (expurgo)."""
    call_command("anonimizar_casos")
    return "ok"
