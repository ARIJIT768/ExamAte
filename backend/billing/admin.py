from django.contrib import admin

from .models import PaymentOrder, Plan, Subscription


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ("slug", "name", "plan_tier", "price_inr", "billing_cycle", "monthly_credits", "is_active")


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("user", "plan", "status", "started_at", "expires_at")


@admin.register(PaymentOrder)
class PaymentOrderAdmin(admin.ModelAdmin):
    list_display = ("provider_order_id", "user", "plan", "amount_inr", "status", "created_at")
