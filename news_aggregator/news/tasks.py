from celery import shared_task

from .feeds import import_source


# Keep the registered task names used in the original beat schedule.
@shared_task
def parse_content_task():
    return import_source("ria")


@shared_task
def parse_content_bbc_task():
    return import_source("bbc")


@shared_task
def parse_lenta_task():
    return import_source("lenta")
