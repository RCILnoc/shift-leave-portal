from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

_DEV_FALLBACK_SECRET = "django-insecure-local-dev-only-change-in-production-env"


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None or not str(value).strip():
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def resolve_secret_key(env: Mapping[str, str], debug: bool) -> str:
    """Require a strong random DJANGO_SECRET_KEY when DEBUG=False."""
    raw = (env.get("DJANGO_SECRET_KEY") or "").strip()
    if debug:
        return raw or _DEV_FALLBACK_SECRET

    if (
        not raw
        or len(raw) < 50
        or raw.startswith("django-insecure-")
        or raw.startswith("replace-with-")
    ):
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY must be set to a strong random string (>= 50 chars) "
            "when DJANGO_DEBUG=False."
        )
    return raw


def build_database_config(env: Mapping[str, str], base_dir: Path) -> dict:
    """Build SQLite (default) or Oracle Autonomous DB config from environment."""
    engine = (env.get("DB_ENGINE") or "sqlite").strip().lower()

    if engine == "oracle":
        user = (env.get("ORACLE_USER") or "").strip()
        password = (env.get("ORACLE_PASSWORD") or "").strip()
        dsn = (env.get("ORACLE_DSN") or "").strip()
        if not (user and password and dsn):
            raise ImproperlyConfigured(
                "ORACLE_USER, ORACLE_PASSWORD, and ORACLE_DSN are required when DB_ENGINE=oracle."
            )
        options: dict[str, str] = {}
        for env_key, opt_key in (
            ("ORACLE_CONFIG_DIR", "config_dir"),
            ("ORACLE_WALLET_LOCATION", "wallet_location"),
            ("ORACLE_WALLET_PASSWORD", "wallet_password"),
        ):
            val = (env.get(env_key) or "").strip()
            if val:
                options[opt_key] = val
        return {
            "ENGINE": "django.db.backends.oracle",
            "NAME": dsn,
            "USER": user,
            "PASSWORD": password,
            "CONN_MAX_AGE": int(env.get("DB_CONN_MAX_AGE", "60")),
            "CONN_HEALTH_CHECKS": True,
            "OPTIONS": options,
        }

    custom_path = (env.get("SQLITE_DB_PATH") or "").strip()
    db_path = Path(custom_path) if custom_path else base_dir / "db.sqlite3"
    return {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": db_path,
        "OPTIONS": {
            "timeout": 20,
        },
    }


DEBUG = _as_bool(os.environ.get("DJANGO_DEBUG"), default=True)
SECRET_KEY = resolve_secret_key(os.environ, debug=DEBUG)

ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if host.strip()
]

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",")
    if origin.strip()
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "accounts",
    "portal",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "portal.context_processors.portal_nav_badges",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": build_database_config(os.environ, BASE_DIR),
}

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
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

LANGUAGE_CODE = "en-us"
TIME_ZONE = os.environ.get("DJANGO_TIME_ZONE", "Asia/Kolkata").strip() or "Asia/Kolkata"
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
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "/login/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/login/"

MAX_HOLIDAY_PDF_MB = int(os.environ.get("MAX_HOLIDAY_PDF_MB", "10"))

# Security & Session Hardening
USE_HTTPS = _as_bool(os.environ.get("DJANGO_USE_HTTPS"), default=not DEBUG)
BEHIND_PROXY = _as_bool(os.environ.get("DJANGO_BEHIND_PROXY"), default=False)

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = int(os.environ.get("DJANGO_SESSION_COOKIE_AGE", "43200"))

SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "same-origin"

SECURE_SSL_REDIRECT = USE_HTTPS
SESSION_COOKIE_SECURE = USE_HTTPS
CSRF_COOKIE_SECURE = USE_HTTPS
SECURE_HSTS_SECONDS = int(
    os.environ.get("DJANGO_SECURE_HSTS_SECONDS", "31536000" if USE_HTTPS else "0")
)
SECURE_HSTS_INCLUDE_SUBDOMAINS = USE_HTTPS
SECURE_HSTS_PRELOAD = USE_HTTPS

if BEHIND_PROXY:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Login Brute-Force Protection
LOGIN_MAX_ATTEMPTS = int(os.environ.get("DJANGO_LOGIN_MAX_ATTEMPTS", "10"))
LOGIN_LOCKOUT_SECONDS = int(os.environ.get("DJANGO_LOGIN_LOCKOUT_SECONDS", "900"))

# Production Rotating File + Console Logging
LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {
            "format": "[{asctime}] {levelname} {name}: {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "standard",
        },
        "file": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": str(LOG_DIR / "portal.log"),
            "maxBytes": 5 * 1024 * 1024,
            "backupCount": 5,
            "encoding": "utf-8",
            "formatter": "standard",
        },
    },
    "loggers": {
        "django.request": {
            "handlers": ["console", "file"],
            "level": "WARNING",
            "propagate": False,
        },
        "django.security": {
            "handlers": ["console", "file"],
            "level": "WARNING",
            "propagate": False,
        },
        "portal": {
            "handlers": ["console", "file"],
            "level": "INFO",
            "propagate": False,
        },
    },
}
