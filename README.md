# pet-back

[![Backend CI](https://github.com/PET-S-D/pet-back/actions/workflows/ci.yml/badge.svg)](https://github.com/PET-S-D/pet-back/actions/workflows/ci.yml)

Backend do projeto PET, desenvolvido com Django REST Framework e PostgreSQL.

## Stack

- Python 3.12
- Django 5 + Django REST Framework
- PostgreSQL 16
- SimpleJWT (autenticação)

## Configuração local

```bash
# Instalar dependências
pip install -r requirements-dev.txt

# Variáveis de ambiente — crie um .env baseado nas vars abaixo
SECRET_KEY=...
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
DB_NAME=petdb
DB_USER=petuser
DB_PASSWORD=petpass
DB_HOST=localhost
DB_PORT=5432

# Migrations e servidor
python manage.py migrate
python manage.py runserver
```

## CI

O pipeline roda automaticamente em push e PR para `main` e `develop`:

| Job | Ferramenta |
|-----|-----------|
| Formatação | `black --check` |
| Lint | `flake8` |
| Migrations | `manage.py migrate` |
| Testes | `manage.py test` (Postgres service) |

## 🛠️ Qualidade de Código (Pre-commit)

Este projeto utiliza o `pre-commit` para garantir que o código esteja formatado (Black) e dentro dos padrões (Flake8) antes de ser enviado para o repositório.

Para habilitar a verificação automática na sua máquina, ative seu ambiente virtual e rode:

```bash
pip install pre-commit
pre-commit install
## ⏰ Tarefas assíncronas (Celery + Redis)

Os lembretes de reunião (24h e 1h antes) rodam via **Celery**, usando o
**Redis** como broker. O `docker-compose` já sobe um **worker** e o **beat**
(agendador):

```bash
docker compose up celery-worker celery-beat
```

Para rodar localmente (fora do Docker), com o Redis no ar:

```bash
# worker
celery -A core worker -l info
# agendador (beat)
celery -A core beat -l info
```

Configuração via env: `CELERY_BROKER_URL` (padrão `redis://localhost:6379/1`).
Em testes, `CELERY_TASK_ALWAYS_EAGER=True` executa as tarefas de forma síncrona.
A tarefa periódica `agendamento.tasks.verificar_lembretes` roda a cada 5 minutos
(ver `CELERY_BEAT_SCHEDULE`).

## Licença

Distribuído sob a licença **MIT** — veja [LICENSE](LICENSE).

Para reportar vulnerabilidades, veja [SECURITY.md](SECURITY.md). Esta é uma
plataforma de saúde: nunca inclua dados reais de pacientes ou segredos no
repositório.
