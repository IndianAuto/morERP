"""Celery application for the MoR ERP project.

Broker/result backend and the beat schedule are configured via ``CELERY_*``
settings (see config/settings.py). Tasks are auto-discovered from each app's
``tasks.py``.
"""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("mor_erp")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
