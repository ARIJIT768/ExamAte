from datetime import timedelta
import hashlib
import hmac
import uuid

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from ai_gateway.ledger import get_or_create_usage_account
from .models import PaymentOrder, Plan, Subscription
from .serializers import PaymentOrderSerializer, PlanSerializer, SubscriptionSerializer


def seed_default_plans() -> None:
    if Plan.objects.exists():
        return
    defaults = [
        {
            "slug": "free",
            "name": "ExamAte Free",
            "plan_tier": "free",
            "price_inr": 0,
            "billing_cycle": "monthly",
            "monthly_credits": 40,
            "ocr_pages_limit": 10,
            "exports_limit": 5,
            "storage_limit_mb": 100,
            "features": ["40 monthly AI credits", "10 OCR pages/month", "5 PDF exports/month", "100 MB PDF storage"],
        },
        {
            "slug": "plus-monthly",
            "name": "ExamAte Plus (Monthly)",
            "plan_tier": "plus",
            "price_inr": 99,
            "billing_cycle": "monthly",
            "monthly_credits": 300,
            "ocr_pages_limit": 200,
            "exports_limit": 50,
            "storage_limit_mb": 2048,
            "features": ["300 monthly AI credits", "200 OCR pages/month", "50 PDF exports/month", "2 GB PDF storage"],
        },
        {
            "slug": "plus-semester",
            "name": "ExamAte Plus (Semester Pass)",
            "plan_tier": "plus",
            "price_inr": 399,
            "billing_cycle": "semester",
            "monthly_credits": 300,
            "ocr_pages_limit": 200,
            "exports_limit": 50,
            "storage_limit_mb": 2048,
            "features": ["6-month semester coverage", "300 monthly AI credits", "Full mock exams & PDF exports"],
        },
        {
            "slug": "department-pilot",
            "name": "Department / College Pilot",
            "plan_tier": "department",
            "price_inr": 14999,
            "billing_cycle": "yearly",
            "monthly_credits": 1000,
            "ocr_pages_limit": 500,
            "exports_limit": 200,
            "storage_limit_mb": 10240,
            "features": ["Department shared syllabus library", "Official blueprint templates", "Cohort analytics"],
        },
    ]
    for spec in defaults:
        Plan.objects.get_or_create(slug=spec["slug"], defaults=spec)


def _apply_plan_to_user(user, plan: Plan) -> Subscription:
    account = get_or_create_usage_account(user)
    account.plan_tier = plan.plan_tier
    account.monthly_credits_limit = plan.monthly_credits
    account.ocr_pages_limit = plan.ocr_pages_limit
    account.exports_limit = plan.exports_limit
    account.storage_limit_bytes = plan.storage_limit_mb * 1024 * 1024
    account.save(
        update_fields=[
            "plan_tier",
            "monthly_credits_limit",
            "ocr_pages_limit",
            "exports_limit",
            "storage_limit_bytes",
        ]
    )

    days = 365 if plan.billing_cycle == "yearly" else (180 if plan.billing_cycle == "semester" else 30)
    return Subscription.objects.create(
        user=user,
        plan=plan,
        status=Subscription.Status.ACTIVE,
        expires_at=timezone.now() + timedelta(days=days),
    )


class PlanListView(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = PlanSerializer

    def get_queryset(self):
        seed_default_plans()
        return Plan.objects.filter(is_active=True)


class CreateCheckoutOrderView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        seed_default_plans()
        plan = get_object_or_404(Plan, slug=request.data.get("plan_slug"), is_active=True)
        order = PaymentOrder.objects.create(
            user=request.user,
            plan=plan,
            provider="razorpay",
            provider_order_id=f"order_{uuid.uuid4().hex[:18]}",
            amount_inr=plan.price_inr,
            status=PaymentOrder.Status.CREATED,
        )
        return Response(
            {
                "order": PaymentOrderSerializer(order).data,
                "razorpay_key_id": getattr(settings, "RAZORPAY_KEY_ID", ""),
            },
            status=status.HTTP_201_CREATED,
        )


class RazorpayWebhookView(APIView):
    """Verify Razorpay webhook signature and activate student subscription on payment.captured."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        secret = getattr(settings, "RAZORPAY_WEBHOOK_SECRET", "").strip()
        if not secret:
            return Response(
                {"detail": "Payment webhook verification is not configured."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        sig = request.headers.get("X-Razorpay-Signature", "")
        expected = hmac.new(secret.encode("utf-8"), request.body, hashlib.sha256).hexdigest()
        if not sig or not hmac.compare_digest(expected, sig):
            return Response({"detail": "Invalid webhook signature."}, status=status.HTTP_400_BAD_REQUEST)

        order_id = request.data.get("order_id")
        payment_id = request.data.get("payment_id", "")
        order = PaymentOrder.objects.select_related("user", "plan").filter(provider_order_id=order_id).first()
        if not order:
            return Response({"detail": "Order not found."}, status=status.HTTP_404_NOT_FOUND)

        if order.status != PaymentOrder.Status.PAID:
            with transaction.atomic():
                order.status = PaymentOrder.Status.PAID
                order.provider_payment_id = payment_id
                order.paid_at = timezone.now()
                order.save(update_fields=["status", "provider_payment_id", "paid_at"])
                _apply_plan_to_user(order.user, order.plan)

        return Response({"status": "processed"}, status=status.HTTP_200_OK)


class MySubscriptionsView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = SubscriptionSerializer

    def get_queryset(self):
        return Subscription.objects.filter(user=self.request.user).select_related("plan")
