from django.http import FileResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from ai_gateway.ledger import QuotaExceededError, consume_export_quota
from documents.storage import get_presigned_download_url, resolve_local_path_if_applicable
from .models import ExportJob
from .serializers import ExportJobCreateSerializer, ExportJobSerializer
from .tasks import render_pdf_task


class ExportJobListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ExportJobSerializer

    def get_queryset(self):
        return ExportJob.objects.filter(owner=self.request.user)

    def create(self, request, *args, **kwargs):
        serializer = ExportJobCreateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            consume_export_quota(request.user, count=1)
        except QuotaExceededError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_402_PAYMENT_REQUIRED)

        paper = data.get("paper")
        note = data.get("note")
        title = paper.title if paper else note.title
        if data["export_type"] == ExportJob.ExportType.ANSWER_KEY and paper:
            title = f"{paper.title} - Answer Key"

        job = ExportJob.objects.create(
            owner=request.user,
            export_type=data["export_type"],
            question_paper=paper,
            generated_note=note,
            title=title[:255],
            status=ExportJob.Status.QUEUED,
        )
        render_pdf_task.delay(str(job.id))
        job.refresh_from_db()
        return Response(ExportJobSerializer(job).data, status=status.HTTP_201_CREATED)


class ExportJobDetailView(generics.RetrieveDestroyAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ExportJobSerializer
    lookup_field = "id"

    def get_queryset(self):
        return ExportJob.objects.filter(owner=self.request.user)


class ExportDownloadView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, id):
        job = get_object_or_404(ExportJob, id=id)
        if job.owner_id != request.user.id:
            return Response({"detail": "You do not have permission to download this export."}, status=status.HTTP_403_FORBIDDEN)
        if job.status != ExportJob.Status.COMPLETED or not job.file:
            return Response({"detail": "Export PDF is not ready yet."}, status=status.HTTP_409_CONFLICT)

        job.download_count += 1
        job.save(update_fields=["download_count"])

        filename = f"{job.export_type}_{job.id}.pdf"
        presigned = get_presigned_download_url(job.file, filename)
        if presigned:
            return HttpResponseRedirect(presigned)

        local_path = resolve_local_path_if_applicable(job.file)
        if local_path is not None:
            if not local_path.exists():
                return Response({"detail": "Exported PDF file missing."}, status=status.HTTP_404_NOT_FOUND)
            response = FileResponse(open(local_path, "rb"), content_type="application/pdf")
        else:
            response = FileResponse(job.file.open("rb"), content_type="application/pdf")

        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response
