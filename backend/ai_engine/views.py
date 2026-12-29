from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from academics.models import Subject
from accounts.permissions import IsEmailVerifiedForAI
from ai_gateway.ledger import QuotaExceededError
from .client import GeminiConfigurationError, GeminiRateLimitError, GeminiServiceError
from .serializers import (
    EvaluateAnswerSerializer,
    ExamAnswerSerializer,
    MCQGeneratorSerializer,
    PracticeQuestionsSerializer,
    RevisionNotesSerializer,
    SummariseSerializer,
)
from .services import run_rag_query
from .throttles import AIRateThrottle


def _format_sources(sources):
    return [
        {
            "chunk_id": s.chunk_id,
            "document_id": s.document_id,
            "document_name": s.document_name,
            "page_number": s.page_number,
            "chunk_index": s.chunk_index,
            "relevance_score": s.score,
            "snippet": s.snippet,
        }
        for s in sources
    ]


def _resolve_doc_ids(validated_data) -> list[str]:
    doc_ids = [str(d) for d in validated_data.get("document_ids", [])]
    if validated_data.get("document_id"):
        single = str(validated_data["document_id"])
        if single not in doc_ids:
            doc_ids.append(single)
    return doc_ids


def _resolve_subject(subject_id):
    if not subject_id:
        return None
    return Subject.objects.filter(id=subject_id).first()


def _execute_ai_view(request, serializer_cls, mode: str, question_builder, extra_builder=None):
    serializer = serializer_cls(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data

    subject = _resolve_subject(data.get("subject_id"))
    doc_ids = _resolve_doc_ids(data)
    question = question_builder(data)
    extra = extra_builder(data) if extra_builder else {}
    idempotency_key = request.headers.get("Idempotency-Key")

    try:
        result = run_rag_query(
            user=request.user,
            question=question,
            mode=mode,
            subject=subject,
            document_ids=doc_ids or None,
            extra_params=extra,
            idempotency_key=idempotency_key,
        )
    except QuotaExceededError as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_402_PAYMENT_REQUIRED)
    except GeminiConfigurationError as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    except GeminiRateLimitError as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_429_TOO_MANY_REQUESTS)
    except GeminiServiceError as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

    return Response(
        {
            "mode": mode,
            "model": result.model,
            "content": result.answer,
            "has_sufficient_context": result.has_sufficient_context,
            "grounding_status": result.grounding_status,
            "sources": _format_sources(result.sources),
        },
        status=status.HTTP_200_OK,
    )


class SummariseView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsEmailVerifiedForAI]
    throttle_classes = [AIRateThrottle]

    def post(self, request):
        return _execute_ai_view(
            request,
            SummariseSerializer,
            mode="summary",
            question_builder=lambda d: (
                f"Summarise the topic: {d['topic']}" if d.get("topic") else "Provide a comprehensive academic summary of the selected material."
            ),
        )


class MCQGenerateView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsEmailVerifiedForAI]
    throttle_classes = [AIRateThrottle]

    def post(self, request):
        return _execute_ai_view(
            request,
            MCQGeneratorSerializer,
            mode="mcq",
            question_builder=lambda d: (
                f"Generate {d['count']} {d['difficulty']} MCQs on {d['topic']}"
                if d.get("topic")
                else f"Generate {d['count']} {d['difficulty']} MCQs from the selected academic material."
            ),
            extra_builder=lambda d: {"count": d["count"], "difficulty": d["difficulty"]},
        )


class RevisionNotesView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsEmailVerifiedForAI]
    throttle_classes = [AIRateThrottle]

    def post(self, request):
        return _execute_ai_view(
            request,
            RevisionNotesSerializer,
            mode="revision_notes",
            question_builder=lambda d: (
                f"Create structured revision notes for: {d['topic']}"
                if d.get("topic")
                else "Create structured university exam revision notes from the selected material."
            ),
        )


class PracticeQuestionsView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsEmailVerifiedForAI]
    throttle_classes = [AIRateThrottle]

    def post(self, request):
        return _execute_ai_view(
            request,
            PracticeQuestionsSerializer,
            mode="practice",
            question_builder=lambda d: (
                f"Generate {d['count']} {d['difficulty']} practice questions ({d['question_type']}) on {d['topic']}"
                if d.get("topic")
                else f"Generate {d['count']} {d['difficulty']} practice questions ({d['question_type']}) from the selected material."
            ),
            extra_builder=lambda d: {
                "count": d["count"],
                "difficulty": d["difficulty"],
                "question_type": d["question_type"],
            },
        )


class ExamAnswerView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsEmailVerifiedForAI]
    throttle_classes = [AIRateThrottle]

    def post(self, request):
        serializer = ExamAnswerSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        marks = serializer.validated_data["marks_type"]
        mode_map = {"2_mark": "short_2", "5_mark": "short_5", "10_mark": "exam_10"}
        return _execute_ai_view(
            request,
            ExamAnswerSerializer,
            mode=mode_map[marks],
            question_builder=lambda d: d["question"],
        )


class EvaluateAnswerView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsEmailVerifiedForAI]
    throttle_classes = [AIRateThrottle]

    def post(self, request):
        return _execute_ai_view(
            request,
            EvaluateAnswerSerializer,
            mode="evaluate",
            question_builder=lambda d: d["question"],
            extra_builder=lambda d: {
                "student_answer": d["student_answer"],
                "max_marks": d["max_marks"],
            },
        )
