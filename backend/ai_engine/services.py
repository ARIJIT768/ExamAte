from dataclasses import dataclass
import hashlib
import inspect
import re

from django.conf import settings
from django.core.cache import cache

from academics.models import Subject
from ai_gateway.ledger import (
    QuotaExceededError,
    refund_reservation,
    reserve_credits,
    settle_reservation,
)
from .client import generate_academic_response
from .guardrails import (
    enforce_output_guardrails,
    get_max_tokens_for_task,
    validate_and_guard_request,
)
from .local_tools import (
    format_extractive_pdf_answer,
    is_explicit_pdf_search,
    try_calculator_tool,
    try_syllabus_tool,
)
from .prompts import build_prompt_for_mode
from .retrieval import RetrievedChunk, get_document_chunks_for_summary, retrieve_relevant_chunks


SOURCE_MARKER_RE = re.compile(r"\[Source:\s*([^,\]]+?),\s*Page\s*(\d+)\]", re.IGNORECASE)


@dataclass
class AIResult:
    answer: str
    model: str
    sources: list[RetrievedChunk]
    has_sufficient_context: bool
    grounding_status: str = "grounded"  # grounded | partially_grounded | insufficient_sources
    verified_citations: list[dict] | None = None
    unverified_citation_count: int = 0


def format_subject_context(user, subject: Subject | None) -> str:
    parts = []
    profile = getattr(user, "profile", None)
    if profile:
        if profile.university:
            parts.append(f"University: {profile.university.short_name}")
        if profile.regulation:
            parts.append(f"Regulation: {profile.regulation.code}")
        if profile.course:
            parts.append(f"Course: {profile.course}")
        if profile.semester_number:
            parts.append(f"Semester: {profile.semester_number}")
    if subject:
        parts.append(f"Subject: {subject.code} - {subject.name}")
        if subject.description:
            parts.append(f"Syllabus Focus: {subject.description}")
    return " | ".join(parts)


def verify_citations_and_grounding(answer_text: str, retrieved_chunks: list[RetrievedChunk]) -> tuple[str, list[dict], str, int]:
    """
    Verify inline source citations against the permission-filtered retrieved chunk set.
    Strips unverified source tags so fabricated citations never reach students.
    """
    if not retrieved_chunks:
        return answer_text, [], "insufficient_sources", 0

    valid_pairs = {
        (c.document_name.strip().lower(), c.page_number): c for c in retrieved_chunks
    }
    unverified = 0

    def _replace_marker(match):
        nonlocal unverified
        doc_name = match.group(1).strip().lower()
        page_num = int(match.group(2))
        if (doc_name, page_num) in valid_pairs:
            return match.group(0)
        unverified += 1
        return "[Unverified source reference removed]"

    cleaned_text = SOURCE_MARKER_RE.sub(_replace_marker, answer_text)
    verified = [
        {
            "chunk_id": c.chunk_id,
            "document_id": c.document_id,
            "document_name": c.document_name,
            "page_number": c.page_number,
            "quote_snippet": c.snippet,
        }
        for c in retrieved_chunks
    ]

    status = "grounded" if unverified == 0 else "partially_grounded"
    return cleaned_text, verified, status, unverified


def run_rag_query(
    user,
    question: str,
    mode: str = "normal",
    subject: Subject | None = None,
    document_ids: list[str] | None = None,
    history: list[dict[str, str]] | None = None,
    extra_params: dict | None = None,
    idempotency_key: str | None = None,
    charge_credits: bool = True,
) -> AIResult:
    """
    Execute permission-filtered RAG pipeline with hard identity/exam guardrails,
    zero-AI local tools first, credit reservation/settlement, citation verification, and caching.
    """
    extra = extra_params or {}
    decision = validate_and_guard_request(
        question,
        mode=mode,
        student_answer=str(extra.get("student_answer", "")),
        has_academic_context=bool(subject or document_ids),
    )
    if not decision.allowed:
        return AIResult(
            answer=decision.refusal_message,
            model=f"guardrail:{decision.reason}",
            sources=[],
            has_sufficient_context=False,
            grounding_status="insufficient_sources",
            verified_citations=[],
            unverified_citation_count=0,
        )

    # 1. Deterministic local tools (0 AI calls, 0 study points)
    calc_answer = try_calculator_tool(question)
    if calc_answer is not None:
        return AIResult(
            answer=calc_answer,
            model="local:calculator",
            sources=[],
            has_sufficient_context=True,
            grounding_status="grounded",
            verified_citations=[],
            unverified_citation_count=0,
        )

    syllabus_answer = try_syllabus_tool(
        question,
        user=user,
        subject=subject,
        mode=mode,
        document_ids=document_ids,
    )
    if syllabus_answer is not None:
        return AIResult(
            answer=syllabus_answer,
            model="local:syllabus_db",
            sources=[],
            has_sufficient_context=True,
            grounding_status="grounded",
            verified_citations=[],
            unverified_citation_count=0,
        )

    subject_id = str(subject.id) if subject else None

    if mode in {"summary", "mcq", "revision_notes", "practice"} and not question.strip():
        chunks = get_document_chunks_for_summary(
            user=user,
            document_id=document_ids[0] if document_ids else None,
            subject_id=subject_id,
        )
    else:
        chunks = retrieve_relevant_chunks(
            user=user,
            query=question,
            subject_id=subject_id,
            document_ids=document_ids,
        )
        if not chunks and mode in {"summary", "mcq", "revision_notes", "practice"}:
            chunks = get_document_chunks_for_summary(
                user=user,
                document_id=document_ids[0] if document_ids else None,
                subject_id=subject_id,
            )

    if is_explicit_pdf_search(question) and chunks:
        extractive = format_extractive_pdf_answer(question, chunks)
        if extractive:
            cleaned, verified, grounding_status, unverified_count = verify_citations_and_grounding(
                extractive, chunks
            )
            return AIResult(
                answer=cleaned,
                model="local:document_search",
                sources=chunks,
                has_sufficient_context=True,
                grounding_status=grounding_status,
                verified_citations=verified,
                unverified_citation_count=unverified_count,
            )

    reservation = None
    if charge_credits and user and getattr(user, "is_authenticated", False):
        reservation, is_dup = reserve_credits(
            user=user,
            task_class=mode,
            idempotency_key=idempotency_key,
        )

    # Check if strict source-only mode short-circuit is requested when zero chunks exist
    strict_grounding = bool((extra_params or {}).get("strict_grounding", False))
    if strict_grounding and not chunks:
        if reservation:
            refund_reservation(reservation, reason="insufficient_sources")
        return AIResult(
            answer="The uploaded study materials do not contain enough information on this point.",
            model="deterministic:insufficient_sources",
            sources=[],
            has_sufficient_context=False,
            grounding_status="insufficient_sources",
            verified_citations=[],
            unverified_citation_count=0,
        )

    has_private_uploads = any(
        c.chunk.document.visibility == "private" for c in chunks if c.chunk is not None
    )

    # Cache identical public-syllabus / no-history queries keyed by corpus version + prompt version
    cache_key = None
    if not history and not has_private_uploads and subject_id and not document_ids:
        from documents.models import Document

        latest_doc_ts = (
            Document.objects.filter(subject_id=subject_id)
            .exclude(visibility=Document.Visibility.PRIVATE)
            .order_by("-updated_at")
            .values_list("updated_at", flat=True)
            .first()
        )
        corpus_ver = latest_doc_ts.isoformat() if latest_doc_ts else "empty"
        raw_sig = f"v2.2:{corpus_ver}:{subject_id}:{mode}:{' '.join(question.strip().lower().split())}"
        cache_key = f"rag_public:{hashlib.sha256(raw_sig.encode('utf-8')).hexdigest()}"
        cached = cache.get(cache_key)
        if cached:
            if reservation:
                settle_reservation(reservation, provider_slug="cache", model_id=cached["model"])
            return AIResult(
                answer=cached["answer"],
                model=cached["model"],
                sources=chunks,
                has_sufficient_context=len(chunks) > 0,
                grounding_status=cached["grounding_status"],
                verified_citations=cached["verified_citations"],
            )

    subject_ctx = format_subject_context(user, subject)
    system_instruction, user_prompt = build_prompt_for_mode(
        mode=mode,
        question=question or f"Generate {mode.replace('_', ' ')} for this subject.",
        chunks=chunks,
        subject_context=subject_ctx,
        extra_params=extra_params,
    )

    window = getattr(settings, "CHAT_HISTORY_WINDOW", 8)
    bounded_history = history[-window:] if history else None

    try:
        sig = inspect.signature(generate_academic_response)
        gen_kwargs = {
            "system_instruction": system_instruction,
            "user_prompt": user_prompt,
            "history": bounded_history,
        }
        if "has_private_uploads" in sig.parameters or any(
            p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()
        ):
            gen_kwargs["has_private_uploads"] = has_private_uploads
        if "max_tokens" in sig.parameters or any(
            p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()
        ):
            gen_kwargs["max_tokens"] = get_max_tokens_for_task(mode)
        answer_text, model_name = generate_academic_response(**gen_kwargs)
    except Exception as exc:
        if reservation:
            refund_reservation(reservation, reason=str(exc))
        raise

    safe_text, was_blocked = enforce_output_guardrails(answer_text, mode=mode)
    if was_blocked and reservation:
        refund_reservation(reservation, reason="guardrail_output_blocked")
        return AIResult(
            answer=safe_text,
            model="guardrail:output_blocked",
            sources=[],
            has_sufficient_context=False,
            grounding_status="insufficient_sources",
            verified_citations=[],
            unverified_citation_count=0,
        )

    cleaned_answer, verified_citations, grounding_status, unverified_count = verify_citations_and_grounding(
        safe_text, chunks
    )

    if reservation:
        provider_slug = model_name.split(":", 1)[0] if ":" in model_name else "gateway"
        settle_reservation(
            reservation,
            provider_slug=provider_slug,
            model_id=model_name,
            metadata={"mode": mode, "grounding_status": grounding_status},
        )

    if cache_key and len(chunks) > 0:
        cache.set(
            cache_key,
            {
                "answer": cleaned_answer,
                "model": model_name,
                "grounding_status": grounding_status,
                "verified_citations": verified_citations,
            },
            timeout=600,
        )

    return AIResult(
        answer=cleaned_answer,
        model=model_name,
        sources=chunks,
        has_sufficient_context=len(chunks) > 0,
        grounding_status=grounding_status,
        verified_citations=verified_citations,
        unverified_citation_count=unverified_count,
    )
