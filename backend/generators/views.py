from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from academics.models import ExamPattern, Subject, Unit
from accounts.permissions import IsEmailVerifiedForAI
from ai_engine.throttles import AIRateThrottle
from ai_gateway.adapters import (
    GatewayConfigurationError,
    GatewayError,
    GatewayPolicyError,
    GatewayRateLimitError,
)
from ai_gateway.ledger import QuotaExceededError
from .models import AnswerEvaluation, Flashcard, FlashcardSet, GeneratedNote, QuestionPaper
from .serializers import (
    AnswerEvaluationSerializer,
    EvaluateAnswerRequestSerializer,
    FlashcardSerializer,
    FlashcardSetSerializer,
    GenerateFlashcardsRequestSerializer,
    GenerateNoteRequestSerializer,
    GenerateQuestionPaperRequestSerializer,
    GeneratedNoteSerializer,
    QuestionPaperSerializer,
)
from .services import (
    evaluate_student_answer,
    generate_flashcard_set,
    generate_mock_question_paper,
    generate_structured_notes,
)


def _handle_gateway_exception(exc: Exception) -> Response:
    if isinstance(exc, QuotaExceededError):
        return Response({"detail": str(exc)}, status=status.HTTP_402_PAYMENT_REQUIRED)
    if isinstance(exc, GatewayPolicyError):
        return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    if isinstance(exc, GatewayConfigurationError):
        return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    if isinstance(exc, GatewayRateLimitError):
        return Response({"detail": str(exc)}, status=status.HTTP_429_TOO_MANY_REQUESTS)
    return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)


class QuestionPaperListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsEmailVerifiedForAI()]
        return super().get_permissions()

    def get_throttles(self):
        if self.request.method == "POST":
            return [AIRateThrottle()]
        return super().get_throttles()

    def get_serializer_class(self):
        return QuestionPaperSerializer

    def get_queryset(self):
        return QuestionPaper.objects.filter(owner=self.request.user).select_related("subject", "exam_pattern").prefetch_related("items")

    def create(self, request, *args, **kwargs):
        serializer = GenerateQuestionPaperRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        subject = Subject.objects.filter(id=data["subject_id"]).first() if data.get("subject_id") else None
        pattern = ExamPattern.objects.filter(id=data["exam_pattern_id"]).first() if data.get("exam_pattern_id") else None
        doc_ids = [str(d) for d in data.get("document_ids", [])]

        try:
            paper = generate_mock_question_paper(
                user=request.user,
                subject=subject,
                exam_pattern=pattern,
                document_ids=doc_ids or None,
                difficulty=data["difficulty"],
                title=data.get("title", ""),
                strict_grounding=data.get("strict_grounding", False),
                idempotency_key=request.headers.get("Idempotency-Key"),
            )
        except (QuotaExceededError, GatewayError) as exc:
            return _handle_gateway_exception(exc)

        paper = QuestionPaper.objects.prefetch_related("items").get(id=paper.id)
        return Response(QuestionPaperSerializer(paper).data, status=status.HTTP_201_CREATED)


class QuestionPaperDetailView(generics.RetrieveDestroyAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = QuestionPaperSerializer
    lookup_field = "id"

    def get_queryset(self):
        return QuestionPaper.objects.filter(owner=self.request.user).prefetch_related("items")


class GeneratedNoteListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = GeneratedNoteSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsEmailVerifiedForAI()]
        return super().get_permissions()

    def get_throttles(self):
        if self.request.method == "POST":
            return [AIRateThrottle()]
        return super().get_throttles()

    def get_queryset(self):
        return GeneratedNote.objects.filter(owner=self.request.user).select_related("subject", "unit")

    def create(self, request, *args, **kwargs):
        serializer = GenerateNoteRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        subject = Subject.objects.filter(id=data["subject_id"]).first() if data.get("subject_id") else None
        unit = Unit.objects.filter(id=data["unit_id"]).first() if data.get("unit_id") else None
        doc_ids = [str(d) for d in data.get("document_ids", [])]

        try:
            note = generate_structured_notes(
                user=request.user,
                subject=subject,
                unit=unit,
                topic=data.get("topic", ""),
                document_ids=doc_ids or None,
                idempotency_key=request.headers.get("Idempotency-Key"),
            )
        except (QuotaExceededError, GatewayError) as exc:
            return _handle_gateway_exception(exc)

        return Response(GeneratedNoteSerializer(note).data, status=status.HTTP_201_CREATED)


class GeneratedNoteDetailView(generics.RetrieveDestroyAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = GeneratedNoteSerializer
    lookup_field = "id"

    def get_queryset(self):
        return GeneratedNote.objects.filter(owner=self.request.user)


class FlashcardSetListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = FlashcardSetSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsEmailVerifiedForAI()]
        return super().get_permissions()

    def get_throttles(self):
        if self.request.method == "POST":
            return [AIRateThrottle()]
        return super().get_throttles()

    def get_queryset(self):
        return FlashcardSet.objects.filter(owner=self.request.user).select_related("subject").prefetch_related("cards")

    def create(self, request, *args, **kwargs):
        serializer = GenerateFlashcardsRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        subject = Subject.objects.filter(id=data["subject_id"]).first() if data.get("subject_id") else None
        doc_ids = [str(d) for d in data.get("document_ids", [])]

        try:
            fc_set = generate_flashcard_set(
                user=request.user,
                subject=subject,
                topic=data.get("topic", ""),
                count=data.get("count", 8),
                document_ids=doc_ids or None,
                idempotency_key=request.headers.get("Idempotency-Key"),
            )
        except (QuotaExceededError, GatewayError) as exc:
            return _handle_gateway_exception(exc)

        fc_set = FlashcardSet.objects.prefetch_related("cards").get(id=fc_set.id)
        return Response(FlashcardSetSerializer(fc_set).data, status=status.HTTP_201_CREATED)


class FlashcardSetDetailView(generics.RetrieveDestroyAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = FlashcardSetSerializer
    lookup_field = "id"

    def get_queryset(self):
        return FlashcardSet.objects.filter(owner=self.request.user).prefetch_related("cards")


class FlashcardToggleMasteredView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, id):
        card = get_object_or_404(Flashcard, id=id, flashcard_set__owner=request.user)
        card.mastered = not card.mastered
        card.save(update_fields=["mastered"])
        return Response(FlashcardSerializer(card).data, status=status.HTTP_200_OK)


class AnswerEvaluationListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = AnswerEvaluationSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsEmailVerifiedForAI()]
        return super().get_permissions()

    def get_throttles(self):
        if self.request.method == "POST":
            return [AIRateThrottle()]
        return super().get_throttles()

    def get_queryset(self):
        return AnswerEvaluation.objects.filter(owner=self.request.user).select_related("subject")

    def create(self, request, *args, **kwargs):
        serializer = EvaluateAnswerRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        subject = Subject.objects.filter(id=data["subject_id"]).first() if data.get("subject_id") else None
        doc_ids = [str(d) for d in data.get("document_ids", [])]

        try:
            evaluation = evaluate_student_answer(
                user=request.user,
                question=data["question"],
                student_answer=data["student_answer"],
                max_marks=data["max_marks"],
                subject=subject,
                document_ids=doc_ids or None,
                idempotency_key=request.headers.get("Idempotency-Key"),
            )
        except (QuotaExceededError, GatewayError) as exc:
            return _handle_gateway_exception(exc)

        return Response(AnswerEvaluationSerializer(evaluation).data, status=status.HTTP_201_CREATED)
