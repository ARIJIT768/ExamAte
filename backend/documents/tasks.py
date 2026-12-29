import logging

from celery import shared_task
from django.conf import settings
from django.core.files.base import ContentFile
from django.db import connection, transaction
from django.utils import timezone

from ai_engine.client import GeminiConfigurationError, GeminiServiceError, generate_embeddings_batch
from .models import ChunkEmbedding, Document, DocumentChunk, ImageAsset, ProcessingJob
from .ocr import OCRExtractionError, extract_pdf_pages_with_ocr
from .services import (
    compute_sha256,
    extract_pdf_images,
    extract_pdf_pages,
    split_text_into_chunks,
)
from .storage import read_private_file_bytes, resolve_local_path_if_applicable

logger = logging.getLogger(__name__)


def _sync_postgres_search_vectors(document: Document) -> None:
    if connection.vendor != "postgresql":
        return
    try:
        from django.contrib.postgres.search import SearchVector

        DocumentChunk.objects.filter(document=document).update(
            search_vector=SearchVector("content", config="english")
        )
    except Exception as exc:
        logger.warning("Failed updating PostgreSQL tsvector for document %s: %s", document.id, exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=15)
def process_document_task(self, document_id: str, job_id: str | None = None, use_ocr: bool = False):
    """
    Asynchronously extract PDF text (with optional gated OCR), create page-aware chunks,
    generate versioned embeddings, and persist chunks + ChunkEmbedding rows.
    """
    try:
        document = Document.objects.select_related("subject", "owner").get(id=document_id)
    except Document.DoesNotExist:
        logger.warning("process_document_task skipped: document %s not found.", document_id)
        return {"status": "missing"}

    if document.processing_status == Document.ProcessingStatus.COMPLETED and not use_ocr:
        logger.info("Document %s already completed; skipping duplicate task.", document_id)
        return {"status": "already_completed"}

    task_id = getattr(self.request, "id", "") or ""
    job = ProcessingJob.objects.filter(id=job_id).first() if job_id else None

    if job is None:
        job = ProcessingJob.objects.create(
            document=document,
            celery_task_id=task_id,
            status=ProcessingJob.Status.RUNNING,
            started_at=timezone.now(),
        )
    else:
        job.celery_task_id = task_id or job.celery_task_id
        job.status = ProcessingJob.Status.RUNNING
        job.started_at = job.started_at or timezone.now()
        job.attempt_count += 1
        job.save(update_fields=["celery_task_id", "status", "started_at", "attempt_count"])

    document.processing_status = Document.ProcessingStatus.PROCESSING
    document.processing_progress = 10
    document.processing_error = ""
    document.ingestion_stage = "TEXT_EXTRACTION"
    document.save(
        update_fields=[
            "processing_status",
            "processing_progress",
            "processing_error",
            "ingestion_stage",
        ]
    )
    job.stage = "TEXT_EXTRACTION"
    job.save(update_fields=["stage"])

    # Whole-file SHA-256 deduplication: reuse chunks/embeddings when exact file already indexed for owner
    if document.content_sha256 and not use_ocr:
        existing_doc = (
            Document.objects.filter(
                owner=document.owner,
                content_sha256=document.content_sha256,
                processing_status=Document.ProcessingStatus.COMPLETED,
            )
            .exclude(id=document.id)
            .prefetch_related("chunks__versioned_embeddings", "image_assets")
            .first()
        )
        if existing_doc and existing_doc.chunks.exists():
            with transaction.atomic():
                DocumentChunk.objects.filter(document=document).delete()
                cloned_chunks = []
                old_to_new_id = {}
                for src_ch in existing_doc.chunks.order_by("chunk_index"):
                    cloned = DocumentChunk.objects.create(
                        document=document,
                        subject=document.subject,
                        chunk_index=src_ch.chunk_index,
                        page_number=src_ch.page_number,
                        printed_page_label=src_ch.printed_page_label,
                        section_heading=src_ch.section_heading,
                        content=src_ch.content,
                        content_hash=src_ch.content_hash or compute_sha256(src_ch.content),
                        token_estimate=src_ch.token_estimate,
                        embedding=src_ch.embedding,
                        embedding_model=src_ch.embedding_model,
                        metadata={**(src_ch.metadata or {}), "deduplicated_from": str(existing_doc.id)},
                    )
                    old_to_new_id[str(src_ch.id)] = str(cloned.id)
                    cloned_chunks.append((src_ch, cloned))

                emb_clones = []
                for src_ch, cloned in cloned_chunks:
                    for src_emb in src_ch.versioned_embeddings.all():
                        emb_clones.append(
                            ChunkEmbedding(
                                chunk=cloned,
                                embedding_model=src_emb.embedding_model,
                                embedding_dim=src_emb.embedding_dim,
                                embedding_version=src_emb.embedding_version,
                                vector_json=src_emb.vector_json,
                                vector=src_emb.vector,
                            )
                        )
                if emb_clones:
                    ChunkEmbedding.objects.bulk_create(emb_clones, batch_size=100)
                _sync_postgres_search_vectors(document)

                document.page_count = existing_doc.page_count
                document.chunk_count = len(cloned_chunks)
                document.extraction_status = existing_doc.extraction_status
                document.processing_status = Document.ProcessingStatus.COMPLETED
                document.processing_progress = 100
                document.ingestion_stage = "PUBLISHED"
                document.last_completed_page = existing_doc.page_count
                document.save(
                    update_fields=[
                        "page_count",
                        "chunk_count",
                        "extraction_status",
                        "processing_status",
                        "processing_progress",
                        "ingestion_stage",
                        "last_completed_page",
                    ]
                )
                job.status = ProcessingJob.Status.COMPLETED
                job.stage = "PUBLISHED"
                job.progress = 100
                job.last_completed_page = existing_doc.page_count
                job.completed_at = timezone.now()
                job.save(
                    update_fields=[
                        "status",
                        "stage",
                        "progress",
                        "last_completed_page",
                        "completed_at",
                    ]
                )
            logger.info(
                "Document %s deduplicated from %s (%d chunks, 0 embedding calls).",
                document_id,
                existing_doc.id,
                len(cloned_chunks),
            )
            return {"status": "completed", "chunks": len(cloned_chunks), "deduplicated": True}

    try:
        local_path = resolve_local_path_if_applicable(document.file)
        source = local_path if local_path is not None else read_private_file_bytes(document.file)
        if use_ocr:
            extraction = extract_pdf_pages_with_ocr(source)
        else:
            extraction = extract_pdf_pages(source)
    except OCRExtractionError as exc:
        logger.warning("OCR error for document %s: %s", document_id, exc)
        _refund_ocr_on_failure(document)
        return _mark_failed(document, job, Document.ExtractionStatus.FAILED, str(exc))
    except Exception as exc:
        logger.exception("Failed opening PDF for document %s", document_id)
        if use_ocr:
            _refund_ocr_on_failure(document)
        return _mark_failed(document, job, Document.ExtractionStatus.FAILED, str(exc))

    document.page_count = extraction.page_count

    if extraction.status == "corrupted":
        if use_ocr:
            _refund_ocr_on_failure(document)
        return _mark_failed(document, job, Document.ExtractionStatus.CORRUPTED, extraction.error)

    if extraction.status == "empty":
        if use_ocr:
            _refund_ocr_on_failure(document)
        return _mark_failed(document, job, Document.ExtractionStatus.EMPTY, extraction.error)

    if extraction.status == "insufficient_text":
        if use_ocr:
            _refund_ocr_on_failure(document)
        document.extraction_status = Document.ExtractionStatus.INSUFFICIENT_TEXT
        document.processing_status = Document.ProcessingStatus.SCANNED_UNSUPPORTED
        document.processing_progress = 100
        document.processing_error = extraction.error
        document.save(
            update_fields=[
                "page_count",
                "extraction_status",
                "processing_status",
                "processing_progress",
                "processing_error",
            ]
        )
        job.status = ProcessingJob.Status.FAILED
        job.progress = 100
        job.error_message = extraction.error
        job.completed_at = timezone.now()
        job.save(update_fields=["status", "progress", "error_message", "completed_at"])
        return {"status": "scanned_unsupported", "error": extraction.error}

    document.extraction_status = Document.ExtractionStatus.TEXT_EXTRACTED
    document.processing_progress = 40
    document.ingestion_stage = "IMAGE_EXTRACTION"
    document.last_completed_page = extraction.page_count
    if use_ocr:
        document.ocr_applied = True
        document.ocr_pages_processed = extraction.page_count
    document.save(
        update_fields=[
            "page_count",
            "extraction_status",
            "processing_progress",
            "ingestion_stage",
            "last_completed_page",
            "ocr_applied",
            "ocr_pages_processed",
        ]
    )
    job.progress = 40
    job.stage = "IMAGE_EXTRACTION"
    job.last_completed_page = extraction.page_count
    job.save(update_fields=["progress", "stage", "last_completed_page"])

    extracted_images = extract_pdf_images(source) if not use_ocr else []

    chunk_records = []
    seq = 0
    for page in extraction.pages:
        page_chunks = split_text_into_chunks(page.text)
        for text_piece in page_chunks:
            chunk_records.append(
                {
                    "chunk_index": seq,
                    "page_number": page.page_number,
                    "printed_page_label": getattr(page, "printed_page_label", "") or str(page.page_number),
                    "section_heading": getattr(page, "heading", "") or "",
                    "content": text_piece,
                    "content_hash": compute_sha256(text_piece),
                    "token_estimate": max(1, len(text_piece.split())),
                    "metadata": {
                        "document_id": str(document.id),
                        "original_filename": document.original_filename,
                        "document_category": document.document_category,
                        "subject_id": str(document.subject_id) if document.subject_id else None,
                        "subject_name": document.subject.name if document.subject else None,
                        "page_number": page.page_number,
                        "printed_page_label": getattr(page, "printed_page_label", "") or str(page.page_number),
                        "section_heading": getattr(page, "heading", "") or "",
                        "chunk_index": seq,
                        "ocr_applied": bool(use_ocr),
                    },
                }
            )
            seq += 1

    if not chunk_records:
        if use_ocr:
            _refund_ocr_on_failure(document)
        return _mark_failed(
            document,
            job,
            Document.ExtractionStatus.EMPTY,
            "No usable text chunks could be created from this PDF.",
        )

    document.processing_progress = 65
    document.ingestion_stage = "EMBEDDING"
    document.save(update_fields=["processing_progress", "ingestion_stage"])
    job.progress = 65
    job.stage = "EMBEDDING"
    job.save(update_fields=["progress", "stage"])

    active_embedding_model = getattr(
        settings,
        "EMBEDDING_MODEL_NAME",
        getattr(settings, "GEMINI_EMBEDDING_MODEL", "gemini-embedding-001"),
    )
    embedding_version = getattr(settings, "EMBEDDING_MODEL_VERSION", "v1")

    # Per-chunk content_hash reuse: avoid re-embedding unchanged chunks
    all_hashes = list({item["content_hash"] for item in chunk_records if item["content_hash"]})
    cached_vectors_by_hash: dict[str, list[float]] = {}
    if all_hashes:
        existing_embs = ChunkEmbedding.objects.filter(
            chunk__content_hash__in=all_hashes,
            embedding_model=active_embedding_model,
            embedding_version=embedding_version,
        ).select_related("chunk")
        for emb in existing_embs:
            if emb.chunk.content_hash and emb.vector_json:
                cached_vectors_by_hash[emb.chunk.content_hash] = emb.vector_json

    missing_indices = [
        idx for idx, item in enumerate(chunk_records)
        if item["content_hash"] not in cached_vectors_by_hash
    ]

    embeddings: list[list[float]] = [[] for _ in chunk_records]
    for idx, item in enumerate(chunk_records):
        if item["content_hash"] in cached_vectors_by_hash:
            embeddings[idx] = cached_vectors_by_hash[item["content_hash"]]

    has_embeddings = len(missing_indices) == 0
    if missing_indices:
        try:
            texts_to_embed = [chunk_records[idx]["content"] for idx in missing_indices]
            new_vectors = generate_embeddings_batch(texts_to_embed)
            if len(new_vectors) == len(missing_indices):
                for pos, orig_idx in enumerate(missing_indices):
                    embeddings[orig_idx] = new_vectors[pos]
                has_embeddings = all(bool(v) for v in embeddings)
        except GeminiConfigurationError as exc:
            if use_ocr:
                _refund_ocr_on_failure(document)
            return _mark_failed(document, job, Document.ExtractionStatus.TEXT_EXTRACTED, str(exc))
        except GeminiServiceError as exc:
            logger.warning("Transient embedding error for document %s (continuing with local keyword index): %s", document_id, exc)
        except Exception as exc:
            logger.warning("Unexpected embedding issue for document %s (continuing with local keyword index): %s", document_id, exc)

    embedding_model = active_embedding_model if has_embeddings else "local:keyword_fts"

    with transaction.atomic():
        DocumentChunk.objects.filter(document=document).delete()
        chunk_objs = [
            DocumentChunk(
                document=document,
                subject=document.subject,
                chunk_index=item["chunk_index"],
                page_number=item["page_number"],
                printed_page_label=item["printed_page_label"],
                section_heading=item["section_heading"],
                content=item["content"],
                content_hash=item["content_hash"],
                token_estimate=item["token_estimate"],
                embedding=embeddings[idx] if has_embeddings else [],
                embedding_model=embedding_model,
                metadata=item["metadata"],
            )
            for idx, item in enumerate(chunk_records)
        ]
        created_chunks = DocumentChunk.objects.bulk_create(chunk_objs, batch_size=100)

        # Persist original extracted images linked to page chunk IDs
        page_chunk_map: dict[int, list[str]] = {}
        for ch_obj in created_chunks:
            page_chunk_map.setdefault(ch_obj.page_number, []).append(str(ch_obj.id))

        ImageAsset.objects.filter(document=document).delete()
        for ext_img in extracted_images:
            asset = ImageAsset(
                document=document,
                page_number=ext_img.page_number,
                printed_page_label=ext_img.printed_page_label,
                checksum=ext_img.checksum,
                width=ext_img.width,
                height=ext_img.height,
                image_format=ext_img.image_format,
                nearby_heading=ext_img.nearby_heading,
                caption=ext_img.caption,
                allow_redistribution=bool(document.allow_redistribution or document.rights_attested),
                related_chunk_ids=page_chunk_map.get(ext_img.page_number, []),
            )
            asset.image_file.save(
                f"{asset.id}.{ext_img.image_format}",
                ContentFile(ext_img.image_bytes),
                save=False,
            )
            asset.save()

        if has_embeddings:
            emb_objs = [
                ChunkEmbedding(
                    chunk=chunk_obj,
                    embedding_model=embedding_model,
                    embedding_dim=len(embeddings[idx]),
                    embedding_version=embedding_version,
                    vector_json=embeddings[idx],
                    vector=embeddings[idx],
                )
                for idx, chunk_obj in enumerate(created_chunks)
            ]
            ChunkEmbedding.objects.bulk_create(emb_objs, batch_size=100)
        _sync_postgres_search_vectors(document)

        document.chunk_count = len(created_chunks)
        document.processing_status = Document.ProcessingStatus.COMPLETED
        document.processing_progress = 100
        document.ingestion_stage = "PUBLISHED"
        document.processing_error = ""
        document.save(
            update_fields=[
                "chunk_count",
                "processing_status",
                "processing_progress",
                "ingestion_stage",
                "processing_error",
            ]
        )

        job.status = ProcessingJob.Status.COMPLETED
        job.stage = "PUBLISHED"
        job.progress = 100
        job.error_message = ""
        job.completed_at = timezone.now()
        job.save(update_fields=["status", "progress", "error_message", "completed_at"])

    logger.info("Document %s processed successfully (%d chunks).", document_id, len(chunk_records))
    return {"status": "completed", "chunks": len(chunk_records)}


@shared_task(bind=True, max_retries=2, default_retry_delay=30)
def reindex_document_embeddings_task(self, document_id: str, embedding_model: str, embedding_version: str = "v1"):
    """Re-embed an existing completed document into a new versioned ChunkEmbedding space."""
    document = Document.objects.filter(id=document_id).first()
    if not document:
        return {"status": "missing"}
    chunks = list(document.chunks.order_by("chunk_index"))
    if not chunks:
        return {"status": "empty"}

    vectors = generate_embeddings_batch([c.content for c in chunks])
    with transaction.atomic():
        for chunk_obj, vec in zip(chunks, vectors):
            ChunkEmbedding.objects.update_or_create(
                chunk=chunk_obj,
                embedding_model=embedding_model,
                embedding_version=embedding_version,
                defaults={
                    "embedding_dim": len(vec),
                    "vector_json": vec,
                    "vector": vec,
                },
            )
            chunk_obj.embedding = vec
            chunk_obj.embedding_model = embedding_model
            chunk_obj.save(update_fields=["embedding", "embedding_model"])
    return {"status": "reindexed", "chunks": len(chunks)}


def _refund_ocr_on_failure(document: Document) -> None:
    if document.page_count <= 0:
        return
    try:
        from ai_gateway.ledger import refund_ocr_pages

        refund_ocr_pages(document.owner, document.page_count)
    except Exception:
        pass


def _mark_failed(document: Document, job: ProcessingJob, extraction_status: str, error_msg: str):
    document.extraction_status = extraction_status
    document.processing_status = Document.ProcessingStatus.FAILED
    document.processing_progress = 100
    document.processing_error = error_msg[:2000]
    document.save(
        update_fields=[
            "extraction_status",
            "processing_status",
            "processing_progress",
            "processing_error",
        ]
    )
    job.status = ProcessingJob.Status.FAILED
    job.progress = 100
    job.error_message = error_msg[:2000]
    job.completed_at = timezone.now()
    job.save(update_fields=["status", "progress", "error_message", "completed_at"])
    return {"status": "failed", "error": error_msg}
