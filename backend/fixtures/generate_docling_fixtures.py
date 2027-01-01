from io import BytesIO
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def make_diagram_png_bytes(width: int = 240, height: int = 160) -> bytes:
    """Create a multi-shape engineering block diagram PNG so layout models detect it cleanly."""
    img = Image.new("RGB", (width, height), color=(248, 250, 252))
    draw = ImageDraw.Draw(img)
    draw.rectangle([16, 20, 96, 70], outline=(30, 64, 175), width=3, fill=(219, 234, 254))
    draw.rectangle([144, 20, 224, 70], outline=(15, 118, 110), width=3, fill=(204, 251, 241))
    draw.line([96, 45, 144, 45], fill=(30, 41, 59), width=3)
    draw.ellipse([80, 96, 160, 144], outline=(180, 83, 9), width=3, fill=(254, 243, 199))
    draw.line([120, 70, 120, 96], fill=(30, 41, 59), width=2)
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def build_headings_pdf(dest: Path) -> Path:
    doc = SimpleDocTemplate(str(dest), pagesize=letter)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("Unit 1: Relational Database Design", styles["Heading1"]),
        Paragraph(
            "Database normalization eliminates redundant data and update anomalies by decomposing relations "
            "using functional dependencies.",
            styles["Normal"],
        ),
        Spacer(1, 12),
        Paragraph("1.1 Third Normal Form (3NF)", styles["Heading2"]),
        Paragraph(
            "A relation schema R is in 3NF if it is in 2NF and no non-prime attribute is transitively dependent "
            "on any candidate key.",
            styles["Normal"],
        ),
    ]
    doc.build(story)
    return dest


def build_table_pdf(dest: Path) -> Path:
    doc = SimpleDocTemplate(str(dest), pagesize=letter)
    styles = getSampleStyleSheet()
    table = Table(
        [
            ["Algorithm", "Best Case", "Worst Case", "Space"],
            ["Binary Search", "O(1)", "O(log n)", "O(1)"],
            ["Merge Sort", "O(n log n)", "O(n log n)", "O(n)"],
            ["Quick Sort", "O(n log n)", "O(n^2)", "O(log n)"],
        ]
    )
    table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
            ]
        )
    )
    doc.build(
        [
            Paragraph("Complexity Comparison Table", styles["Heading1"]),
            Spacer(1, 12),
            table,
        ]
    )
    return dest


def build_diagram_pdf(dest: Path) -> Path:
    pm = pymupdf.open()
    page = pm.new_page()
    page.insert_text(
        (72, 64),
        "Chapter 4: Control Systems Architecture\nFigure 4.1 Closed-loop feedback block diagram.",
        fontsize=12,
    )
    page.insert_image(pymupdf.Rect(72, 110, 312, 270), stream=make_diagram_png_bytes())
    pm.save(str(dest))
    pm.close()
    return dest


def _render_text_as_scanned_page_bytes(text_lines: list[str]) -> bytes:
    img = Image.new("RGB", (900, 420), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    y = 40
    for line in text_lines:
        draw.text((40, y), line, fill=(15, 23, 42))
        y += 38
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def build_scanned_pdf(dest: Path) -> Path:
    pm = pymupdf.open()
    page = pm.new_page()
    scan_png = _render_text_as_scanned_page_bytes(
        [
            "SCANNED EXAM NOTES: FOURIER TRANSFORM",
            "F(w) = integral f(t) exp(-j*w*t) dt",
            "Parseval theorem preserves signal energy.",
        ]
    )
    page.insert_image(pymupdf.Rect(40, 60, 540, 290), stream=scan_png)
    pm.save(str(dest))
    pm.close()
    return dest


def build_mixed_pdf(dest: Path) -> Path:
    pm = pymupdf.open()
    p1 = pm.new_page()
    p1.insert_text(
        (72, 72),
        "Page 1 Native Text: Linear Time-Invariant (LTI) Systems\nImpulse response h(t) characterizes an LTI system.",
        fontsize=12,
    )
    p2 = pm.new_page()
    scan_png = _render_text_as_scanned_page_bytes(["Page 2 Scanned Appendix: Laplace Transform Pairs"])
    p2.insert_image(pymupdf.Rect(40, 60, 540, 290), stream=scan_png)
    pm.save(str(dest))
    pm.close()
    return dest


def build_multipage_header_footer_pdf(dest: Path) -> Path:
    pm = pymupdf.open()
    for i in range(1, 4):
        p = pm.new_page()
        p.insert_text((72, 36), "MAKAUT Engineering Reference Manual", fontsize=9)
        p.insert_text(
            (72, 100),
            f"Section {i}: Operating Systems Scheduling\nPage {i} discusses preemptive round-robin scheduling.",
            fontsize=11,
        )
        p.insert_text((72, 760), f"Confidential Study Copy - Page {i} of 3", fontsize=9)
    pm.save(str(dest))
    pm.close()
    return dest


def build_empty_pdf(dest: Path) -> Path:
    pm = pymupdf.open()
    pm.new_page()
    pm.save(str(dest))
    pm.close()
    return dest


def build_corrupt_pdf(dest: Path) -> Path:
    dest.write_bytes(b"%PDF-1.4\n%%CORRUPT-BODY-NOT-VALID-XREF")
    return dest
