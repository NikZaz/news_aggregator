from django.apps import AppConfig
from django.db.backends.signals import connection_created


def configure_sqlite(sender, connection, **kwargs):
    # SQLite's built-in LOWER only handles ASCII.
    if connection.vendor == "sqlite":
        connection.connection.create_function(
            "news_lower", 1, lambda s: (s or "").lower(), deterministic=True
        )


class NewsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "news"

    def ready(self):
        connection_created.connect(configure_sqlite, dispatch_uid="news.sqlite_lower")
