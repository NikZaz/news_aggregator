import os

from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "news_aggregator.settings")
app = Celery("news_aggregator")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
app.conf.beat_schedule = {
    name: {"task": f"news.tasks.{name}", "schedule": crontab(minute=minute)}
    for minute, name in [
        (0, "parse_content_task"),
        (5, "parse_content_bbc_task"),
        (10, "parse_lenta_task"),
    ]
}
