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


@shared_task(bind=True, max_retries=2, default_retry_delay=20)
def ingest_document_with_docling_task(
    self,
    document_id: str,
    job_id: str | None = None,
    *,
    profile: str | None = None,
    pipeline_version: str | None = None,
    retain_source_pdf: bool | None = None,
    force_reprocess: bool = False,
    import_url: str | None = None,
):
    """
    Structured Docling PDF ingestion pipeline (ZERO LLM or hosted embedding API calls).
    Lifecycle: UPLOADED/QUEUED -> DOWNLOADING (URL) -> CONVERTING -> EXPORTING -> CHUNKING -> COMPLETED/PARTIAL_SUCCESS.
    """
    import tempfile
    from pathlib import Path

    from .docling_service import (
        DoclingIngestionError,
        get_installed_docling_version,
        normalize_profile,
        run_docling_pipeline,
    )
    from .models import DocumentVersion
    from .services import compute_sha256, sanitize_filename
    from .storage import delete_private_file
    from .url_import import UrlImportError, download_pdf_from_url

    document = Document.objects.select_related("subject", "owner").filter(id=document_id).first()
    if not document:
        logger.warning("ingest_document_with_docling_task skipped: document %s missing.", document_id)
        return {"status": "missing"}

    norm_profile = normalize_profile(profile)
    eff_pipeline_ver = (pipeline_version or getattr(settings, "DOCLING_PIPELINE_VERSION", "docling-2-v1")).strip()
    eff_retain = (
        bool(retain_source_pdf)
        if retain_source_pdf is not None
        else bool(getattr(settings, "INGESTION_RETAIN_SOURCE_PDF", False))
    )

    task_id = getattr(self.request, "id", "") or ""
    job = ProcessingJob.objects.filter(id=job_id).first() if job_id else None
    if job is None:
        job = ProcessingJob.objects.create(
            document=document,
            celery_task_id=task_id,
            status=ProcessingJob.Status.RUNNING,
            stage="QUEUED",
            started_at=timezone.now(),
        )
    else:
        job.celery_task_id = task_id or job.celery_task_id
        job.status = ProcessingJob.Status.RUNNING
        job.started_at = job.started_at or timezone.now()
        job.attempt_count += 1
        job.save(update_fields=["celery_task_id", "status", "started_at", "attempt_count"])

    temp_download_dir = None
    temp_source_copy = None
    version_obj = None

    try:
        # Optional direct URL download stage (admin URL import)
        target_url = (import_url or "").strip()
        if target_url and not document.file:
            document.processing_status = Document.ProcessingStatus.DOWNLOADING
            document.ingestion_stage = "DOWNLOADING"
            document.processing_progress = 5
            document.save(update_fields=["processing_status", "ingestion_stage", "processing_progress"])
            job.status = ProcessingJob.Status.DOWNLOADING
            job.stage = "DOWNLOADING"
            job.progress = 5
            job.save(update_fields=["status", "stage", "progress"])

            temp_download_dir = tempfile.TemporaryDirectory(prefix="docling_url_")
            dl_path = Path(temp_download_dir.name) / "downloaded.pdf"
            dl_res = download_pdf_from_url(target_url, dl_path)

            document.source_url = dl_res.canonical_url
            document.original_filename = sanitize_filename(dl_res.filename)
            document.content_sha256 = dl_res.sha256
            document.file_size = dl_res.file_size
            document.retrieved_at = timezone.now()
            with open(dl_path, "rb") as fh:
                document.file.save(document.stored_filename, ContentFile(fh.read()), save=False)
            document.save(
                update_fields=[
                    "source_url",
                    "original_filename",
                    "content_sha256",
                    "file_size",
                    "retrieved_at",
                    "file",
                ]
            )
            pdf_local_path = dl_path
        else:
            local_path = resolve_local_path_if_applicable(document.file)
            if local_path is not None and local_path.exists():
                pdf_local_path = local_path
            elif document.file:
                temp_download_dir = tempfile.TemporaryDirectory(prefix="docling_src_")
                temp_source_copy = Path(temp_download_dir.name) / "source.pdf"
                with document.file.open("rb") as fh:
                    with open(temp_source_copy, "wb") as out_fh:
                        while True:
                            buf = fh.read(65536)
                            if not buf:
                                break
                            out_fh.write(buf)
                pdf_local_path = temp_source_copy
            else:
                raise DoclingIngestionError("Document has no source PDF file attached.", error_code="missing_source_pdf")

        if not document.content_sha256:
            sha = compute_sha256(pdf_local_path.read_bytes())
            document.content_sha256 = sha
            document.save(update_fields=["content_sha256"])

        # Idempotent version deduplication: never duplicate same (sha256, pipeline_version, profile) unless forced
        if not force_reprocess:
            existing_ver = (
                DocumentVersion.objects.filter(
                    document=document,
                    source_sha256=document.content_sha256,
                    pipeline_version=eff_pipeline_ver,
                    profile=norm_profile,
                    status__in=[
                        DocumentVersion.Status.COMPLETED,
                        DocumentVersion.Status.PARTIAL_SUCCESS,
                    ],
                )
                .order_by("-version_number")
                .first()
            )
            if existing_ver:
                job.document_version = existing_ver
                job.status = ProcessingJob.Status.COMPLETED
                job.stage = "COMPLETED"
                job.progress = 100
                job.completed_at = timezone.now()
                job.stats = {**(existing_ver.stats or {}), "deduplicated": True}
                job.save(update_fields=["document_version", "status", "stage", "progress", "completed_at", "stats"])
                return {"status": "skipped", "version_id": str(existing_ver.id), "deduplicated": True}

        # Allocate new immutable version without overwriting older versions
        last_ver = document.versions.order_by("-version_number").first()
        next_ver_num = (last_ver.version_number + 1) if last_ver else 1
        version_obj = DocumentVersion.objects.create(
            document=document,
            version_number=next_ver_num,
            source_sha256=document.content_sha256,
            docling_version=get_installed_docling_version(),
            pipeline_version=eff_pipeline_ver,
            profile=norm_profile,
            status=DocumentVersion.Status.PROCESSING,
            source_file_retained=eff_retain,
            source_file_key=document.file.name if (eff_retain and document.file) else "",
        )

        document.processing_status = Document.ProcessingStatus.PROCESSING
        document.ingestion_stage = "CONVERTING"
        document.processing_progress = 20
        document.processing_error = ""
        document.current_version = next_ver_num
        document.save(
            update_fields=[
                "processing_status",
                "ingestion_stage",
                "processing_progress",
                "processing_error",
                "current_version",
            ]
        )
        job.document_version = version_obj
        job.status = ProcessingJob.Status.RUNNING
        job.stage = "CONVERTING"
        job.progress = 20
        job.save(update_fields=["document_version", "status", "stage", "progress"])

        result = run_docling_pipeline(
            document=document,
            version=version_obj,
            pdf_path=pdf_local_path,
            profile=norm_profile,
            retain_source_pdf=eff_retain,
        )

        document.ingestion_stage = "CHUNKING"
        document.processing_progress = 80
        document.save(update_fields=["ingestion_stage", "processing_progress"])
        job.stage = "CHUNKING"
        job.progress = 80
        job.save(update_fields=["stage", "progress"])

        with transaction.atomic():
            # Save extracted figure ImageAsset records for this version
            asset_objs: list[ImageAsset] = []
            asset_id_map: dict[str, str] = {}
            for fig in result.figures:
                asset = ImageAsset(
                    id=fig.asset_id,
                    document=document,
                    document_version=version_obj,
                    asset_index=fig.asset_index,
                    page_number=fig.page_number,
                    printed_page_label=str(fig.page_number),
                    checksum=fig.checksum,
                    width=fig.width,
                    height=fig.height,
                    image_format=fig.image_format,
                    mime_type=fig.mime_type,
                    file_size=fig.file_size,
                    bbox=fig.bbox,
                    nearby_heading=fig.nearby_heading,
                    nearby_text=fig.nearby_text,
                    caption=fig.caption,
                    source_url=document.source_url,
                    license_name=document.license_name,
                    extraction_method=fig.extraction_method,
                    review_status=(
                        ImageAsset.ReviewStatus.APPROVED
                        if document.rights_status == Document.RightsStatus.APPROVED
                        else ImageAsset.ReviewStatus.PENDING_REVIEW
                    ),
                    allow_redistribution=bool(document.allow_redistribution),
                    storage_key=fig.storage_key,
                )
                asset.image_file.save(
                    f"{asset.id}.{fig.image_format}",
                    ContentFile(fig.image_bytes),
                    save=False,
                )
                asset.storage_key = asset.image_file.name
                asset_objs.append(asset)
                asset_id_map[str(fig.asset_id)] = str(asset.id)
            if asset_objs:
                ImageAsset.objects.bulk_create(asset_objs, batch_size=50)

            # Persist structured RAG-ready chunks WITHOUT calling Gemini/LLM/hosted embeddings
            DocumentChunk.objects.filter(document=document).delete()
            chunk_objs = [
                DocumentChunk(
                    document=document,
                    document_version=version_obj,
                    subject=document.subject,
                    chunk_index=ch.chunk_index,
                    page_number=ch.page_start,
                    page_start=ch.page_start,
                    page_end=ch.page_end,
                    pages=ch.pages,
                    printed_page_label=str(ch.page_start),
                    section_heading=" > ".join(ch.heading_path)[:255],
                    heading_path=ch.heading_path,
                    content=ch.text,
                    contextualized_content=ch.contextualized_text,
                    content_hash=compute_sha256(ch.text),
                    chunk_type=ch.chunk_type,
                    token_estimate=ch.token_estimate,
                    tokenizer_name=ch.tokenizer_name,
                    linked_asset_ids=ch.linked_asset_ids,
                    quality_warning=ch.quality_warning,
                    embedding=[],
                    embedding_model="pending:unembedded",
                    metadata={
                        **ch.metadata,
                        "document_id": str(document.id),
                        "version_id": str(version_obj.id),
                        "original_filename": document.original_filename,
                        "source_url": document.source_url,
                        "license_name": document.license_name,
                    },
                )
                for ch in result.chunks
            ]
            created_chunks = DocumentChunk.objects.bulk_create(chunk_objs, batch_size=100)
            _sync_postgres_search_vectors(document)

            # Link page chunks back onto ImageAssets
            chunks_by_asset: dict[str, list[str]] = {}
            for ch_obj in created_chunks:
                for aid in ch_obj.linked_asset_ids or []:
                    chunks_by_asset.setdefault(aid, []).append(str(ch_obj.id))
            for asset in asset_objs:
                related = chunks_by_asset.get(str(asset.id), [])
                if related:
                    asset.related_chunk_ids = related
                    asset.save(update_fields=["related_chunk_ids"])

            ver_status = (
                DocumentVersion.Status.PARTIAL_SUCCESS
                if result.status == "partial_success"
                else DocumentVersion.Status.COMPLETED
            )
            version_obj.status = ver_status
            version_obj.docling_version = result.docling_version
            version_obj.json_artifact_key = result.json_artifact_key
            version_obj.markdown_artifact_key = result.markdown_artifact_key
            version_obj.chunks_artifact_key = result.chunks_artifact_key
            version_obj.manifest_artifact_key = result.manifest_artifact_key
            version_obj.page_count = result.page_count
            version_obj.extracted_char_count = result.extracted_char_count
            version_obj.table_count = result.table_count
            version_obj.picture_count = result.picture_count
            version_obj.chunk_count = result.chunk_count
            version_obj.warnings = result.warnings + result.errors
            version_obj.stats = result.stats
            version_obj.save()

            doc_status = (
                Document.ProcessingStatus.PARTIAL_SUCCESS
                if result.status == "partial_success"
                else Document.ProcessingStatus.COMPLETED
            )
            document.page_count = result.page_count
            document.chunk_count = result.chunk_count
            document.extraction_status = Document.ExtractionStatus.TEXT_EXTRACTED
            document.processing_status = doc_status
            document.processing_progress = 100
            document.ingestion_stage = "COMPLETED"
            document.last_completed_page = result.page_count
            document.ocr_applied = norm_profile in {"balanced", "scanned_pdf"}
            document.processing_error = "; ".join(result.errors)[:2000] if result.errors else ""
            document.save(
                update_fields=[
                    "page_count",
                    "chunk_count",
                    "extraction_status",
                    "processing_status",
                    "processing_progress",
                    "ingestion_stage",
                    "last_completed_page",
                    "ocr_applied",
                    "processing_error",
                ]
            )

            job.status = (
                ProcessingJob.Status.PARTIAL_SUCCESS
                if result.status == "partial_success"
                else ProcessingJob.Status.COMPLETED
            )
            job.stage = "COMPLETED"
            job.progress = 100
            job.total_pages = result.page_count
            job.last_completed_page = result.page_count
            job.warnings = result.warnings + result.errors
            job.stats = result.stats
            job.error_message = ""
            job.completed_at = timezone.now()
            job.save()

        # Only delete source copy if retention is disabled AND derivative artifacts succeeded
        if not eff_retain and document.file:
            try:
                delete_private_file(document)
                document.file = None
                document.save(update_fields=["file"])
                version_obj.source_file_retained = False
                version_obj.source_file_key = ""
                version_obj.save(update_fields=["source_file_retained", "source_file_key"])
            except Exception as exc:
                logger.warning("Could not delete non-retained source PDF for %s: %s", document.id, exc)

        logger.info(
            "Docling ingestion %s completed (%s): pages=%d chunks=%d pictures=%d tables=%d elapsed=%.2fs",
            document.id,
            result.status,
            result.page_count,
            result.chunk_count,
            result.picture_count,
            result.table_count,
            result.stats.get("elapsed_seconds", 0.0),
        )
        return {
            "status": result.status,
            "version_id": str(version_obj.id),
            "pages": result.page_count,
            "chunks": result.chunk_count,
            "pictures": result.picture_count,
        }

    except (UrlImportError, DoclingIngestionError) as exc:
        if not exc.permanent and self.request.retries < self.max_retries:
            raise self.retry(exc=exc)
        if version_obj is not None:
            version_obj.status = DocumentVersion.Status.FAILED
            version_obj.warnings = [str(exc)]
            version_obj.save(update_fields=["status", "warnings"])
        job.error_code = getattr(exc, "error_code", "ingestion_error")
        job.save(update_fields=["error_code"])
        return _mark_failed(document, job, Document.ExtractionStatus.FAILED, str(exc))
    except Exception as exc:
        logger.exception("Unexpected error during Docling ingestion for document %s", document_id)
        if version_obj is not None:
            version_obj.status = DocumentVersion.Status.FAILED
            version_obj.warnings = [str(exc)]
            version_obj.save(update_fields=["status", "warnings"])
        return _mark_failed(document, job, Document.ExtractionStatus.FAILED, str(exc))
    finally:
        if temp_download_dir is not None:
            try:
                temp_download_dir.cleanup()
            except Exception:
                pass

