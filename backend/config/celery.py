import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("exammate")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.conf.task_default_queue = "celery"
app.conf.task_routes = {
    "documents.tasks.*": {"queue": "ingestion"},
    "generators.tasks.*": {"queue": "generation"},
    "exports.tasks.*": {"queue": "exports"},
}
app.autodiscover_tasks()
