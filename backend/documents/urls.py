from django.urls import path

from .views import (
    DocumentDetailView,
    DocumentDownloadView,
    DocumentListCreateView,
    DocumentOCRView,
    DocumentProcessingStatusView,
    DocumentReprocessView,
    DocumentRevokeShareView,
    DocumentShareView,
    SharedDocumentListView,
)

urlpatterns = [
    path("", DocumentListCreateView.as_view(), name="document-list-create"),
    path("shared/", SharedDocumentListView.as_view(), name="document-shared-list"),
    path("<uuid:id>/", DocumentDetailView.as_view(), name="document-detail"),
    path("<uuid:id>/download/", DocumentDownloadView.as_view(), name="document-download"),
    path("<uuid:id>/status/", DocumentProcessingStatusView.as_view(), name="document-status"),
    path("<uuid:id>/reprocess/", DocumentReprocessView.as_view(), name="document-reprocess"),
    path("<uuid:id>/ocr/", DocumentOCRView.as_view(), name="document-ocr"),
    path("<uuid:id>/share/", DocumentShareView.as_view(), name="document-share"),
    path("<uuid:id>/revoke/", DocumentRevokeShareView.as_view(), name="document-revoke"),
]
