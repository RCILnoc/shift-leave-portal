"""Test settings using in-memory SQLite for local automated tests without live Oracle credentials."""

from .settings import *  # noqa: F401, F403

SECRET_KEY = "django-insecure-test-only-key"
DEBUG = False
ALLOWED_HOSTS = ["testserver", "localhost", "127.0.0.1"]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}
