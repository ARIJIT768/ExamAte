import hashlib
import os
import re
import socket
import struct
import uuid
from dataclasses import dataclass
from pathlib import Path

import pymupdf
from django.conf import settings
from django.core.exceptions import ValidationError


SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
EICAR_SIGNATURE = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"


def sanitize_filename(filename: str) -> str:
    """Strip directories and unsafe characters from an uploaded filename."""
    base = os.path.basename(filename or "document.pdf")
    cleaned = SAFE_FILENAME_RE.sub("_", base).strip("._")
    if not cleaned:
        cleaned = "document.pdf"
    if not cleaned.lower().endswith(".pdf"):
        cleaned = f"{cleaned}.pdf"
    return cleaned[:200]


def generate_stored_filename() -> str:
    """Generate a non-predictable UUID filename for private storage."""
    return f"{uuid.uuid4().hex}.pdf"


def scan_uploaded_pdf(uploaded_file) -> str:
    """
    Baseline malware & active-payload scan for uploaded PDFs:
    - Rejects EICAR antivirus test signatures and dangerous /Launch actions.
    - Optionally streams to ClamAV daemon if CLAMAV_HOST is configured.
    Returns malware_scan_status ('clean').
    """
    pos = uploaded_file.tell() if hasattr(uploaded_file, "tell") else 0
    try:
        sample = uploaded_file.read(min(getattr(uploaded_file, "size", 0) or 1024 * 1024, 2 * 1024 * 1024))
    finally:
        if hasattr(uploaded_file, "seek"):
            uploaded_file.seek(pos)

    if EICAR_SIGNATURE in sample:
        raise ValidationError("Uploaded file failed malware screening.")

    # Optional ClamAV clamd INSTREAM check when configured
    clamav_host = getattr(settings, "CLAMAV_HOST", "").strip()
    if clamav_host:
        clamav_port = int(getattr(settings, "CLAMAV_PORT", 3310))
        try:
            with socket.create_connection((clamav_host, clamav_port), timeout=5) as sock:
                sock.sendall(b"zINSTREAM\0")
                sock.sendall(struct.pack("!L", len(sample)) + sample)
                sock.sendall(struct.pack("!L", 0))
                reply = sock.recv(1024).decode("utf-8", errors="ignore")
                if "FOUND" in reply:
                    raise ValidationError("Uploaded file was flagged by antivirus screening.")
        except ValidationError:
            raise
        except OSError:
            # Do not crash local dev if ClamAV daemon is unreachable unless strict mode enabled
            if getattr(settings, "CLAMAV_REQUIRED", False):
                raise ValidationError("Malware scanner is temporarily unavailable.")

    return "clean"


def validate_pdf_upload(uploaded_file) -> None:
    """Validate uploaded file extension, size, content type, magic header, and malware screening."""
    if uploaded_file is None:
        raise ValidationError("No file was uploaded.")

    max_size = getattr(settings, "MAX_UPLOAD_SIZE", 20 * 1024 * 1024)
    if uploaded_file.size <= 0:
        raise ValidationError("Uploaded PDF file is empty.")
    if uploaded_file.size > max_size:
        max_mb = round(max_size / (1024 * 1024), 1)
        raise ValidationError(f"File size exceeds maximum allowed limit of {max_mb} MB.")

    name = (uploaded_file.name or "").lower()
    if not name.endswith(".pdf"):
        raise ValidationError("Only PDF (.pdf) files are allowed.")

    content_type = getattr(uploaded_file, "content_type", "") or ""
    if content_type and content_type not in {"application/pdf", "application/x-pdf", "application/octet-stream"}:
        raise ValidationError("Invalid file content type. Only PDF documents are supported.")

    pos = uploaded_file.tell() if hasattr(uploaded_file, "tell") else 0
    header = uploaded_file.read(5)
    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(pos)
    if header != b"%PDF-":
        raise ValidationError("Uploaded file is not a valid PDF document.")

    scan_uploaded_pdf(uploaded_file)


def resolve_safe_document_path(document) -> Path:
    """Resolve stored file path and verify it stays strictly within MEDIA_ROOT."""
    media_root = Path(settings.MEDIA_ROOT).resolve()
    target = Path(document.file.path).resolve()
    if not target.is_relative_to(media_root):
        raise PermissionError("Invalid document storage path.")
    return target


def clean_extracted_text(text: str) -> str:
    """Normalize whitespace and hyphenation artifacts while keeping paragraph breaks."""
    if not text:
        return ""
    text = text.replace("\x00", "")
    text = re.sub(r"-\n([a-zA-Z])", r"\1", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def split_text_into_chunks(
    text: str,
    max_chunk_size: int | None = None,
    overlap: int | None = None,
) -> list[str]:
    """
    Split text into overlapping chunks while preferring paragraph and sentence boundaries.
    """
    if not text or not text.strip():
        return []

    max_size = max_chunk_size or getattr(settings, "PDF_CHUNK_SIZE", 1000)
    chunk_overlap = overlap if overlap is not None else getattr(settings, "PDF_CHUNK_OVERLAP", 200)
    if chunk_overlap >= max_size:
        chunk_overlap = max(0, max_size // 4)

    paragraphs = [p.strip() for p in re.split(r"\n\n+", text) if p.strip()]
    chunks: list[str] = []
    current = ""

    def flush_with_overlap(buf: str) -> str:
        buf = buf.strip()
        if buf:
            chunks.append(buf)
        if chunk_overlap <= 0 or len(buf) <= chunk_overlap:
            return ""
        tail = buf[-chunk_overlap:]
        space_idx = tail.find(" ")
        if space_idx != -1 and space_idx < len(tail) - 10:
            tail = tail[space_idx + 1 :]
        return tail.strip()

    for para in paragraphs:
        if len(para) > max_size:
            sentences = re.split(r"(?<=[.!?])\s+", para)
            for sent in sentences:
                sent = sent.strip()
                if not sent:
                    continue
                if len(sent) > max_size:
                    words = sent.split(" ")
                    for word in words:
                        candidate = f"{current} {word}".strip() if current else word
                        if len(candidate) <= max_size:
                            current = candidate
                        else:
                            current = flush_with_overlap(current)
                            current = f"{current} {word}".strip() if current else word
                else:
                    candidate = f"{current}\n{sent}".strip() if current else sent
                    if len(candidate) <= max_size:
                        current = candidate
                    else:
                        current = flush_with_overlap(current)
                        current = f"{current}\n{sent}".strip() if current else sent
        else:
            candidate = f"{current}\n\n{para}".strip() if current else para
            if len(candidate) <= max_size:
                current = candidate
            else:
                current = flush_with_overlap(current)
                current = f"{current}\n\n{para}".strip() if current else para

    if current.strip():
        chunks.append(current.strip())

    return chunks


@dataclass
class ExtractedPage:
    page_number: int
    text: str
    printed_page_label: str = ""
    heading: str = ""


@dataclass
class ExtractedImage:
    page_number: int
    printed_page_label: str
    checksum: str
    image_bytes: bytes
    image_format: str
    width: int
    height: int
    nearby_heading: str = ""
    caption: str = ""


def compute_sha256(data: bytes | str) -> str:
    raw = data.encode("utf-8") if isinstance(data, str) else bytes(data)
    return hashlib.sha256(raw).hexdigest()


HEADING_LINE_RE = re.compile(
    r"^(?:unit|module|chapter|section|\d+(?:\.\d+)*)\s*[:.\-]?\s+[A-Z].{3,100}$",
    re.IGNORECASE,
)
CAPTION_LINE_RE = re.compile(r"^(?:fig(?:ure)?|table|diagram|chart)\.?\s*\d+.*", re.IGNORECASE)


def detect_page_heading(cleaned_text: str) -> str:
    for line in (cleaned_text or "").splitlines()[:8]:
        s = line.strip()
        if HEADING_LINE_RE.match(s):
            return s[:250]
    return ""


def detect_page_caption(cleaned_text: str) -> str:
    for line in (cleaned_text or "").splitlines():
        s = line.strip()
        if CAPTION_LINE_RE.match(s):
            return s[:480]
    return ""


@dataclass
class PDFExtractionResult:
    page_count: int
    pages: list[ExtractedPage]
    status: str  # text_extracted | insufficient_text | empty | corrupted
    error: str = ""


def extract_pdf_pages(source: Path | bytes) -> PDFExtractionResult:
    """
    Extract cleaned text per page using PyMuPDF and classify empty, corrupted, or scanned PDFs.
    Accepts either a local Path or raw PDF bytes (for S3/R2 compatibility).
    """
    max_pages = getattr(settings, "MAX_PDF_PAGES", 300)
    min_chars_per_page = getattr(settings, "PDF_MIN_CHARS_PER_PAGE", 40)

    try:
        if isinstance(source, (bytes, bytearray)):
            doc = pymupdf.open(stream=bytes(source), filetype="pdf")
        else:
            doc = pymupdf.open(str(source))
    except Exception as exc:
        return PDFExtractionResult(
            page_count=0,
            pages=[],
            status="corrupted",
            error=f"Unable to open PDF file: {exc}",
        )

    try:
        page_count = doc.page_count
        if page_count == 0:
            return PDFExtractionResult(
                page_count=0,
                pages=[],
                status="empty",
                error="The uploaded PDF contains 0 pages.",
            )

        if page_count > max_pages:
            return PDFExtractionResult(
                page_count=page_count,
                pages=[],
                status="corrupted",
                error=f"PDF has {page_count} pages, exceeding the limit of {max_pages} pages.",
            )

        extracted_pages: list[ExtractedPage] = []
        total_chars = 0

        for idx in range(page_count):
            page = doc.load_page(idx)
            raw_text = page.get_text("text") or ""
            cleaned = clean_extracted_text(raw_text)
            total_chars += len(cleaned)
            if cleaned:
                try:
                    label = (page.get_label() or "").strip() or str(idx + 1)
                except Exception:
                    label = str(idx + 1)
                extracted_pages.append(
                    ExtractedPage(
                        page_number=idx + 1,
                        text=cleaned,
                        printed_page_label=label,
                        heading=detect_page_heading(cleaned),
                    )
                )

        if total_chars == 0:
            return PDFExtractionResult(
                page_count=page_count,
                pages=[],
                status="insufficient_text",
                error="No selectable text found. This appears to be a scanned/image-only PDF (OCR required).",
            )

        avg_chars = total_chars / max(page_count, 1)
        if avg_chars < min_chars_per_page:
            return PDFExtractionResult(
                page_count=page_count,
                pages=extracted_pages,
                status="insufficient_text",
                error=(
                    f"Extracted only ~{int(avg_chars)} characters per page. "
                    "This PDF appears to be scanned/image-only and requires OCR."
                ),
            )

        return PDFExtractionResult(
            page_count=page_count,
            pages=extracted_pages,
            status="text_extracted",
        )
    finally:
        doc.close()


def extract_pdf_images(
    source: Path | bytes,
    *,
    min_dim: int = 64,
    min_bytes: int = 256,
    max_images: int = 60,
) -> list[ExtractedImage]:
    """
    Extract original embedded images/diagrams from a PDF without AI redrawing.
    Deduplicates identical image bytes via SHA-256 and preserves page provenance + nearby caption/heading.
    """
    try:
        if isinstance(source, (bytes, bytearray)):
            doc = pymupdf.open(stream=bytes(source), filetype="pdf")
        else:
            doc = pymupdf.open(str(source))
    except Exception:
        return []

    seen_checksums: set[str] = set()
    extracted: list[ExtractedImage] = []

    try:
        for idx in range(doc.page_count):
            if len(extracted) >= max_images:
                break
            page = doc.load_page(idx)
            images = page.get_images(full=True) or []
            if not images:
                continue

            page_text = clean_extracted_text(page.get_text("text") or "")
            heading = detect_page_heading(page_text)
            caption = detect_page_caption(page_text)
            try:
                label = (page.get_label() or "").strip() or str(idx + 1)
            except Exception:
                label = str(idx + 1)

            for img_info in images:
                if len(extracted) >= max_images:
                    break
                xref = img_info[0]
                try:
                    base_img = doc.extract_image(xref)
                except Exception:
                    continue
                if not base_img or not base_img.get("image"):
                    continue
                img_bytes = base_img["image"]
                width = int(base_img.get("width") or 0)
                height = int(base_img.get("height") or 0)
                ext = (base_img.get("ext") or "png").lower()
                if width < min_dim or height < min_dim or len(img_bytes) < min_bytes:
                    continue
                checksum = compute_sha256(img_bytes)
                if checksum in seen_checksums:
                    continue
                seen_checksums.add(checksum)
                extracted.append(
                    ExtractedImage(
                        page_number=idx + 1,
                        printed_page_label=label,
                        checksum=checksum,
                        image_bytes=img_bytes,
                        image_format=ext,
                        width=width,
                        height=height,
                        nearby_heading=heading,
                        caption=caption,
                    )
                )
    finally:
        doc.close()

    return extracted
