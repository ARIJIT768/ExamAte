from io import BytesIO
from PIL import Image
import pymupdf
import pytest

from ai_engine.client import generate_embedding
from ai_engine.prompts import build_context_block, pack_evidence_to_budget
from ai_engine.retrieval import RetrievedChunk, get_candidate_image_assets, validate_image_asset_ids
from documents.models import Document, DocumentChunk, ImageAsset
from exports.models import ExportJob
from exports.tasks import render_pdf_task
from generators.models import GeneratedNote
from tests.conftest import auth_client, build_text_pdf_bytes, deterministic_embedding, make_uploaded_pdf


def _build_pdf_with_diagram() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text(
        (72, 72),
        "Unit 2: Balanced Trees\nFigure 2.1 Binary Search Tree Rotation Diagram\n"
        "AVL trees maintain balance factor in {-1, 0, +1}.",
        fontsize=11,
    )
    img = Image.new("RGB", (120, 120), color=(29, 78, 216))
    buf = BytesIO()
    img.save(buf, format="PNG")
    page.insert_image(pymupdf.Rect(72, 140, 220, 288), stream=buf.getvalue())
    data = doc.tobytes()
    doc.close()
    return data


@pytest.mark.django_db
def test_sha256_deduplication_chunk_hash_reuse_and_image_asset_extraction(monkeypatch, makaut_data, student_a, student_b):
    embed_calls = {"count": 0}

    def fake_embed_batch(texts, batch_size=32):
        embed_calls["count"] += len(texts)
        return [deterministic_embedding(t) for t in texts]

    monkeypatch.setattr("documents.tasks.generate_embeddings_batch", fake_embed_batch)

    client_a = auth_client(student_a)
    pdf_bytes = _build_pdf_with_diagram()

    # 1. First upload extracts text, chunks, embeds once, and extracts original ImageAsset
    up1 = client_a.post(
        "/api/documents/",
        {
            "file": make_uploaded_pdf("bst_unit2.pdf", pdf_bytes),
            "subject": str(makaut_data["dsa"].id),
        },
        format="multipart",
    )
    assert up1.status_code == 201
    assert up1.data["ingestion_stage"] == "PUBLISHED"
    assert up1.data["image_asset_count"] == 1
    first_embed_calls = embed_calls["count"]
    assert first_embed_calls >= 1

    doc1 = Document.objects.get(id=up1.data["id"])
    assert doc1.content_sha256
    asset = ImageAsset.objects.get(document=doc1)
    assert asset.width == 120 and asset.height == 120
    assert "Figure 2.1" in asset.caption

    # 2. Second upload of identical SHA-256 PDF by same user reuses chunks & embeddings (0 new embed calls)
    up2 = client_a.post(
        "/api/documents/",
        {
            "file": make_uploaded_pdf("bst_unit2_copy.pdf", pdf_bytes),
            "subject": str(makaut_data["dsa"].id),
        },
        format="multipart",
    )
    assert up2.status_code == 201
    assert embed_calls["count"] == first_embed_calls

    # 3. Student B cannot receive Student A's private ImageAsset candidates
    chunks_a = [
        RetrievedChunk(
            chunk=ch,
            chunk_id=str(ch.id),
            document_id=str(doc1.id),
            document_name=doc1.original_filename,
            page_number=ch.page_number,
            chunk_index=ch.chunk_index,
            score=0.9,
            snippet=ch.content[:100],
        )
        for ch in doc1.chunks.all()
    ]
    assert len(get_candidate_image_assets(student_a, chunks_a)) == 1
    assert len(get_candidate_image_assets(student_b, chunks_a)) == 0
    assert validate_image_asset_ids(student_b, [str(asset.id)], [asset]) == []


@pytest.mark.django_db
def test_embedding_cache_token_budget_and_export_manifest(monkeypatch, makaut_data, student_a):
    q_embed_calls = {"count": 0}

    def fake_batch(texts, batch_size=32):
        q_embed_calls["count"] += 1
        return [deterministic_embedding(t) for t in texts]

    monkeypatch.setattr("ai_engine.client.generate_embeddings_batch", fake_batch)
    monkeypatch.setattr("documents.tasks.generate_embeddings_batch", fake_batch)

    # Normalized query embedding cache avoids repeating identical query embeddings
    v1 = generate_embedding("  AVL Tree Rotation  ")
    v2 = generate_embedding("avl tree rotation")
    assert v1 == v2
    assert q_embed_calls["count"] == 1

    # Upload document with original diagram
    client_a = auth_client(student_a)
    up = client_a.post(
        "/api/documents/",
        {
            "file": make_uploaded_pdf("trees.pdf", _build_pdf_with_diagram()),
            "subject": str(makaut_data["dsa"].id),
        },
        format="multipart",
    )
    assert up.status_code == 201
    doc = Document.objects.get(id=up.data["id"])
    chunk = DocumentChunk.objects.filter(document=doc).first()

    # Token-budgeted evidence packer caps passages without mid-chunk truncation
    retrieved = [
        RetrievedChunk(
            chunk=chunk,
            chunk_id=str(chunk.id),
            document_id=str(doc.id),
            document_name=doc.original_filename,
            page_number=1,
            chunk_index=0,
            score=0.95,
            snippet=chunk.content[:80],
        )
    ]
    packed = pack_evidence_to_budget(retrieved * 40, max_evidence_tokens=40)
    assert 1 <= len(packed) < 40
    ctx_xml = build_context_block(retrieved, image_candidates=list(doc.image_assets.all()))
    assert "AssetID:" in ctx_xml

    # Deterministic export records manifest_json with source SHA-256 and permitted asset_ids
    note = GeneratedNote.objects.create(
        owner=student_a,
        subject=makaut_data["dsa"],
        title="Balanced Trees Revision",
        content_json={
            "title": "Balanced Trees Revision",
            "unit_title": "Unit 2",
            "important_definitions": [{"term": "AVL", "definition": "Self-balancing BST"}],
            "key_formulas_or_algorithms": [],
            "core_concepts": ["Balance factor in {-1, 0, +1}"],
            "worked_examples": [],
            "exam_tips": [],
            "source_chunk_ids": [str(chunk.id)],
        },
        source_chunk_ids=[str(chunk.id)],
    )
    job = ExportJob.objects.create(
        owner=student_a,
        export_type=ExportJob.ExportType.REVISION_NOTES,
        generated_note=note,
        title=note.title,
    )
    render_pdf_task(str(job.id))
    job.refresh_from_db()
    assert job.status == ExportJob.Status.COMPLETED
    assert job.file_size > 0
    assert job.manifest_json["source_documents"][0]["content_sha256"] == doc.content_sha256
    assert len(job.manifest_json["asset_ids"]) == 1
