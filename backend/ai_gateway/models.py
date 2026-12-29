import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone


class AIProvider(models.Model):
    """Registered upstream AI provider with policy, compliance, and budget guards."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    slug = models.SlugField(max_length=50, unique=True)
    name = models.CharField(max_length=120)
    is_enabled = models.BooleanField(default=True, db_index=True)

    # Policy & data-classification flags (Section 4.2)
    allows_consumer_use = models.BooleanField(default=True)
    allows_under_18 = models.BooleanField(default=False)
    trains_on_data = models.BooleanField(default=False)
    approved_for_private_uploads = models.BooleanField(default=False, db_index=True)

    # Global budget guardrails
    daily_budget_units = models.BigIntegerField(default=10000)
    daily_used_units = models.BigIntegerField(default=0)
    monthly_budget_usd = models.DecimalField(max_digits=10, decimal_places=4, default=Decimal("0.0000"))
    monthly_spent_usd = models.DecimalField(max_digits=10, decimal_places=4, default=Decimal("0.0000"))
    budget_reset_date = models.DateField(default=timezone.localdate)
    alert_threshold_notified = models.PositiveSmallIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["slug"]

    def __str__(self) -> str:
        return f"{self.name} ({self.slug})"


class AIModel(models.Model):
    """Specific model capability entry under an AIProvider."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    provider = models.ForeignKey(
        AIProvider,
        on_delete=models.CASCADE,
        related_name="models",
    )
    model_id = models.CharField(max_length=180, db_index=True)
    display_name = models.CharField(max_length=180)
    task_classes = models.JSONField(default=list, blank=True)
    context_window = models.PositiveIntegerField(default=32768)
    max_output_tokens = models.PositiveIntegerField(default=4096)
    supports_structured_output = models.BooleanField(default=True)
    supports_streaming = models.BooleanField(default=True)
    is_embedding_model = models.BooleanField(default=False, db_index=True)
    embedding_dim = models.PositiveIntegerField(default=0)
    rpm_limit = models.PositiveIntegerField(default=30)
    tpm_limit = models.PositiveIntegerField(default=60000)
    rpd_limit = models.PositiveIntegerField(default=1000)
    safety_margin_ratio = models.FloatField(default=0.80)
    cost_per_1k_input_usd = models.DecimalField(max_digits=10, decimal_places=6, default=Decimal("0.000000"))
    cost_per_1k_output_usd = models.DecimalField(max_digits=10, decimal_places=6, default=Decimal("0.000000"))
    priority = models.PositiveSmallIntegerField(default=10, db_index=True)
    is_enabled = models.BooleanField(default=True, db_index=True)

    class Meta:
        unique_together = [("provider", "model_id")]
        ordering = ["priority", "model_id"]

    def __str__(self) -> str:
        return f"{self.provider.slug}:{self.model_id}"


class ProviderHealth(models.Model):
    """Live circuit-breaker & throttle state for an AIProvider."""

    class State(models.TextChoices):
        HEALTHY = "healthy", "Healthy"
        THROTTLED = "throttled", "Throttled (429)"
        CIRCUIT_OPEN = "circuit_open", "Circuit Open"
        DISABLED = "disabled", "Disabled"
        TERMS_REVIEW_REQUIRED = "terms_review_required", "Terms Review Required"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    provider = models.OneToOneField(
        AIProvider,
        on_delete=models.CASCADE,
        related_name="health",
    )
    state = models.CharField(
        max_length=32,
        choices=State.choices,
        default=State.HEALTHY,
        db_index=True,
    )
    consecutive_failures = models.PositiveSmallIntegerField(default=0)
    retry_after = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True)
    last_checked_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"{self.provider.slug}: {self.state}"


class UsageAccount(models.Model):
    """Per-student credit, OCR, export, and storage quota ledger account."""

    class PlanTier(models.TextChoices):
        FREE = "free", "Free Plan"
        PLUS = "plus", "ExamAte Plus"
        DEPARTMENT = "department", "Department Pilot"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="usage_account",
    )
    plan_tier = models.CharField(
        max_length=24,
        choices=PlanTier.choices,
        default=PlanTier.FREE,
    )
    monthly_credits_limit = models.PositiveIntegerField(default=40)
    credits_used = models.PositiveIntegerField(default=0)
    credits_reserved = models.PositiveIntegerField(default=0)

    ocr_pages_limit = models.PositiveIntegerField(default=10)
    ocr_pages_used = models.PositiveIntegerField(default=0)

    exports_limit = models.PositiveIntegerField(default=5)
    exports_used = models.PositiveIntegerField(default=0)

    storage_limit_bytes = models.BigIntegerField(default=100 * 1024 * 1024)
    period_start = models.DateField(default=timezone.localdate)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def credits_remaining(self) -> int:
        return max(0, self.monthly_credits_limit - self.credits_used - self.credits_reserved)

    @property
    def ocr_pages_remaining(self) -> int:
        return max(0, self.ocr_pages_limit - self.ocr_pages_used)

    @property
    def exports_remaining(self) -> int:
        return max(0, self.exports_limit - self.exports_used)

    def __str__(self) -> str:
        return f"Usage({self.user.email}, {self.plan_tier}, rem={self.credits_remaining})"


class UsageReservation(models.Model):
    """Idempotent credit reservation implementing reserve -> settle -> refund."""

    class Status(models.TextChoices):
        RESERVED = "reserved", "Reserved"
        SETTLED = "settled", "Settled"
        REFUNDED = "refunded", "Refunded"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    account = models.ForeignKey(
        UsageAccount,
        on_delete=models.CASCADE,
        related_name="reservations",
    )
    idempotency_key = models.CharField(max_length=128, unique=True, db_index=True)
    task_class = models.CharField(max_length=64)
    credits_reserved = models.PositiveIntegerField(default=1)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.RESERVED,
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    settled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Res({self.idempotency_key}, {self.credits_reserved}, {self.status})"


class UsageLedgerEntry(models.Model):
    """Immutable audit entry of settled/refunded AI calls, tokens, Neurons, latency, and cost."""

    class Status(models.TextChoices):
        SETTLED = "settled", "Settled"
        REFUNDED = "refunded", "Refunded"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    account = models.ForeignKey(
        UsageAccount,
        on_delete=models.CASCADE,
        related_name="ledger_entries",
    )
    reservation = models.ForeignKey(
        UsageReservation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ledger_entries",
    )
    task_class = models.CharField(max_length=64, db_index=True)
    provider_slug = models.CharField(max_length=50, blank=True, db_index=True)
    model_id = models.CharField(max_length=180, blank=True)
    credits_charged = models.IntegerField(default=0)
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    neurons_used = models.PositiveIntegerField(default=0)
    latency_ms = models.PositiveIntegerField(default=0)
    estimated_cost_usd = models.DecimalField(max_digits=10, decimal_places=6, default=Decimal("0.000000"))
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.SETTLED,
        db_index=True,
    )
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Ledger({self.account.user.email}, {self.task_class}, {self.status}, {self.credits_charged}cr)"
