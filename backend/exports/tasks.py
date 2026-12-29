from datetime import timedelta
import logging

from celery import shared_task
from django.core.files.base import ContentFile
from django.utils import timezone

from ai_gateway.ledger import refund_export_quota
from .models import ExportJob
from .renderer import (
    build_export_manifest,
    render_export_pdf_bytes,
    resolve_permitted_export_assets,
)

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=2, default_retry_delay=15)
def render_pdf_task(self, export_job_id: str):
    """Celery task rendering a validated QuestionPaper or GeneratedNote to a deterministic PDF."""
    job = (
        ExportJob.objects.select_related("owner", "question_paper__subject", "generated_note__subject")
        .prefetch_related("question_paper__items")
        .filter(id=export_job_id)
        .first()
    )
    if not job:
        return {"status": "missing"}

    job.status = ExportJob.Status.RUNNING
    job.celery_task_id = getattr(self.request, "id", "") or job.celery_task_id
    job.save(update_fields=["status", "celery_task_id"])

    try:
        resolved_assets, warnings = resolve_permitted_export_assets(job)
        pdf_bytes = render_export_pdf_bytes(job, resolved_assets=resolved_assets)
        manifest = build_export_manifest(job, resolved_assets=resolved_assets, warnings=warnings)
        filename = f"{job.export_type}_{job.id}.pdf"
        job.file.save(filename, ContentFile(pdf_bytes), save=False)
        job.file_size = len(pdf_bytes)
        job.manifest_json = manifest
        job.status = ExportJob.Status.COMPLETED
        job.error_message = ""
        job.completed_at = timezone.now()
        job.expires_at = timezone.now() + timedelta(days=7)
        job.save()
        return {"status": "completed", "size": len(pdf_bytes)}
    except Exception as exc:
        logger.exception("Export job %s failed", export_job_id)
        refund_export_quota(job.owner, count=1)
        job.status = ExportJob.Status.FAILED
        job.error_message = str(exc)[:2000]
        job.completed_at = timezone.now()
        job.save(update_fields=["status", "error_message", "completed_at"])
        return {"status": "failed", "error": str(exc)}
