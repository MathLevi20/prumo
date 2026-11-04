"""
Configurações do Prumo — Plataforma de Gestão de Empreendimentos (Repasse CCA).

Todos os valores sensíveis vêm de variáveis de ambiente (arquivo .env na pasta backend).
"""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def env_bool(nome: str, padrao: bool = False) -> bool:
    return os.getenv(nome, str(padrao)).strip().lower() in {"1", "true", "sim", "yes", "on"}


def env_list(nome: str, padrao: str = "") -> list[str]:
    return [item.strip() for item in os.getenv(nome, padrao).split(",") if item.strip()]


SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-inseguro-troque-em-producao")
DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS", "http://127.0.0.1:4200,http://localhost:4200")

if not DEBUG and SECRET_KEY.startswith("dev-"):
    raise RuntimeError("Defina DJANGO_SECRET_KEY antes de executar com DEBUG desligado.")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "django_filters",
    "drf_spectacular",
    "drf_spectacular_sidecar",
    "contas",
    "nucleo",
    "incorporacao",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "contas.middleware.CabecalhosSegurancaMiddleware",
    "contas.middleware.RegistroAcessoMiddleware",
]

ROOT_URLCONF = "config.urls"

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

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("POSTGRES_DB", "prumo"),
        "USER": os.getenv("POSTGRES_USER", "prumo"),
        "PASSWORD": os.getenv("POSTGRES_PASSWORD", "prumo_dev_senha"),
        "HOST": os.getenv("POSTGRES_HOST", "127.0.0.1"),
        "PORT": os.getenv("POSTGRES_PORT", "5434"),
        "CONN_MAX_AGE": 60,
        "OPTIONS": {"connect_timeout": 5},
    }
}

AUTH_USER_MODEL = "contas.Usuario"

# Senhas: mínimo de 12 caracteres, sem senhas comuns, numéricas ou parecidas com nome/e-mail (cap. 12.1)
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
        "OPTIONS": {"user_attributes": ("email", "nome")},
    },
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Força bruta: bloqueio após 5 falhas em 15 minutos por conta, e limite por IP
LOGIN_MAX_FALHAS_CONTA = 5
LOGIN_MAX_FALHAS_IP = 20
LOGIN_JANELA_MINUTOS = 15

# Sessões de 8 horas, encerradas ao fechar o navegador
SESSION_COOKIE_AGE = 8 * 60 * 60
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_NAME = "prumo_sessao"
CSRF_COOKIE_NAME = "prumo_csrf"
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = env_bool("DJANGO_COOKIES_SEGUROS", not DEBUG)
CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE

# Cabeçalhos de segurança
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
if not DEBUG:
    SECURE_HSTS_SECONDS = 31536000
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Fortaleza"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# Arquivos privados ficam fora da pasta do código e de pastas sincronizadas (cap. 8.1 e RNF-09)
DADOS_DIR = Path(os.getenv("PRUMO_DADOS_DIR", Path.home() / ".prumo" / "dados")).expanduser()
MEDIA_ROOT = DADOS_DIR / "arquivos"
MEDIA_URL = None  # nunca servidos diretamente: download apenas por endpoint autorizado
BACKUP_DIR = DADOS_DIR / "backups"

ARQUIVO_TAMANHO_MAXIMO_MB = int(os.getenv("PRUMO_ARQUIVO_MAX_MB", "25"))
ARQUIVO_EXTENSOES_PERMITIDAS = {
    "pdf", "png", "jpg", "jpeg", "webp", "xlsx", "xls", "csv", "docx", "doc", "odt", "ods", "txt", "dwg", "ifc",
}
DATA_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["contas.permissoes.UsuarioAtivoComSenhaDefinitiva"],
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"]
    + (["rest_framework.renderers.BrowsableAPIRenderer"] if DEBUG else []),
    "DEFAULT_PAGINATION_CLASS": None,
    "DATE_INPUT_FORMATS": ["iso-8601", "%d/%m/%Y"],
    "EXCEPTION_HANDLER": "nucleo.excecoes.tratar_excecao",
    "DEFAULT_THROTTLE_RATES": {"login": "30/min"},
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Prumo — API de integração",
    "DESCRIPTION": (
        "Plataforma integradora de licenciamento e regularização de empreendimentos habitacionais (Hub de Moradia B2G). "
        "Integrações autenticam com `Authorization: Bearer prumo_<prefixo>_<segredo>`; cada chave tem escopos. "
        "Arquivos nunca são expostos, apenas metadados e hashes SHA-256."
    ),
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SWAGGER_UI_DIST": "SIDECAR",
    "SWAGGER_UI_FAVICON_HREF": "SIDECAR",
    "REDOC_DIST": "SIDECAR",
    "SCHEMA_PATH_PREFIX": "/api/",
    "COMPONENT_SPLIT_REQUEST": True,
    "DISABLE_ERRORS_AND_WARNINGS": True,
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "WARNING"},
}
