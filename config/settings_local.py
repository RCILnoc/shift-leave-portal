"""Local preview settings using SQLite (db.sqlite3) before connecting Oracle Autonomous DB."""

from .settings import *  # noqa: F401, F403

DEBUG = True
SECRET_KEY = "django-insecure-local-preview-only-key"
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",  # noqa: F405
    }
}
