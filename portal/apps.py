from django.apps import AppConfig
from django.db.backends.signals import connection_created


def _enable_sqlite_pragmas(sender, connection, **kwargs):
    if connection.vendor != "sqlite":
        return
    db_name = str(connection.settings_dict.get("NAME", ""))
    if not db_name or db_name == ":memory:" or "memorydb" in db_name:
        return
    with connection.cursor() as cursor:
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA synchronous=NORMAL;")
        cursor.execute("PRAGMA foreign_keys=ON;")


class PortalConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "portal"

    def ready(self):
        connection_created.connect(_enable_sqlite_pragmas, dispatch_uid="portal_sqlite_pragmas")
