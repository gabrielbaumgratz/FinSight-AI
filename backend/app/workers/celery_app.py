"""Aplicação Celery. Broker Redis em produção; modo eager em testes."""

from celery import Celery

from app.core.config import get_settings

settings = get_settings()
celery_app = Celery("finsight", broker=settings.celery_broker_url, include=["app.workers.tasks"])
celery_app.conf.update(
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_always_eager=settings.celery_task_always_eager,
    task_eager_propagates=False,
    task_ignore_result=True,
    task_time_limit=60 * 30,
    task_soft_time_limit=60 * 25,
    broker_connection_retry_on_startup=True,
)

# Dev local sem Redis: broker em pastas do sistema de arquivos (um worker, sem resultados).
if settings.celery_broker_url.startswith("filesystem://"):
    queue_dir = settings.storage_dir.resolve() / "celery-queue"
    for sub in ("out", "processed"):
        (queue_dir / sub).mkdir(parents=True, exist_ok=True)
    celery_app.conf.broker_transport_options = {
        "data_folder_in": str(queue_dir / "out"),
        "data_folder_out": str(queue_dir / "out"),
        "processed_folder": str(queue_dir / "processed"),
        "store_processed": False,
    }
