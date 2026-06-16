from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "business_listing_service",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Kolkata",
    enable_utc=True,
    task_routes={
        "app.workers.sync_tasks.*": {"queue": "sync"},
        "app.workers.reconcile_tasks.*": {"queue": "reconcile"},
    },
)

celery_app.conf.beat_schedule = {
    "weekly-reconciliation": {
        "task": "app.workers.reconcile_tasks.run_weekly_reconciliation",
        "schedule": 60 * 60 * 24 * 7,  # every 7 days; use crontab() in production
    },
}

celery_app.autodiscover_tasks(["app.workers"])
