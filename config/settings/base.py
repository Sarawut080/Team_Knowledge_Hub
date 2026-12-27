"""Base Django 5.2 settings for Team Knowledge Hub."""
from __future__ import annotations

import os
from pathlib import Path

import dj_database_url
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env")


def env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: list[str] | None = None) -> list[str]:
    raw = os.getenv(name, "")
    items = [item.strip() for item in raw.split(",") if item.strip()]
    return items or (default or [])


SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-insecure-fallback-key")
DEBUG = env_bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", ["127.0.0.1", "localhost"])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "channels",
    "rest_framework",
    "corsheaders",
    "apps.core",
    "apps.chat",
    "apps.knowledge",
    "apps.connectors",
    "apps.linebot",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "config.middleware.TeamPasscodeMiddleware",
    "config.middleware.ApiKeyOrSessionMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.core.context_processors.hub_context",
            ],
        },
    },
]

DATABASES = {
    "default": dj_database_url.config(
        default=os.getenv(
            "DATABASE_URL",
            "postgres://postgres:postgres@127.0.0.1:5433/team_hub",
        ),
        conn_max_age=60,
        conn_health_checks=True,
    )
}

USE_PGVECTOR = env_bool("USE_PGVECTOR", default=False)

CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels.layers.InMemoryChannelLayer",
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "th"
TIME_ZONE = "Asia/Bangkok"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

MEDIA_ROOT = Path(os.getenv("MEDIA_ROOT", r"D:\team-hub-files"))
MEDIA_URL = "/media/"
MAX_UPLOAD_FILE_BYTES = int(os.getenv("MAX_UPLOAD_FILE_BYTES", str(100 * 1024 * 1024)))
DATA_UPLOAD_MAX_MEMORY_SIZE = MAX_UPLOAD_FILE_BYTES
FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024  # Spool files > 10 MB to temp disk

PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
BACKEND_API_KEY = os.getenv("BACKEND_API_KEY", "")
TEAM_PASSCODE = os.getenv("TEAM_PASSCODE", "").strip()

# Cloudflare Tunnel & Django 5.2 CSRF safety
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_REFERRER_POLICY = "same-origin"
CSRF_TRUSTED_ORIGINS = env_list(
    "CSRF_TRUSTED_ORIGINS",
    ["http://127.0.0.1:8000", "http://localhost:8000"],
)
CORS_ALLOWED_ORIGINS = env_list(
    "CORS_ALLOWED_ORIGINS",
    ["http://127.0.0.1:8000", "http://localhost:8000"],
)
CORS_ALLOW_HEADERS = [
    "accept",
    "authorization",
    "content-type",
    "origin",
    "x-api-key",
    "x-csrftoken",
    "x-requested-with",
]

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.AllowAny",
    ],
}

# Pluggable AI Gateway (3 independent OpenAI-compatible slots)
AI_GATEWAY = {
    "CHAT_PRIMARY_BASE_URL": os.getenv("CHAT_LLM_PRIMARY_BASE_URL", "").strip(),
    "CHAT_PRIMARY_API_KEY": os.getenv("CHAT_LLM_PRIMARY_API_KEY", "local-no-key").strip(),
    "CHAT_PRIMARY_MODEL": os.getenv("CHAT_LLM_PRIMARY_MODEL", "Qwen3.6-35B").strip(),
    "CHAT_FALLBACK_BASE_URL": os.getenv(
        "CHAT_LLM_FALLBACK_BASE_URL",
        "https://generativelanguage.googleapis.com/v1beta/openai/",
    ).strip(),
    "CHAT_FALLBACK_API_KEY": os.getenv("CHAT_LLM_FALLBACK_API_KEY", "").strip(),
    "CHAT_FALLBACK_MODEL": os.getenv("CHAT_LLM_FALLBACK_MODEL", "gemini-2.5-flash").strip(),
    "DIGEST_BASE_URL": os.getenv(
        "DIGEST_LLM_BASE_URL",
        "https://generativelanguage.googleapis.com/v1beta/openai/",
    ).strip(),
    "DIGEST_API_KEY": os.getenv("DIGEST_LLM_API_KEY", "").strip(),
    "DIGEST_MODEL": os.getenv("DIGEST_LLM_MODEL", "gemini-2.5-flash").strip(),
    "EMBEDDING_BASE_URL": os.getenv(
        "EMBEDDING_BASE_URL",
        "https://generativelanguage.googleapis.com/v1beta/openai/",
    ).strip(),
    "EMBEDDING_API_KEY": os.getenv("EMBEDDING_API_KEY", "").strip(),
    "EMBEDDING_MODEL": os.getenv("EMBEDDING_MODEL", "gemini-embedding-001").strip(),
    "EMBEDDING_DIMENSIONS": int(os.getenv("EMBEDDING_DIMENSIONS", "1024")),
    "LOCAL_CONNECT_TIMEOUT": float(os.getenv("LOCAL_AI_CONNECT_TIMEOUT", "3.0")),
    "CHAT_PRIMARY_DISABLE_THINKING": env_bool("CHAT_LLM_PRIMARY_DISABLE_THINKING", default=True),
    "CHAT_MAX_TOKENS": int(os.getenv("CHAT_LLM_MAX_TOKENS", "512")),
}

# External Connectors & LINE OA
CONNECTORS = {
    "CLICKUP_API_TOKEN": os.getenv("CLICKUP_API_TOKEN", "").strip(),
    "CLICKUP_TEAM_ID": os.getenv("CLICKUP_TEAM_ID", "").strip(),
    "GDRIVE_SERVICE_ACCOUNT_JSON": os.getenv("GDRIVE_SERVICE_ACCOUNT_JSON", "").strip(),
    "GDRIVE_SERVICE_ACCOUNT_EMAIL": os.getenv("GDRIVE_SERVICE_ACCOUNT_EMAIL", "").strip(),
    "GDRIVE_LOCAL_ROOT": os.getenv("GDRIVE_LOCAL_ROOT", "").strip(),
    "GDRIVE_LOCAL_DIRS": env_list("GDRIVE_LOCAL_DIRS", []),
    "GDRIVE_EXCLUDE_DIRS": env_list(
        "GDRIVE_EXCLUDE_DIRS",
        ["VDO", "wallpaper_engine", ".git", "node_modules", ".venv", "__pycache__"],
    ),
    "GDRIVE_MAX_EXTRACT_MB": int(os.getenv("GDRIVE_MAX_EXTRACT_MB", "25")),
    "DISCORD_BOT_TOKEN": os.getenv("DISCORD_BOT_TOKEN", "").strip(),
    "DISCORD_CHANNEL_IDS": env_list("DISCORD_CHANNEL_IDS", []),
}

LINE_CHANNEL_SECRET = os.getenv("LINE_CHANNEL_SECRET", "").strip()
LINE_CHANNEL_ACCESS_TOKEN = os.getenv("LINE_CHANNEL_ACCESS_TOKEN", "").strip()
LINE_BRIEFING_TARGET_ID = os.getenv("LINE_BRIEFING_TARGET_ID", "").strip()

ASYNC_FILE_INDEXING = env_bool("ASYNC_FILE_INDEXING", default=True)
