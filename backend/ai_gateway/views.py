from django.db.models import Avg, Count, Sum
from django.shortcuts import get_object_or_404
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAdminRole
from .ledger import CREDIT_WEIGHTS, get_or_create_usage_account
from .models import AIProvider, ProviderHealth, UsageLedgerEntry
from .router import seed_default_providers
from .serializers import (
    AIProviderSerializer,
    UsageAccountSerializer,
    UsageLedgerEntrySerializer,
)


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int((pct / 100.0) * (len(sorted_vals) - 1))))
    return round(float(sorted_vals[idx]), 2)


class StudentUsageView(APIView):
    """Return authenticated student's monthly credits, OCR/export/storage quotas, and ledger history."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        account = get_or_create_usage_account(request.user)
        recent = account.ledger_entries.all()[:25]
        routing_mode = "auto" if account.plan_tier == "free" else "standard"
        return Response(
            {
                "account": UsageAccountSerializer(account).data,
                "credit_weights": CREDIT_WEIGHTS,
                "recent_entries": UsageLedgerEntrySerializer(recent, many=True).data,
                "routing_mode": routing_mode,
                "routing_label": "Auto (Local Tools + Free Provider Balancing)",
            }
        )


class AdminGatewayOverviewView(APIView):
    """Admin dashboard metrics: provider health, budget guards, p50/p95 latency & cost telemetry."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        seed_default_providers()
        providers = AIProvider.objects.select_related("health").prefetch_related("models").all()

        entries = UsageLedgerEntry.objects.filter(status=UsageLedgerEntry.Status.SETTLED)
        latencies = sorted(entries.values_list("latency_ms", flat=True))
        costs = sorted(float(c) for c in entries.values_list("estimated_cost_usd", flat=True))
        agg = entries.aggregate(
            total_calls=Count("id"),
            total_credits=Sum("credits_charged"),
            total_tokens_in=Sum("input_tokens"),
            total_tokens_out=Sum("output_tokens"),
            total_neurons=Sum("neurons_used"),
            total_cost_usd=Sum("estimated_cost_usd"),
            avg_latency_ms=Avg("latency_ms"),
        )

        return Response(
            {
                "providers": AIProviderSerializer(providers, many=True).data,
                "telemetry": {
                    "total_calls": agg["total_calls"] or 0,
                    "total_credits": agg["total_credits"] or 0,
                    "total_tokens": (agg["total_tokens_in"] or 0) + (agg["total_tokens_out"] or 0),
                    "total_neurons": agg["total_neurons"] or 0,
                    "total_cost_usd": float(agg["total_cost_usd"] or 0),
                    "avg_latency_ms": round(float(agg["avg_latency_ms"] or 0), 2),
                    "p50_latency_ms": _percentile(latencies, 50),
                    "p95_latency_ms": _percentile(latencies, 95),
                    "p50_cost_usd": _percentile(costs, 50),
                    "p95_cost_usd": _percentile(costs, 95),
                },
            }
        )


class AdminProviderToggleView(APIView):
    """Admin action to enable/disable a provider or reset its circuit breaker."""

    permission_classes = [IsAdminRole]

    def post(self, request, slug):
        provider = get_object_or_404(AIProvider, slug=slug)
        action = request.data.get("action", "reset_circuit")

        if action == "toggle_enabled":
            provider.is_enabled = not provider.is_enabled
            provider.save(update_fields=["is_enabled"])
        elif action == "reset_circuit":
            health, _ = ProviderHealth.objects.get_or_create(provider=provider)
            health.state = ProviderHealth.State.HEALTHY
            health.consecutive_failures = 0
            health.retry_after = None
            health.last_error = ""
            health.save()
        else:
            return Response({"detail": "Unsupported action."}, status=status.HTTP_400_BAD_REQUEST)

        return Response(AIProviderSerializer(provider).data, status=status.HTTP_200_OK)
