"""
Celery Worker Configuration for Scraper Service
"""
from celery import Celery
import structlog

from core.config import settings

logger = structlog.get_logger()

# Initialize Celery app
celery_app = Celery(
    "scraper_worker",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["tasks.scrape_tasks"]  # Auto-discover tasks
)

# Celery configuration
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes max per task
    task_soft_time_limit=25 * 60,  # Soft limit at 25 minutes
    worker_prefetch_multiplier=1,  # Only fetch one task at a time
    worker_max_tasks_per_child=50,  # Restart worker after 50 tasks
)

logger.info("Celery worker configured", broker=settings.CELERY_BROKER_URL)
