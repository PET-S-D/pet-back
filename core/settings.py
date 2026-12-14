"""
Django settings for core project.
"""

import sys
from pathlib import Path

from celery.schedules import crontab
from decouple import config, Csv

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent


# ===========================================================================
# SEGURANÇA
# ===========================================================================

SECRET_KEY = config("SECRET_KEY")

# Criptografia em repouso dos campos clínicos (LGPD). Chave Fernet dedicada
# (urlsafe-base64, 32 bytes). Vazia => derivada do SECRET_KEY (ver casos/fields).
# Em produção, defina uma chave própria e guarde-a em segredo, separada do BD.
FIELD_ENCRYPTION_KEY = config("FIELD_ENCRYPTION_KEY", default="")

DEBUG = config("DEBUG", default=False, cast=bool)

ALLOWED_HOSTS = config("ALLOWED_HOSTS", default="localhost,127.0.0.1", cast=Csv())


# ===========================================================================
# APLICAÇÕES
# ===========================================================================

INSTALLED_APPS = [
    # daphne deve vir antes de staticfiles para servir o ASGI no runserver.
    "daphne",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Terceiros
    "channels",
    "rest_framework",
    "rest_framework_simplejwt",
    "drf_spectacular",
    "corsheaders",
    # Internos
    "accounts",
    "casos",
    "notificacoes",
    "agendamento",
    "relatorios",
]

# django-debug-toolbar só em DEBUG e fora dos testes (perfil de queries — S10-04).
DEBUG_TOOLBAR = DEBUG and "test" not in sys.argv
if DEBUG_TOOLBAR:
    INSTALLED_APPS.append("debug_toolbar")

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    # WhiteNoise serve os estáticos (admin/DRF) em produção sem nginx.
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

if DEBUG_TOOLBAR:
    MIDDLEWARE.insert(0, "debug_toolbar.middleware.DebugToolbarMiddleware")
    INTERNAL_IPS = ["127.0.0.1"]

ROOT_URLCONF = "core.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "core.wsgi.application"
ASGI_APPLICATION = "core.asgi.application"


# ===========================================================================
# BANCO DE DADOS
# ===========================================================================

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": config("DB_NAME", default="petdb"),
        "USER": config("DB_USER", default="petuser"),
        "PASSWORD": config("DB_PASSWORD", default="petpass"),
        "HOST": config("DB_HOST", default="localhost"),
        "PORT": config("DB_PORT", default="5432"),
    }
}

# Em produção (Render e afins) o banco vem como uma única URL em DATABASE_URL.
# Quando presente, ela tem prioridade sobre os campos DB_* acima.
_DATABASE_URL = config("DATABASE_URL", default="")
if _DATABASE_URL:
    import dj_database_url

    DATABASES["default"] = dj_database_url.parse(
        _DATABASE_URL,
        conn_max_age=600,
        ssl_require=config("DB_SSL_REQUIRE", default=True, cast=bool),
    )


# ===========================================================================
# AUTENTICAÇÃO
# ===========================================================================

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",  # noqa: E501
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# ===========================================================================
# INTERNACIONALIZAÇÃO
# ===========================================================================

LANGUAGE_CODE = "pt-br"

TIME_ZONE = "America/Sao_Paulo"

USE_I18N = True

USE_TZ = True


# ===========================================================================
# ARQUIVOS ESTÁTICOS
# ===========================================================================

STATIC_URL = "static/"
# Destino do collectstatic em produção (servido pelo WhiteNoise).
STATIC_ROOT = BASE_DIR / "staticfiles"

# Mídia enviada pelos usuários (mapas de cobertura, anexos de caso).
# Em produção aponte MEDIA_ROOT para um disco persistente do host
# (ex.: /var/media no Render), senão os uploads somem a cada deploy.
MEDIA_URL = "media/"
MEDIA_ROOT = config("MEDIA_ROOT", default=str(BASE_DIR / "media"))
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# ===========================================================================
# DJANGO REST FRAMEWORK
# ===========================================================================

REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    # Rate limiting (S11-03): protege contra abuso/força-bruta. Os limites
    # usam o cache (Redis em produção, memória em teste).
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": config("THROTTLE_ANON", default="60/min"),
        "user": config("THROTTLE_USER", default="1000/hour"),
        # Escopo dedicado ao login (força-bruta de credenciais).
        "login": config("THROTTLE_LOGIN", default="10/min"),
    },
}

# Nos testes, desliga o rate limiting por padrão (as suítes disparam muitas
# requisições rápidas). Os testes de throttle reativam limites baixos via
# override_settings pontualmente.
if "test" in sys.argv:
    REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] = {
        "anon": None,
        "user": None,
        "login": None,
    }

SPECTACULAR_SETTINGS = {
    "TITLE": "Matrici@mente API",
    "DESCRIPTION": "API do sistema de matriciamento (autenticação, usuários, casos).",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "ENUM_NAME_OVERRIDES": {
        "EstadoEnum": "casos.models.Caso.Estado",
    },
}

from datetime import timedelta  # noqa: E402

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=60),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "AUTH_HEADER_TYPES": ("Bearer",),
}


# ===========================================================================
# CORS
# ===========================================================================

# Origens do frontend. Em produção defina CORS_ALLOWED_ORIGINS via ambiente
# (lista separada por vírgula), ex.: "https://app.exemplo.br".
CORS_ALLOWED_ORIGINS = config(
    "CORS_ALLOWED_ORIGINS",
    default="http://localhost:5173,http://127.0.0.1:5173",
    cast=Csv(),
)

# Origens confiáveis para CSRF (login do admin / POSTs por formulário atrás de
# HTTPS e domínio diferente). Em produção inclua a URL do frontend e do backend,
# ex.: "https://app.exemplo.br,https://api.exemplo.br".
CSRF_TRUSTED_ORIGINS = config(
    "CSRF_TRUSTED_ORIGINS",
    default="http://localhost:5173,http://127.0.0.1:5173",
    cast=Csv(),
)


# ===========================================================================
# CHANNELS / WEBSOCKET (S5-03)
# ===========================================================================

# Camada de canais em Redis (broadcast entre conexões/processos). Em teste,
# use o override para InMemoryChannelLayer (não exige Redis).
REDIS_URL = config("REDIS_URL", default="redis://localhost:6379/0")

# Em hosts com Redis muito limitado (ex.: Render free, que estoura "max number
# of clients"), rode cache e channels EM MEMÓRIA definindo USE_REDIS=False.
# Vale para uma única instância (cache por processo; chat dentro do processo) —
# suficiente para um piloto. Com múltiplas instâncias, use Redis (USE_REDIS=True).
USE_REDIS = config("USE_REDIS", default=True, cast=bool)

if USE_REDIS:
    CHANNEL_LAYERS = {
        "default": {
            "BACKEND": "channels_redis.core.RedisChannelLayer",
            "CONFIG": {"hosts": [REDIS_URL]},
        }
    }
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": REDIS_URL,
        }
    }
else:
    CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

if "test" in sys.argv:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}


# ===========================================================================
# CELERY / LEMBRETES (S6-06 / S6-07)
# ===========================================================================

# Em produção um único Redis atende broker, resultado, cache e channels; por
# isso o padrão do broker/resultado é o próprio REDIS_URL quando não há um
# valor específico (localhost usa bancos distintos no dev).
CELERY_BROKER_URL = config("CELERY_BROKER_URL", default=REDIS_URL)
CELERY_RESULT_BACKEND = config("CELERY_RESULT_BACKEND", default=REDIS_URL)
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = TIME_ZONE

# Em teste (e onde não há worker), roda as tarefas de forma síncrona.
CELERY_TASK_ALWAYS_EAGER = config("CELERY_TASK_ALWAYS_EAGER", default=False, cast=bool)

# Beat: verifica lembretes de reunião a cada 5 minutos.
CELERY_BEAT_SCHEDULE = {
    "verificar-lembretes-reuniao": {
        "task": "agendamento.tasks.verificar_lembretes",
        "schedule": 300.0,
    },
    # Expurgo LGPD: anonimiza casos encerrados além do prazo, 1x/dia (03:30).
    "anonimizar-casos-retencao": {
        "task": "casos.tasks.anonimizar_casos_periodico",
        "schedule": crontab(hour=3, minute=30),
    },
}


# ===========================================================================
# GOOGLE CALENDAR (S7)
# ===========================================================================

GOOGLE_CLIENT_ID = config("GOOGLE_CLIENT_ID", default="")
GOOGLE_CLIENT_SECRET = config("GOOGLE_CLIENT_SECRET", default="")
GOOGLE_OAUTH_REDIRECT_URI = config(
    "GOOGLE_OAUTH_REDIRECT_URI",
    default="http://localhost:5173/google/callback",
)
GOOGLE_CALENDAR_SCOPES = ["https://www.googleapis.com/auth/calendar.events"]

# A integração só é oferecida quando as credenciais estão configuradas;
# caso contrário, degrada graciosamente (reunião segue com link manual).
GOOGLE_CALENDAR_ENABLED = bool(GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET)


# ===========================================================================
# E-MAIL (S4-06)
# ===========================================================================

# Em desenvolvimento o backend padrão apenas imprime os e-mails no console.
# Em produção, configure SMTP via variáveis de ambiente.
EMAIL_BACKEND = config(
    "EMAIL_BACKEND",
    default="django.core.mail.backends.console.EmailBackend",
)
EMAIL_HOST = config("EMAIL_HOST", default="localhost")
EMAIL_PORT = config("EMAIL_PORT", default=25, cast=int)
EMAIL_HOST_USER = config("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = config("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = config("EMAIL_USE_TLS", default=False, cast=bool)

DEFAULT_FROM_EMAIL = config(
    "DEFAULT_FROM_EMAIL",
    default="nao-responder@matriciamente.local",
)


# ===========================================================================
# SEGURANÇA — HEADERS / COOKIES (S11-01)
# ===========================================================================

# Endurecimento aplicado apenas fora de DEBUG (produção). Em desenvolvimento
# não força HTTPS para não quebrar o fluxo local.
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "same-origin"

if not DEBUG:
    SECURE_SSL_REDIRECT = config("SECURE_SSL_REDIRECT", default=True, cast=bool)
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = config("SECURE_HSTS_SECONDS", default=31536000, cast=int)
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True


# ===========================================================================
# LGPD — RETENÇÃO DE DADOS (S11-02)
# ===========================================================================

# Prazo (em dias) para anonimizar casos encerrados. Após esse período, dados
# sensíveis do caso (prontuário, descrição, parecer) são substituídos, mantendo
# apenas os metadados necessários para estatísticas. Padrão: 5 anos.
RETENCAO_CASOS_DIAS = config("RETENCAO_CASOS_DIAS", default=1825, cast=int)


# ===========================================================================
# OBSERVABILIDADE — LOGS ESTRUTURADOS + SENTRY (S11-05)
# ===========================================================================

LOG_LEVEL = config("LOG_LEVEL", default="INFO")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": (
                "%(asctime)s %(levelname)s %(name)s "
                "%(module)s:%(lineno)d %(message)s"
            ),
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": LOG_LEVEL,
    },
    "loggers": {
        "django.request": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        },
    },
}

# Sentry (monitoramento de erros) só é inicializado quando SENTRY_DSN está
# definido — degrada graciosamente em dev/teste (mesma abordagem do Google).
SENTRY_DSN = config("SENTRY_DSN", default="")
if SENTRY_DSN and "test" not in sys.argv:
    try:
        import sentry_sdk
        from sentry_sdk.integrations.django import DjangoIntegration

        sentry_sdk.init(
            dsn=SENTRY_DSN,
            integrations=[DjangoIntegration()],
            traces_sample_rate=config(
                "SENTRY_TRACES_SAMPLE_RATE", default=0.1, cast=float
            ),
            send_default_pii=False,
            environment=config("SENTRY_ENVIRONMENT", default="production"),
        )
    except ImportError:
        # sentry-sdk não instalado — segue sem monitoramento externo.
        pass
