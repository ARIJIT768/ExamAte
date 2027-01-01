import hashlib
import hmac
import json

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command

from accounts.models import User
from academics.models import Regulation, Unit
from ai_gateway.ledger import get_or_create_usage_account
from documents.models import ChunkEmbedding, Document
from documents.services import EICAR_SIGNATURE
from tests.conftest import (
    auth_client,
    build_image_only_pdf_bytes,
    build_text_pdf_bytes,
    deterministic_embedding,
    make_uploaded_pdf,
)


@pytest.mark.django_db
def test_email_verification_gate_and_dpdp_consent_and_deletion(settings, makaut_data):
    from rest_framework.test import APIClient

    client = APIClient()

    # Reject explicit DPDP consent = False or under-18 attestation = False
    bad_dpdp = client.post(
        "/api/auth/register/",
        {
            "full_name": "Minor User",
            "email": "minor@makaut.edu",
            "password": "StrongPassword99!",
            "college_name": "IEM",
            "dpdp_consent_accepted": False,
        },
        format="json",
    )
    assert bad_dpdp.status_code == 400

    # Valid registration issues verification token (exposed in response only when DEBUG=True)
    reg = client.post(
        "/api/auth/register/",
        {
            "full_name": "Riya Das",
            "email": "riya@makaut.edu",
            "password": "StrongPassword99!",
            "college_name": "Heritage Institute of Technology",
            "dpdp_consent_accepted": True,
            "is_adult_attested": True,
        },
        format="json",
    )
    assert reg.status_code == 201
    assert "dev_verification_token" not in reg.data  # DEBUG=False in test runner
    from accounts.models import EmailVerificationToken

    token = EmailVerificationToken.objects.get(user__email="riya@makaut.edu").token
    access = reg.data["access"]
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

    # When REQUIRE_EMAIL_VERIFICATION_FOR_AI=True, unverified user is blocked from AI tools
    settings.REQUIRE_EMAIL_VERIFICATION_FOR_AI = True
    blocked = client.post("/api/ai/summarise/", {"topic": "AVL"}, format="json")
    assert blocked.status_code == 403

    # Verify email unlocks AI gate
    ver = client.post("/api/auth/verify-email/", {"token": token}, format="json")
    assert ver.status_code == 200
    assert ver.data["is_email_verified"] is True

    # DPDP privacy summary
    priv = client.get("/api/auth/privacy-summary/")
    assert priv.status_code == 200
    assert priv.data["dpdp_consent_accepted"] is True
    assert len(priv.data["ai_processors"]) >= 2

    # Self-service account deletion removes user cleanly
    del_res = client.delete("/api/auth/account/", {"password": "StrongPassword99!"}, format="json")
    assert del_res.status_code == 200
    assert not User.objects.filter(email="riya@makaut.edu").exists()


@pytest.mark.django_db
def test_regulations_units_malware_ocr_streaming_and_billing(monkeypatch, settings, makaut_data, student_a):
    # Regulations and Units seeded
    assert Regulation.objects.filter(code="R2018").exists()
    assert Unit.objects.filter(subject=makaut_data["dsa"]).count() == 4

    client = auth_client(student_a)

    # Malware EICAR check rejects PDF containing test signature
    eicar_pdf = SimpleUploadedFile("eicar.pdf", b"%PDF-1.4\n" + EICAR_SIGNATURE, content_type="application/pdf")
    mal_res = client.post("/api/documents/", {"file": eicar_pdf}, format="multipart")
    assert mal_res.status_code == 400

    # Scanned PDF -> gated OCR endpoint
    monkeypatch.setattr(
        "documents.tasks.generate_embeddings_batch",
        lambda texts: [deterministic_embedding(t) for t in texts],
    )
    monkeypatch.setattr(
        "ai_engine.retrieval.generate_embedding",
        lambda q: deterministic_embedding(q),
    )

    scanned_bytes = build_image_only_pdf_bytes()
    up_scan = client.post(
        "/api/documents/",
        {"file": make_uploaded_pdf("scanned.pdf", scanned_bytes), "subject": str(makaut_data["dsa"].id)},
        format="multipart",
    )
    assert up_scan.status_code == 201
    scan_doc_id = up_scan.data["id"]
    assert Document.objects.get(id=scan_doc_id).processing_status == Document.ProcessingStatus.SCANNED_UNSUPPORTED

    # Mock OCR extraction to return extracted text
    from documents.services import ExtractedPage, PDFExtractionResult

    monkeypatch.setattr(
        "documents.tasks.extract_pdf_pages_with_ocr",
        lambda src: PDFExtractionResult(
            page_count=1,
            pages=[ExtractedPage(page_number=1, text="AVL Tree rotation restores balance factor in O(log n) time.")],
            status="text_extracted",
        ),
    )
    ocr_res = client.post(f"/api/documents/{scan_doc_id}/ocr/")
    assert ocr_res.status_code == 202
    doc = Document.objects.get(id=scan_doc_id)
    assert doc.processing_status == Document.ProcessingStatus.COMPLETED
    assert doc.ocr_applied is True
    assert ChunkEmbedding.objects.filter(chunk__document=doc).exists()
    assert get_or_create_usage_account(student_a).ocr_pages_used == 1

    # Reindex embeddings command works cleanly
    call_command("reindex_embeddings", document_id=scan_doc_id)

    # SSE Streaming chat endpoint
    monkeypatch.setattr(
        "ai_engine.services.generate_academic_response",
        lambda **kwargs: ("AVL rotations restore balance [Source: scanned.pdf, Page 1].", "cloudflare:llama"),
    )
    conv = client.post(
        "/api/chat/conversations/",
        {"title": "Stream Session", "subject": str(makaut_data["dsa"].id), "selected_document_ids": [scan_doc_id]},
        format="json",
    ).data
    stream_res = client.post(
        f"/api/chat/conversations/{conv['id']}/stream/",
        {"content": "Explain AVL rotations", "mode": "normal"},
        format="json",
    )
    assert stream_res.status_code == 200
    body = b"".join(stream_res.streaming_content).decode("utf-8")
    assert "event: meta" in body
    assert "event: token" in body
    assert "event: done" in body

    # Billing plans + checkout + verified Razorpay webhook upgrades UsageAccount to Plus
    plans_res = client.get("/api/billing/plans/")
    assert plans_res.status_code == 200
    assert any(p["slug"] == "plus-monthly" for p in plans_res.data["results"])

    checkout = client.post("/api/billing/checkout/", {"plan_slug": "plus-monthly"}, format="json")
    assert checkout.status_code == 201
    order_id = checkout.data["order"]["provider_order_id"]

    settings.RAZORPAY_WEBHOOK_SECRET = "test_secret_123"
    webhook_payload = json.dumps({"order_id": order_id, "payment_id": "pay_mock_1"}).encode("utf-8")
    sig = hmac.new(b"test_secret_123", webhook_payload, hashlib.sha256).hexdigest()

    from rest_framework.test import APIClient

    wh_client = APIClient()

    # Security check: empty secret or invalid signature must NEVER upgrade a user
    settings.RAZORPAY_WEBHOOK_SECRET = ""
    unconfigured_res = wh_client.post("/api/billing/webhook/", data=webhook_payload, content_type="application/json")
    assert unconfigured_res.status_code == 503
    assert get_or_create_usage_account(student_a).plan_tier == "free"

    settings.RAZORPAY_WEBHOOK_SECRET = "test_secret_123"
    bad_sig_res = wh_client.post(
        "/api/billing/webhook/",
        data=webhook_payload,
        content_type="application/json",
        HTTP_X_RAZORPAY_SIGNATURE="invalid_sig",
    )
    assert bad_sig_res.status_code == 400
    assert get_or_create_usage_account(student_a).plan_tier == "free"

    wh_res = wh_client.post(
        "/api/billing/webhook/",
        data=webhook_payload,
        content_type="application/json",
        HTTP_X_RAZORPAY_SIGNATURE=sig,
    )
    assert wh_res.status_code == 200
    acc = get_or_create_usage_account(student_a)
    assert acc.plan_tier == "plus"
    assert acc.monthly_credits_limit == 300
