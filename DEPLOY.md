# Deploy — Matrici@mente

Arquitetura: **frontend na Vercel** (SPA Vite) + **backend no Render**
(Django ASGi/daphne + Postgres + Redis + disco persistente para uploads).

O backend **não** roda na Vercel: usa WebSocket (chat), Celery e banco.

---

## 1. Backend no Render (via Blueprint)

1. Faça push do repositório `pet-back` para o GitHub.
2. No Render: **New > Blueprint** e aponte para o repositório. Ele lê o
   [`render.yaml`](render.yaml) e cria: Postgres, Redis, e o web service
   (`matriciamente-api`) com um disco de 1 GB montado em `/var/media`.
3. No deploy, o Render roda:
   - build: `pip install -r requirements.txt && collectstatic`
   - pre-deploy: `migrate`
   - start: `daphne ... core.asgi:application`
4. Variáveis já resolvidas pelo blueprint: `SECRET_KEY` (gerada),
   `DATABASE_URL`, `REDIS_URL`, `MEDIA_ROOT=/var/media`, `DEBUG=False`,
   `ALLOWED_HOSTS=.onrender.com`.
5. **Preencha depois** (marcadas `sync: false`), com a URL do front na Vercel:
   - `CORS_ALLOWED_ORIGINS` = `https://SEU-APP.vercel.app`
   - `CSRF_TRUSTED_ORIGINS` = `https://SEU-APP.vercel.app`
   - (opcional) `GOOGLE_CLIENT_ID/SECRET`, `GOOGLE_OAUTH_REDIRECT_URI`, `SENTRY_DSN`.
6. Após o primeiro deploy, no **Shell** do serviço:
   ```bash
   python manage.py createsuperuser
   # opcional, dados do piloto Benedito Bentes:
   python manage.py shell < scripts/seed_cobertura.py
   python manage.py shell < scripts/reset_unidades_casos.py
   ```

A URL do backend fica tipo `https://matriciamente-api.onrender.com`.

### Notas
- **Tier gratuito**: o web dorme após inatividade (primeira requisição demora).
  `CELERY_TASK_ALWAYS_EAGER=True` roda as notificações inline; os **lembretes
  periódicos de reunião** (Celery beat) só disparam se você criar um worker e um
  beat dedicados (ver `Procfile`: processos `worker` e `beat`) — exige plano pago.
- **Uploads** ficam no disco `/var/media` (sobrevivem a deploys). Para escala,
  troque por S3 via `django-storages` (não incluso).
- Domínio próprio: adicione-o em `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS` e
  `CSRF_TRUSTED_ORIGINS`.

---

## 2. Frontend na Vercel

1. Faça push do repositório `pet-front` para o GitHub.
2. Na Vercel: **Add New > Project**, importe o repositório. Framework
   **Vite** é detectado (build `npm run build`, output `dist`). O
   [`vercel.json`](../pet-front/vercel.json) faz o rewrite de SPA (rotas do
   React Router).
3. Em **Environment Variables**, defina:
   - `VITE_API_URL` = `https://matriciamente-api.onrender.com/api`
     (a URL do backend no Render, **com `/api` no final**).
4. Deploy. A URL fica tipo `https://matriciamente.vercel.app`.
5. **Volte ao Render** e preencha `CORS_ALLOWED_ORIGINS` e
   `CSRF_TRUSTED_ORIGINS` com essa URL da Vercel; redeploy do backend.

O WebSocket do chat usa a mesma `VITE_API_URL` (troca `https`→`wss`
automaticamente).

---

## 3. Ordem recomendada

1. Backend no Render (anote a URL `...onrender.com`).
2. Frontend na Vercel com `VITE_API_URL` apontando pro backend.
3. Preencher CORS/CSRF no Render com a URL da Vercel e redeploy.
4. `createsuperuser` + seeds no Shell do Render.
5. Testar login, abrir caso, chat (WebSocket), upload de anexo, relatórios.
