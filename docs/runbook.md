# Runbook Operacional — Matrici@mente (S12-10)

Operação, deploy, backup/restore e resposta a incidentes.

## 1. Arquitetura (produção)
- **Backend**: Django (ASGI via **daphne**, por causa do WebSocket de chat).
- **Frontend**: build estático do Vite (servido por CDN/nginx).
- **Banco**: PostgreSQL. **Redis**: cache, channel layer e broker do Celery.
- **Celery**: `worker` + `beat` (lembretes de reunião).
- **Estáticos** do Django/DRF/admin: **WhiteNoise** (`collectstatic`).

## 2. Variáveis de ambiente essenciais
Ver `.env.example`. Em produção, no mínimo:
`SECRET_KEY`, `DEBUG=False`, `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`,
`DB_*`, `REDIS_URL`, `SECURE_SSL_REDIRECT=True`, SMTP (`EMAIL_*`),
`SENTRY_DSN` (opcional). Frontend: `VITE_API_URL` no build.

## 3. Deploy (passos)
```bash
# Backend
pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
daphne -b 0.0.0.0 -p 8000 core.asgi:application     # app (HTTP + WS)
celery -A core worker -l info                        # tarefas
celery -A core beat -l info                          # agendador
# Frontend
VITE_API_URL=https://api.exemplo.br/api npm run build   # publica dist/
```
Checklist pós-deploy (**smoke test** — S12-11):
- [ ] `GET /api/docs/` responde 200.
- [ ] Login e refresh de token funcionam (token expira em 60min e renova).
- [ ] Abrir caso, comentar, chat (WebSocket) conecta.
- [ ] Relatórios carregam (Gestor). Estáticos do admin com CSS.
- [ ] HTTPS ativo, sem loop de redirect (proxy repassa `X-Forwarded-Proto`).

## 4. Backups
- Diário via cron: `scripts/backup_postgres.sh` (dump comprimido + retenção).
  ```
  0 3 * * * /app/scripts/backup_postgres.sh >> /var/log/pet-backup.log 2>&1
  ```
- **Restore**:
  ```bash
  gunzip -c backups/petdb-YYYYMMDD-HHMMSS.sql.gz | \
    psql --host=$DB_HOST --username=$DB_USER $DB_NAME
  ```
- Teste o restore periodicamente em ambiente separado.

## 5. Observabilidade
- Logs estruturados no stdout (agregar no coletor da infra).
- Erros: **Sentry** (definir `SENTRY_DSN`; sem PII).
- Teste de carga: `locust -f loadtest/locustfile.py --host <url>`.

## 6. Incidentes comuns
| Sintoma | Causa provável | Ação |
|---|---|---|
| 400 Bad Request geral | `ALLOWED_HOSTS` sem o domínio | ajustar env + reiniciar |
| Front sem dados / CORS | `CORS_ALLOWED_ORIGINS`/`VITE_API_URL` errados | corrigir e rebuildar |
| Admin sem CSS | faltou `collectstatic` / WhiteNoise | rodar collectstatic |
| Loop de redirect HTTPS | proxy sem `X-Forwarded-Proto` | configurar proxy |
| 429 em massa | throttle atrás de proxy (IP único) | configurar forwarded headers |
| Chat não conecta | daphne/Redis fora | verificar ASGI + Redis |
| Lembretes não saem | Celery worker/beat parados | reiniciar processos |
| Erro 5xx com Redis | Redis indisponível (cache/throttle) | restaurar Redis |

## 7. Rotinas de manutenção
- **Anonimização LGPD** (cron mensal): `python manage.py anonimizar_casos`.
- Revisar backups e alertas do Sentry semanalmente.
- Revisar Política de Privacidade/Termos a cada mudança de tratamento de dados.
