import hashlib
import io
import json
import logging
import re
import tempfile
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.utils import timezone
from PIL import Image

from .models import Document, DocumentVersion, ImageAsset
from .services import compute_sha256

logger = logging.getLogger(__name__)

VALID_PROFILES = {"balanced", "digital_pdf_fast", "scanned_pdf"}
BASE64_DATA_URI_RE = re.compile(r"data:image/[a-zA-Z0-9.+-]+;base64,[A-Za-z0-9+/=]+")

_CONVERTER_LOCK = threading.Lock()
_CONVERTER_CACHE: dict[tuple, object] = {}


class DoclingIngestionError(Exception):
    """Error raised during Docling conversion, export, or chunking."""

    def __init__(self, message: str, *, permanent: bool = True, error_code: str = "docling_error"):
        super().__init__(message)
        self.permanent = permanent
        self.error_code = error_code


@dataclass
class ExtractedFigureMeta:
    asset_id: uuid.UUID
    asset_index: int
    page_number: int
    width: int
    height: int
    image_format: str
    mime_type: str
    checksum: str
    file_size: int
    image_bytes: bytes
    extraction_method: str
    bbox: dict = field(default_factory=dict)
    caption: str = ""
    nearby_heading: str = ""
    nearby_text: str = ""
    storage_key: str = ""


@dataclass
class ExtractedChunkRecord:
    chunk_index: int
    text: str
    contextualized_text: str
    heading_path: list[str]
    pages: list[int]
    page_start: int
    page_end: int
    chunk_type: str
    token_estimate: int
    tokenizer_name: str
    linked_asset_ids: list[str]
    quality_warning: str = ""
    metadata: dict = field(default_factory=dict)


@dataclass
class DoclingConversionOutput:
    status: str  # completed | partial_success | failed
    docling_version: str
    pipeline_version: str
    profile: str
    page_count: int
    extracted_char_count: int
    table_count: int
    picture_count: int
    chunk_count: int
    warnings: list[str]
    errors: list[str]
    failed_pages: list[int]
    stats: dict
    json_artifact_key: str
    markdown_artifact_key: str
    chunks_artifact_key: str
    manifest_artifact_key: str
    figures: list[ExtractedFigureMeta]
    chunks: list[ExtractedChunkRecord]
    manifest: dict


def get_installed_docling_version() -> str:
    try:
        import docling

        return str(getattr(docling, "__version__", "unknown"))
    except Exception:
        return "not_installed"


def normalize_profile(profile: str | None) -> str:
    cand = (profile or getattr(settings, "DOCLING_PROFILE", "balanced") or "balanced").strip().lower()
    return cand if cand in VALID_PROFILES else "balanced"


def _build_converter(profile: str):
    if not getattr(settings, "DOCLING_ENABLED", True):
        raise DoclingIngestionError("Docling ingestion is disabled (DOCLING_ENABLED=false).", error_code="docling_disabled")

    try:
        from docling.datamodel.base_models import InputFormat
        from docling.datamodel.pipeline_options import (
            AcceleratorOptions,
            PdfPipelineOptions,
            RapidOcrOptions,
        )
        from docling.document_converter import DocumentConverter, PdfFormatOption
    except ImportError as exc:
        raise DoclingIngestionError(
            "Docling is not installed in this Python environment. Install requirements-ingestion.txt in the worker.",
            error_code="docling_not_installed",
        ) from exc

    generate_pictures = bool(getattr(settings, "DOCLING_GENERATE_PICTURE_IMAGES", True))
    use_embedded = bool(getattr(settings, "DOCLING_USE_EMBEDDED_PICTURE_IMAGES", True))
    images_scale = float(getattr(settings, "DOCLING_IMAGES_SCALE", 1.5))
    doc_timeout = float(getattr(settings, "DOCLING_DOCUMENT_TIMEOUT_SECONDS", 900))
    remote_services = bool(getattr(settings, "DOCLING_REMOTE_SERVICES", False))
    heading_hierarchy = bool(getattr(settings, "DOCLING_HEADING_HIERARCHY", True))

    cache_key = (
        profile,
        generate_pictures,
        use_embedded,
        images_scale,
        heading_hierarchy,
        doc_timeout,
        remote_services,
    )
    with _CONVERTER_LOCK:
        cached = _CONVERTER_CACHE.get(cache_key)
        if cached is not None:
            return cached

        opts = PdfPipelineOptions()
        opts.accelerator_options = AcceleratorOptions(device="cpu")
        opts.enable_remote_services = remote_services
        opts.document_timeout = doc_timeout
        opts.do_table_structure = True
        opts.generate_picture_images = generate_pictures
        opts.use_embedded_picture_images = use_embedded
        opts.images_scale = images_scale
        opts.do_picture_description = False
        opts.do_formula_enrichment = False
        opts.do_code_enrichment = False

        if profile == "digital_pdf_fast":
            opts.do_ocr = False
        elif profile == "scanned_pdf":
            opts.do_ocr = True
            opts.ocr_options = RapidOcrOptions(backend="onnxruntime")
        else:
            opts.do_ocr = True
            opts.ocr_options = RapidOcrOptions(backend="onnxruntime")

        converter = DocumentConverter(
            format_options={
                InputFormat.PDF: PdfFormatOption(pipeline_options=opts),
            }
        )
        _CONVERTER_CACHE[cache_key] = converter
        return converter


def _preflight_pdf(pdf_path: Path) -> int:
    max_mb = int(getattr(settings, "DOCLING_MAX_FILE_MB", 100))
    max_pages = int(getattr(settings, "DOCLING_MAX_PAGES", 1500))
    if not pdf_path.exists() or pdf_path.stat().st_size <= 0:
        raise DoclingIngestionError("PDF file is missing or empty.", error_code="empty_file")
    if pdf_path.stat().st_size > max_mb * 1024 * 1024:
        raise DoclingIngestionError(f"PDF exceeds maximum size limit ({max_mb} MB).", error_code="file_too_large")

    with open(pdf_path, "rb") as fh:
        if fh.read(5) != b"%PDF-":
            raise DoclingIngestionError("File header is not a valid %PDF- document.", error_code="invalid_pdf_magic")

    try:
        pm = pymupdf.open(str(pdf_path))
        page_count = pm.page_count
        pm.close()
    except Exception as exc:
        raise DoclingIngestionError(f"Corrupted or unreadable PDF: {exc}", error_code="corrupted_pdf") from exc

    if page_count <= 0:
        raise DoclingIngestionError("PDF contains zero pages.", error_code="empty_pdf")
    if page_count > max_pages:
        raise DoclingIngestionError(
            f"PDF has {page_count} pages, exceeding DOCLING_MAX_PAGES ({max_pages}).",
            error_code="page_limit_exceeded",
        )
    return page_count


def _extract_bbox_dict(prov_item) -> dict:
    bbox = getattr(prov_item, "bbox", None)
    if bbox is None:
        return {}
    return {
        "l": float(getattr(bbox, "l", 0.0)),
        "t": float(getattr(bbox, "t", 0.0)),
        "r": float(getattr(bbox, "r", 0.0)),
        "b": float(getattr(bbox, "b", 0.0)),
    }


def _collect_page_headings(dl_doc) -> dict[int, str]:
    """Collect the first heading per page as nearby heading context for figures."""
    headings_by_page: dict[int, str] = {}
    try:
        for item, _level in dl_doc.iterate_items():
            label = str(getattr(item, "label", "")).lower()
            if "heading" not in label and "title" not in label:
                continue
            text = (getattr(item, "text", "") or "").strip()
            if not text:
                continue
            for prov in getattr(item, "prov", []) or []:
                pno = int(getattr(prov, "page_no", 1) or 1)
                headings_by_page.setdefault(pno, text[:250])
    except Exception:
        pass
    return headings_by_page


def _extract_figures(
    *,
    dl_doc,
    pdf_path: Path,
    document_id: str,
    version_id: str,
    use_embedded: bool,
) -> tuple[list[ExtractedFigureMeta], dict[str, str]]:
    """
    Extract genuine figure images from Docling PictureItems (plus PyMuPDF fallback for embedded diagrams
    if Docling layout missed a picture box), filtering tiny decorative fragments and deduplicating by SHA-256.
    """
    figures: list[ExtractedFigureMeta] = []
    seen_hashes: set[str] = set()
    ref_replacements: dict[str, str] = {}
    headings_by_page = _collect_page_headings(dl_doc)

    # 1. Extract from Docling PictureItems
    for idx, pic in enumerate(getattr(dl_doc, "pictures", []) or []):
        pil_img = None
        try:
            pil_img = pic.get_image(dl_doc)
        except Exception:
            pil_img = None
        if pil_img is None:
            continue
        if pil_img.width < 48 or pil_img.height < 48:
            continue

        buf = io.BytesIO()
        pil_img.save(buf, format="PNG")
        img_bytes = buf.getvalue()
        checksum = hashlib.sha256(img_bytes).hexdigest()

        asset_id = uuid.uuid4()
        rel_path = f"images/{asset_id}.png"
        storage_key = f"documents/{document_id}/versions/{version_id}/{rel_path}"

        # Record any docling self-referenced image URI for rewriting
        orig_img_ref = getattr(pic, "image", None)
        orig_uri = str(getattr(orig_img_ref, "uri", "") or "")

        if checksum in seen_hashes:
            existing_fig = next((f for f in figures if f.checksum == checksum), None)
            if existing_fig and orig_uri:
                ref_replacements[orig_uri] = f"images/{existing_fig.asset_id}.png"
            continue
        seen_hashes.add(checksum)

        page_no = 1
        bbox = {}
        prov_list = getattr(pic, "prov", []) or []
        if prov_list:
            page_no = int(getattr(prov_list[0], "page_no", 1) or 1)
            bbox = _extract_bbox_dict(prov_list[0])

        caption = ""
        try:
            if hasattr(pic, "caption_text"):
                caption = (pic.caption_text(dl_doc) or "").strip()[:500]
        except Exception:
            caption = ""

        method = (
            ImageAsset.ExtractionMethod.EMBEDDED_IMAGE
            if use_embedded
            else ImageAsset.ExtractionMethod.PAGE_REGION_CROP
        )
        if orig_uri:
            ref_replacements[orig_uri] = rel_path

        figures.append(
            ExtractedFigureMeta(
                asset_id=asset_id,
                asset_index=len(figures),
                page_number=page_no,
                width=pil_img.width,
                height=pil_img.height,
                image_format="png",
                mime_type="image/png",
                checksum=checksum,
                file_size=len(img_bytes),
                image_bytes=img_bytes,
                extraction_method=method,
                bbox=bbox,
                caption=caption,
                nearby_heading=headings_by_page.get(page_no, ""),
                storage_key=storage_key,
            )
        )

    # 2. Fallback embedded bitmap inspection via PyMuPDF for diagrams missed by layout classifier
    try:
        pm = pymupdf.open(str(pdf_path))
        try:
            for p_idx in range(pm.page_count):
                page = pm[p_idx]
                page_no = p_idx + 1
                page_text = (page.get_text("text") or "").strip()
                cap_match = re.search(r"(?:Figure|Fig\.?|Diagram)\s*\d*[:.\-]?\s*([^\n]{0,120})", page_text, re.I)
                fallback_caption = cap_match.group(0).strip() if cap_match else ""
                for img_info in page.get_images(full=True):
                    xref = img_info[0]
                    base_img = pm.extract_image(xref)
                    if not base_img or not base_img.get("image"):
                        continue
                    raw_bytes = base_img["image"]
                    try:
                        pil = Image.open(io.BytesIO(raw_bytes))
                        w, h = pil.size
                        ext = (base_img.get("ext") or "png").lower()
                        if ext == "jpeg":
                            ext = "jpg"
                        if w < 48 or h < 48:
                            continue
                    except Exception:
                        continue
                    checksum = hashlib.sha256(raw_bytes).hexdigest()
                    if checksum in seen_hashes:
                        continue
                    seen_hashes.add(checksum)
                    asset_id = uuid.uuid4()
                    rel_path = f"images/{asset_id}.{ext}"
                    mime = "image/jpeg" if ext == "jpg" else f"image/{ext}"
                    figures.append(
                        ExtractedFigureMeta(
                            asset_id=asset_id,
                            asset_index=len(figures),
                            page_number=page_no,
                            width=w,
                            height=h,
                            image_format=ext,
                            mime_type=mime,
                            checksum=checksum,
                            file_size=len(raw_bytes),
                            image_bytes=raw_bytes,
                            extraction_method=ImageAsset.ExtractionMethod.EMBEDDED_IMAGE,
                            caption=fallback_caption[:500],
                            nearby_heading=headings_by_page.get(page_no, ""),
                            nearby_text=page_text[:400],
                            storage_key=f"documents/{document_id}/versions/{version_id}/{rel_path}",
                        )
                    )
        finally:
            pm.close()
    except Exception as exc:
        logger.debug("Fallback PyMuPDF image scan skipped: %s", exc)

    return figures, ref_replacements


def _assess_ocr_noise(text: str) -> str:
    stripped = (text or "").strip()
    if len(stripped) < 15:
        return "very_short_chunk"
    alnum = sum(1 for ch in stripped if ch.isalnum() or ch.isspace())
    if len(stripped) > 0 and (alnum / len(stripped)) < 0.65:
        return "possible_ocr_symbol_noise"
    return ""


def _chunk_docling_document(
    *,
    dl_doc,
    max_tokens: int,
    figures: list[ExtractedFigureMeta],
    profile: str,
) -> tuple[list[ExtractedChunkRecord], str]:
    """
    Structure-aware chunking via Docling HybridChunker without calling any external LLM or embedding API.
    Falls back cleanly if a HuggingFace tokenizer cannot be loaded in an offline environment.
    """
    from docling.chunking import HybridChunker
    from docling_core.transforms.chunker.tokenizer.huggingface import HuggingFaceTokenizer

    tokenizer_name = "sentence-transformers/all-MiniLM-L6-v2"
    try:
        tok = HuggingFaceTokenizer.from_pretrained(
            model_name=tokenizer_name,
            max_tokens=max_tokens,
        )
        chunker = HybridChunker(tokenizer=tok)
        raw_chunks = list(chunker.chunk(dl_doc=dl_doc))
        contextualize_fn = chunker.contextualize
    except Exception as exc:
        logger.warning("HybridChunker fallback triggered (%s); using section-preserving paragraph split.", exc)
        tokenizer_name = "local-fallback-whitespace"
        raw_chunks = []
        contextualize_fn = None

    assets_by_page: dict[int, list[str]] = {}
    for fig in figures:
        assets_by_page.setdefault(fig.page_number, []).append(str(fig.asset_id))

    records: list[ExtractedChunkRecord] = []
    if raw_chunks:
        for idx, ch in enumerate(raw_chunks):
            text = (getattr(ch, "text", "") or "").strip()
            if not text:
                continue
            try:
                ctx_text = (contextualize_fn(chunk=ch) or text).strip()
            except Exception:
                ctx_text = text

            meta = getattr(ch, "meta", None)
            headings = [str(h).strip() for h in (getattr(meta, "headings", None) or []) if str(h).strip()]
            doc_items = getattr(meta, "doc_items", None) or []

            pages_set: set[int] = set()
            labels: list[str] = []
            for item in doc_items:
                lbl = str(getattr(item, "label", "") or "").lower()
                if lbl:
                    labels.append(lbl)
                for prov in getattr(item, "prov", None) or []:
                    pno = getattr(prov, "page_no", None)
                    if pno:
                        pages_set.add(int(pno))

            pages = sorted(pages_set) if pages_set else [1]
            chunk_type = "paragraph"
            if any("table" in l for l in labels):
                chunk_type = "table"
            elif any("formula" in l for l in labels):
                chunk_type = "formula"
            elif any("code" in l for l in labels):
                chunk_type = "code"
            elif any("list" in l for l in labels):
                chunk_type = "list"

            linked_assets: list[str] = []
            for pno in pages:
                for aid in assets_by_page.get(pno, []):
                    if aid not in linked_assets:
                        linked_assets.append(aid)

            warning = _assess_ocr_noise(text)
            if profile == "scanned_pdf" and not warning:
                warning = "ocr_derived_text_review_recommended"

            records.append(
                ExtractedChunkRecord(
                    chunk_index=len(records),
                    text=text,
                    contextualized_text=ctx_text,
                    heading_path=headings,
                    pages=pages,
                    page_start=pages[0],
                    page_end=pages[-1],
                    chunk_type=chunk_type,
                    token_estimate=max(1, len(ctx_text.split())),
                    tokenizer_name=tokenizer_name,
                    linked_asset_ids=linked_assets,
                    quality_warning=warning,
                    metadata={
                        "heading_path": headings,
                        "pages": pages,
                        "page_start": pages[0],
                        "page_end": pages[-1],
                        "chunk_type": chunk_type,
                        "linked_asset_ids": linked_assets,
                        "tokenizer_name": tokenizer_name,
                        "quality_warning": warning,
                    },
                )
            )
    else:
        # Clean offline fallback chunking directly from DoclingDocument items
        md_text = dl_doc.export_to_markdown()
        parts = [p.strip() for p in re.split(r"\n{2,}", md_text) if p.strip()]
        for part in parts:
            records.append(
                ExtractedChunkRecord(
                    chunk_index=len(records),
                    text=part,
                    contextualized_text=part,
                    heading_path=[],
                    pages=[1],
                    page_start=1,
                    page_end=1,
                    chunk_type="paragraph",
                    token_estimate=max(1, len(part.split())),
                    tokenizer_name=tokenizer_name,
                    linked_asset_ids=assets_by_page.get(1, []),
                    quality_warning=_assess_ocr_noise(part),
                    metadata={"pages": [1], "chunk_type": "paragraph", "tokenizer_name": tokenizer_name},
                )
            )

    return records, tokenizer_name


def run_docling_pipeline(
    *,
    document: Document,
    version: DocumentVersion,
    pdf_path: Path,
    profile: str,
    retain_source_pdf: bool,
) -> DoclingConversionOutput:
    """
    Execute Docling PDF conversion, referenced image extraction, local structure-aware chunking,
    and artifact export into Django storage with zero external AI/LLM/embedding API calls.
    """
    from docling.datamodel.base_models import ConversionStatus
    from docling_core.types.doc import ImageRefMode

    t0 = time.monotonic()
    norm_profile = normalize_profile(profile)
    docling_ver = get_installed_docling_version()
    pipeline_ver = version.pipeline_version or getattr(settings, "DOCLING_PIPELINE_VERSION", "docling-2-v1")

    page_count = _preflight_pdf(pdf_path)
    converter = _build_converter(norm_profile)
    max_mb = int(getattr(settings, "DOCLING_MAX_FILE_MB", 100))
    max_pages = int(getattr(settings, "DOCLING_MAX_PAGES", 1500))

    res = converter.convert(
        pdf_path,
        raises_on_error=False,
        max_num_pages=max_pages,
        max_file_size=max_mb * 1024 * 1024,
    )

    warnings: list[str] = []
    errors: list[str] = []
    failed_pages: list[int] = []
    for err in getattr(res, "errors", []) or []:
        msg = str(getattr(err, "error_message", "") or err)
        pno = getattr(err, "page_no", None)
        if pno is not None:
            failed_pages.append(int(pno))
            msg = f"Page {pno}: {msg}"
        errors.append(msg)

    raw_status = getattr(res, "status", ConversionStatus.FAILURE)
    if raw_status == ConversionStatus.SUCCESS:
        conv_status = "completed"
    elif raw_status == ConversionStatus.PARTIAL_SUCCESS:
        conv_status = "partial_success"
        warnings.append("Some pages could not be converted cleanly; partial outputs retained.")
    else:
        detail = "; ".join(errors) if errors else f"Docling conversion ended with status {raw_status}."
        raise DoclingIngestionError(detail, permanent=True, error_code="conversion_failed")

    dl_doc = res.document
    actual_pages = len(getattr(dl_doc, "pages", {}) or {}) or page_count
    table_count = len(getattr(dl_doc, "tables", []) or [])

    doc_id = str(document.id)
    ver_id = str(version.id)
    base_prefix = f"documents/{doc_id}/versions/{ver_id}"

    use_embedded = bool(getattr(settings, "DOCLING_USE_EMBEDDED_PICTURE_IMAGES", True))
    figures, ref_replacements = _extract_figures(
        dl_doc=dl_doc,
        pdf_path=pdf_path,
        document_id=doc_id,
        version_id=ver_id,
        use_embedded=use_embedded,
    )

    with tempfile.TemporaryDirectory(prefix="docling_export_") as tmpdir:
        tmp_path = Path(tmpdir)
        temp_img_dir = tmp_path / "docling_imgs"
        temp_img_dir.mkdir(parents=True, exist_ok=True)
        json_local = tmp_path / "document.json"
        md_local = tmp_path / "document.md"

        # Export referenced JSON & Markdown (never Base64 embedded)
        dl_doc.save_as_json(json_local, artifacts_dir=temp_img_dir, image_mode=ImageRefMode.REFERENCED)
        dl_doc.save_as_markdown(md_local, artifacts_dir=temp_img_dir, image_mode=ImageRefMode.REFERENCED)

        md_text = md_local.read_text(encoding="utf-8", errors="replace")
        json_text = json_local.read_text(encoding="utf-8", errors="replace")

        # Rewrite Docling temp image references cleanly to relative images/<asset_uuid>.ext
        for orig_ref, rel_target in ref_replacements.items():
            if orig_ref:
                md_text = md_text.replace(orig_ref, rel_target)
                json_text = json_text.replace(orig_ref, rel_target)

        # Strip any residual base64 strings defensively if Docling emitted any fallback
        if "data:image/" in md_text:
            md_text = BASE64_DATA_URI_RE.sub("images/omitted-inline-image.png", md_text)
            warnings.append("Removed unexpected inline Base64 image data URI from Markdown export.")

        # Also append referenced fallback images if Markdown has fewer image links than extracted figures
        for fig in figures:
            rel_link = f"images/{fig.asset_id}.{fig.image_format}"
            if rel_link not in md_text:
                label = fig.caption or f"Extracted figure (Page {fig.page_number})"
                md_text += f"\n\n![{label}]({rel_link})\n"

        # Chunk locally using HybridChunker
        generate_chunks = bool(getattr(settings, "INGESTION_GENERATE_CHUNKS", True))
        max_tokens = int(getattr(settings, "INGESTION_CHUNK_MAX_TOKENS", 512))
        if generate_chunks:
            chunks, tokenizer_name = _chunk_docling_document(
                dl_doc=dl_doc,
                max_tokens=max_tokens,
                figures=figures,
                profile=norm_profile,
            )
        else:
            chunks, tokenizer_name = [], "disabled"

        extracted_chars = len(md_text.strip())
        if extracted_chars == 0 and not chunks:
            warnings.append("Document produced empty Markdown/text output.")

        # Build chunks.jsonl
        chunks_lines = [
            json.dumps(
                {
                    "document_id": doc_id,
                    "version_id": ver_id,
                    "chunk_index": c.chunk_index,
                    "text": c.text,
                    "contextualized_text": c.contextualized_text,
                    "heading_path": c.heading_path,
                    "pages": c.pages,
                    "page_start": c.page_start,
                    "page_end": c.page_end,
                    "chunk_type": c.chunk_type,
                    "token_estimate": c.token_estimate,
                    "tokenizer_name": c.tokenizer_name,
                    "linked_asset_ids": c.linked_asset_ids,
                    "quality_warning": c.quality_warning,
                },
                ensure_ascii=False,
            )
            for c in chunks
        ]
        chunks_jsonl = "\n".join(chunks_lines) + ("\n" if chunks_lines else "")

        elapsed = round(time.monotonic() - t0, 3)
        stats = {
            "elapsed_seconds": elapsed,
            "page_count": actual_pages,
            "extracted_char_count": extracted_chars,
            "table_count": table_count,
            "picture_count": len(figures),
            "chunk_count": len(chunks),
            "tokenizer_name": tokenizer_name,
            "failed_pages": failed_pages,
        }
        manifest = {
            "document_id": doc_id,
            "version_id": ver_id,
            "version_number": version.version_number,
            "original_filename": document.original_filename,
            "source_type": document.source_type,
            "source_url": document.source_url,
            "source_sha256": document.content_sha256,
            "file_size_bytes": document.file_size,
            "page_count": actual_pages,
            "docling_version": docling_ver,
            "pipeline_version": pipeline_ver,
            "profile": norm_profile,
            "settings": {
                "generate_picture_images": bool(getattr(settings, "DOCLING_GENERATE_PICTURE_IMAGES", True)),
                "use_embedded_picture_images": use_embedded,
                "images_scale": float(getattr(settings, "DOCLING_IMAGES_SCALE", 1.5)),
                "chunk_max_tokens": max_tokens,
                "remote_services": bool(getattr(settings, "DOCLING_REMOTE_SERVICES", False)),
            },
            "conversion_status": conv_status,
            "created_at": version.created_at.isoformat() if version.created_at else timezone.now().isoformat(),
            "processed_at": timezone.now().isoformat(),
            "extracted_char_count": extracted_chars,
            "table_count": table_count,
            "picture_count": len(figures),
            "chunk_count": len(chunks),
            "warnings": warnings,
            "errors": errors,
            "failed_pages": failed_pages,
            "rights_status": document.rights_status,
            "source_file_retained": bool(retain_source_pdf),
            "elapsed_seconds": elapsed,
        }

        # Save all version artifacts to configured Django storage
        json_key = f"{base_prefix}/document.json"
        md_key = f"{base_prefix}/document.md"
        chunks_key = f"{base_prefix}/chunks.jsonl"
        manifest_key = f"{base_prefix}/manifest.json"

        def _write_storage(key: str, data_bytes: bytes):
            if default_storage.exists(key):
                default_storage.delete(key)
            default_storage.save(key, ContentFile(data_bytes))

        _write_storage(json_key, json_text.encode("utf-8"))
        _write_storage(md_key, md_text.encode("utf-8"))
        _write_storage(chunks_key, chunks_jsonl.encode("utf-8"))
        _write_storage(manifest_key, json.dumps(manifest, indent=2, ensure_ascii=False).encode("utf-8"))

        return DoclingConversionOutput(
            status=conv_status,
            docling_version=docling_ver,
            pipeline_version=pipeline_ver,
            profile=norm_profile,
            page_count=actual_pages,
            extracted_char_count=extracted_chars,
            table_count=table_count,
            picture_count=len(figures),
            chunk_count=len(chunks),
            warnings=warnings,
            errors=errors,
            failed_pages=failed_pages,
            stats=stats,
            json_artifact_key=json_key,
            markdown_artifact_key=md_key,
            chunks_artifact_key=chunks_key,
            manifest_artifact_key=manifest_key,
            figures=figures,
            chunks=chunks,
            manifest=manifest,
        )
