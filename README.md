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