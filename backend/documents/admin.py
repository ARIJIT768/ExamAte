from django.contrib import admin

from .models import ChunkEmbedding, Document, DocumentChunk, DocumentShare, ProcessingJob


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = (
        "original_filename",
        "owner",
        "subject",
        "visibility",
        "processing_status",
        "ocr_applied",
        "malware_scan_status",
        "page_count",
        "chunk_count",
        "upload_timestamp",
    )
    list_filter = ("processing_status", "extraction_status", "visibility", "document_category", "ocr_applied")
    search_fields = ("original_filename", "owner__email", "subject__name", "subject__code")
    readonly_fields = ("id", "stored_filename", "upload_timestamp", "updated_at")


@admin.register(DocumentShare)
class DocumentShareAdmin(admin.ModelAdmin):
    list_display = ("document", "shared_with", "shared_by", "created_at")
    search_fields = ("document__original_filename", "shared_with__email", "shared_by__email")


@admin.register(DocumentChunk)
class DocumentChunkAdmin(admin.ModelAdmin):
    list_display = ("document", "subject", "chunk_index", "page_number", "token_estimate")
    list_filter = ("subject",)
    search_fields = ("document__original_filename", "content")


@admin.register(ChunkEmbedding)
class ChunkEmbeddingAdmin(admin.ModelAdmin):
    list_display = ("chunk", "embedding_model", "embedding_dim", "embedding_version", "created_at")
    list_filter = ("embedding_model", "embedding_version")


@admin.register(ProcessingJob)
class ProcessingJobAdmin(admin.ModelAdmin):
    list_display = ("document", "status", "progress", "attempt_count", "created_at", "completed_at")
    list_filter = ("status",)
