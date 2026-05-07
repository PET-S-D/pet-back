<<<<<<< HEAD
# 🐾 Pet Backend - Docker Setup

Passo a passo para rodar o projeto com Docker Compose.

---

## ✨ Pré-requisitos

- **Docker** instalado (v20.0+)
- **Docker Compose** instalado (v1.29+)

Verificar:
```bash
docker --version
docker-compose --version
```

---

## 🚀 Guia de Subida (5 Minutos)

### **Passo 1: Copie o arquivo `.env.example` para `.env`**

```bash
# Windows (PowerShell)
Copy-Item .env.example .env

# Linux/macOS
cp .env.example .env
```

As variáveis de ambiente já estão configuradas com valores padrão.

### **Passo 2: Inicie os containers**

```bash
docker-compose up -d
```

O que acontece:
- ✅ Constrói a imagem do backend
- ✅ Inicia o PostgreSQL (pet-db)
- ✅ Inicia o Django (pet-backend)

### **Passo 3: Aguarde o PostgreSQL ficar pronto**

```bash
docker-compose ps
```

Aguarde até ver `(healthy)` no serviço `db`:

```
NAME      SERVICE    STATUS
pet-db    db         running (healthy)
pet-backend backend  running
```

### **Passo 4: Execute as migrações**

```bash
docker-compose exec backend python manage.py migrate
```

### **Passo 5: Crie um superuser (admin)**

```bash
docker-compose exec backend python manage.py createsuperuser
```

Siga os prompts:
```
Username: admin
Email: admin@example.com
Password: 
Password (again):
```

### **Passo 6: Acesse a aplicação**

- 🌐 **API**: http://localhost:8000
- 🔐 **Admin**: http://localhost:8000/admin

---

## 📋 Comandos Principais

### **Iniciar**
```bash
docker-compose up -d
```

### **Parar (mantém dados)**
```bash
docker-compose stop
```

### **Parar e remover containers**
```bash
docker-compose down
```

### **Ver logs em tempo real**
```bash
# Backend
docker-compose logs -f backend

# PostgreSQL
docker-compose logs -f db

# Todos
docker-compose logs -f
```

### **Executar comandos Django**
```bash
# Executar migrações
docker-compose exec backend python manage.py migrate

# Criar superuser
docker-compose exec backend python manage.py createsuperuser

# Shell Django
docker-compose exec backend python manage.py shell

# Fazer migrações (modelo novo)
docker-compose exec backend python manage.py makemigrations
```

### **Acessar o terminal do container**
```bash
# Backend
docker-compose exec backend bash

# PostgreSQL
docker-compose exec db bash
```

---

## 🔧 Troubleshooting

### **Erro: "db is not available"**

Aguarde o PostgreSQL ficar pronto (verificar status com `docker-compose ps`).

### **Erro: "Connection refused"**

```bash
# Ver logs do banco
docker-compose logs db

# Reiniciar
docker-compose restart
```

### **Porta 5432 ou 8000 já em uso**

Edite o `docker-compose.yml` e altere as portas:

```yaml
# De: "8000:8000"
# Para: "8001:8000"
```

### **Resetar tudo (deleta dados!)**

```bash
docker-compose down -v
docker-compose build --no-cache
docker-compose up -d
docker-compose exec backend python manage.py migrate
```

---

## 🔐 Variáveis de Ambiente

Ver arquivo `.env.example` para documentação completa.

**Principais:**
- `SECRET_KEY`: Chave secreta do Django
- `DEBUG`: `True` (dev) ou `False` (prod)
- `DB_NAME`: Nome do banco (`petdb`)
- `DB_USER`: Usuário PostgreSQL (`petuser`)
- `DB_PASSWORD`: Senha PostgreSQL (`petpass`)
- `DB_HOST`: Host (`db` para Docker)

---

## 📁 Arquivos Importantes

- `.env` → Variáveis de ambiente (local, não commitar)
- `.env.example` → Template com documentação
- `docker-compose.yml` → Configuração dos containers
- `Dockerfile` → Imagem do backend
- `requirements.txt` → Dependências Python

---

**Last Updated:** 2026-05-01

=======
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
>>>>>>> f3ab51c7bdb6e8c07be0843f7ab3554aca96eb62
