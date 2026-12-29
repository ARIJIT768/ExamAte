from rest_framework import serializers

from generators.models import GeneratedNote, QuestionPaper
from .models import ExportJob


class ExportJobSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExportJob
        fields = [
            "id",
            "export_type",
            "question_paper",
            "generated_note",
            "title",
            "template_version",
            "status",
            "file_size",
            "download_count",
            "error_message",
            "manifest_json",
            "expires_at",
            "created_at",
            "completed_at",
        ]
        read_only_fields = fields


class ExportJobCreateSerializer(serializers.Serializer):
    export_type = serializers.ChoiceField(choices=ExportJob.ExportType.choices)
    question_paper_id = serializers.UUIDField(required=False, allow_null=True)
    generated_note_id = serializers.UUIDField(required=False, allow_null=True)

    def validate(self, attrs):
        user = self.context["request"].user
        etype = attrs["export_type"]
        if etype in (ExportJob.ExportType.QUESTION_PAPER, ExportJob.ExportType.ANSWER_KEY):
            pid = attrs.get("question_paper_id")
            if not pid:
                raise serializers.ValidationError({"question_paper_id": "question_paper_id is required."})
            paper = QuestionPaper.objects.filter(id=pid, owner=user).first()
            if not paper:
                raise serializers.ValidationError({"question_paper_id": "Question paper not found."})
            attrs["paper"] = paper
        elif etype == ExportJob.ExportType.REVISION_NOTES:
            nid = attrs.get("generated_note_id")
            if not nid:
                raise serializers.ValidationError({"generated_note_id": "generated_note_id is required."})
            note = GeneratedNote.objects.filter(id=nid, owner=user).first()
            if not note:
                raise serializers.ValidationError({"generated_note_id": "Generated note not found."})
            attrs["note"] = note
        return attrs
