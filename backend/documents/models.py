import uuid

from django.conf import settings
from django.db import models

from .fields import CompatibleSearchVectorField, CompatibleVectorField


def secure_document_upload_path(instance, filename: str) -> str:
    """Store uploaded PDFs under a non-predictable UUID path decoupled from user filenames."""
    return f"private_documents/{instance.owner_id}/{instance.stored_filename}"


class Document(models.Model):
    """Uploaded academic PDF document with strict ownership, rights attestation, and sharing controls."""

    class Visibility(models.TextChoices):
        PRIVATE = "private", "Private"
        SHARED = "shared", "Shared with specific students"
        GROUP = "group", "Academic Group Shared"

    class ProcessingStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"
        SCANNED_UNSUPPORTED = "scanned_unsupported", "Scanned PDF (OCR Required)"

    class ExtractionStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        TEXT_EXTRACTED = "text_extracted", "Text Extracted"
        INSUFFICIENT_TEXT = "insufficient_text", "Insufficient Text (Scanned)"
        EMPTY = "empty", "Empty Document"
        CORRUPTED = "corrupted", "Corrupted PDF"
        FAILED = "failed", "Extraction Failed"

    class Category(models.TextChoices):
        NOTES = "notes", "Class Notes"
        PYQ = "pyq", "Previous-Year Question Paper"
        UNIVERSITY_PAPER = "university_paper", "University Question Paper"
        SYLLABUS = "syllabus", "Syllabus PDF"
        REFERENCE = "reference", "Reference Book / Material"
        ASSIGNMENT = "assignment", "Assignment PDF"
        OTHER = "other", "Other"

    class MalwareScanStatus(models.TextChoices):
        CLEAN = "clean", "Clean"
        PENDING = "pending", "Pending"
        FLAGGED = "flagged", "Flagged"
        SKIPPED = "skipped", "Skipped"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="owned_documents",
    )
    original_filename = models.CharField(max_length=255)
    stored_filename = models.CharField(max_length=255, unique=True)
    file = models.FileField(upload_to=secure_document_upload_path)
    file_size = models.BigIntegerField()
    file_type = models.CharField(max_length=100, default="application/pdf")
    document_category = models.CharField(
        max_length=32,
        choices=Category.choices,
        default=Category.NOTES,
    )
    upload_timestamp = models.DateTimeField(auto_now_add=True, db_index=True)

    course = models.ForeignKey(
        "academics.Course",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="documents",
    )
    semester = models.ForeignKey(
        "academics.Semester",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="documents",
    )
    subject = models.ForeignKey(
        "academics.Subject",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="documents",
    )
    description = models.TextField(blank=True)

    processing_status = models.CharField(
        max_length=32,
        choices=ProcessingStatus.choices,
        default=ProcessingStatus.PENDING,
        db_index=True,
    )
    processing_progress = models.PositiveSmallIntegerField(default=0)
    extraction_status = models.CharField(
        max_length=32,
        choices=ExtractionStatus.choices,
        default=ExtractionStatus.PENDING,
    )
    page_count = models.PositiveIntegerField(default=0)
    chunk_count = models.PositiveIntegerField(default=0)
    processing_error = models.TextField(blank=True)
    ocr_applied = models.BooleanField(default=False)
    ocr_pages_processed = models.PositiveIntegerField(default=0)
    malware_scan_status = models.CharField(
        max_length=20,
        choices=MalwareScanStatus.choices,
        default=MalwareScanStatus.CLEAN,
    )
    rights_attested = models.BooleanField(default=True)
    rights_attested_at = models.DateTimeField(null=True, blank=True)
    content_sha256 = models.CharField(max_length=64, blank=True, db_index=True)
    source_url = models.URLField(blank=True)
    license_name = models.CharField(max_length=120, blank=True)
    allow_redistribution = models.BooleanField(default=False)
    trust_level = models.CharField(max_length=32, default="student_contribution")
    ingestion_stage = models.CharField(max_length=32, default="registered")
    last_completed_page = models.PositiveIntegerField(default=0)

    visibility = models.CharField(
        max_length=20,
        choices=Visibility.choices,
        default=Visibility.PRIVATE,
        db_index=True,
    )
    group_share_approved = models.BooleanField(
        default=False,
        help_text="Explicit confirmation required before academic group access is enabled.",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-upload_timestamp"]
        indexes = [
            models.Index(fields=["owner", "processing_status"]),
            models.Index(fields=["subject", "visibility"]),
            models.Index(fields=["course", "semester", "visibility"]),
        ]

    def __str__(self) -> str:
        return f"{self.original_filename} ({self.owner.email})"


class DocumentShare(models.Model):
    """Explicit per-student document sharing grant."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name="shares",
    )
    shared_with = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="received_shares",
    )
    shared_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="granted_shares",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("document", "shared_with")]
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["shared_with", "document"]),
        ]

    def __str__(self) -> str:
        return f"{self.document.original_filename} -> {self.shared_with.email}"


class DocumentChunk(models.Model):
    """Extracted and embedded text chunk belonging to a Document."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name="chunks",
    )
    subject = models.ForeignKey(
        "academics.Subject",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="document_chunks",
    )
    chunk_index = models.PositiveIntegerField()
    page_number = models.PositiveIntegerField(db_index=True)
    printed_page_label = models.CharField(max_length=32, blank=True)
    section_heading = models.CharField(max_length=255, blank=True)
    content = models.TextField()
    content_hash = models.CharField(max_length=64, blank=True, db_index=True)
    token_estimate = models.PositiveIntegerField(default=0)
    # Kept for backwards compatibility / SQLite dev; pgvector versioned vectors live in ChunkEmbedding.
    embedding = models.JSONField(default=list, blank=True)
    embedding_model = models.CharField(max_length=100, blank=True)
    search_vector = CompatibleSearchVectorField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("document", "chunk_index")]
        ordering = ["document", "chunk_index"]
        indexes = [
            models.Index(fields=["document", "page_number"]),
            models.Index(fields=["subject", "document"]),
        ]

    def __str__(self) -> str:
        return f"{self.document_id} [chunk {self.chunk_index}, p.{self.page_number}]"


class ChunkEmbedding(models.Model):
    """
    Model- and version-pinned vector embedding for a DocumentChunk.
    Prevents vector-space mixing when switching embedding providers or models.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    chunk = models.ForeignKey(
        DocumentChunk,
        on_delete=models.CASCADE,
        related_name="versioned_embeddings",
    )
    embedding_model = models.CharField(max_length=120, db_index=True)
    embedding_dim = models.PositiveIntegerField(default=768)
    embedding_version = models.CharField(max_length=32, default="v1", db_index=True)
    vector_json = models.JSONField(default=list, blank=True)
    vector = CompatibleVectorField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("chunk", "embedding_model", "embedding_version")]
        indexes = [
            models.Index(fields=["embedding_model", "embedding_version"]),
        ]

    def __str__(self) -> str:
        return f"Emb({self.chunk_id}, {self.embedding_model}@{self.embedding_version}, dim={self.embedding_dim})"


def secure_asset_upload_path(instance, filename: str) -> str:
    ext = (instance.image_format or "png").lstrip(".").lower()
    return f"private_assets/{instance.document_id}/{instance.id}.{ext}"


class ImageAsset(models.Model):
    """Original embedded image/diagram extracted from an approved PDF without AI redraw."""

    class AssetType(models.TextChoices):
        DIAGRAM = "diagram", "Diagram"
        CHART = "chart", "Chart / Graph"
        TABLE_IMAGE = "table_image", "Table Image"
        ILLUSTRATION = "illustration", "Illustration"
        UNKNOWN = "unknown", "Unknown"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name="image_assets",
    )
    page_number = models.PositiveIntegerField(db_index=True)
    printed_page_label = models.CharField(max_length=32, blank=True)
    image_file = models.FileField(upload_to=secure_asset_upload_path)
    checksum = models.CharField(max_length=64, db_index=True)
    width = models.PositiveIntegerField(default=0)
    height = models.PositiveIntegerField(default=0)
    image_format = models.CharField(max_length=16, default="png")
    nearby_heading = models.CharField(max_length=255, blank=True)
    caption = models.CharField(max_length=500, blank=True)
    ocr_text = models.TextField(blank=True)
    asset_type = models.CharField(
        max_length=24,
        choices=AssetType.choices,
        default=AssetType.DIAGRAM,
    )
    allow_redistribution = models.BooleanField(default=False)
    related_chunk_ids = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["document", "page_number"]
        indexes = [
            models.Index(fields=["document", "page_number"]),
            models.Index(fields=["checksum"]),
        ]

    def __str__(self) -> str:
        return f"ImageAsset({self.document_id}, p.{self.page_number}, {self.width}x{self.height})"


class ProcessingJob(models.Model):
    """Tracks asynchronous Celery PDF processing runs for observability and duplicate protection."""

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        RUNNING = "running", "Running"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name="processing_jobs",
    )
    celery_task_id = models.CharField(max_length=255, blank=True, db_index=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.QUEUED,
        db_index=True,
    )
    stage = models.CharField(max_length=32, default="queued")
    last_completed_page = models.PositiveIntegerField(default=0)
    progress = models.PositiveSmallIntegerField(default=0)
    attempt_count = models.PositiveSmallIntegerField(default=0)
    error_message = models.TextField(blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Job({self.document_id}, {self.status})"
