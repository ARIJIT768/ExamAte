import io
import json
import socket
import zipfile
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command

from documents.docling_service import ExtractedChunkRecord, ExtractedFigureMeta
from documents.models import Document, DocumentChunk, DocumentVersion, ImageAsset, ProcessingJob
from documents.url_import import UrlImportError, download_pdf_from_url, validate_safe_pdf_url
from fixtures.generate_docling_fixtures import (
    build_corrupt_pdf,
    build_diagram_pdf,
    build_empty_pdf,
    build_headings_pdf,
    build_mixed_pdf,
    build_multipage_header_footer_pdf,
    build_scanned_pdf,
    build_table_pdf,
    make_diagram_png_bytes,
)
from tests.conftest import auth_client


@pytest.fixture
def admin_user(db):
    from django.contrib.auth import get_user_model

    User = get_user_model()
    return User.objects.create_user(
        email="ingestion.admin@makaut.ac.in",
        password="AdminStrongPassword!123",
        full_name="Ingestion Admin",
        role="admin",
        is_staff=True,
        dpdp_consent_accepted=True,
        is_adult_attested=True,
    )


def _forbid_external_ai(monkeypatch):
    def _fail(*args, **kwargs):
        raise AssertionError("External AI / embedding API must NOT be called during PDF ingestion!")

    monkeypatch.setattr("ai_engine.client.generate_embeddings_batch", _fail)
    monkeypatch.setattr("ai_engine.client.generate_embedding", _fail)
    monkeypatch.setattr("documents.tasks.generate_embeddings_batch", _fail)


@pytest.mark.django_db
def test_ingestion_auth_validation_and_queue_response(monkeypatch, tmp_path, student_a):
    _forbid_external_ai(monkeypatch)
    # Unauthenticated request rejected
    from rest_framework.test import APIClient

    anon = APIClient()
    assert anon.get("/api/ingestion/documents/").status_code == 401

    client = auth_client(student_a)
    # Reject invalid magic bytes & non-PDF
    bad_txt = SimpleUploadedFile("notes.txt", b"plain text", content_type="text/plain")
    assert client.post("/api/ingestion/documents/", {"file": bad_txt}, format="multipart").status_code == 400
    bad_pdf = SimpleUploadedFile("bad.pdf", b"NOT_A_PDF", content_type="application/pdf")
    assert client.post("/api/ingestion/documents/", {"file": bad_pdf}, format="multipart").status_code == 400

    # Mock Celery delay to verify 202 Accepted queuing semantics without running conversion inline
    queued_calls = []

    class FakeAsync:
        id = "celery-task-123"

    def fake_delay(*args, **kwargs):
        queued_calls.append((args, kwargs))
        return FakeAsync()

    monkeypatch.setattr("documents.ingestion_views.ingest_document_with_docling_task.delay", fake_delay)
    pdf_path = build_headings_pdf(tmp_path / "headings.pdf")
    upload = SimpleUploadedFile("headings.pdf", pdf_path.read_bytes(), content_type="application/pdf")
    res = client.post(
        "/api/ingestion/documents/",
        {"file": upload, "profile": "digital_pdf_fast", "title": "DBMS Headings"},
        format="multipart",
    )
    assert res.status_code == 202
    assert res.data["job"]["celery_task_id"] == "celery-task-123"
    assert res.data["status_url"].startswith("/api/ingestion/jobs/")
    assert len(queued_calls) == 1

    # Poll job endpoint
    job_res = client.get(res.data["status_url"])
    assert job_res.status_code == 200
    assert job_res.data["status"] == "queued"


@pytest.mark.django_db
def test_ssrf_url_import_security_and_permissions(monkeypatch, settings, tmp_path, student_a, admin_user):
    _forbid_external_ai(monkeypatch)
    # Ordinary student cannot submit URL imports
    student_client = auth_client(student_a)
    res_stu = student_client.post("/api/ingestion/import-url/", {"url": "https://example.org/test.pdf"}, format="json")
    assert res_stu.status_code == 403

    # SSRF protections block http, embedded credentials, localhost, private & metadata IPs
    for bad_url in [
        "http://example.org/book.pdf",
        "https://user:pass@example.org/book.pdf",
        "https://localhost/secret.pdf",
        "https://127.0.0.1/secret.pdf",
        "https://169.254.169.254/latest/meta-data",
        "https://10.0.0.5/internal.pdf",
    ]:
        with pytest.raises(UrlImportError):
            validate_safe_pdf_url(bad_url)

    # DNS resolving to private IP is also rejected
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda host, port, type=0: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("192.168.1.50", 443))],
    )
    with pytest.raises(UrlImportError):
        validate_safe_pdf_url("https://evil-rebind.example.org/book.pdf")

    # Domain allowlist restriction
    settings.INGESTION_URL_DOMAIN_ALLOWLIST = ["open.umn.edu"]
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda host, port, type=0: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))],
    )
    with pytest.raises(UrlImportError):
        validate_safe_pdf_url("https://untrusted.example.org/book.pdf")
    assert validate_safe_pdf_url("https://open.umn.edu/textbook.pdf") == "https://open.umn.edu/textbook.pdf"

    # Redirect hop to private IP is rejected
    class FakeRedirectResp:
        status_code = 302
        headers = {"Location": "https://127.0.0.1/internal.pdf"}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def stream(self, method, url, headers=None):
            return FakeRedirectResp()

    monkeypatch.setattr("documents.url_import.httpx.Client", FakeClient)
    with pytest.raises(UrlImportError):
        download_pdf_from_url("https://open.umn.edu/redirect.pdf", tmp_path / "out.pdf")

    # Admin URL import validation rejects bad URL cleanly via API
    admin_client = auth_client(admin_user)
    res_bad = admin_client.post(
        "/api/ingestion/import-url/",
        {"url": "https://169.254.169.254/meta.pdf"},
        format="json",
    )
    assert res_bad.status_code == 400


@pytest.mark.django_db
def test_docling_end_to_end_artifacts_images_chunking_zip_and_privacy(
    monkeypatch, settings, tmp_path, student_a, student_b, admin_user
):
    _forbid_external_ai(monkeypatch)
    # Keep test offline-safe if HF tokenizer cache isn't preloaded, while still running real Docling conversion
    settings.CELERY_TASK_ALWAYS_EAGER = True

    diagram_pdf = build_diagram_pdf(tmp_path / "diagram_chapter.pdf")
    table_pdf = build_table_pdf(tmp_path / "algorithms_table.pdf")
    headings_pdf = build_headings_pdf(tmp_path / "dbms_headings.pdf")
    multipage_pdf = build_multipage_header_footer_pdf(tmp_path / "os_multipage.pdf")
    scanned_pdf = build_scanned_pdf(tmp_path / "fourier_scanned.pdf")
    mixed_pdf = build_mixed_pdf(tmp_path / "lti_mixed.pdf")

    client_a = auth_client(student_a)
    client_b = auth_client(student_b)

    # 1. Convert diagram PDF (real Docling + PyMuPDF image verification)
    res_diag = client_a.post(
        "/api/ingestion/documents/",
        {
            "file": SimpleUploadedFile("diagram_chapter.pdf", diagram_pdf.read_bytes(), content_type="application/pdf"),
            "profile": "digital_pdf_fast",
            "retain_source_pdf": "true",
        },
        format="multipart",
    )
    assert res_diag.status_code == 202
    doc_id = res_diag.data["document"]["id"]
    doc = Document.objects.get(id=doc_id)
    assert doc.processing_status == Document.ProcessingStatus.COMPLETED
    assert doc.current_version == 1

    ver = DocumentVersion.objects.get(document=doc, version_number=1)
    assert ver.page_count == 1
    assert ver.chunk_count >= 1
    assert ver.picture_count >= 1
    assert default_storage.exists(ver.json_artifact_key)
    assert default_storage.exists(ver.markdown_artifact_key)
    assert default_storage.exists(ver.chunks_artifact_key)
    assert default_storage.exists(ver.manifest_artifact_key)

    md_bytes = default_storage.open(ver.markdown_artifact_key, "rb").read().decode("utf-8")
    json_bytes = default_storage.open(ver.json_artifact_key, "rb").read().decode("utf-8")
    assert len(md_bytes.strip()) > 0
    assert len(json_bytes.strip()) > 0
    assert "data:image/" not in md_bytes
    assert "data:image/" not in json_bytes

    # Chunks preserve provenance without embeddings
    chunks = list(DocumentChunk.objects.filter(document=doc, document_version=ver).order_by("chunk_index"))
    assert len(chunks) >= 1
    assert chunks[0].page_start == 1
    assert chunks[0].embedding == []
    assert chunks[0].embedding_model == "pending:unembedded"

    # Extracted ImageAsset exists & Markdown reference resolves
    assets = list(ImageAsset.objects.filter(document=doc, document_version=ver))
    assert len(assets) >= 1
    assert f"images/{assets[0].id}.{assets[0].image_format}" in md_bytes

    # Artifacts API + ZIP download with relative image paths
    art_res = client_a.get(f"/api/ingestion/documents/{doc_id}/artifacts/")
    assert art_res.status_code == 200
    assert len(art_res.data["images"]) >= 1
    zip_res = client_a.get(f"/api/ingestion/documents/{doc_id}/artifacts/?download=zip")
    assert zip_res.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zip_res.content)) as zf:
        names = set(zf.namelist())
        assert {"document.json", "document.md", "chunks.jsonl", "manifest.json"}.issubset(names)
        assert f"images/{assets[0].id}.{assets[0].image_format}" in names

    # Private document & asset isolation against Student B
    assert client_b.get(f"/api/ingestion/documents/{doc_id}/").status_code == 403
    assert client_b.get(f"/api/ingestion/documents/{doc_id}/artifacts/").status_code == 403
    assert client_b.get(f"/api/ingestion/documents/{doc_id}/assets/{assets[0].id}/").status_code == 403

    # Reprocessing with a new pipeline version creates v2 without overwriting v1
    rep_res = client_a.post(
        f"/api/ingestion/documents/{doc_id}/reprocess/",
        {"profile": "balanced", "pipeline_version": "docling-2-v2", "force": True},
        format="json",
    )
    assert rep_res.status_code == 202
    doc.refresh_from_db()
    assert doc.current_version == 2
    assert DocumentVersion.objects.filter(document=doc).count() == 2
    assert default_storage.exists(ver.markdown_artifact_key)  # v1 preserved

    # 2. Verify Table, Headings, Multi-page, Scanned OCR, and Mixed PDFs also convert cleanly
    for label, p, prof in [
        ("table", table_pdf, "digital_pdf_fast"),
        ("headings", headings_pdf, "digital_pdf_fast"),
        ("multipage", multipage_pdf, "digital_pdf_fast"),
        ("scanned", scanned_pdf, "scanned_pdf"),
        ("mixed", mixed_pdf, "balanced"),
    ]:
        r = client_a.post(
            "/api/ingestion/documents/",
            {
                "file": SimpleUploadedFile(f"{label}.pdf", p.read_bytes(), content_type="application/pdf"),
                "profile": prof,
            },
            format="multipart",
        )
        assert r.status_code == 202, f"{label} upload failed: {r.data}"
        d = Document.objects.get(id=r.data["document"]["id"])
        assert d.processing_status in (
            Document.ProcessingStatus.COMPLETED,
            Document.ProcessingStatus.PARTIAL_SUCCESS,
        ), f"{label} status={d.processing_status} err={d.processing_error}"
        assert d.chunk_count >= 1


@pytest.mark.django_db
def test_partial_success_corrupt_empty_and_batch_ingest_command(monkeypatch, settings, tmp_path):
    _forbid_external_ai(monkeypatch)
    settings.CELERY_TASK_ALWAYS_EAGER = True

    folder = tmp_path / "books"
    sub = folder / "cs"
    sub.mkdir(parents=True)
    good = build_headings_pdf(sub / "good_notes.pdf")
    (sub / "good_notes_duplicate.pdf").write_bytes(good.read_bytes())
    build_corrupt_pdf(sub / "corrupt.pdf")
    build_empty_pdf(sub / "empty.pdf")

    # Dry-run creates zero DB rows
    out_dry = io.StringIO()
    call_command("ingest_pdfs", path=str(folder), dry_run=True, stdout=out_dry)
    assert Document.objects.count() == 0
    assert "queued=3" in out_dry.getvalue() and "rejected=1" in out_dry.getvalue()

    # Real batch run continues cleanly when corrupt/empty PDFs fail and skips duplicate sha256 on second run
    out_real = io.StringIO()
    err_real = io.StringIO()
    call_command(
        "ingest_pdfs",
        path=str(folder),
        profile="digital_pdf_fast",
        retain_source=True,
        stdout=out_real,
        stderr=err_real,
    )
    summary1 = out_real.getvalue()
    assert "Batch summary:" in summary1
    assert DocumentVersion.objects.filter(status=DocumentVersion.Status.COMPLETED).count() >= 1

    # Second run skips already-indexed SHA-256 PDFs
    out_second = io.StringIO()
    call_command("ingest_pdfs", path=str(folder), profile="digital_pdf_fast", stdout=out_second)
    assert "skipped=" in out_second.getvalue()

    # Partial success handling in task
    doc = Document.objects.filter(processing_status=Document.ProcessingStatus.COMPLETED).first()
    assert doc is not None

    from documents.docling_service import DoclingConversionOutput
    from documents.tasks import ingest_document_with_docling_task

    fake_out = DoclingConversionOutput(
        status="partial_success",
        docling_version="2.159.2",
        pipeline_version="docling-2-partial",
        profile="balanced",
        page_count=3,
        extracted_char_count=120,
        table_count=0,
        picture_count=0,
        chunk_count=1,
        warnings=["Some pages could not be converted cleanly; partial outputs retained."],
        errors=["Page 2: OCR timeout"],
        failed_pages=[2],
        stats={"elapsed_seconds": 0.4, "failed_pages": [2]},
        json_artifact_key="documents/fake/document.json",
        markdown_artifact_key="documents/fake/document.md",
        chunks_artifact_key="documents/fake/chunks.jsonl",
        manifest_artifact_key="documents/fake/manifest.json",
        figures=[],
        chunks=[
            ExtractedChunkRecord(
                chunk_index=0,
                text="Partial conversion chunk from page 1.",
                contextualized_text="Unit 1 > Partial conversion chunk from page 1.",
                heading_path=["Unit 1"],
                pages=[1],
                page_start=1,
                page_end=1,
                chunk_type="paragraph",
                token_estimate=6,
                tokenizer_name="test",
                linked_asset_ids=[],
            )
        ],
        manifest={},
    )
    monkeypatch.setattr("documents.docling_service.run_docling_pipeline", lambda **kwargs: fake_out)
    res = ingest_document_with_docling_task(
        str(doc.id),
        profile="balanced",
        pipeline_version="docling-2-partial",
        retain_source_pdf=True,
        force_reprocess=True,
    )
    assert res["status"] == "partial_success"
    doc.refresh_from_db()
    assert doc.processing_status == Document.ProcessingStatus.PARTIAL_SUCCESS
