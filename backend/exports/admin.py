from django.contrib import admin

from .models import ExportJob


@admin.register(ExportJob)
class ExportJobAdmin(admin.ModelAdmin):
    list_display = ("title", "export_type", "owner", "status", "file_size", "download_count", "created_at")
    list_filter = ("export_type", "status")
