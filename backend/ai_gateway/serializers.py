from rest_framework import serializers

from .models import AIModel, AIProvider, ProviderHealth, UsageAccount, UsageLedgerEntry


class UsageAccountSerializer(serializers.ModelSerializer):
    credits_remaining = serializers.IntegerField(read_only=True)
    ocr_pages_remaining = serializers.IntegerField(read_only=True)
    exports_remaining = serializers.IntegerField(read_only=True)

    class Meta:
        model = UsageAccount
        fields = [
            "id",
            "plan_tier",
            "monthly_credits_limit",
            "credits_used",
            "credits_reserved",
            "credits_remaining",
            "ocr_pages_limit",
            "ocr_pages_used",
            "ocr_pages_remaining",
            "exports_limit",
            "exports_used",
            "exports_remaining",
            "storage_limit_bytes",
            "period_start",
            "updated_at",
        ]


class UsageLedgerEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = UsageLedgerEntry
        fields = [
            "id",
            "task_class",
            "provider_slug",
            "model_id",
            "credits_charged",
            "input_tokens",
            "output_tokens",
            "neurons_used",
            "latency_ms",
            "estimated_cost_usd",
            "status",
            "metadata",
            "created_at",
        ]


class AIModelSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIModel
        fields = [
            "id",
            "model_id",
            "display_name",
            "task_classes",
            "context_window",
            "max_output_tokens",
            "supports_structured_output",
            "supports_streaming",
            "is_embedding_model",
            "embedding_dim",
            "rpm_limit",
            "priority",
            "is_enabled",
        ]


class ProviderHealthSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProviderHealth
        fields = ["state", "consecutive_failures", "retry_after", "last_error", "last_checked_at"]


class AIProviderSerializer(serializers.ModelSerializer):
    health = ProviderHealthSerializer(read_only=True)
    models = AIModelSerializer(many=True, read_only=True)
    budget_usage_percent = serializers.SerializerMethodField()

    class Meta:
        model = AIProvider
        fields = [
            "id",
            "slug",
            "name",
            "is_enabled",
            "allows_consumer_use",
            "allows_under_18",
            "trains_on_data",
            "approved_for_private_uploads",
            "daily_budget_units",
            "daily_used_units",
            "budget_usage_percent",
            "monthly_budget_usd",
            "monthly_spent_usd",
            "alert_threshold_notified",
            "health",
            "models",
        ]

    def get_budget_usage_percent(self, obj: AIProvider) -> float:
        if obj.daily_budget_units <= 0:
            return 0.0
        return round((obj.daily_used_units / obj.daily_budget_units) * 100.0, 2)
