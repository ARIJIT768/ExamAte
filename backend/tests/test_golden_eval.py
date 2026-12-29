import json
from pathlib import Path

import pytest

from ai_engine.retrieval import retrieve_relevant_chunks
from ai_engine.services import verify_citations_and_grounding
from fixtures.generate_sample_pdf import create_sample_makaut_pdf
from tests.conftest import auth_client, deterministic_embedding, make_uploaded_pdf


@pytest.mark.django_db
def test_makaut_golden_evaluation_set_integrity_and_rag_recall(monkeypatch, tmp_path, makaut_data, student_a):
    """
    Phase 0 Golden Eval Gate:
    - Verifies the 50-question MAKAUT CSE/IT golden evaluation fixture schema & coverage.
    - Runs retrieval recall and citation verification against the sample MAKAUT DSA PDF.
    """
    fixture_path = Path(__file__).resolve().parent.parent / "fixtures" / "makaut_golden_eval_set.json"
    eval_items = json.loads(fixture_path.read_text(encoding="utf-8"))
    assert len(eval_items) == 50

    subjects = {item["subject_code"] for item in eval_items}
    assert {"PCC-CS301", "PCC-CS302", "PCC-CS502", "PCC-CS601", "PCC-CS602"}.issubset(subjects)

    monkeypatch.setattr(
        "documents.tasks.generate_embeddings_batch",
        lambda texts: [deterministic_embedding(t) for t in texts],
    )
    monkeypatch.setattr(
        "ai_engine.retrieval.generate_embedding",
        lambda q: deterministic_embedding(q),
    )

    sample_pdf = create_sample_makaut_pdf(tmp_path / "sample_makaut_dsa.pdf")
    client = auth_client(student_a)
    up = client.post(
        "/api/documents/",
        {
            "file": make_uploaded_pdf("sample_makaut_dsa.pdf", sample_pdf.read_bytes()),
            "subject": str(makaut_data["dsa"].id),
            "document_category": "notes",
        },
        format="multipart",
    )
    assert up.status_code == 201

    dsa_items = [item for item in eval_items if item["subject_code"] == "PCC-CS301" and "AVL" in item["question"] or "BFS" in item["question"] or "Kruskal" in item["question"]]
    assert len(dsa_items) >= 3

    for item in dsa_items:
        chunks = retrieve_relevant_chunks(
            user=student_a,
            query=item["question"],
            subject_id=str(makaut_data["dsa"].id),
            min_similarity=0.0,
        )
        assert len(chunks) >= 1
        assert any(c.page_number == item["expected_page"] for c in chunks)

        # Verify citation sanitizer keeps valid citation & strips fabricated one
        raw_ans = (
            f"Answer [Source: sample_makaut_dsa.pdf, Page {item['expected_page']}] "
            "and bogus [Source: hallucinated.pdf, Page 99]."
        )
        cleaned, verified, status, stripped_count = verify_citations_and_grounding(raw_ans, chunks)
        assert f"[Source: sample_makaut_dsa.pdf, Page {item['expected_page']}]" in cleaned
        assert "[Unverified source reference removed]" in cleaned
        assert stripped_count == 1
        assert status == "partially_grounded"
        assert len(verified) == len(chunks)
