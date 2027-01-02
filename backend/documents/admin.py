from django.contrib import admin

from .models import (
    ChunkEmbedding,
    Document,
    DocumentChunk,
    DocumentShare,
    DocumentVersion,
    ImageAsset,
    ProcessingJob,
)


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = (
        "original_filename",
        "source_type",
        "owner",
        "subject",
        "visibility",
        "rights_status",
        "processing_status",
        "current_version",
        "page_count",
        "chunk_count",
        "upload_timestamp",
    )
    list_filter = ("processing_status", "extraction_status", "visibility", "rights_status", "source_type", "document_category", "ocr_applied")
    search_fields = ("original_filename", "title", "owner__email", "subject__name", "subject__code")
    readonly_fields = ("id", "stored_filename", "upload_timestamp", "updated_at")


@admin.register(DocumentVersion)
class DocumentVersionAdmin(admin.ModelAdmin):
    list_display = ("document", "version_number", "profile", "pipeline_version", "status", "page_count", "chunk_count", "picture_count", "created_at")
    list_filter = ("status", "profile", "pipeline_version")
    search_fields = ("document__original_filename", "source_sha256")


@admin.register(DocumentShare)
class DocumentShareAdmin(admin.ModelAdmin):
    list_display = ("document", "shared_with", "shared_by", "created_at")
    search_fields = ("document__original_filename", "shared_with__email", "shared_by__email")


@admin.register(DocumentChunk)
class DocumentChunkAdmin(admin.ModelAdmin):
    list_display = ("document", "document_version", "subject", "chunk_index", "page_number", "chunk_type", "token_estimate")
    list_filter = ("subject", "chunk_type")
    search_fields = ("document__original_filename", "content")


@admin.register(ChunkEmbedding)
class ChunkEmbeddingAdmin(admin.ModelAdmin):
    list_display = ("chunk", "embedding_model", "embedding_dim", "embedding_version", "created_at")
    list_filter = ("embedding_model", "embedding_version")


@admin.register(ImageAsset)
class ImageAssetAdmin(admin.ModelAdmin):
    list_display = ("document", "document_version", "page_number", "extraction_method", "review_status", "width", "height")
    list_filter = ("extraction_method", "review_status")


@admin.register(ProcessingJob)
class ProcessingJobAdmin(admin.ModelAdmin):
    list_display = ("document", "document_version", "status", "stage", "progress", "attempt_count", "created_at", "completed_at")
    list_filter = ("status", "stage")
