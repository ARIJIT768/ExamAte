from base64 import b64encode
from datetime import datetime, timezone as dt_timezone
from html import escape
from io import BytesIO
import logging
from pathlib import Path
import re

from jinja2 import Environment, FileSystemLoader, select_autoescape

logger = logging.getLogger(__name__)

CODE_BLOCK_RE = re.compile(r"```([a-zA-Z0-9_+-]*)\n(.*?)```", re.DOTALL)
DISCLAIMER_TEXT = "Practice Material - AI-Generated from Study Sources (Not Official MAKAUT Paper)"

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates" / "exports"
_JINJA_ENV = Environment(
    loader=FileSystemLoader(str(TEMPLATES_DIR)),
    autoescape=select_autoescape(["html", "xml"]),
)


def format_rich_text_html(text: str) -> str:
    """Escape HTML safely and syntax-highlight fenced code blocks with Pygments."""
    if not text:
        return ""
    try:
        from pygments import highlight
        from pygments.formatters import HtmlFormatter
        from pygments.lexers import TextLexer, get_lexer_by_name

        formatter = HtmlFormatter(noclasses=True, style="friendly")
    except Exception:
        highlight = None
        formatter = None

    parts: list[str] = []
    last_end = 0
    for match in CODE_BLOCK_RE.finditer(text):
        plain = text[last_end : match.start()]
        if plain:
            parts.append(escape(plain).replace("\n", "<br/>"))
        lang = (match.group(1) or "text").strip()
        code = match.group(2)
        if highlight and formatter:
            try:
                lexer = get_lexer_by_name(lang) if lang else TextLexer()
            except Exception:
                lexer = TextLexer()
            parts.append(highlight(code, lexer, formatter))
        else:
            parts.append(f"<pre><code>{escape(code)}</code></pre>")
        last_end = match.end()

    tail = text[last_end:]
    if tail:
        parts.append(escape(tail).replace("\n", "<br/>"))
    return "".join(parts)


def _group_paper_sections(paper) -> list[dict]:
    grouped: dict[int, dict] = {}
    for item in paper.items.order_by("section_index", "question_number"):
        sec = grouped.setdefault(
            item.section_index,
            {
                "name": item.section_name,
                "instructions": item.section_instructions,
                "required_attempts": item.required_attempts,
                "marks_each": item.marks,
                "questions": [],
            },
        )
        sec["questions"].append(
            {
                "question_number": item.question_number,
                "question_html": format_rich_text_html(item.question_text),
                "question_text": item.question_text,
                "marks": item.marks,
                "unit_number": item.unit_number,
                "options": item.options or [],
                "correct_answer_html": format_rich_text_html(item.correct_answer),
                "correct_answer": item.correct_answer,
                "marking_rubric": item.marking_rubric or [],
                "source_chunk_ids": item.source_chunk_ids or [],
            }
        )
    return [grouped[idx] for idx in sorted(grouped.keys())]


def _render_figures_html(resolved_assets: list) -> str:
    """Render permitted original ImageAssets with preserved aspect ratio, caption, and attribution."""
    if not resolved_assets:
        return ""
    blocks = [
        '<section style="margin-top:20px;page-break-inside:avoid;">',
        '<h3 style="font-size:14px;color:#0f172a;margin-bottom:8px;">Referenced Source Figures</h3>',
    ]
    for idx, asset in enumerate(resolved_assets, start=1):
        try:
            with asset.image_file.open("rb") as fh:
                raw_bytes = fh.read()
        except Exception:
            continue
        b64 = b64encode(raw_bytes).decode("ascii")
        fmt = escape((asset.image_format or "png").lower())
        caption = escape(asset.caption or asset.nearby_heading or f"Diagram from page {asset.page_number}")
        source_title = escape(asset.document.original_filename)
        page_lbl = escape(asset.printed_page_label or str(asset.page_number))
        blocks.append(
            '<figure style="border:1px solid #cbd5e1;padding:10px;margin:0 0 12px 0;page-break-inside:avoid;">'
            f'<img src="data:image/{fmt};base64,{b64}" style="max-width:100%;max-height:260px;height:auto;display:block;margin:0 auto;" />'
            f'<figcaption style="font-size:11px;color:#475569;margin-top:6px;text-align:center;">'
            f'Figure {idx} — {caption}. Source: {source_title}, p. {page_lbl}.</figcaption>'
            "</figure>"
        )
    blocks.append("</section>")
    return "\n".join(blocks)


def render_export_html(export_job, resolved_assets: list | None = None) -> str:
    """Render deterministic versioned HTML for Question Paper, Answer Key, or Revision Notes."""
    html_out = ""
    if export_job.export_type in ("question_paper", "answer_key") and export_job.question_paper:
        paper = export_job.question_paper
        sections = _group_paper_sections(paper)
        template_name = (
            "answer_key.html"
            if export_job.export_type == "answer_key"
            else "question_paper.html"
        )
        template = _JINJA_ENV.get_template(template_name)
        html_out = template.render(
            job=export_job,
            paper=paper,
            sections=sections,
            disclaimer=DISCLAIMER_TEXT,
        )

    elif export_job.export_type == "revision_notes" and export_job.generated_note:
        note = export_job.generated_note
        content = note.content_json or {}
        template = _JINJA_ENV.get_template("revision_notes.html")
        html_out = template.render(
            job=export_job,
            note=note,
            content=content,
            concepts_html=[format_rich_text_html(c) for c in content.get("core_concepts", [])],
            formulas_html=[format_rich_text_html(f) for f in content.get("key_formulas_or_algorithms", [])],
            examples_html=[format_rich_text_html(e) for e in content.get("worked_examples", [])],
            disclaimer=DISCLAIMER_TEXT,
        )
    else:
        raise ValueError("Export job is missing the linked QuestionPaper or GeneratedNote.")

    if resolved_assets and export_job.export_type in ("answer_key", "revision_notes"):
        figures_html = _render_figures_html(resolved_assets)
        if figures_html:
            if "</body>" in html_out:
                html_out = html_out.replace("</body>", f"{figures_html}</body>")
            else:
                html_out = f"{html_out}\n{figures_html}"

    return html_out


def _render_reportlab_fallback(title: str, lines: list[str]) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    y = height - 50
    c.setFont("Helvetica-Bold", 14)
    c.drawString(45, y, title[:90])
    y -= 22
    c.setFont("Helvetica-Oblique", 8)
    c.drawString(45, y, DISCLAIMER_TEXT)
    y -= 24
    c.setFont("Helvetica", 10)
    for line in lines:
        if y < 55:
            c.showPage()
            y = height - 50
            c.setFont("Helvetica", 10)
        c.drawString(45, y, str(line)[:105])
        y -= 15
    c.save()
    return buf.getvalue()


def build_export_manifest(export_job, resolved_assets: list | None = None, warnings: list[str] | None = None) -> dict:
    """Build an auditable export manifest with source provenance, asset IDs, and validation warnings."""
    chunk_ids: list[str] = []
    ai_model = ""
    if export_job.question_paper:
        ai_model = export_job.question_paper.ai_model
        for item in export_job.question_paper.items.all():
            chunk_ids.extend(item.source_chunk_ids or [])
    elif export_job.generated_note:
        ai_model = export_job.generated_note.ai_model
        chunk_ids.extend(export_job.generated_note.source_chunk_ids or [])

    unique_chunk_ids = list(dict.fromkeys(str(cid) for cid in chunk_ids if cid))
    source_docs: list[dict] = []
    if unique_chunk_ids:
        from documents.models import DocumentChunk

        seen_docs: dict[str, dict] = {}
        for ch in (
            DocumentChunk.objects.filter(id__in=unique_chunk_ids)
            .select_related("document")
            .order_by("page_number")
        ):
            did = str(ch.document_id)
            entry = seen_docs.setdefault(
                did,
                {
                    "document_id": did,
                    "title": ch.document.original_filename,
                    "content_sha256": ch.document.content_sha256,
                    "pages": [],
                },
            )
            if ch.page_number not in entry["pages"]:
                entry["pages"].append(ch.page_number)
        source_docs = list(seen_docs.values())

    return {
        "export_id": str(export_job.id),
        "export_type": export_job.export_type,
        "template_version": export_job.template_version,
        "disclaimer": DISCLAIMER_TEXT,
        "ai_model": ai_model,
        "source_chunk_count": len(unique_chunk_ids),
        "source_documents": source_docs,
        "asset_ids": [str(a.id) for a in (resolved_assets or [])],
        "validation_warnings": warnings or [],
        "rendered_at": datetime.now(dt_timezone.utc).isoformat(),
    }


def resolve_permitted_export_assets(export_job) -> tuple[list, list[str]]:
    """
    Resolve original ImageAssets linked to cited chunks on the export owner's permitted documents,
    enforcing allow_redistribution and skipping unavailable assets cleanly.
    """
    from documents.models import DocumentChunk, ImageAsset
    from documents.permissions import get_accessible_documents_queryset

    chunk_ids: list[str] = []
    if export_job.question_paper:
        for item in export_job.question_paper.items.all():
            chunk_ids.extend(item.source_chunk_ids or [])
    elif export_job.generated_note:
        chunk_ids.extend(export_job.generated_note.source_chunk_ids or [])

    if not chunk_ids:
        return [], []

    accessible_doc_ids = set(
        get_accessible_documents_queryset(export_job.owner).values_list("id", flat=True)
    )
    chunks = DocumentChunk.objects.filter(
        id__in=chunk_ids,
        document_id__in=accessible_doc_ids,
    ).values_list("document_id", "page_number")
    pairs = {(did, p) for did, p in chunks}
    if not pairs:
        return [], []

    assets = list(
        ImageAsset.objects.filter(
            document_id__in=[d for d, _ in pairs],
            page_number__in=[p for _, p in pairs],
        ).select_related("document")[:6]
    )
    permitted: list = []
    warnings: list[str] = []
    for asset in assets:
        if (asset.document_id, asset.page_number) not in pairs:
            continue
        if not asset.allow_redistribution:
            warnings.append(f"Asset {asset.id} omitted due to redistribution restriction.")
            continue
        permitted.append(asset)
    return permitted, warnings


def render_export_pdf_bytes(export_job, resolved_assets: list | None = None) -> bytes:
    """Render deterministic PDF bytes via WeasyPrint HTML/CSS with ReportLab fallback."""
    html = render_export_html(export_job, resolved_assets=resolved_assets)
    try:
        from weasyprint import HTML

        return HTML(string=html).write_pdf()
    except Exception as exc:
        logger.warning("WeasyPrint unavailable (%s); using ReportLab fallback.", exc)
        lines = []
        if export_job.question_paper:
            for sec in _group_paper_sections(export_job.question_paper):
                lines.append(f"=== {sec['name']} ===")
                for q in sec["questions"]:
                    lines.append(f"{q['question_number']} ({q['marks']}m): {q['question_text']}")
        elif export_job.generated_note:
            c = export_job.generated_note.content_json or {}
            lines.extend(c.get("core_concepts", []))
        return _render_reportlab_fallback(export_job.title, lines)
