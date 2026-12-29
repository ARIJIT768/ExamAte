from rest_framework import serializers

from academics.models import Subject
from documents.models import Document
from documents.permissions import get_accessible_documents_queryset
from .models import Conversation, Message, MessageSource


class MessageSourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = MessageSource
        fields = [
            "id",
            "document",
            "chunk_id",
            "document_name",
            "page_number",
            "chunk_index",
            "relevance_score",
            "snippet",
        ]


class MessageSerializer(serializers.ModelSerializer):
    sources = MessageSourceSerializer(many=True, read_only=True)

    class Meta:
        model = Message
        fields = [
            "id",
            "conversation",
            "sender",
            "content",
            "mode",
            "ai_model",
            "has_sufficient_context",
            "grounding_status",
            "sources",
            "created_at",
        ]
        read_only_fields = fields


class ConversationSerializer(serializers.ModelSerializer):
    subject_name = serializers.CharField(source="subject.name", read_only=True)
    subject_code = serializers.CharField(source="subject.code", read_only=True)
    message_count = serializers.SerializerMethodField()
    last_message_preview = serializers.SerializerMethodField()
    selected_document_ids = serializers.PrimaryKeyRelatedField(
        source="selected_documents",
        queryset=Document.objects.all(),
        many=True,
        required=False,
    )

    class Meta:
        model = Conversation
        fields = [
            "id",
            "title",
            "subject",
            "subject_name",
            "subject_code",
            "selected_document_ids",
            "message_count",
            "last_message_preview",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_message_count(self, obj: Conversation) -> int:
        return obj.messages.count()

    def get_last_message_preview(self, obj: Conversation) -> str:
        last_msg = obj.messages.order_by("-created_at").first()
        if not last_msg:
            return ""
        return last_msg.content[:120]


class ConversationCreateUpdateSerializer(serializers.ModelSerializer):
    subject = serializers.PrimaryKeyRelatedField(
        queryset=Subject.objects.all(),
        required=False,
        allow_null=True,
    )
    selected_document_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        default=list,
    )

    class Meta:
        model = Conversation
        fields = ["title", "subject", "selected_document_ids"]

    def validate_selected_document_ids(self, value):
        if not value:
            return []
        request = self.context["request"]
        accessible_ids = set(
            get_accessible_documents_queryset(request.user)
            .filter(id__in=value)
            .values_list("id", flat=True)
        )
        requested_ids = set(value)
        if not requested_ids.issubset(accessible_ids):
            raise serializers.ValidationError(
                "One or more selected documents do not exist or you do not have permission to access them."
            )
        return value

    def create(self, validated_data):
        doc_ids = validated_data.pop("selected_document_ids", [])
        conv = Conversation.objects.create(owner=self.context["request"].user, **validated_data)
        if doc_ids:
            conv.selected_documents.set(Document.objects.filter(id__in=doc_ids))
        return conv

    def update(self, instance: Conversation, validated_data):
        doc_ids = validated_data.pop("selected_document_ids", None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        instance.save()
        if doc_ids is not None:
            instance.selected_documents.set(Document.objects.filter(id__in=doc_ids))
        return instance


class SendMessageSerializer(serializers.Serializer):
    content = serializers.CharField(min_length=1, max_length=8000)
    mode = serializers.ChoiceField(
        choices=[
            "normal",
            "exam_10",
            "short_2",
            "short_5",
            "summary",
            "mcq",
            "revision_notes",
            "practice",
            "evaluate",
        ],
        default="normal",
    )
    subject_id = serializers.UUIDField(required=False, allow_null=True)
    document_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        allow_null=True,
    )
    extra_params = serializers.DictField(required=False, default=dict)

    def validate_document_ids(self, value):
        if not value:
            return value
        request = self.context["request"]
        accessible_ids = set(
            get_accessible_documents_queryset(request.user)
            .filter(id__in=value)
            .values_list("id", flat=True)
        )
        if not set(value).issubset(accessible_ids):
            raise serializers.ValidationError(
                "One or more referenced documents do not exist or you do not have permission to access them."
            )
        return value
