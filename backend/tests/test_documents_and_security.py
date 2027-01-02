import pytest

from ai_engine.retrieval import retrieve_relevant_chunks
from chat.models import Conversation
from documents.models import Document, DocumentChunk
from tests.conftest import (
    auth_client,
    build_text_pdf_bytes,
    deterministic_embedding,
    make_uploaded_pdf,
)


@pytest.mark.django_db
def test_cross_student_document_conversation_and_rag_isolation(
    monkeypatch, makaut_data, student_a, student_b, student_c
):
    """
    Mandatory security test suite proving all 9 cross-student isolation guarantees:
    1. Student A can access their private document.
    2. Student B cannot access Student A's private document.
    3. Student A can share a document with Student B.
    4. Student B can access the shared document.
    5. Student A can revoke Student B's access.
    6. Student B loses access after revocation.
    7. Student C cannot access either student's private or shared documents.
    8. A student cannot read another student's conversations.
    9. RAG retrieval cannot return chunks from inaccessible documents.
    """
    # Mock embeddings for upload processing and query retrieval
    monkeypatch.setattr(
        "documents.tasks.generate_embeddings_batch",
        lambda texts: [deterministic_embedding(t) for t in texts],
    )
    monkeypatch.setattr(
        "ai_engine.retrieval.generate_embedding",
        lambda q: deterministic_embedding(q),
    )

    client_a = auth_client(student_a)
    client_b = auth_client(student_b)
    client_c = auth_client(student_c)

    pdf_bytes = build_text_pdf_bytes(
        [
            "AVL Trees are height-balanced binary search trees with balance factor -1, 0, or +1. "
            "Rotations LL, RR, LR, RL restore balance in O(log n) time."
        ]
    )
    upload = client_a.post(
        "/api/documents/",
        {
            "file": make_uploaded_pdf("avl_private_notes.pdf", pdf_bytes),
            "subject": str(makaut_data["dsa"].id),
            "visibility": "private",
        },
        format="multipart",
    )
    assert upload.status_code == 201
    doc_id = upload.data["id"]
    doc = Document.objects.get(id=doc_id)
    assert doc.processing_status == Document.ProcessingStatus.COMPLETED
    assert DocumentChunk.objects.filter(document=doc).count() >= 1

    # 1. Student A can access their private document
    assert client_a.get(f"/api/documents/{doc_id}/").status_code == 200
    assert client_a.get(f"/api/documents/{doc_id}/download/").status_code == 200
    assert client_a.get(f"/api/documents/{doc_id}/status/").status_code == 200

    # 2. Student B cannot access Student A's private document
    assert client_b.get(f"/api/documents/{doc_id}/").status_code == 403
    assert client_b.get(f"/api/documents/{doc_id}/download/").status_code == 403
    assert client_b.get(f"/api/documents/{doc_id}/status/").status_code == 403
    assert len(client_b.get("/api/documents/").data["results"]) == 0

    # 9a. RAG retrieval for Student B must NOT return chunks from Student A's private document
    chunks_b_before = retrieve_relevant_chunks(
        student_b, "Explain AVL tree rotations", document_ids=[doc_id], min_similarity=0.0
    )
    assert chunks_b_before == []

    # 3. Student A shares document with Student B
    share_res = client_a.post(
        f"/api/documents/{doc_id}/share/",
        {"email": student_b.email},
        format="json",
    )
    assert share_res.status_code == 201

    # 4. Student B can now access the shared document & retrieve its chunks in RAG
    assert client_b.get(f"/api/documents/{doc_id}/").status_code == 200
    assert client_b.get(f"/api/documents/{doc_id}/download/").status_code == 200
    shared_list_b = client_b.get("/api/documents/shared/").data["results"]
    assert any(item["id"] == doc_id for item in shared_list_b)

    chunks_b_shared = retrieve_relevant_chunks(
        student_b, "Explain AVL tree rotations", min_similarity=0.0
    )
    assert len(chunks_b_shared) >= 1
    assert all(c.document_id == doc_id for c in chunks_b_shared)

    # 7. Student C cannot access either student's private or shared documents
    assert client_c.get(f"/api/documents/{doc_id}/").status_code == 403
    assert client_c.get(f"/api/documents/{doc_id}/download/").status_code == 403
    assert len(client_c.get("/api/documents/").data["results"]) == 0
    assert len(client_c.get("/api/documents/shared/").data["results"]) == 0
    assert retrieve_relevant_chunks(student_c, "AVL tree rotations", min_similarity=0.0) == []

    # 5. Student A revokes Student B's access
    revoke_res = client_a.post(
        f"/api/documents/{doc_id}/revoke/",
        {"email": student_b.email},
        format="json",
    )
    assert revoke_res.status_code == 200

    # 6 & 9b. Student B loses access immediately after revocation (API + RAG)
    assert client_b.get(f"/api/documents/{doc_id}/").status_code == 403
    assert client_b.get(f"/api/documents/{doc_id}/download/").status_code == 403
    assert len(client_b.get("/api/documents/shared/").data["results"]) == 0
    assert retrieve_relevant_chunks(student_b, "AVL tree rotations", min_similarity=0.0) == []

    # 8. A student cannot read or mutate another student's conversations
    conv_a = Conversation.objects.create(owner=student_a, title="A Private DSA Chat", subject=makaut_data["dsa"])
    assert client_a.get(f"/api/chat/conversations/{conv_a.id}/").status_code == 200
    assert client_b.get(f"/api/chat/conversations/{conv_a.id}/").status_code == 403
    assert client_b.get(f"/api/chat/conversations/{conv_a.id}/messages/").status_code == 403
    assert client_c.delete(f"/api/chat/conversations/{conv_a.id}/").status_code == 403
    assert client_b.patch(f"/api/chat/conversations/{conv_a.id}/", {"title": "Hijacked"}, format="json").status_code == 403
