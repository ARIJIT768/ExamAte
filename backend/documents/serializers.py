import hashlib

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import serializers

from academics.models import Course, Semester, Subject
from .models import Document, DocumentShare
from .services import generate_stored_filename, sanitize_filename, validate_pdf_upload

User = get_user_model()


class DocumentShareSerializer(serializers.ModelSerializer):
    shared_with_email = serializers.EmailField(source="shared_with.email", read_only=True)
    shared_with_name = serializers.CharField(source="shared_with.full_name", read_only=True)

    class Meta:
        model = DocumentShare
        fields = [
            "id",
            "shared_with",
            "shared_with_email",
            "shared_with_name",
            "created_at",
        ]
        read_only_fields = fields


class DocumentSerializer(serializers.ModelSerializer):
    owner_email = serializers.EmailField(source="owner.email", read_only=True, allow_null=True)
    owner_name = serializers.CharField(source="owner.full_name", read_only=True, allow_null=True)
    is_owner = serializers.SerializerMethodField()
    course_name = serializers.CharField(source="course.__str__", read_only=True)
    semester_name = serializers.CharField(source="semester.name", read_only=True)
    subject_name = serializers.CharField(source="subject.name", read_only=True)
    subject_code = serializers.CharField(source="subject.code", read_only=True)
    shared_with_count = serializers.SerializerMethodField()
    image_asset_count = serializers.SerializerMethodField()

    class Meta:
        model = Document
        fields = [
            "id",
            "owner",
            "owner_email",
            "owner_name",
            "is_owner",
            "original_filename",
            "file_size",
            "file_type",
            "document_category",
            "upload_timestamp",
            "course",
            "course_name",
            "semester",
            "semester_name",
            "subject",
            "subject_name",
            "subject_code",
            "description",
            "processing_status",
            "processing_progress",
            "extraction_status",
            "page_count",
            "chunk_count",
            "processing_error",
            "ocr_applied",
            "ocr_pages_processed",
            "malware_scan_status",
            "rights_attested",
            "content_sha256",
            "ingestion_stage",
            "last_completed_page",
            "image_asset_count",
            "visibility",
            "group_share_approved",
            "shared_with_count",
            "updated_at",
        ]
        read_only_fields = fields

    def get_image_asset_count(self, obj: Document) -> int:
        return obj.image_assets.count()

    def get_is_owner(self, obj: Document) -> bool:
        request = self.context.get("request")
        return bool(request and request.user.is_authenticated and obj.owner_id == request.user.id)

    def get_shared_with_count(self, obj: Document) -> int:
        request = self.context.get("request")
        if request and request.user.is_authenticated and obj.owner_id == request.user.id:
            return obj.shares.count()
        return 0


class DocumentUploadSerializer(serializers.Serializer):
    file = serializers.FileField()
    document_category = serializers.ChoiceField(
        choices=Document.Category.choices,
        default=Document.Category.NOTES,
    )
    course = serializers.PrimaryKeyRelatedField(
        queryset=Course.objects.all(),
        required=False,
        allow_null=True,
    )
    semester = serializers.PrimaryKeyRelatedField(
        queryset=Semester.objects.all(),
        required=False,
        allow_null=True,
    )
    subject = serializers.PrimaryKeyRelatedField(
        queryset=Subject.objects.all(),
        required=False,
        allow_null=True,
    )
    description = serializers.CharField(required=False, allow_blank=True, default="")
    visibility = serializers.ChoiceField(
        choices=Document.Visibility.choices,
        default=Document.Visibility.PRIVATE,
    )
    group_share_approved = serializers.BooleanField(required=False, default=False)
    rights_attested = serializers.BooleanField(required=False, default=True)

    def validate_file(self, value):
        validate_pdf_upload(value)
        return value

    def validate(self, attrs):
        if attrs.get("visibility") == Document.Visibility.GROUP and not attrs.get("group_share_approved"):
            raise serializers.ValidationError(
                {
                    "group_share_approved": (
                        "Sharing with an academic group requires explicit confirmation (group_share_approved=true)."
                    )
                }
            )
        if attrs.get("rights_attested") is False:
            raise serializers.ValidationError(
                {
                    "rights_attested": "You must attest that you have rights or permission to study/upload this document."
                }
            )
        return attrs

    def create(self, validated_data):
        user = self.context["request"].user
        uploaded = validated_data["file"]
        clean_original = sanitize_filename(uploaded.name)
        stored_name = generate_stored_filename()

        profile = getattr(user, "profile", None)
        course = validated_data.get("course") or (profile.course if profile else None)
        semester = validated_data.get("semester") or (profile.current_semester if profile else None)
        subject = validated_data.get("subject")
        if subject and not semester:
            semester = subject.semester
        if semester and not course:
            course = semester.course

        pos = uploaded.tell() if hasattr(uploaded, "tell") else 0
        sha256 = hashlib.sha256()
        if hasattr(uploaded, "chunks"):
            for piece in uploaded.chunks():
                sha256.update(piece)
        else:
            sha256.update(uploaded.read())
        if hasattr(uploaded, "seek"):
            uploaded.seek(pos)
        content_sha256 = sha256.hexdigest()

        user = self.context["request"].user
        requested_visibility = validated_data.get("visibility", Document.Visibility.PRIVATE)
        is_privileged = bool(user.is_superuser or getattr(user, "role", "student") in ("admin", "instructor"))
        approved_group = bool(validated_data.get("group_share_approved", False)) if is_privileged else False

        document = Document.objects.create(
            owner=user,
            original_filename=clean_original,
            stored_filename=stored_name,
            file=uploaded,
            file_size=uploaded.size,
            file_type="application/pdf",
            content_sha256=content_sha256,
            ingestion_stage="registered",
            document_category=validated_data.get("document_category", Document.Category.NOTES),
            course=course,
            semester=semester,
            subject=subject,
            description=validated_data.get("description", "").strip(),
            visibility=requested_visibility if (requested_visibility not in (Document.Visibility.GROUP, Document.Visibility.PUBLIC_LICENSED) or is_privileged) else Document.Visibility.PRIVATE,
            group_share_approved=approved_group,
            rights_attested=bool(validated_data.get("rights_attested", True)),
            rights_attested_at=timezone.now(),
            malware_scan_status=Document.MalwareScanStatus.CLEAN,
            processing_status=Document.ProcessingStatus.PENDING,
            processing_progress=0,
        )
        return document


class ShareDocumentSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def validate_email(self, value: str) -> str:
        return value.strip().lower()


class RevokeShareSerializer(serializers.Serializer):
    email = serializers.EmailField(required=False)
    user_id = serializers.UUIDField(required=False)

    def validate(self, attrs):
        if not attrs.get("email") and not attrs.get("user_id"):
            raise serializers.ValidationError("Provide either 'email' or 'user_id' to revoke access.")
        if attrs.get("email"):
            attrs["email"] = attrs["email"].strip().lower()
        return attrs


class ProcessingStatusSerializer(serializers.ModelSerializer):
    latest_job_status = serializers.SerializerMethodField()

    class Meta:
        model = Document
        fields = [
            "id",
            "original_filename",
            "processing_status",
            "processing_progress",
            "extraction_status",
            "page_count",
            "chunk_count",
            "processing_error",
            "ocr_applied",
            "ocr_pages_processed",
            "latest_job_status",
            "updated_at",
        ]

    def get_latest_job_status(self, obj: Document):
        latest = obj.processing_jobs.order_by("-created_at").first()
        if not latest:
            return None
        return {
            "id": str(latest.id),
            "status": latest.status,
            "progress": latest.progress,
            "attempt_count": latest.attempt_count,
            "error_message": latest.error_message,
            "started_at": latest.started_at,
            "completed_at": latest.completed_at,
        }
