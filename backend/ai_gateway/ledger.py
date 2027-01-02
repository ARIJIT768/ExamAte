import uuid
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from .models import UsageAccount, UsageLedgerEntry, UsageReservation


class QuotaExceededError(Exception):
    """Raised when a student exceeds monthly credits, OCR pages, exports, or storage."""


CREDIT_WEIGHTS = {
    "rag_tutor": 1,
    "normal": 1,
    "short_2": 1,
    "short_5": 2,
    "exam_10": 2,
    "evaluate": 2,
    "answer_evaluation": 2,
    "summary": 2,
    "revision_notes": 3,
    "notes_and_flashcards": 3,
    "mcq": 3,
    "practice": 3,
    "mock_exam": 6,
}

PLAN_QUOTAS = {
    UsageAccount.PlanTier.FREE: {
        "monthly_credits_limit": 40,
        "daily_credits_limit": 40,
        "daily_calls_limit": 12,
        "ocr_pages_limit": 10,
        "exports_limit": 5,
        "storage_limit_bytes": 100 * 1024 * 1024,
    },
    UsageAccount.PlanTier.PLUS: {
        "monthly_credits_limit": 300,
        "daily_credits_limit": 100,
        "daily_calls_limit": 100,
        "ocr_pages_limit": 200,
        "exports_limit": 50,
        "storage_limit_bytes": 2 * 1024 * 1024 * 1024,
    },
    UsageAccount.PlanTier.DEPARTMENT: {
        "monthly_credits_limit": 1000,
        "daily_credits_limit": 300,
        "daily_calls_limit": 300,
        "ocr_pages_limit": 500,
        "exports_limit": 200,
        "storage_limit_bytes": 10 * 1024 * 1024 * 1024,
    },
}


def get_credit_weight(task_class: str) -> int:
    return CREDIT_WEIGHTS.get(task_class, 1)


def _refresh_period_if_needed(account: UsageAccount) -> None:
    today = timezone.localdate()
    if account.period_start.year != today.year or account.period_start.month != today.month:
        account.credits_used = 0
        account.credits_reserved = 0
        account.ocr_pages_used = 0
        account.exports_used = 0
        account.period_start = today
        account.save(
            update_fields=[
                "credits_used",
                "credits_reserved",
                "ocr_pages_used",
                "exports_used",
                "period_start",
            ]
        )


def _sync_pool_from_account(account: UsageAccount) -> None:
    ip = getattr(account.user, "registration_ip", None)
    if not ip:
        return
    from accounts.models import IPUsagePool

    today = timezone.localdate()
    pool, _ = IPUsagePool.objects.get_or_create(ip_address=ip)
    if pool.period_start.year != today.year or pool.period_start.month != today.month:
        pool.credits_used = 0
        pool.ocr_pages_used = 0
        pool.exports_used = 0
        pool.period_start = today
    pool.credits_used = max(pool.credits_used, account.credits_used)
    pool.ocr_pages_used = max(pool.ocr_pages_used, account.ocr_pages_used)
    pool.exports_used = max(pool.exports_used, account.exports_used)
    pool.save(update_fields=["credits_used", "ocr_pages_used", "exports_used", "period_start", "updated_at"])


def get_or_create_usage_account(user) -> UsageAccount:
    account, _ = UsageAccount.objects.get_or_create(user=user)
    _refresh_period_if_needed(account)
    ip = getattr(user, "registration_ip", None)
    if ip:
        from accounts.models import IPUsagePool

        today = timezone.localdate()
        pool, _ = IPUsagePool.objects.get_or_create(ip_address=ip)
        if pool.period_start.year != today.year or pool.period_start.month != today.month:
            pool.credits_used = 0
            pool.ocr_pages_used = 0
            pool.exports_used = 0
            pool.period_start = today
            pool.save(update_fields=["credits_used", "ocr_pages_used", "exports_used", "period_start", "updated_at"])
        changed = False
        if pool.credits_used > account.credits_used:
            account.credits_used = pool.credits_used
            changed = True
        if pool.ocr_pages_used > account.ocr_pages_used:
            account.ocr_pages_used = pool.ocr_pages_used
            changed = True
        if pool.exports_used > account.exports_used:
            account.exports_used = pool.exports_used
            changed = True
        if changed:
            account.save(update_fields=["credits_used", "ocr_pages_used", "exports_used"])
    return account


@transaction.atomic
def reserve_credits(
    user,
    task_class: str,
    credits: int | None = None,
    idempotency_key: str | None = None,
) -> tuple[UsageReservation, bool]:
    """
    Atomically reserve credits for an AI operation.
    Returns (reservation, is_duplicate_existing).
    """
    key = (idempotency_key or "").strip() or f"auto:{user.id}:{uuid.uuid4().hex}"
    existing = UsageReservation.objects.select_for_update().filter(idempotency_key=key).first()
    if existing:
        return existing, True

    account, _ = UsageAccount.objects.select_for_update().get_or_create(user=user)
    _refresh_period_if_needed(account)

    cost = credits if credits is not None else get_credit_weight(task_class)
    if account.credits_remaining < cost:
        raise QuotaExceededError(
            f"Monthly AI credit limit reached ({account.credits_remaining} remaining, {cost} required)."
        )

    plan_cfg = PLAN_QUOTAS.get(account.plan_tier, PLAN_QUOTAS[UsageAccount.PlanTier.FREE])
    daily_calls_limit = plan_cfg["daily_calls_limit"]
    daily_credits_limit = plan_cfg["daily_credits_limit"]
    today_start = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
    today_reservations = UsageReservation.objects.filter(
        account=account,
        created_at__gte=today_start,
        status__in=[UsageReservation.Status.RESERVED, UsageReservation.Status.SETTLED],
    )
    today_calls = today_reservations.count()
    today_credits = sum(today_reservations.values_list("credits_reserved", flat=True))
    if today_calls >= daily_calls_limit or (today_credits + cost) > daily_credits_limit:
        raise QuotaExceededError(
            f"Daily AI usage cap reached ({today_calls}/{daily_calls_limit} requests, "
            f"{today_credits}/{daily_credits_limit} study points today). Use local syllabus/PDF search or resume tomorrow."
        )

    account.credits_reserved += cost
    account.save(update_fields=["credits_reserved"])

    reservation = UsageReservation.objects.create(
        account=account,
        idempotency_key=key,
        task_class=task_class,
        credits_reserved=cost,
        status=UsageReservation.Status.RESERVED,
    )
    return reservation, False


@transaction.atomic
def settle_reservation(
    reservation: UsageReservation,
    *,
    provider_slug: str = "",
    model_id: str = "",
    input_tokens: int = 0,
    output_tokens: int = 0,
    neurons_used: int = 0,
    latency_ms: int = 0,
    estimated_cost_usd: float = 0.0,
    metadata: dict | None = None,
) -> UsageLedgerEntry:
    res = UsageReservation.objects.select_for_update().select_related("account").get(id=reservation.id)
    if res.status == UsageReservation.Status.SETTLED:
        existing = res.ledger_entries.first()
        if existing:
            return existing

    account = UsageAccount.objects.select_for_update().select_related("user").get(id=res.account_id)
    if res.status == UsageReservation.Status.RESERVED:
        account.credits_reserved = max(0, account.credits_reserved - res.credits_reserved)
        account.credits_used += res.credits_reserved
        account.save(update_fields=["credits_reserved", "credits_used"])
        _sync_pool_from_account(account)
        res.status = UsageReservation.Status.SETTLED
        res.settled_at = timezone.now()
        res.save(update_fields=["status", "settled_at"])

    return UsageLedgerEntry.objects.create(
        account=account,
        reservation=res,
        task_class=res.task_class,
        provider_slug=provider_slug,
        model_id=model_id,
        credits_charged=res.credits_reserved,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        neurons_used=neurons_used,
        latency_ms=latency_ms,
        estimated_cost_usd=Decimal(str(round(estimated_cost_usd, 6))),
        status=UsageLedgerEntry.Status.SETTLED,
        metadata=metadata or {},
    )


@transaction.atomic
def refund_reservation(
    reservation: UsageReservation,
    reason: str = "",
    provider_slug: str = "",
    model_id: str = "",
) -> UsageLedgerEntry:
    res = UsageReservation.objects.select_for_update().select_related("account").get(id=reservation.id)
    if res.status == UsageReservation.Status.REFUNDED:
        existing = res.ledger_entries.first()
        if existing:
            return existing

    account = UsageAccount.objects.select_for_update().get(id=res.account_id)
    if res.status == UsageReservation.Status.RESERVED:
        account.credits_reserved = max(0, account.credits_reserved - res.credits_reserved)
        account.save(update_fields=["credits_reserved"])
    elif res.status == UsageReservation.Status.SETTLED:
        account.credits_used = max(0, account.credits_used - res.credits_reserved)
        account.save(update_fields=["credits_used"])

    res.status = UsageReservation.Status.REFUNDED
    res.settled_at = timezone.now()
    res.save(update_fields=["status", "settled_at"])

    return UsageLedgerEntry.objects.create(
        account=account,
        reservation=res,
        task_class=res.task_class,
        provider_slug=provider_slug,
        model_id=model_id,
        credits_charged=0,
        status=UsageLedgerEntry.Status.REFUNDED,
        metadata={"refund_reason": reason},
    )


@transaction.atomic
def consume_ocr_pages(user, pages: int) -> None:
    account, _ = UsageAccount.objects.select_for_update().get_or_create(user=user)
    _refresh_period_if_needed(account)
    if account.ocr_pages_remaining < pages:
        raise QuotaExceededError(
            f"Monthly OCR page quota exceeded ({account.ocr_pages_remaining} pages remaining, {pages} required)."
        )
    account.ocr_pages_used += pages
    account.save(update_fields=["ocr_pages_used"])


@transaction.atomic
def refund_ocr_pages(user, pages: int) -> None:
    account = UsageAccount.objects.select_for_update().filter(user=user).first()
    if account:
        account.ocr_pages_used = max(0, account.ocr_pages_used - pages)
        account.save(update_fields=["ocr_pages_used"])


@transaction.atomic
def consume_export_quota(user, count: int = 1) -> None:
    account, _ = UsageAccount.objects.select_for_update().get_or_create(user=user)
    _refresh_period_if_needed(account)
    if account.exports_remaining < count:
        raise QuotaExceededError(
            f"Monthly PDF export limit reached ({account.exports_remaining} remaining)."
        )
    account.exports_used += count
    account.save(update_fields=["exports_used"])


@transaction.atomic
def refund_export_quota(user, count: int = 1) -> None:
    account = UsageAccount.objects.select_for_update().filter(user=user).first()
    if account:
        account.exports_used = max(0, account.exports_used - count)
        account.save(update_fields=["exports_used"])


def check_storage_quota(user, incoming_bytes: int) -> None:
    from django.db.models import Sum
    from documents.models import Document

    account = get_or_create_usage_account(user)
    used_bytes = (
        Document.objects.filter(owner=user).aggregate(total=Sum("file_size")).get("total") or 0
    )
    if used_bytes + incoming_bytes > account.storage_limit_bytes:
        limit_mb = round(account.storage_limit_bytes / (1024 * 1024), 1)
        raise QuotaExceededError(
            f"Storage quota exceeded (plan limit: {limit_mb} MB)."
        )
