import logging

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.http import FileResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Document, DocumentShare, ProcessingJob
from .permissions import IsDocumentAccessible, IsDocumentOwner, get_accessible_documents_queryset
from .serializers import (
    DocumentSerializer,
    DocumentShareSerializer,
    DocumentUploadSerializer,
    ProcessingStatusSerializer,
    RevokeShareSerializer,
    ShareDocumentSerializer,
)
from .storage import (
    delete_private_file,
    get_presigned_download_url,
    resolve_local_path_if_applicable,
    safe_header_filename,
)
from .tasks import process_document_task

logger = logging.getLogger(__name__)
User = get_user_model()


class DocumentListCreateView(generics.ListCreateAPIView):
    """
    GET: List documents owned by or shared with the authenticated student.
    POST: Upload a new PDF document and queue asynchronous Celery processing.
    """

    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return DocumentUploadSerializer
        return DocumentSerializer

    def get_queryset(self):
        qs = get_accessible_documents_queryset(self.request.user)
        ownership = self.request.query_params.get("ownership")
        subject_id = self.request.query_params.get("subject")
        status_filter = self.request.query_params.get("status")
        search = self.request.query_params.get("search")

        if ownership == "owned":
            qs = qs.filter(owner=self.request.user)
        elif ownership == "shared":
            qs = qs.exclude(owner=self.request.user)

        if subject_id:
            qs = qs.filter(subject_id=subject_id)
        if status_filter:
            qs = qs.filter(processing_status=status_filter)
        if search:
            qs = qs.filter(
                Q(original_filename__icontains=search) | Q(description__icontains=search)
            )
        return qs

    def create(self, request, *args, **kwargs):
        serializer = DocumentUploadSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)

        # Enforce storage quota when ai_gateway ledger is available
        try:
            from ai_gateway.ledger import check_storage_quota

            check_storage_quota(request.user, serializer.validated_data["file"].size)
        except ImportError:
            pass
        except Exception as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_402_PAYMENT_REQUIRED)

        document = serializer.save()

        job = ProcessingJob.objects.create(
            document=document,
            status=ProcessingJob.Status.QUEUED,
            progress=0,
        )

        try:
            async_result = process_document_task.delay(str(document.id), str(job.id))
            job.celery_task_id = getattr(async_result, "id", "") or ""
            job.save(update_fields=["celery_task_id"])
        except Exception as exc:
            logger.exception("Failed to queue Celery task for document %s", document.id)
            document.processing_status = Document.ProcessingStatus.FAILED
            document.processing_error = "Background worker queue is unavailable. Please ensure Redis & Celery are running."
            document.save(update_fields=["processing_status", "processing_error"])
            job.status = ProcessingJob.Status.FAILED
            job.error_message = str(exc)
            job.save(update_fields=["status", "error_message"])

        document.refresh_from_db()
        return Response(
            DocumentSerializer(document, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class SharedDocumentListView(generics.ListAPIView):
    """List documents shared with the authenticated user (explicitly or via approved group)."""

    permission_classes = [permissions.IsAuthenticated]
    serializer_class = DocumentSerializer

    def get_queryset(self):
        return get_accessible_documents_queryset(self.request.user).exclude(owner=self.request.user)


class DocumentDetailView(generics.RetrieveDestroyAPIView):
    """
    GET: Retrieve metadata for an accessible document.
    DELETE: Delete an owned document (and its file + chunks).
    """

    permission_classes = [permissions.IsAuthenticated]
    serializer_class = DocumentSerializer
    lookup_field = "id"

    def get_object(self):
        doc = get_object_or_404(
            Document.objects.select_related("owner", "course", "semester", "subject"),
            id=self.kwargs["id"],
        )
        perm = IsDocumentOwner() if self.request.method == "DELETE" else IsDocumentAccessible()
        if not perm.has_object_permission(self.request, self, doc):
            self.permission_denied(self.request, message="You do not have permission to access this document.")
        return doc

    def perform_destroy(self, instance: Document):
        try:
            delete_private_file(instance)
        except Exception:
            logger.warning("Could not remove stored file for document %s during deletion.", instance.id)
        instance.delete()


class DocumentDownloadView(APIView):
    """Authorize and stream a private PDF securely (or redirect to presigned S3/R2 URL)."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, id):
        doc = get_object_or_404(Document, id=id)
        if not IsDocumentAccessible().has_object_permission(request, self, doc):
            return Response(
                {"detail": "You do not have permission to download this document."},
                status=status.HTTP_403_FORBIDDEN,
            )

        presigned = get_presigned_download_url(doc.file, doc.original_filename)
        if presigned:
            return HttpResponseRedirect(presigned)

        local_path = resolve_local_path_if_applicable(doc.file)
        if local_path is not None:
            if not local_path.exists():
                return Response({"detail": "Stored PDF file not found."}, status=status.HTTP_404_NOT_FOUND)
            response = FileResponse(open(local_path, "rb"), content_type="application/pdf")
        else:
            response = FileResponse(doc.file.open("rb"), content_type="application/pdf")

        response["Content-Disposition"] = f'inline; filename="{safe_header_filename(doc.original_filename)}"'
        return response


class DocumentProcessingStatusView(APIView):
    """Check asynchronous PDF processing progress and status."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, id):
        doc = get_object_or_404(Document, id=id)
        if not IsDocumentAccessible().has_object_permission(request, self, doc):
            return Response(
                {"detail": "You do not have permission to access this document."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return Response(ProcessingStatusSerializer(doc).data, status=status.HTTP_200_OK)


class DocumentReprocessView(APIView):
    """Allow document owner to retry failed processing."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, id):
        doc = get_object_or_404(Document, id=id)
        if not IsDocumentOwner().has_object_permission(request, self, doc):
            return Response(
                {"detail": "Only the document owner can trigger reprocessing."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if doc.processing_status == Document.ProcessingStatus.PROCESSING:
            return Response({"detail": "Document is already being processed."}, status=status.HTTP_409_CONFLICT)

        doc.processing_status = Document.ProcessingStatus.PENDING
        doc.processing_progress = 0
        doc.processing_error = ""
        doc.save(update_fields=["processing_status", "processing_progress", "processing_error"])
        job = ProcessingJob.objects.create(document=doc, status=ProcessingJob.Status.QUEUED)
        process_document_task.delay(str(doc.id), str(job.id))
        doc.refresh_from_db()
        return Response(ProcessingStatusSerializer(doc).data, status=status.HTTP_202_ACCEPTED)


class DocumentOCRView(APIView):
    """Credit- and quota-gated OCR processing for scanned_unsupported PDFs."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, id):
        if not getattr(settings, "OCR_ENABLED", True):
            return Response({"detail": "OCR processing is disabled on this server."}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        doc = get_object_or_404(Document, id=id)
        if not IsDocumentOwner().has_object_permission(request, self, doc):
            return Response(
                {"detail": "Only the document owner can trigger OCR."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if doc.processing_status == Document.ProcessingStatus.PROCESSING:
            return Response({"detail": "Document is already being processed."}, status=status.HTTP_409_CONFLICT)

        pages_needed = max(1, doc.page_count or 1)
        try:
            from ai_gateway.ledger import QuotaExceededError, consume_ocr_pages

            consume_ocr_pages(request.user, pages_needed)
        except QuotaExceededError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_402_PAYMENT_REQUIRED)
        except ImportError:
            pass

        doc.processing_status = Document.ProcessingStatus.PENDING
        doc.processing_progress = 0
        doc.processing_error = ""
        doc.save(update_fields=["processing_status", "processing_progress", "processing_error"])
        job = ProcessingJob.objects.create(document=doc, status=ProcessingJob.Status.QUEUED)
        process_document_task.delay(str(doc.id), str(job.id), use_ocr=True)
        doc.refresh_from_db()
        return Response(ProcessingStatusSerializer(doc).data, status=status.HTTP_202_ACCEPTED)


class DocumentShareView(APIView):
    """
    GET: List registered students a document is shared with (owner only).
    POST: Share an owned document with another registered student by email.
    """

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, id):
        doc = get_object_or_404(Document, id=id)
        if not IsDocumentOwner().has_object_permission(request, self, doc):
            return Response(
                {"detail": "Only the document owner can view sharing settings."},
                status=status.HTTP_403_FORBIDDEN,
            )
        shares = doc.shares.select_related("shared_with").all()
        return Response(DocumentShareSerializer(shares, many=True).data, status=status.HTTP_200_OK)

    def post(self, request, id):
        doc = get_object_or_404(Document, id=id)
        if not IsDocumentOwner().has_object_permission(request, self, doc):
            return Response(
                {"detail": "Only the document owner can share this document."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = ShareDocumentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target_email = serializer.validated_data["email"]

        if target_email == request.user.email.lower():
            return Response(
                {"detail": "You already own this document."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        target_user = User.objects.filter(email=target_email, is_active=True).first()
        if not target_user:
            return Response(
                {"detail": f"No registered student found with email '{target_email}'."},
                status=status.HTTP_404_NOT_FOUND,
            )

        share, created = DocumentShare.objects.get_or_create(
            document=doc,
            shared_with=target_user,
            defaults={"shared_by": request.user},
        )
        if doc.visibility == Document.Visibility.PRIVATE:
            doc.visibility = Document.Visibility.SHARED
            doc.save(update_fields=["visibility"])

        return Response(
            {
                "created": created,
                "share": DocumentShareSerializer(share).data,
            },
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class DocumentRevokeShareView(APIView):
    """Revoke a student's access to an owned document."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, id):
        doc = get_object_or_404(Document, id=id)
        if not IsDocumentOwner().has_object_permission(request, self, doc):
            return Response(
                {"detail": "Only the document owner can revoke sharing."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = RevokeShareSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        qs = doc.shares.all()
        if serializer.validated_data.get("user_id"):
            qs = qs.filter(shared_with_id=serializer.validated_data["user_id"])
        else:
            qs = qs.filter(shared_with__email=serializer.validated_data["email"])

        deleted_count, _ = qs.delete()
        if deleted_count == 0:
            return Response(
                {"detail": "No matching share record found for this document."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not doc.shares.exists() and doc.visibility == Document.Visibility.SHARED:
            doc.visibility = Document.Visibility.PRIVATE
            doc.save(update_fields=["visibility"])

        return Response({"detail": "Document access revoked."}, status=status.HTTP_200_OK)
