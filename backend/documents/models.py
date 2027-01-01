import uuid

from django.conf import settings
from django.db import models

from .fields import CompatibleSearchVectorField, CompatibleVectorField


def secure_document_upload_path(instance, filename: str) -> str:
    """Store uploaded PDFs under a non-predictable UUID path decoupled from user filenames."""
    owner_seg = str(instance.owner_id) if instance.owner_id else "system"
    return f"private_documents/{owner_seg}/{instance.stored_filename}"


class Document(models.Model):
    """Uploaded academic PDF document with strict ownership, rights attestation, and sharing controls."""

    class Visibility(models.TextChoices):
        PRIVATE = "private", "Private"
        SHARED = "shared", "Shared with specific students"
        GROUP = "group", "Academic Group Shared"
        PUBLIC_LICENSED = "public_licensed", "Public / Open-Licensed Corpus"

    class SourceType(models.TextChoices):
        UPLOAD = "upload", "Authenticated Upload"
        URL = "url", "Admin URL Import"
        LOCAL_BATCH = "local_batch", "Local Folder Batch"

    class RightsStatus(models.TextChoices):
        UNKNOWN = "unknown", "Unknown"
        REVIEW_REQUIRED = "review_required", "Review Required"
        APPROVED = "approved", "Approved"
        RESTRICTED = "restricted", "Restricted"
        REJECTED = "rejected", "Rejected"

    class ProcessingStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        QUEUED = "queued", "Queued"
        DOWNLOADING = "downloading", "Downloading"
        PROCESSING = "processing", "Processing"
        COMPLETED = "completed", "Completed"
        PARTIAL_SUCCESS = "partial_success", "Partial Success"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"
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
        null=True,
        blank=True,
    )
    title = models.CharField(max_length=255, blank=True)
    source_type = models.CharField(
        max_length=24,
        choices=SourceType.choices,
        default=SourceType.UPLOAD,
        db_index=True,
    )
    original_filename = models.CharField(max_length=255)
    stored_filename = models.CharField(max_length=255, unique=True)
    file = models.FileField(upload_to=secure_document_upload_path, max_length=500, null=True, blank=True)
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
    publisher_or_owner = models.CharField(max_length=255, blank=True)
    license_name = models.CharField(max_length=120, blank=True)
    license_url = models.URLField(blank=True)
    rights_status = models.CharField(
        max_length=24,
        choices=RightsStatus.choices,
        default=RightsStatus.REVIEW_REQUIRED,
        db_index=True,
    )
    retrieved_at = models.DateTimeField(null=True, blank=True)
    allow_redistribution = models.BooleanField(default=False)
    trust_level = models.CharField(max_length=32, default="student_contribution")
    ingestion_stage = models.CharField(max_length=32, default="registered")
    last_completed_page = models.PositiveIntegerField(default=0)
    current_version = models.PositiveIntegerField(default=1)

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
        owner_label = self.owner.email if self.owner_id else "system"
        return f"{self.original_filename} ({owner_label})"


class DocumentVersion(models.Model):
    """Immutable versioned artifact snapshot generated by Docling PDF conversion."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        COMPLETED = "completed", "Completed"
        PARTIAL_SUCCESS = "partial_success", "Partial Success"
        FAILED = "failed", "Failed"
        SKIPPED = "skipped", "Skipped"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name="versions",
    )
    version_number = models.PositiveIntegerField(default=1)
    source_sha256 = models.CharField(max_length=64, blank=True, db_index=True)
    docling_version = models.CharField(max_length=64, blank=True)
    pipeline_version = models.CharField(max_length=64, default="docling-2-v1", db_index=True)
    profile = models.CharField(max_length=32, default="balanced", db_index=True)
    status = models.CharField(
        max_length=24,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    source_file_retained = models.BooleanField(default=True)
    source_file_key = models.CharField(max_length=500, blank=True)
    json_artifact_key = models.CharField(max_length=500, blank=True)
    markdown_artifact_key = models.CharField(max_length=500, blank=True)
    chunks_artifact_key = models.CharField(max_length=500, blank=True)
    manifest_artifact_key = models.CharField(max_length=500, blank=True)
    page_count = models.PositiveIntegerField(default=0)
    extracted_char_count = models.PositiveIntegerField(default=0)
    table_count = models.PositiveIntegerField(default=0)
    picture_count = models.PositiveIntegerField(default=0)
    chunk_count = models.PositiveIntegerField(default=0)
    warnings = models.JSONField(default=list, blank=True)
    stats = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("document", "version_number")]
        ordering = ["-version_number", "-created_at"]
        indexes = [
            models.Index(fields=["source_sha256", "pipeline_version", "profile"]),
            models.Index(fields=["document", "status"]),
        ]

    def __str__(self) -> str:
        return f"Version({self.document_id} v{self.version_number}, {self.status})"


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
    document_version = models.ForeignKey(
        DocumentVersion,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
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
    page_start = models.PositiveIntegerField(default=1)
    page_end = models.PositiveIntegerField(default=1)
    pages = models.JSONField(default=list, blank=True)
    printed_page_label = models.CharField(max_length=32, blank=True)
    section_heading = models.CharField(max_length=255, blank=True)
    heading_path = models.JSONField(default=list, blank=True)
    content = models.TextField()
    contextualized_content = models.TextField(blank=True)
    content_hash = models.CharField(max_length=64, blank=True, db_index=True)
    chunk_type = models.CharField(max_length=48, default="paragraph")
    token_estimate = models.PositiveIntegerField(default=0)
    tokenizer_name = models.CharField(max_length=120, blank=True)
    linked_asset_ids = models.JSONField(default=list, blank=True)
    quality_warning = models.TextField(blank=True)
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
    if getattr(instance, "document_version_id", None):
        return f"documents/{instance.document_id}/versions/{instance.document_version_id}/images/{instance.id}.{ext}"
    return f"private_assets/{instance.document_id}/{instance.id}.{ext}"


class ImageAsset(models.Model):
    """Original embedded image/diagram extracted from an approved PDF without AI redraw."""

    class AssetType(models.TextChoices):
        DIAGRAM = "diagram", "Diagram"
        CHART = "chart", "Chart / Graph"
        TABLE_IMAGE = "table_image", "Table Image"
        ILLUSTRATION = "illustration", "Illustration"
        UNKNOWN = "unknown", "Unknown"

    class ExtractionMethod(models.TextChoices):
        EMBEDDED_IMAGE = "embedded_image", "Embedded Image"
        PAGE_REGION_CROP = "page_region_crop", "Page Region Crop"

    class ReviewStatus(models.TextChoices):
        PENDING_REVIEW = "pending_review", "Pending Review"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name="image_assets",
    )
    document_version = models.ForeignKey(
        DocumentVersion,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="image_assets",
    )
    asset_index = models.PositiveIntegerField(default=0)
    page_number = models.PositiveIntegerField(db_index=True)
    printed_page_label = models.CharField(max_length=32, blank=True)
    image_file = models.FileField(upload_to=secure_asset_upload_path, max_length=500)
    storage_key = models.CharField(max_length=500, blank=True)
    mime_type = models.CharField(max_length=64, default="image/png")
    file_size = models.PositiveIntegerField(default=0)
    checksum = models.CharField(max_length=64, db_index=True)
    width = models.PositiveIntegerField(default=0)
    height = models.PositiveIntegerField(default=0)
    image_format = models.CharField(max_length=16, default="png")
    bbox = models.JSONField(default=dict, blank=True)
    nearby_heading = models.CharField(max_length=255, blank=True)
    nearby_text = models.TextField(blank=True)
    caption = models.CharField(max_length=500, blank=True)
    ocr_text = models.TextField(blank=True)
    source_url = models.URLField(blank=True)
    license_name = models.CharField(max_length=120, blank=True)
    extraction_method = models.CharField(
        max_length=24,
        choices=ExtractionMethod.choices,
        default=ExtractionMethod.PAGE_REGION_CROP,
    )
    review_status = models.CharField(
        max_length=24,
        choices=ReviewStatus.choices,
        default=ReviewStatus.PENDING_REVIEW,
    )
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
        DOWNLOADING = "downloading", "Downloading"
        RUNNING = "running", "Running"
        COMPLETED = "completed", "Completed"
        PARTIAL_SUCCESS = "partial_success", "Partial Success"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name="processing_jobs",
    )
    document_version = models.ForeignKey(
        DocumentVersion,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="jobs",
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
    total_pages = models.PositiveIntegerField(default=0)
    progress = models.PositiveSmallIntegerField(default=0)
    attempt_count = models.PositiveSmallIntegerField(default=0)
    error_code = models.CharField(max_length=64, blank=True)
    error_message = models.TextField(blank=True)
    warnings = models.JSONField(default=list, blank=True)
    stats = models.JSONField(default=dict, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Job({self.document_id}, {self.status})"
