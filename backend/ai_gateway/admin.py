from django.contrib import admin

from .models import (
    AIModel,
    AIProvider,
    ProviderHealth,
    UsageAccount,
    UsageLedgerEntry,
    UsageReservation,
)


@admin.register(AIProvider)
class AIProviderAdmin(admin.ModelAdmin):
    list_display = (
        "slug",
        "name",
        "is_enabled",
        "approved_for_private_uploads",
        "daily_used_units",
        "daily_budget_units",
    )
    list_filter = ("is_enabled", "approved_for_private_uploads", "allows_consumer_use")


@admin.register(AIModel)
class AIModelAdmin(admin.ModelAdmin):
    list_display = ("provider", "model_id", "display_name", "is_embedding_model", "priority", "is_enabled")
    list_filter = ("provider", "is_embedding_model", "is_enabled")


@admin.register(ProviderHealth)
class ProviderHealthAdmin(admin.ModelAdmin):
    list_display = ("provider", "state", "consecutive_failures", "retry_after", "last_checked_at")
    list_filter = ("state",)


@admin.register(UsageAccount)
class UsageAccountAdmin(admin.ModelAdmin):
    list_display = ("user", "plan_tier", "credits_used", "monthly_credits_limit", "ocr_pages_used", "exports_used")
    list_filter = ("plan_tier",)
    search_fields = ("user__email",)


@admin.register(UsageReservation)
class UsageReservationAdmin(admin.ModelAdmin):
    list_display = ("idempotency_key", "account", "task_class", "credits_reserved", "status", "created_at")
    list_filter = ("status", "task_class")


@admin.register(UsageLedgerEntry)
class UsageLedgerEntryAdmin(admin.ModelAdmin):
    list_display = ("account", "task_class", "provider_slug", "credits_charged", "latency_ms", "status", "created_at")
    list_filter = ("status", "provider_slug", "task_class")
