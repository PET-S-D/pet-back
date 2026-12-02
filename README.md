<div align="center">

# Matrici@mente — Backend (`pet-back`)

**Apoio especializado a um clique de distância.**
API de uma plataforma de **matriciamento em saúde mental** que conecta a
Atenção Primária (APS) às equipes especializadas.

[![Backend CI](https://github.com/PET-S-D/pet-back/actions/workflows/ci.yml/badge.svg)](https://github.com/PET-S-D/pet-back/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Frontend](https://img.shields.io/badge/frontend-pet--front-00b0f0)](https://github.com/PET-S-D/pet-front)

![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-6-092E20?logo=django&logoColor=white)
![DRF](https://img.shields.io/badge/DRF-A30000?logo=django&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-DD0031?logo=redis&logoColor=white)
![Celery](https://img.shields.io/badge/Celery-37814A?logo=celery&logoColor=white)
![Channels](https://img.shields.io/badge/WebSocket-Channels-092E20)

</div>

---

## ✨ O que é

Matrici@mente apoia o **matriciamento**: a APS abre um caso para discutir com um
serviço especializado (CAPS, ambulatório, hospital), que acompanha, agenda
reuniões e devolve o cuidado. Esta API cobre casos, discussão, chat em tempo
real, agendamento, relatórios gerenciais e territórios/áreas de cobertura.

## 🧩 Funcionalidades

- **Casos de matriciamento** com máquina de estados auditada (aberto → em
  discussão → reunião/complemento → encerrado/recusado)
- **Chat em tempo real** por caso (WebSocket via Channels)
- **Agendamento** de reuniões com disponibilidade semanal, sugestão de horário
  e lembretes (Celery)
- **Priorização** (escore de risco + SLA) e painel de pendências
- **Anexos** por caso e **resumo automático** (determinístico)
- **Unidades, territórios e áreas de cobertura** (mapas por USF)
- **Relatórios** gerenciais (resumo, produtividade, série temporal, geográfico,
  heatmap de carga) e exportação CSV/XLSX
- **Autenticação JWT** com perfis (APS, Especializado, Gestor, Admin)

## 🛠️ Stack

Python 3.12 · Django 6 + Django REST Framework · PostgreSQL 16 · Redis ·
Celery (+ beat) · Django Channels (ASGI/daphne) · SimpleJWT · WhiteNoise

## 🚀 Configuração local

Com **Docker** (recomendado — sobe Postgres, Redis e a API):

```bash
docker compose up db redis backend
# API em http://localhost:8000  ·  admin em /admin
```

Sem Docker:

```bash
pip install -r requirements-dev.txt

# .env baseado nas variáveis abaixo
SECRET_KEY=troque-isto
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
DB_NAME=petdb
DB_USER=petuser
DB_PASSWORD=petpass
DB_HOST=localhost
DB_PORT=5432

python manage.py migrate
python manage.py runserver
```

## ⏰ Tarefas assíncronas (Celery + Redis)

Lembretes de reunião (24h e 1h antes) rodam via **Celery** com **Redis** como
broker. O `docker-compose` já sobe **worker** e **beat**:

```bash
docker compose up celery-worker celery-beat
```

Fora do Docker (Redis no ar): `celery -A core worker -l info` e
`celery -A core beat -l info`. Em testes, `CELERY_TASK_ALWAYS_EAGER=True`
executa as tarefas de forma síncrona.

## 🤝 Qualidade de código

`pre-commit` garante formatação (**Black**) e lint (**Flake8**) antes do commit:

```bash
pip install pre-commit
pre-commit install
```

### CI

Roda em push e PR para `main` e `develop`:

| Job | Ferramenta |
|-----|-----------|
| Formatação | `black --check` |
| Lint | `flake8` |
| Migrations | `manage.py migrate` |
| Testes | `manage.py test` (Postgres service) |

## ☁️ Deploy

Instruções de produção (Render + Vercel, com WebSocket, Redis e disco) em
[DEPLOY.md](DEPLOY.md).

## 📦 Repositórios

| Parte | Repositório |
|-------|-------------|
| Backend (este) | [`PET-S-D/pet-back`](https://github.com/PET-S-D/pet-back) |
| Frontend | [`PET-S-D/pet-front`](https://github.com/PET-S-D/pet-front) |

## 📄 Licença

Distribuído sob a licença **MIT** — veja [LICENSE](LICENSE).

Reporte vulnerabilidades conforme [SECURITY.md](SECURITY.md). Esta é uma
plataforma de saúde: **nunca** inclua dados reais de pacientes ou segredos no
repositório.
