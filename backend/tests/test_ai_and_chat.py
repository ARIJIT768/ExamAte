import pytest

from ai_engine.client import GeminiConfigurationError, GeminiRateLimitError
from ai_engine.prompts import build_prompt_for_mode
from chat.models import Conversation, Message
from tests.conftest import (
    auth_client,
    build_text_pdf_bytes,
    deterministic_embedding,
    make_uploaded_pdf,
)


@pytest.mark.django_db
def test_chat_rag_citations_followup_and_exam_modes(monkeypatch, makaut_data, student_a):
    monkeypatch.setattr(
        "documents.tasks.generate_embeddings_batch",
        lambda texts: [deterministic_embedding(t) for t in texts],
    )
    monkeypatch.setattr(
        "ai_engine.retrieval.generate_embedding",
        lambda q: deterministic_embedding(q),
    )

    captured_histories = []

    def fake_generate(system_instruction, user_prompt, history=None, temperature=0.3):
        captured_histories.append(history)
        return (
            "1. **Introduction**: An AVL tree maintains balance factor in {-1, 0, +1} "
            "[Source: dsa_unit1.pdf, Page 1].",
            "gemini-2.5-flash",
        )

    monkeypatch.setattr("ai_engine.services.generate_academic_response", fake_generate)

    client = auth_client(student_a)

    pdf_bytes = build_text_pdf_bytes(
        [
            "AVL Trees maintain balance factor = Height(Left) - Height(Right) in {-1, 0, +1}. "
            "Rotations LL, RR, LR, RL keep operations O(log n)."
        ]
    )
    up = client.post(
        "/api/documents/",
        {
            "file": make_uploaded_pdf("dsa_unit1.pdf", pdf_bytes),
            "subject": str(makaut_data["dsa"].id),
        },
        format="multipart",
    )
    assert up.status_code == 201
    doc_id = up.data["id"]

    # Create conversation
    conv_res = client.post(
        "/api/chat/conversations/",
        {
            "title": "New Study Session",
            "subject": str(makaut_data["dsa"].id),
            "selected_document_ids": [doc_id],
        },
        format="json",
    )
    assert conv_res.status_code == 201
    conv_id = conv_res.data["id"]

    # Send 10-mark exam answer message
    msg_res = client.post(
        f"/api/chat/conversations/{conv_id}/messages/",
        {"content": "Write a 10-mark answer on AVL trees", "mode": "exam_10"},
        format="json",
    )
    assert msg_res.status_code == 201
    assistant_msg = msg_res.data["assistant_message"]
    assert "AVL tree" in assistant_msg["content"]
    assert len(assistant_msg["sources"]) >= 1
    assert assistant_msg["sources"][0]["document_name"] == "dsa_unit1.pdf"
    assert assistant_msg["sources"][0]["page_number"] == 1

    # Follow-up question receives bounded prior history
    follow_res = client.post(
        f"/api/chat/conversations/{conv_id}/messages/",
        {"content": "Give a numerical example of LR rotation", "mode": "normal"},
        format="json",
    )
    assert follow_res.status_code == 201
    assert len(captured_histories[-1]) == 2  # prior user + assistant message

    # Exam AI utility endpoints
    for endpoint, payload in [
        ("summarise", {"subject_id": str(makaut_data["dsa"].id), "topic": "AVL Trees"}),
        ("mcqs", {"subject_id": str(makaut_data["dsa"].id), "count": 3, "difficulty": "medium"}),
        ("revision-notes", {"subject_id": str(makaut_data["dsa"].id)}),
        ("practice-questions", {"subject_id": str(makaut_data["dsa"].id), "count": 4}),
        ("exam-answer", {"subject_id": str(makaut_data["dsa"].id), "question": "Explain AVL rotations", "marks_type": "5_mark"}),
        (
            "evaluate-answer",
            {
                "subject_id": str(makaut_data["dsa"].id),
                "question": "Define AVL tree",
                "student_answer": "An AVL tree is a self-balancing BST where balance factor is -1, 0, or +1.",
                "max_marks": 5,
            },
        ),
    ]:
        ai_res = client.post(f"/api/ai/{endpoint}/", payload, format="json")
        assert ai_res.status_code == 200, f"Endpoint {endpoint} failed: {ai_res.data}"
        assert "content" in ai_res.data and len(ai_res.data["sources"]) >= 1


@pytest.mark.django_db
def test_ai_error_handling_and_prompt_injection_guard(monkeypatch, makaut_data, student_a):
    client = auth_client(student_a)
    conv = Conversation.objects.create(owner=student_a, title="Error Test", subject=makaut_data["dsa"])

    # Missing API key -> 503 without exposing secrets
    def raise_config(*args, **kwargs):
        raise GeminiConfigurationError("AI service is not configured yet (missing GEMINI_API_KEY on the server).")

    monkeypatch.setattr("ai_engine.services.generate_academic_response", raise_config)
    res_503 = client.post(
        f"/api/chat/conversations/{conv.id}/messages/",
        {"content": "What is BFS?", "mode": "normal"},
        format="json",
    )
    assert res_503.status_code == 503
    assert Message.objects.filter(conversation=conv).count() == 0

    # Rate limit -> 429
    def raise_rate(*args, **kwargs):
        raise GeminiRateLimitError("Rate limit reached.")

    monkeypatch.setattr("ai_engine.services.generate_academic_response", raise_rate)
    res_429 = client.post(
        f"/api/chat/conversations/{conv.id}/messages/",
        {"content": "What is BFS?", "mode": "normal"},
        format="json",
    )
    assert res_429.status_code == 429

    # Prompt injection isolation check
    sys_inst, prompt = build_prompt_for_mode("normal", "Explain BFS", [])
    assert "untrusted reference text" in sys_inst.lower()
    assert "<academic_context_data>" in prompt
