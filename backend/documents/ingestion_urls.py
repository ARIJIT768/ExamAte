from django.urls import path

from .ingestion_views import (
    IngestionArtifactsView,
    IngestionAssetDownloadView,
    IngestionDocumentDetailView,
    IngestionDocumentListCreateView,
    IngestionJobDetailView,
    IngestionReprocessView,
    IngestionUrlImportView,
)

urlpatterns = [
    path("documents/", IngestionDocumentListCreateView.as_view(), name="ingestion-document-list-create"),
    path("import-url/", IngestionUrlImportView.as_view(), name="ingestion-import-url"),
    path("jobs/<uuid:job_id>/", IngestionJobDetailView.as_view(), name="ingestion-job-detail"),
    path("documents/<uuid:id>/", IngestionDocumentDetailView.as_view(), name="ingestion-document-detail"),
    path("documents/<uuid:id>/artifacts/", IngestionArtifactsView.as_view(), name="ingestion-document-artifacts"),
    path("documents/<uuid:id>/assets/<uuid:asset_id>/", IngestionAssetDownloadView.as_view(), name="ingestion-asset-download"),
    path("documents/<uuid:id>/reprocess/", IngestionReprocessView.as_view(), name="ingestion-document-reprocess"),
]
