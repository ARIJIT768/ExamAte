from rest_framework import serializers

from .models import PaymentOrder, Plan, Subscription


class PlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = Plan
        fields = [
            "id",
            "slug",
            "name",
            "plan_tier",
            "price_inr",
            "billing_cycle",
            "monthly_credits",
            "ocr_pages_limit",
            "exports_limit",
            "storage_limit_mb",
            "features",
        ]


class SubscriptionSerializer(serializers.ModelSerializer):
    plan = PlanSerializer(read_only=True)

    class Meta:
        model = Subscription
        fields = ["id", "plan", "status", "started_at", "expires_at"]


class PaymentOrderSerializer(serializers.ModelSerializer):
    plan_name = serializers.CharField(source="plan.name", read_only=True)

    class Meta:
        model = PaymentOrder
        fields = [
            "id",
            "plan",
            "plan_name",
            "provider",
            "provider_order_id",
            "provider_payment_id",
            "amount_inr",
            "currency",
            "status",
            "created_at",
            "paid_at",
        ]
