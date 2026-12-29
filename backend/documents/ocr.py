from io import BytesIO
from pathlib import Path

import pymupdf
from django.conf import settings

from .services import ExtractedPage, PDFExtractionResult, clean_extracted_text


class OCRExtractionError(Exception):
    """Raised when OCR extraction cannot run or tesseract is unavailable."""


def extract_pdf_pages_with_ocr(
    source: Path | bytes,
    max_pages: int | None = None,
    dpi: int | None = None,
) -> PDFExtractionResult:
    """
    Rasterize scanned PDF pages via PyMuPDF and run Tesseract OCR via pytesseract.
    """
    try:
        import pytesseract
        from PIL import Image
    except ImportError as exc:
        raise OCRExtractionError("OCR dependencies (pytesseract / Pillow) are not installed.") from exc

    effective_dpi = dpi or int(getattr(settings, "OCR_DPI", 200))
    page_cap = max_pages or int(getattr(settings, "MAX_PDF_PAGES", 300))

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
            error=f"Unable to open PDF for OCR: {exc}",
        )

    try:
        page_count = doc.page_count
        if page_count == 0:
            return PDFExtractionResult(page_count=0, pages=[], status="empty", error="PDF has 0 pages.")
        if page_count > page_cap:
            return PDFExtractionResult(
                page_count=page_count,
                pages=[],
                status="corrupted",
                error=f"PDF has {page_count} pages, exceeding OCR limit of {page_cap}.",
            )

        extracted_pages: list[ExtractedPage] = []
        total_chars = 0
        for idx in range(page_count):
            page = doc.load_page(idx)
            # First try selectable text if partially present, else rasterize & OCR
            text = clean_extracted_text(page.get_text("text") or "")
            if len(text) < 20:
                pix = page.get_pixmap(dpi=effective_dpi)
                img = Image.open(BytesIO(pix.tobytes("png")))
                try:
                    ocr_raw = pytesseract.image_to_string(img)
                except Exception as exc:
                    raise OCRExtractionError(
                        f"Tesseract OCR binary failed or is not installed on the server: {exc}"
                    ) from exc
                text = clean_extracted_text(ocr_raw)

            if text:
                total_chars += len(text)
                extracted_pages.append(ExtractedPage(page_number=idx + 1, text=text))

        if total_chars == 0:
            return PDFExtractionResult(
                page_count=page_count,
                pages=[],
                status="insufficient_text",
                error="OCR completed but no readable text could be detected.",
            )

        return PDFExtractionResult(
            page_count=page_count,
            pages=extracted_pages,
            status="text_extracted",
        )
    finally:
        doc.close()
