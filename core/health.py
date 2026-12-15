"""Healthcheck simples para monitoramento de deploy (Render, uptime)."""

from django.db import connection
from django.http import JsonResponse


def healthcheck(request):
    """Retorna 200 se a app e o banco respondem; 503 caso contrário.

    Público e barato: não toca dados sensíveis, só faz `SELECT 1`.
    """
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()
        db_ok = True
    except Exception:
        db_ok = False
    status = 200 if db_ok else 503
    return JsonResponse(
        {"status": "ok" if db_ok else "degraded", "db": db_ok}, status=status
    )
