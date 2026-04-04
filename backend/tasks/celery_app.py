"""Celery application with Redis broker and per-pillar task routing."""

from __future__ import annotations

from celery import Celery

from backend.core.config import settings

celery = Celery("steward")

celery.conf.update(
    broker_url=settings.CELERY_BROKER_URL,
    result_backend=settings.CELERY_RESULT_BACKEND,
    # Serialisation
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    # Timezone
    timezone="UTC",
    enable_utc=True,
    # Reliability
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    # Result expiry (24 hours)
    result_expires=86400,
    # Task routing — one queue per pillar + a default queue
    task_routes={
        "backend.tasks.crews.execute_crew": {"queue": "crews"},
        "backend.tasks.crews.execute_triage": {"queue": "pillar_1_triage"},
        "backend.tasks.crews.execute_maintenance": {"queue": "pillar_2_maintenance"},
        "backend.tasks.crews.execute_change_mgmt": {"queue": "pillar_3_change_mgmt"},
        "backend.tasks.crews.execute_release": {"queue": "pillar_4_release"},
        "backend.tasks.crews.execute_reporting": {"queue": "pillar_5_reporting"},
    },
    task_default_queue="default",
)

# Auto-discover tasks in backend/tasks/
celery.autodiscover_tasks(["backend.tasks"])
