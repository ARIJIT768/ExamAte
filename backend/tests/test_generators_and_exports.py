import json

import pytest

from academics.models import ExamPattern
from academics.schemas import ExamBlueprintSchema
from ai_gateway.adapters import GatewayResponse
from ai_gateway.ledger import get_or_create_usage_account
from exports.models import ExportJob
from generators.models import QuestionPaper
from generators.schemas import QuestionPaperSchema
from generators.validators import validate_question_paper
from tests.conftest import auth_client, build_text_pdf_bytes, deterministic_embedding, make_uploaded_pdf


def _build_valid_paper_payload(blueprint: ExamBlueprintSchema, valid_chunk_id: str) -> dict:
    distinct_topics = [
        "asymptotic big-O notation and space complexity",
        "stack overflow and postfix evaluation",
        "circular queue implementation using array",
        "singly linked list reversal pointer logic",
        "doubly linked list insertion at middle",
        "binary search tree inorder traversal",
        "AVL tree left-right double rotation",
        "B-tree splitting during key insertion",
        "breadth-first search queue level ordering",
        "depth-first search recursion stack trace",
        "Kruskal minimum spanning tree union-find",
        "Prim greedy priority queue edge selection",
        "Dijkstra shortest path relaxation step",
        "QuickSort pivot partition worst case",
        "MergeSort divide and conquer stability",
        "HeapSort binary max-heapify operation",
        "separate chaining hash table collision",
        "linear probing clustering in open addressing",
        "radix sort counting digit stability",
        "Bellman-Ford negative weight cycle detection",
    ]
    sections = []
    q_counter = 1
    for s_idx, sec in enumerate(blueprint.sections):
        questions = []
        for q_i in range(sec.question_count):
            topic = distinct_topics[(q_counter - 1) % len(distinct_topics)]
            questions.append(
                {
                    "question_number": f"Q{q_counter}",
                    "question_text": f"Discuss {topic} (Question {q_counter}).",
                    "marks": sec.marks_each,
                    "unit_number": (q_i % 4) + 1,
                    "unit_title": f"Unit {(q_i % 4) + 1}",
                    "difficulty": "medium",
                    "question_type": sec.question_type,
                    "options": ["A) Option 1", "B) Option 2", "C) Option 3", "D) Option 4"]
                    if sec.question_type == "mcq_or_1mark"
                    else [],
                    "correct_answer": "O(log n) worst case." if sec.question_type == "mcq_or_1mark" else "Detailed model answer with steps.",
                    "marking_rubric": ["Definition (40%)", "Example / Complexity (60%)"],
                    "source_chunk_ids": [valid_chunk_id, "00000000-fake-chunk-id"],
                }
            )
            q_counter += 1
        sections.append(
            {
                "name": sec.name,
                "instructions": sec.instructions,
                "marks_each": sec.marks_each,
                "required_attempts": sec.required_attempts,
                "question_count": sec.question_count,
                "questions": questions,
            }
        )
    return {
        "title": "MAKAUT PCC-CS301 Mock Exam",
        "subject_code": "PCC-CS301",
        "subject_name": "Data Structures and Algorithms",
        "blueprint_id": blueprint.blueprint_id,
        "duration_minutes": blueprint.duration_minutes,
        "maximum_marks": blueprint.maximum_marks,
        "sections": sections,
    }


@pytest.mark.django_db
def test_deterministic_blueprint_validator_and_mock_paper_generation_plus_pdf_exports(
    monkeypatch, makaut_data, student_a, student_b
):
    monkeypatch.setattr(
        "documents.tasks.generate_embeddings_batch",
        lambda texts: [deterministic_embedding(t) for t in texts],
    )
    monkeypatch.setattr(
        "ai_engine.retrieval.generate_embedding",
        lambda q: deterministic_embedding(q),
    )

    client_a = auth_client(student_a)
    pdf_bytes = build_text_pdf_bytes(
        [
            "AVL Trees maintain balance factor in {-1, 0, +1} with LL, RR, LR, RL rotations in O(log n).",
            "BFS uses Queue and DFS uses Stack in O(V + E). Kruskal MST takes O(E log E).",
        ]
    )
    up = client_a.post(
        "/api/documents/",
        {
            "file": make_uploaded_pdf("dsa_notes.pdf", pdf_bytes),
            "subject": str(makaut_data["dsa"].id),
            "rights_attested": "true",
        },
        format="multipart",
    )
    assert up.status_code == 201
    doc_id = up.data["id"]

    pattern = ExamPattern.objects.filter(blueprint_id="makaut_btech_70_v1").first()
    assert pattern is not None
    bp = pattern.get_validated_blueprint()
    assert bp.maximum_marks == 70

    # 1. Direct validator check: strips fake chunk IDs & flags duplicate questions
    from documents.models import DocumentChunk

    real_chunk_id = str(DocumentChunk.objects.filter(document_id=doc_id).first().id)
    valid_payload = _build_valid_paper_payload(bp, real_chunk_id)
    schema_obj = QuestionPaperSchema.model_validate(valid_payload)
    val_res = validate_question_paper(
        schema_obj,
        bp,
        valid_chunk_ids={real_chunk_id},
        expected_units=[1, 2, 3, 4],
    )
    assert val_res.is_valid is True
    assert val_res.stripped_citation_count > 0
    assert val_res.verified_citation_count > 0

    # 2. Mock AIRouter.execute_structured for paper, notes, flashcards, evaluation
    def fake_execute_structured(self, *, task_class, schema_cls, **kwargs):
        if schema_cls.__name__ == "QuestionPaperSchema":
            return QuestionPaperSchema.model_validate(valid_payload), GatewayResponse(
                text="{}", provider_slug="cloudflare", model_id="llama-3.1-8b", input_tokens=300, output_tokens=800, neurons_used=50, latency_ms=500
            )
        if schema_cls.__name__ == "GeneratedNoteSchema":
            return schema_cls.model_validate(
                {
                    "title": "AVL Trees Revision Notes",
                    "unit_title": "Unit 2: Trees",
                    "important_definitions": [{"term": "Balance Factor", "definition": "Height(Left) - Height(Right)"}],
                    "key_formulas_or_algorithms": ["LL, RR, LR, RL rotations"],
                    "core_concepts": ["Self-balancing BST with O(log n) operations"],
                    "worked_examples": ["Insert 10, 20, 30 -> RR rotation"],
                    "exam_tips": ["Always draw before/after tree diagrams in MAKAUT 10-mark answers"],
                    "source_chunk_ids": [real_chunk_id],
                }
            ), GatewayResponse(text="{}", provider_slug="cloudflare", model_id="llama-3.1-8b")
        if schema_cls.__name__ == "FlashcardSetSchema":
            return schema_cls.model_validate(
                {
                    "title": "DSA Quick Flashcards",
                    "cards": [
                        {"front": "AVL balance factor range?", "back": "-1, 0, +1", "hint": "Height diff", "difficulty": "easy", "source_chunk_ids": [real_chunk_id]},
                        {"front": "BFS data structure?", "back": "Queue (FIFO)", "hint": "Level order", "difficulty": "easy", "source_chunk_ids": [real_chunk_id]},
                        {"front": "Kruskal MST complexity?", "back": "O(E log E)", "hint": "Edge sort", "difficulty": "medium", "source_chunk_ids": [real_chunk_id]},
                    ],
                }
            ), GatewayResponse(text="{}", provider_slug="cloudflare", model_id="llama-3.1-8b")
        if schema_cls.__name__ == "AnswerEvaluationSchema":
            return schema_cls.model_validate(
                {
                    "indicative_score": 4.0,
                    "max_marks": 5,
                    "conceptual_correctness": "Correct balance factor definition.",
                    "missing_points": ["Mention O(log n) worst-case bound"],
                    "strengths": ["Clear notation"],
                    "suggested_improvements": ["Add LL/RR rotation example"],
                    "rubric_breakdown": [{"criterion": "Definition", "score": 4.0, "max_score": 5.0, "feedback": "Accurate"}],
                    "source_chunk_ids": [real_chunk_id],
                }
            ), GatewayResponse(text="{}", provider_slug="cloudflare", model_id="llama-3.1-8b")
        raise AssertionError(f"Unexpected schema {schema_cls}")

    monkeypatch.setattr("ai_gateway.router.AIRouter.execute_structured", fake_execute_structured)

    # Generate mock paper
    paper_res = client_a.post(
        "/api/generators/question-papers/",
        {
            "subject_id": str(makaut_data["dsa"].id),
            "exam_pattern_id": str(pattern.id),
            "document_ids": [doc_id],
            "difficulty": "medium",
        },
        format="json",
    )
    assert paper_res.status_code == 201
    paper_id = paper_res.data["id"]
    assert paper_res.data["maximum_marks"] == 70
    assert len(paper_res.data["items"]) == 20  # 10 + 5 + 5

    # Generate notes, flashcards, evaluation
    note_res = client_a.post(
        "/api/generators/notes/",
        {"subject_id": str(makaut_data["dsa"].id), "topic": "AVL Trees", "document_ids": [doc_id]},
        format="json",
    )
    assert note_res.status_code == 201
    note_id = note_res.data["id"]

    fc_res = client_a.post(
        "/api/generators/flashcards/",
        {"subject_id": str(makaut_data["dsa"].id), "topic": "DSA", "count": 3, "document_ids": [doc_id]},
        format="json",
    )
    assert fc_res.status_code == 201
    card_id = fc_res.data["cards"][0]["id"]
    toggle = client_a.patch(f"/api/generators/flashcards/cards/{card_id}/mastered/")
    assert toggle.status_code == 200 and toggle.data["mastered"] is True

    eval_res = client_a.post(
        "/api/generators/evaluations/",
        {
            "subject_id": str(makaut_data["dsa"].id),
            "question": "Define AVL tree",
            "student_answer": "An AVL tree is a self-balancing BST where balance factor is -1, 0, or +1.",
            "max_marks": 5,
            "document_ids": [doc_id],
        },
        format="json",
    )
    assert eval_res.status_code == 201
    assert eval_res.data["indicative_score"] == 4.0

    # Export all 3 deterministic PDFs (question_paper, answer_key, revision_notes)
    for export_payload in [
        {"export_type": "question_paper", "question_paper_id": paper_id},
        {"export_type": "answer_key", "question_paper_id": paper_id},
        {"export_type": "revision_notes", "generated_note_id": note_id},
    ]:
        exp_res = client_a.post("/api/exports/", export_payload, format="json")
        assert exp_res.status_code == 201, exp_res.data
        assert exp_res.data["status"] == "completed"
        exp_id = exp_res.data["id"]

        dl_res = client_a.get(f"/api/exports/{exp_id}/download/")
        assert dl_res.status_code == 200
        pdf_stream = b"".join(dl_res.streaming_content)
        assert pdf_stream.startswith(b"%PDF-")

        # Student B cannot download Student A's exported PDF
        client_b = auth_client(student_b)
        assert client_b.get(f"/api/exports/{exp_id}/download/").status_code == 403

    acc = get_or_create_usage_account(student_a)
    assert acc.exports_used == 3
    assert acc.credits_used == 6 + 3 + 3 + 2  # mock_exam(6) + notes(3) + flashcards(3) + eval(2)


def test_question_paper_schema_coerces_small_llm_field_quirks():
    from generators.schemas import QuestionPaperSchema

    parsed = QuestionPaperSchema.model_validate(
        {
            "title": "DBMS Mock Paper",
            "subject_code": "PCC-CS501",
            "duration_minutes": 180,
            "maximum_marks": 70,
            "sections": [
                {
                    "name": "Group A",
                    "instructions": None,
                    "marks_each": 1,
                    "required_attempts": 1,
                    "question_count": 1,
                    "questions": [
                        {
                            "question_number": 1,
                            "question_text": "Define Third Normal Form (3NF).",
                            "marks": 1,
                            "difficulty": "Moderate",
                            "options": None,
                            "marking_rubric": "State 2NF requirement and no transitive dependency",
                            "source_chunk_ids": None,
                        }
                    ],
                }
            ],
        }
    )
    q = parsed.sections[0].questions[0]
    assert q.question_number == "1"
    assert q.difficulty == "medium"
    assert q.options == []
    assert q.marking_rubric == ["State 2NF requirement and no transitive dependency"]
