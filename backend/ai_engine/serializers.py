from rest_framework import serializers


class BaseAIToolSerializer(serializers.Serializer):
    subject_id = serializers.UUIDField(required=False, allow_null=True)
    document_id = serializers.UUIDField(required=False, allow_null=True)
    document_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        default=list,
    )


class SummariseSerializer(BaseAIToolSerializer):
    topic = serializers.CharField(required=False, allow_blank=True, default="")


class MCQGeneratorSerializer(BaseAIToolSerializer):
    topic = serializers.CharField(required=False, allow_blank=True, default="")
    count = serializers.IntegerField(min_value=1, max_value=20, default=5)
    difficulty = serializers.ChoiceField(choices=["easy", "medium", "hard"], default="medium")


class RevisionNotesSerializer(BaseAIToolSerializer):
    topic = serializers.CharField(required=False, allow_blank=True, default="")


class PracticeQuestionsSerializer(BaseAIToolSerializer):
    topic = serializers.CharField(required=False, allow_blank=True, default="")
    count = serializers.IntegerField(min_value=1, max_value=15, default=5)
    difficulty = serializers.ChoiceField(choices=["easy", "medium", "hard"], default="medium")
    question_type = serializers.ChoiceField(
        choices=["mixed", "2_mark", "5_mark", "10_mark"],
        default="mixed",
    )


class ExamAnswerSerializer(BaseAIToolSerializer):
    question = serializers.CharField(min_length=3)
    marks_type = serializers.ChoiceField(choices=["2_mark", "5_mark", "10_mark"], default="10_mark")


class EvaluateAnswerSerializer(BaseAIToolSerializer):
    question = serializers.CharField(min_length=3)
    student_answer = serializers.CharField(min_length=5)
    max_marks = serializers.IntegerField(min_value=1, max_value=20, default=10)
