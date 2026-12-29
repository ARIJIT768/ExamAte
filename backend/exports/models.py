import uuid

from django.conf import settings
from django.db import models


def secure_export_upload_path(instance, filename: str) -> str:
    return f"private_exports/{instance.owner_id}/{instance.id}.pdf"


class ExportJob(models.Model):
    """Asynchronous deterministic PDF rendering job for study artifacts."""

    class ExportType(models.TextChoices):
        QUESTION_PAPER = "question_paper", "Mock Question Paper"
        ANSWER_KEY = "answer_key", "Answer Key & Rubric"
        REVISION_NOTES = "revision_notes", "Revision Notes"

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        RUNNING = "running", "Running"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="export_jobs",
    )
    export_type = models.CharField(max_length=32, choices=ExportType.choices, db_index=True)
    question_paper = models.ForeignKey(
        "generators.QuestionPaper",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="exports",
    )
    generated_note = models.ForeignKey(
        "generators.GeneratedNote",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="exports",
    )
    title = models.CharField(max_length=255)
    template_version = models.CharField(max_length=20, default="v2")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.QUEUED, db_index=True)
    file = models.FileField(upload_to=secure_export_upload_path, blank=True, null=True)
    file_size = models.BigIntegerField(default=0)
    download_count = models.PositiveIntegerField(default=0)
    celery_task_id = models.CharField(max_length=255, blank=True)
    error_message = models.TextField(blank=True)
    manifest_json = models.JSONField(default=dict, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Export({self.export_type}, {self.title}, {self.status})"
