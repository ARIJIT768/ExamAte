from rest_framework import serializers

from academics.models import ExamPattern, Subject, Unit
from .models import (
    AnswerEvaluation,
    Flashcard,
    FlashcardSet,
    GeneratedNote,
    QuestionPaper,
    QuestionPaperItem,
)


class QuestionPaperItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = QuestionPaperItem
        fields = [
            "id",
            "section_index",
            "section_name",
            "section_instructions",
            "required_attempts",
            "question_number",
            "question_text",
            "question_type",
            "marks",
            "unit_number",
            "unit_title",
            "difficulty",
            "options",
            "correct_answer",
            "marking_rubric",
            "source_chunk_ids",
        ]


class QuestionPaperSerializer(serializers.ModelSerializer):
    subject_name = serializers.CharField(source="subject.name", read_only=True)
    subject_code = serializers.CharField(source="subject.code", read_only=True)
    items = QuestionPaperItemSerializer(many=True, read_only=True)

    class Meta:
        model = QuestionPaper
        fields = [
            "id",
            "subject",
            "subject_name",
            "subject_code",
            "exam_pattern",
            "title",
            "blueprint_id",
            "duration_minutes",
            "maximum_marks",
            "difficulty",
            "source_grounded",
            "grounding_status",
            "validation_report",
            "ai_model",
            "items",
            "created_at",
        ]


class GenerateQuestionPaperRequestSerializer(serializers.Serializer):
    subject_id = serializers.UUIDField(required=False, allow_null=True)
    exam_pattern_id = serializers.UUIDField(required=False, allow_null=True)
    document_ids = serializers.ListField(child=serializers.UUIDField(), required=False, default=list)
    difficulty = serializers.ChoiceField(choices=["easy", "medium", "hard"], default="medium")
    title = serializers.CharField(required=False, allow_blank=True, default="")
    strict_grounding = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        if attrs.get("subject_id") and not Subject.objects.filter(id=attrs["subject_id"]).exists():
            raise serializers.ValidationError({"subject_id": "Selected subject not found."})
        if attrs.get("exam_pattern_id") and not ExamPattern.objects.filter(id=attrs["exam_pattern_id"]).exists():
            raise serializers.ValidationError({"exam_pattern_id": "Selected exam pattern not found."})
        return attrs


class GeneratedNoteSerializer(serializers.ModelSerializer):
    subject_name = serializers.CharField(source="subject.name", read_only=True)
    subject_code = serializers.CharField(source="subject.code", read_only=True)

    class Meta:
        model = GeneratedNote
        fields = [
            "id",
            "subject",
            "subject_name",
            "subject_code",
            "unit",
            "title",
            "content_json",
            "source_chunk_ids",
            "grounding_status",
            "ai_model",
            "created_at",
        ]


class GenerateNoteRequestSerializer(serializers.Serializer):
    subject_id = serializers.UUIDField(required=False, allow_null=True)
    unit_id = serializers.UUIDField(required=False, allow_null=True)
    topic = serializers.CharField(required=False, allow_blank=True, default="")
    document_ids = serializers.ListField(child=serializers.UUIDField(), required=False, default=list)

    def validate(self, attrs):
        if attrs.get("unit_id") and not Unit.objects.filter(id=attrs["unit_id"]).exists():
            raise serializers.ValidationError({"unit_id": "Selected unit not found."})
        return attrs


class FlashcardSerializer(serializers.ModelSerializer):
    class Meta:
        model = Flashcard
        fields = [
            "id",
            "order_index",
            "front",
            "back",
            "hint",
            "difficulty",
            "mastered",
            "source_chunk_ids",
        ]


class FlashcardSetSerializer(serializers.ModelSerializer):
    subject_name = serializers.CharField(source="subject.name", read_only=True)
    subject_code = serializers.CharField(source="subject.code", read_only=True)
    cards = FlashcardSerializer(many=True, read_only=True)

    class Meta:
        model = FlashcardSet
        fields = [
            "id",
            "subject",
            "subject_name",
            "subject_code",
            "title",
            "grounding_status",
            "ai_model",
            "cards",
            "created_at",
        ]


class GenerateFlashcardsRequestSerializer(serializers.Serializer):
    subject_id = serializers.UUIDField(required=False, allow_null=True)
    topic = serializers.CharField(required=False, allow_blank=True, default="")
    count = serializers.IntegerField(min_value=3, max_value=25, default=8)
    document_ids = serializers.ListField(child=serializers.UUIDField(), required=False, default=list)


class AnswerEvaluationSerializer(serializers.ModelSerializer):
    subject_name = serializers.CharField(source="subject.name", read_only=True)
    subject_code = serializers.CharField(source="subject.code", read_only=True)

    class Meta:
        model = AnswerEvaluation
        fields = [
            "id",
            "subject",
            "subject_name",
            "subject_code",
            "question",
            "student_answer",
            "max_marks",
            "indicative_score",
            "evaluation_json",
            "missing_points",
            "source_chunk_ids",
            "ai_model",
            "created_at",
        ]


class EvaluateAnswerRequestSerializer(serializers.Serializer):
    subject_id = serializers.UUIDField(required=False, allow_null=True)
    question = serializers.CharField(min_length=3)
    student_answer = serializers.CharField(min_length=5)
    max_marks = serializers.IntegerField(min_value=1, max_value=50, default=10)
    document_ids = serializers.ListField(child=serializers.UUIDField(), required=False, default=list)
