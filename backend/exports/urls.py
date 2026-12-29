from django.urls import path

from .views import ExportDownloadView, ExportJobDetailView, ExportJobListCreateView

urlpatterns = [
    path("", ExportJobListCreateView.as_view(), name="export-list-create"),
    path("<uuid:id>/", ExportJobDetailView.as_view(), name="export-detail"),
    path("<uuid:id>/download/", ExportDownloadView.as_view(), name="export-download"),
]
