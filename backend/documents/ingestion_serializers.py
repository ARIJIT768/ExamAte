import hashlib

from django.conf import settings
from django.utils import timezone
from rest_framework import serializers

from academics.models import Course, Semester, Subject
from .docling_service import VALID_PROFILES, normalize_profile
from .models import Document, DocumentVersion, ImageAsset, ProcessingJob
from .services import generate_stored_filename, sanitize_filename, validate_pdf_upload
from .url_import import UrlImportError, validate_safe_pdf_url


class DocumentVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentVersion
        fields = [
            "id",
            "version_number",
            "source_sha256",
            "docling_version",
            "pipeline_version",
            "profile",
            "status",
            "source_file_retained",
            "page_count",
            "extracted_char_count",
            "table_count",
            "picture_count",
            "chunk_count",
            "warnings",
            "stats",
            "created_at",
        ]
        read_only_fields = fields


class ImageAssetDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = ImageAsset
        fields = [
            "id",
            "asset_index",
            "page_number",
            "width",
            "height",
            "image_format",
            "mime_type",
            "file_size",
            "checksum",
            "bbox",
            "caption",
            "nearby_heading",
            "extraction_method",
            "review_status",
            "source_url",
            "license_name",
        ]
        read_only_fields = fields


class IngestionJobSerializer(serializers.ModelSerializer):
    document_id = serializers.UUIDField(source="document.id", read_only=True)
    document_status = serializers.CharField(source="document.processing_status", read_only=True)
    document_title = serializers.CharField(source="document.title", read_only=True)
    original_filename = serializers.CharField(source="document.original_filename", read_only=True)
    version_id = serializers.UUIDField(source="document_version.id", read_only=True, allow_null=True)

    class Meta:
        model = ProcessingJob
        fields = [
            "id",
            "document_id",
            "document_status",
            "document_title",
            "original_filename",
            "version_id",
            "celery_task_id",
            "status",
            "stage",
            "progress",
            "last_completed_page",
            "total_pages",
            "attempt_count",
            "error_code",
            "error_message",
            "warnings",
            "stats",
            "started_at",
            "completed_at",
            "created_at",
        ]
        read_only_fields = fields


class IngestionDocumentSerializer(serializers.ModelSerializer):
    latest_version = serializers.SerializerMethodField()
    latest_job = serializers.SerializerMethodField()

    class Meta:
        model = Document
        fields = [
            "id",
            "title",
            "original_filename",
            "source_type",
            "source_url",
            "publisher_or_owner",
            "license_name",
            "license_url",
            "rights_status",
            "retrieved_at",
            "allow_redistribution",
            "visibility",
            "document_category",
            "course",
            "semester",
            "subject",
            "description",
            "file_size",
            "content_sha256",
            "page_count",
            "chunk_count",
            "current_version",
            "processing_status",
            "ingestion_stage",
            "processing_progress",
            "processing_error",
            "latest_version",
            "latest_job",
            "upload_timestamp",
            "updated_at",
        ]
        read_only_fields = fields

    def get_latest_version(self, obj: Document):
        ver = obj.versions.order_by("-version_number").first()
        return DocumentVersionSerializer(ver).data if ver else None

    def get_latest_job(self, obj: Document):
        job = obj.processing_jobs.order_by("-created_at").first()
        return IngestionJobSerializer(job).data if job else None


class IngestionUploadSerializer(serializers.Serializer):
    file = serializers.FileField()
    title = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    document_category = serializers.ChoiceField(
        choices=Document.Category.choices,
        default=Document.Category.REFERENCE,
    )
    course = serializers.PrimaryKeyRelatedField(queryset=Course.objects.all(), required=False, allow_null=True)
    semester = serializers.PrimaryKeyRelatedField(queryset=Semester.objects.all(), required=False, allow_null=True)
    subject = serializers.PrimaryKeyRelatedField(queryset=Subject.objects.all(), required=False, allow_null=True)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    visibility = serializers.ChoiceField(choices=Document.Visibility.choices, default=Document.Visibility.PRIVATE)
    profile = serializers.ChoiceField(choices=[(p, p) for p in sorted(VALID_PROFILES)], required=False, default="balanced")
    retain_source_pdf = serializers.BooleanField(required=False, default=True)
    rights_attested = serializers.BooleanField(required=False, default=True)
    license_name = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    publisher_or_owner = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")

    def validate_file(self, value):
        max_bytes = int(getattr(settings, "DOCLING_MAX_FILE_MB", 100)) * 1024 * 1024
        orig_limit = getattr(settings, "MAX_UPLOAD_SIZE", 20 * 1024 * 1024)
        # Validate PDF header, extension, and malware screening using ingestion size cap
        if value.size > max_bytes:
            raise serializers.ValidationError(
                f"File size exceeds ingestion limit of {getattr(settings, 'DOCLING_MAX_FILE_MB', 100)} MB."
            )
        prev_max = getattr(settings, "MAX_UPLOAD_SIZE", orig_limit)
        try:
            settings.MAX_UPLOAD_SIZE = max(prev_max, max_bytes)
            validate_pdf_upload(value)
        finally:
            settings.MAX_UPLOAD_SIZE = prev_max
        return value

    def validate(self, attrs):
        if attrs.get("rights_attested") is False:
            raise serializers.ValidationError({"rights_attested": "Rights attestation is required."})
        return attrs

    def create(self, validated_data):
        user = self.context["request"].user
        uploaded = validated_data["file"]
        clean_original = sanitize_filename(uploaded.name)
        stored_name = generate_stored_filename()

        pos = uploaded.tell() if hasattr(uploaded, "tell") else 0
        sha = hashlib.sha256()
        if hasattr(uploaded, "chunks"):
            for piece in uploaded.chunks():
                sha.update(piece)
        else:
            sha.update(uploaded.read())
        if hasattr(uploaded, "seek"):
            uploaded.seek(pos)

        is_priv = bool(user.is_superuser or getattr(user, "role", "student") in ("admin", "instructor"))
        req_vis = validated_data.get("visibility", Document.Visibility.PRIVATE)
        vis = req_vis if (req_vis not in (Document.Visibility.GROUP, Document.Visibility.PUBLIC_LICENSED) or is_priv) else Document.Visibility.PRIVATE

        return Document.objects.create(
            owner=user,
            title=(validated_data.get("title") or clean_original).strip()[:255],
            source_type=Document.SourceType.UPLOAD,
            original_filename=clean_original,
            stored_filename=stored_name,
            file=uploaded,
            file_size=uploaded.size,
            file_type="application/pdf",
            content_sha256=sha.hexdigest(),
            document_category=validated_data.get("document_category", Document.Category.REFERENCE),
            course=validated_data.get("course"),
            semester=validated_data.get("semester"),
            subject=validated_data.get("subject"),
            description=validated_data.get("description", "").strip(),
            visibility=vis,
            group_share_approved=bool(is_priv and vis == Document.Visibility.GROUP),
            rights_attested=True,
            rights_attested_at=timezone.now(),
            rights_status=Document.RightsStatus.APPROVED if is_priv and vis == Document.Visibility.PUBLIC_LICENSED else Document.RightsStatus.REVIEW_REQUIRED,
            license_name=validated_data.get("license_name", "").strip(),
            publisher_or_owner=validated_data.get("publisher_or_owner", "").strip(),
            malware_scan_status=Document.MalwareScanStatus.CLEAN,
            processing_status=Document.ProcessingStatus.QUEUED,
            ingestion_stage="QUEUED",
        )


class IngestionUrlImportSerializer(serializers.Serializer):
    url = serializers.URLField(max_length=1000)
    title = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    document_category = serializers.ChoiceField(
        choices=Document.Category.choices,
        default=Document.Category.REFERENCE,
    )
    course = serializers.PrimaryKeyRelatedField(queryset=Course.objects.all(), required=False, allow_null=True)
    semester = serializers.PrimaryKeyRelatedField(queryset=Semester.objects.all(), required=False, allow_null=True)
    subject = serializers.PrimaryKeyRelatedField(queryset=Subject.objects.all(), required=False, allow_null=True)
    publisher_or_owner = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    license_name = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    license_url = serializers.URLField(max_length=500, required=False, allow_blank=True, default="")
    rights_status = serializers.ChoiceField(
        choices=Document.RightsStatus.choices,
        default=Document.RightsStatus.REVIEW_REQUIRED,
    )
    visibility = serializers.ChoiceField(
        choices=Document.Visibility.choices,
        default=Document.Visibility.PRIVATE,
    )
    profile = serializers.ChoiceField(choices=[(p, p) for p in sorted(VALID_PROFILES)], required=False, default="balanced")
    retain_source_pdf = serializers.BooleanField(required=False, default=False)

    def validate_url(self, value):
        try:
            return validate_safe_pdf_url(value)
        except UrlImportError as exc:
            raise serializers.ValidationError(str(exc)) from exc


class IngestionReprocessSerializer(serializers.Serializer):
    profile = serializers.ChoiceField(choices=[(p, p) for p in sorted(VALID_PROFILES)], required=False)
    pipeline_version = serializers.CharField(max_length=64, required=False)
    retain_source_pdf = serializers.BooleanField(required=False)
    force = serializers.BooleanField(required=False, default=True)

    def validate_profile(self, value):
        return normalize_profile(value)
