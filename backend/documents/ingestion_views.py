import io
import json
import logging
import os
import zipfile
from urllib.parse import urlparse

from django.conf import settings
from django.core.files.storage import default_storage
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAdminRole
from .docling_service import normalize_profile
from .ingestion_serializers import (
    DocumentVersionSerializer,
    ImageAssetDetailSerializer,
    IngestionDocumentSerializer,
    IngestionJobSerializer,
    IngestionReprocessSerializer,
    IngestionUploadSerializer,
    IngestionUrlImportSerializer,
)
from .models import Document, DocumentVersion, ImageAsset, ProcessingJob
from .permissions import (
    IsDocumentAccessible,
    IsDocumentOwnerOrAdmin,
    get_accessible_documents_queryset,
    is_privileged_ingestion_user,
)
from .services import generate_stored_filename, sanitize_filename
from .storage import delete_private_file, get_presigned_download_url, safe_header_filename
from .tasks import ingest_document_with_docling_task

logger = logging.getLogger(__name__)


def _can_view_ingestion_doc(user, doc: Document) -> bool:
    if is_privileged_ingestion_user(user):
        return True
    return IsDocumentAccessible().has_object_permission(type("Req", (), {"user": user})(), None, doc)


def _read_storage_bytes(key: str) -> bytes:
    if not key or not default_storage.exists(key):
        raise FileNotFoundError(key)
    with default_storage.open(key, "rb") as fh:
        return fh.read()


class IngestionDocumentListCreateView(generics.ListCreateAPIView):
    """
    GET: List documents in the structured Docling ingestion view (admins see all; students see accessible).
    POST: Upload a PDF and queue Docling conversion (returns 202 Accepted).
    """

    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return IngestionUploadSerializer
        return IngestionDocumentSerializer

    def get_queryset(self):
        if is_privileged_ingestion_user(self.request.user):
            return Document.objects.select_related("owner", "course", "semester", "subject").order_by("-upload_timestamp")
        return get_accessible_documents_queryset(self.request.user).order_by("-upload_timestamp")

    def create(self, request, *args, **kwargs):
        serializer = IngestionUploadSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        document = serializer.save()

        profile = normalize_profile(serializer.validated_data.get("profile"))
        retain = bool(serializer.validated_data.get("retain_source_pdf", True))

        job = ProcessingJob.objects.create(
            document=document,
            status=ProcessingJob.Status.QUEUED,
            stage="QUEUED",
            progress=0,
        )
        async_res = ingest_document_with_docling_task.delay(
            str(document.id),
            str(job.id),
            profile=profile,
            retain_source_pdf=retain,
        )
        job.celery_task_id = getattr(async_res, "id", "") or ""
        job.save(update_fields=["celery_task_id"])

        document.refresh_from_db()
        job.refresh_from_db()
        return Response(
            {
                "document": IngestionDocumentSerializer(document).data,
                "job": IngestionJobSerializer(job).data,
                "status_url": f"/api/ingestion/jobs/{job.id}/",
                "document_url": f"/api/ingestion/documents/{document.id}/",
            },
            status=status.HTTP_202_ACCEPTED,
        )


class IngestionUrlImportView(APIView):
    """Admin-only direct PDF URL import with strict SSRF & streaming size protection."""

    permission_classes = [IsAdminRole]
    parser_classes = [JSONParser]

    def post(self, request):
        if not getattr(settings, "INGESTION_ALLOW_URL_IMPORT", True):
            return Response(
                {"detail": "URL import is disabled by configuration."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = IngestionUrlImportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        vd = serializer.validated_data

        url = vd["url"]
        raw_name = os.path.basename(urlparse(url).path) or "imported_document.pdf"
        clean_name = sanitize_filename(raw_name)

        document = Document.objects.create(
            owner=request.user,
            title=(vd.get("title") or clean_name).strip()[:255],
            source_type=Document.SourceType.URL,
            source_url=url,
            publisher_or_owner=vd.get("publisher_or_owner", "").strip(),
            license_name=vd.get("license_name", "").strip(),
            license_url=vd.get("license_url", "").strip(),
            rights_status=vd.get("rights_status", Document.RightsStatus.REVIEW_REQUIRED),
            visibility=vd.get("visibility", Document.Visibility.PRIVATE),
            allow_redistribution=(
                vd.get("rights_status") == Document.RightsStatus.APPROVED
                and vd.get("visibility") == Document.Visibility.PUBLIC_LICENSED
            ),
            original_filename=clean_name,
            stored_filename=generate_stored_filename(),
            file=None,
            file_size=0,
            document_category=vd.get("document_category", Document.Category.REFERENCE),
            course=vd.get("course"),
            semester=vd.get("semester"),
            subject=vd.get("subject"),
            processing_status=Document.ProcessingStatus.QUEUED,
            ingestion_stage="QUEUED",
        )
        job = ProcessingJob.objects.create(
            document=document,
            status=ProcessingJob.Status.QUEUED,
            stage="QUEUED",
            progress=0,
        )
        async_res = ingest_document_with_docling_task.delay(
            str(document.id),
            str(job.id),
            profile=normalize_profile(vd.get("profile")),
            retain_source_pdf=bool(vd.get("retain_source_pdf", False)),
            import_url=url,
        )
        job.celery_task_id = getattr(async_res, "id", "") or ""
        job.save(update_fields=["celery_task_id"])

        document.refresh_from_db()
        job.refresh_from_db()
        return Response(
            {
                "document": IngestionDocumentSerializer(document).data,
                "job": IngestionJobSerializer(job).data,
                "status_url": f"/api/ingestion/jobs/{job.id}/",
                "document_url": f"/api/ingestion/documents/{document.id}/",
            },
            status=status.HTTP_202_ACCEPTED,
        )


class IngestionJobDetailView(APIView):
    """Poll ingestion job status, progress, warnings, and timing statistics."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, job_id):
        job = get_object_or_404(ProcessingJob.objects.select_related("document", "document_version"), id=job_id)
        if not _can_view_ingestion_doc(request.user, job.document):
            return Response({"detail": "Permission denied."}, status=status.HTTP_403_FORBIDDEN)
        return Response(IngestionJobSerializer(job).data, status=status.HTTP_200_OK)


class IngestionDocumentDetailView(generics.RetrieveDestroyAPIView):
    """GET metadata/version details or DELETE document and stored artifacts."""

    permission_classes = [permissions.IsAuthenticated]
    serializer_class = IngestionDocumentSerializer
    lookup_field = "id"

    def get_object(self):
        doc = get_object_or_404(Document, id=self.kwargs["id"])
        if self.request.method == "DELETE":
            if not IsDocumentOwnerOrAdmin().has_object_permission(self.request, self, doc):
                self.permission_denied(self.request, message="Only owner or admin may delete this document.")
        else:
            if not _can_view_ingestion_doc(self.request.user, doc):
                self.permission_denied(self.request, message="Permission denied.")
        return doc

    def perform_destroy(self, instance: Document):
        try:
            delete_private_file(instance)
        except Exception:
            pass
        for ver in instance.versions.all():
            for key in (ver.json_artifact_key, ver.markdown_artifact_key, ver.chunks_artifact_key, ver.manifest_artifact_key):
                if key and default_storage.exists(key):
                    try:
                        default_storage.delete(key)
                    except Exception:
                        pass
        for asset in instance.image_assets.all():
            try:
                if asset.image_file:
                    asset.image_file.delete(save=False)
            except Exception:
                pass
        instance.delete()


class IngestionArtifactsView(APIView):
    """
    List and download Docling conversion artifacts (JSON, Markdown, Chunks JSONL, Manifest, Images, or ZIP).
    Never exposes server filesystem paths.
    """

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, id):
        doc = get_object_or_404(Document, id=id)
        if not _can_view_ingestion_doc(request.user, doc):
            return Response({"detail": "Permission denied."}, status=status.HTTP_403_FORBIDDEN)

        version_id = request.query_params.get("version_id")
        if version_id:
            ver = get_object_or_404(DocumentVersion, id=version_id, document=doc)
        else:
            ver = doc.versions.order_by("-version_number").first()

        if not ver:
            return Response({"detail": "No conversion versions exist for this document yet."}, status=status.HTTP_404_NOT_FOUND)

        download = (request.query_params.get("download") or "").strip().lower()
        base_name = safe_header_filename((doc.original_filename or "document").rsplit(".", 1)[0])

        if download == "json":
            data = _read_storage_bytes(ver.json_artifact_key)
            resp = HttpResponse(data, content_type="application/json; charset=utf-8")
            resp["Content-Disposition"] = f'attachment; filename="{base_name}.docling.json"'
            return resp
        if download == "markdown":
            data = _read_storage_bytes(ver.markdown_artifact_key)
            resp = HttpResponse(data, content_type="text/markdown; charset=utf-8")
            resp["Content-Disposition"] = f'attachment; filename="{base_name}.md"'
            return resp
        if download == "chunks":
            data = _read_storage_bytes(ver.chunks_artifact_key)
            resp = HttpResponse(data, content_type="application/x-ndjson; charset=utf-8")
            resp["Content-Disposition"] = f'attachment; filename="{base_name}.chunks.jsonl"'
            return resp
        if download == "manifest":
            data = _read_storage_bytes(ver.manifest_artifact_key)
            resp = HttpResponse(data, content_type="application/json; charset=utf-8")
            resp["Content-Disposition"] = f'attachment; filename="{base_name}.manifest.json"'
            return resp
        if download == "zip":
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                for arcname, key in [
                    ("document.json", ver.json_artifact_key),
                    ("document.md", ver.markdown_artifact_key),
                    ("chunks.jsonl", ver.chunks_artifact_key),
                    ("manifest.json", ver.manifest_artifact_key),
                ]:
                    if key and default_storage.exists(key):
                        zf.writestr(arcname, _read_storage_bytes(key))
                for asset in ver.image_assets.order_by("asset_index"):
                    if asset.image_file and default_storage.exists(asset.image_file.name):
                        rel_img = f"images/{asset.id}.{asset.image_format}"
                        zf.writestr(rel_img, _read_storage_bytes(asset.image_file.name))
            resp = HttpResponse(buf.getvalue(), content_type="application/zip")
            resp["Content-Disposition"] = f'attachment; filename="{base_name}-artifacts.zip"'
            return resp

        # JSON summary + optional Markdown preview + asset descriptors
        md_preview = ""
        if ver.markdown_artifact_key and default_storage.exists(ver.markdown_artifact_key):
            md_preview = _read_storage_bytes(ver.markdown_artifact_key)[:25000].decode("utf-8", errors="replace")

        manifest_data = {}
        if ver.manifest_artifact_key and default_storage.exists(ver.manifest_artifact_key):
            try:
                manifest_data = json.loads(_read_storage_bytes(ver.manifest_artifact_key).decode("utf-8"))
            except Exception:
                manifest_data = {}

        assets = ver.image_assets.order_by("asset_index")
        asset_items = []
        for asset in assets:
            item = ImageAssetDetailSerializer(asset).data
            item["download_url"] = f"/api/ingestion/documents/{doc.id}/assets/{asset.id}/"
            asset_items.append(item)

        return Response(
            {
                "document_id": str(doc.id),
                "version": DocumentVersionSerializer(ver).data,
                "artifacts": {
                    "json": f"/api/ingestion/documents/{doc.id}/artifacts/?version_id={ver.id}&download=json",
                    "markdown": f"/api/ingestion/documents/{doc.id}/artifacts/?version_id={ver.id}&download=markdown",
                    "chunks": f"/api/ingestion/documents/{doc.id}/artifacts/?version_id={ver.id}&download=chunks",
                    "manifest": f"/api/ingestion/documents/{doc.id}/artifacts/?version_id={ver.id}&download=manifest",
                    "zip": f"/api/ingestion/documents/{doc.id}/artifacts/?version_id={ver.id}&download=zip",
                },
                "markdown_preview": md_preview,
                "manifest": manifest_data,
                "images": asset_items,
            },
            status=status.HTTP_200_OK,
        )


class IngestionAssetDownloadView(APIView):
    """Serve an extracted ImageAsset securely only to authorized viewers."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, id, asset_id):
        doc = get_object_or_404(Document, id=id)
        if not _can_view_ingestion_doc(request.user, doc):
            return Response({"detail": "Permission denied."}, status=status.HTTP_403_FORBIDDEN)
        asset = get_object_or_404(ImageAsset, id=asset_id, document=doc)
        if not asset.image_file:
            return Response({"detail": "Image file unavailable."}, status=status.HTTP_404_NOT_FOUND)
        presigned = get_presigned_download_url(asset.image_file, f"{asset.id}.{asset.image_format}")
        if presigned:
            from django.http import HttpResponseRedirect

            return HttpResponseRedirect(presigned)
        with asset.image_file.open("rb") as fh:
            resp = HttpResponse(fh.read(), content_type=asset.mime_type or "image/png")
        resp["Content-Disposition"] = f'inline; filename="{asset.id}.{asset.image_format}"'
        return resp


class IngestionReprocessView(APIView):
    """Create a new versioned Docling conversion run (admin or owner)."""

    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [JSONParser]

    def post(self, request, id):
        doc = get_object_or_404(Document, id=id)
        if not IsDocumentOwnerOrAdmin().has_object_permission(request, self, doc):
            return Response({"detail": "Only owner or admin may reprocess this document."}, status=status.HTTP_403_FORBIDDEN)
        if not doc.file and not doc.source_url:
            return Response(
                {"detail": "No retained source PDF or source_url is available for reprocessing."},
                status=status.HTTP_409_CONFLICT,
            )

        serializer = IngestionReprocessSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        vd = serializer.validated_data

        job = ProcessingJob.objects.create(
            document=doc,
            status=ProcessingJob.Status.QUEUED,
            stage="QUEUED",
            progress=0,
        )
        async_res = ingest_document_with_docling_task.delay(
            str(doc.id),
            str(job.id),
            profile=vd.get("profile"),
            pipeline_version=vd.get("pipeline_version"),
            retain_source_pdf=vd.get("retain_source_pdf", bool(doc.file)),
            force_reprocess=bool(vd.get("force", True)),
            import_url=doc.source_url if not doc.file else None,
        )
        job.celery_task_id = getattr(async_res, "id", "") or ""
        job.save(update_fields=["celery_task_id"])

        job.refresh_from_db()
        return Response(
            {
                "job": IngestionJobSerializer(job).data,
                "status_url": f"/api/ingestion/jobs/{job.id}/",
            },
            status=status.HTTP_202_ACCEPTED,
        )
