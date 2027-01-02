from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from documents.models import Document, DocumentChunk
from fixtures.generate_sample_pdf import create_sample_makaut_pdf
from tests.conftest import (
    auth_client,
    build_image_only_pdf_bytes,
    deterministic_embedding,
    make_uploaded_pdf,
)


@pytest.mark.django_db
def test_pdf_upload_validation(makaut_data, student_a):
    client = auth_client(student_a)

    # Reject non-PDF extension
    txt_file = SimpleUploadedFile("notes.txt", b"hello world", content_type="text/plain")
    res_txt = client.post("/api/documents/", {"file": txt_file}, format="multipart")
    assert res_txt.status_code == 400

    # Reject fake .pdf without %PDF- header
    fake_pdf = SimpleUploadedFile("fake.pdf", b"not a real pdf", content_type="application/pdf")
    res_fake = client.post("/api/documents/", {"file": fake_pdf}, format="multipart")
    assert res_fake.status_code == 400

    # Group visibility without explicit group_share_approved=True is rejected
    real_bytes = build_image_only_pdf_bytes()
    res_group = client.post(
        "/api/documents/",
        {
            "file": make_uploaded_pdf("group.pdf", real_bytes),
            "visibility": "group",
            "group_share_approved": "false",
        },
        format="multipart",
    )
    assert res_group.status_code == 400


@pytest.mark.django_db
def test_sample_makaut_pdf_processing_chunks_and_metadata(monkeypatch, tmp_path, makaut_data, student_a):
    monkeypatch.setattr(
        "documents.tasks.generate_embeddings_batch",
        lambda texts: [deterministic_embedding(t) for t in texts],
    )

    sample_path = create_sample_makaut_pdf(tmp_path / "sample_makaut_dsa.pdf")
    pdf_bytes = Path(sample_path).read_bytes()

    client = auth_client(student_a)
    res = client.post(
        "/api/documents/",
        {
            "file": make_uploaded_pdf("sample_makaut_dsa.pdf", pdf_bytes),
            "subject": str(makaut_data["dsa"].id),
            "document_category": "notes",
        },
        format="multipart",
    )
    assert res.status_code == 201
    doc = Document.objects.get(id=res.data["id"])
    assert doc.processing_status == Document.ProcessingStatus.COMPLETED
    assert doc.extraction_status == Document.ExtractionStatus.TEXT_EXTRACTED
    assert doc.page_count == 2
    assert doc.chunk_count >= 2

    chunks = DocumentChunk.objects.filter(document=doc).order_by("chunk_index")
    pages_covered = {c.page_number for c in chunks}
    assert pages_covered == {1, 2}
    assert chunks[0].metadata["subject_name"] == "Data Structures and Algorithms"


@pytest.mark.django_db
def test_scanned_and_corrupted_pdf_handling(makaut_data, student_a):
    client = auth_client(student_a)

    # Scanned/image-only PDF must NOT be marked completed
    scanned_bytes = build_image_only_pdf_bytes()
    res_scanned = client.post(
        "/api/documents/",
        {"file": make_uploaded_pdf("scanned_notes.pdf", scanned_bytes)},
        format="multipart",
    )
    assert res_scanned.status_code == 201
    doc_scanned = Document.objects.get(id=res_scanned.data["id"])
    assert doc_scanned.processing_status == Document.ProcessingStatus.SCANNED_UNSUPPORTED
    assert doc_scanned.extraction_status == Document.ExtractionStatus.INSUFFICIENT_TEXT

    # Corrupted PDF with %PDF- magic header but invalid body
    corrupted = make_uploaded_pdf("corrupt.pdf", b"%PDF-1.4\n%%corrupted-binary-garbage")
    res_corrupt = client.post("/api/documents/", {"file": corrupted}, format="multipart")
    assert res_corrupt.status_code == 201
    doc_corrupt = Document.objects.get(id=res_corrupt.data["id"])
    assert doc_corrupt.processing_status == Document.ProcessingStatus.FAILED
    assert doc_corrupt.extraction_status == Document.ExtractionStatus.CORRUPTED


@pytest.mark.django_db
def test_missing_gemini_api_key_fails_processing_cleanly_while_non_ai_works(settings, makaut_data, student_a):
    settings.GEMINI_API_KEY = ""
    client = auth_client(student_a)

    # Non-AI endpoints continue working normally
    assert client.get("/api/auth/profile/").status_code == 200
    assert client.get("/api/documents/").status_code == 200

    # Uploading valid text PDF without GEMINI_API_KEY records honest failure instead of faking embeddings
    sample_path = create_sample_makaut_pdf(Path(settings.MEDIA_ROOT) / "temp_sample.pdf")
    res = client.post(
        "/api/documents/",
        {"file": make_uploaded_pdf("no_key_test.pdf", sample_path.read_bytes())},
        format="multipart",
    )
    assert res.status_code == 201
    doc = Document.objects.get(id=res.data["id"])
    assert doc.extraction_status == Document.ExtractionStatus.TEXT_EXTRACTED
    assert doc.processing_status == Document.ProcessingStatus.FAILED
    assert "GEMINI_API_KEY" in doc.processing_error
