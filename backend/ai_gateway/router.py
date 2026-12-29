from datetime import timedelta
import json
import logging
import random
import re
import time
from typing import TypeVar

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone
from pydantic import BaseModel

from .adapters import (
    GatewayBudgetError,
    GatewayConfigurationError,
    GatewayError,
    GatewayPolicyError,
    GatewayRateLimitError,
    GatewayResponse,
    get_provider_adapter,
)
from .models import AIModel, AIProvider, ProviderHealth

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)

JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)


def seed_default_providers() -> None:
    """Ensure the capability registry has default provider & model rows."""
    if AIProvider.objects.exists():
        return

    allow_unpaid_gemini_private = bool(
        getattr(settings, "AI_ALLOW_UNPAID_GEMINI_FOR_PRIVATE_UPLOADS", False)
    )
    cf_budget = int(getattr(settings, "CLOUDFLARE_DAILY_NEURON_BUDGET", 10000))

    specs = [
        {
            "slug": "cloudflare",
            "name": "Cloudflare Workers AI",
            "allows_consumer_use": True,
            "allows_under_18": True,
            "trains_on_data": False,
            "approved_for_private_uploads": True,
            "daily_budget_units": cf_budget,
            "state": ProviderHealth.State.HEALTHY,
            "models": [
                {
                    "model_id": getattr(settings, "CLOUDFLARE_MODEL", "@cf/meta/llama-3.1-8b-instruct"),
                    "display_name": "Llama 3.1 8B Instruct (CF)",
                    "task_classes": ["rag_tutor", "notes_and_flashcards", "mock_exam", "answer_evaluation", "tagging_and_metadata"],
                    "priority": 10,
                },
                {
                    "model_id": getattr(settings, "CLOUDFLARE_EMBEDDING_MODEL", "@cf/baai/bge-base-en-v1.5"),
                    "display_name": "BGE Base EN v1.5 (CF)",
                    "task_classes": ["embedding"],
                    "is_embedding_model": True,
                    "embedding_dim": 768,
                    "supports_structured_output": False,
                    "supports_streaming": False,
                    "priority": 10,
                },
            ],
        },
        {
            "slug": "gemini",
            "name": "Google Gemini API",
            "allows_consumer_use": allow_unpaid_gemini_private,
            "allows_under_18": False,
            "trains_on_data": not allow_unpaid_gemini_private,
            "approved_for_private_uploads": allow_unpaid_gemini_private or bool(settings.DEBUG),
            "daily_budget_units": 50000,
            "state": ProviderHealth.State.HEALTHY,
            "models": [
                {
                    "model_id": getattr(settings, "GEMINI_MODEL", "gemini-3.5-flash-lite"),
                    "display_name": "Gemini 3.5 Flash Lite",
                    "task_classes": ["rag_tutor", "notes_and_flashcards", "mock_exam", "answer_evaluation", "tagging_and_metadata"],
                    "priority": 20,
                },
                {
                    "model_id": getattr(settings, "GEMINI_EMBEDDING_MODEL", "gemini-embedding-001"),
                    "display_name": "Gemini Embedding 001",
                    "task_classes": ["embedding"],
                    "is_embedding_model": True,
                    "embedding_dim": 768,
                    "supports_structured_output": False,
                    "supports_streaming": False,
                    "priority": 20,
                },
            ],
        },
        {
            "slug": "openrouter",
            "name": "OpenRouter",
            "allows_consumer_use": True,
            "allows_under_18": False,
            "trains_on_data": False,
            "approved_for_private_uploads": False,
            "daily_budget_units": 1000,
            "state": ProviderHealth.State.HEALTHY,
            "models": [
                {
                    "model_id": getattr(settings, "OPENROUTER_MODEL", "openrouter/free"),
                    "display_name": "OpenRouter Auto Free",
                    "task_classes": ["rag_tutor", "notes_and_flashcards", "mock_exam", "answer_evaluation"],
                    "priority": 30,
                }
            ],
        },
        {
            "slug": "cohere",
            "name": "Cohere",
            "allows_consumer_use": True,
            "allows_under_18": False,
            "trains_on_data": False,
            "approved_for_private_uploads": False,
            "daily_budget_units": 1000,
            "state": ProviderHealth.State.HEALTHY,
            "models": [
                {
                    "model_id": "command-a-03-2025",
                    "display_name": "Cohere Command A",
                    "task_classes": ["rag_tutor", "notes_and_flashcards", "answer_evaluation"],
                    "priority": 40,
                }
            ],
        },
        {
            "slug": "groq",
            "name": "GroqCloud (Blocked for Consumer Traffic)",
            "is_enabled": False,
            "allows_consumer_use": False,
            "allows_under_18": False,
            "trains_on_data": False,
            "approved_for_private_uploads": False,
            "daily_budget_units": 1000,
            "state": ProviderHealth.State.TERMS_REVIEW_REQUIRED,
            "models": [],
        },
    ]

    for spec in specs:
        provider, _ = AIProvider.objects.get_or_create(
            slug=spec["slug"],
            defaults={
                "name": spec["name"],
                "is_enabled": spec.get("is_enabled", True),
                "allows_consumer_use": spec["allows_consumer_use"],
                "allows_under_18": spec["allows_under_18"],
                "trains_on_data": spec["trains_on_data"],
                "approved_for_private_uploads": spec["approved_for_private_uploads"],
                "daily_budget_units": spec["daily_budget_units"],
            },
        )
        ProviderHealth.objects.get_or_create(
            provider=provider,
            defaults={"state": spec["state"]},
        )
        for m in spec["models"]:
            AIModel.objects.get_or_create(
                provider=provider,
                model_id=m["model_id"],
                defaults={
                    "display_name": m["display_name"],
                    "task_classes": m["task_classes"],
                    "is_embedding_model": m.get("is_embedding_model", False),
                    "embedding_dim": m.get("embedding_dim", 0),
                    "supports_structured_output": m.get("supports_structured_output", True),
                    "supports_streaming": m.get("supports_streaming", True),
                    "priority": m.get("priority", 10),
                },
            )


def _reset_daily_budget_if_needed(provider: AIProvider) -> None:
    today = timezone.localdate()
    if provider.budget_reset_date != today:
        provider.daily_used_units = 0
        provider.alert_threshold_notified = 0
        provider.budget_reset_date = today
        provider.save(update_fields=["daily_used_units", "alert_threshold_notified", "budget_reset_date"])


def _extract_json_text(raw: str) -> str:
    text = (raw or "").strip()
    fence = JSON_FENCE_RE.search(text)
    if fence:
        return fence.group(1).strip()
    # Attempt to slice outermost JSON object/array
    start_obj = text.find("{")
    end_obj = text.rfind("}")
    if start_obj != -1 and end_obj > start_obj:
        return text[start_obj : end_obj + 1]
    return text


class AIRouter:
    """
    Policy-aware, budget-guarded AI router with automatic circuit breakers and fallback.
    """

    CIRCUIT_FAILURE_THRESHOLD = 3
    CIRCUIT_COOLDOWN_SECONDS = 120

    def select_candidates(
        self,
        *,
        task_class: str,
        has_private_uploads: bool = False,
        require_structured_output: bool = False,
    ) -> list[AIModel]:
        seed_default_providers()
        now = timezone.now()

        models_qs = (
            AIModel.objects.select_related("provider", "provider__health")
            .filter(is_enabled=True, provider__is_enabled=True)
            .order_by("priority", "model_id")
        )

        eligible: list[AIModel] = []
        default_provider = getattr(settings, "AI_DEFAULT_PROVIDER", "auto").strip().lower()
        is_auto = default_provider in {"", "auto"}

        for model in models_qs:
            if task_class not in (model.task_classes or []):
                continue
            if require_structured_output and not model.supports_structured_output:
                continue

            provider = model.provider
            _reset_daily_budget_if_needed(provider)

            if has_private_uploads and not provider.approved_for_private_uploads:
                continue

            if provider.daily_budget_units > 0 and provider.daily_used_units >= provider.daily_budget_units:
                continue

            health = getattr(provider, "health", None)
            if health:
                if health.state in (
                    ProviderHealth.State.DISABLED,
                    ProviderHealth.State.TERMS_REVIEW_REQUIRED,
                ):
                    continue
                if health.state in (ProviderHealth.State.THROTTLED, ProviderHealth.State.CIRCUIT_OPEN):
                    if health.retry_after and health.retry_after > now:
                        continue
                    # Cooldown elapsed -> half-open probe allowed
                    health.state = ProviderHealth.State.HEALTHY
                    health.consecutive_failures = 0
                    health.save(update_fields=["state", "consecutive_failures"])

            adapter = get_provider_adapter(provider.slug)
            if not adapter or not adapter.is_configured():
                continue

            eligible.append(model)

        if is_auto:
            def _weighted_score(m: AIModel) -> float:
                p = m.provider
                budget = max(1, p.daily_budget_units or 1)
                remaining_capacity = max(0.0, (budget - p.daily_used_units) / budget)
                health_obj = getattr(p, "health", None)
                recent_failures = float(health_obj.consecutive_failures) if health_obj else 0.0
                avg_latency_s = float(cache.get(f"gw:lat:{p.slug}") or 1.0) / 1000.0
                rpm_used = int(cache.get(f"gw:rpm:{p.slug}") or 0)
                rpm_penalty = rpm_used / 30.0
                quality_score = max(0.2, 1.0 - (m.priority / 100.0))
                est_cost = float(m.cost_per_1k_input_usd) + float(m.cost_per_1k_output_usd)
                # Higher score wins (spec Section 9.2 weighted routing)
                return (
                    (2.0 * quality_score)
                    + (1.5 * remaining_capacity)
                    - (5.0 * est_cost)
                    - (0.4 * avg_latency_s)
                    - (0.8 * recent_failures)
                    - (0.6 * rpm_penalty)
                )

            eligible.sort(key=_weighted_score, reverse=True)
        elif default_provider:
            eligible.sort(key=lambda m: (0 if m.provider.slug == default_provider else 1, m.priority))
        return eligible

    def _acquire_rpm_slot(self, provider_slug: str, rpm_limit: int = 30) -> bool:
        rpm_key = f"gw:rpm:{provider_slug}"
        cur = int(cache.get(rpm_key) or 0)
        if cur >= rpm_limit:
            return False
        cache.set(rpm_key, cur + 1, timeout=60)
        return True

    def _record_latency(self, provider_slug: str, latency_ms: int) -> None:
        lat_key = f"gw:lat:{provider_slug}"
        prev = float(cache.get(lat_key) or latency_ms)
        ema = int(0.7 * prev + 0.3 * latency_ms)
        cache.set(lat_key, ema, timeout=900)

    @transaction.atomic
    def record_success(self, provider: AIProvider, units: int = 1, cost_usd: float = 0.0) -> None:
        provider = AIProvider.objects.select_for_update().get(id=provider.id)
        _reset_daily_budget_if_needed(provider)
        provider.daily_used_units += max(1, units)
        if cost_usd > 0:
            provider.monthly_spent_usd = provider.monthly_spent_usd + type(provider.monthly_spent_usd)(str(round(cost_usd, 6)))

        if provider.daily_budget_units > 0:
            pct = int((provider.daily_used_units / provider.daily_budget_units) * 100)
            for threshold in (90, 75, 50):
                if pct >= threshold and provider.alert_threshold_notified < threshold:
                    provider.alert_threshold_notified = threshold
                    logger.warning(
                        "AI provider budget alert: provider=%s usage=%d%% (%d/%d)",
                        provider.slug,
                        pct,
                        provider.daily_used_units,
                        provider.daily_budget_units,
                    )
                    break

        provider.save(update_fields=["daily_used_units", "monthly_spent_usd", "alert_threshold_notified"])

        health, _ = ProviderHealth.objects.get_or_create(provider=provider)
        if health.consecutive_failures or health.state != ProviderHealth.State.HEALTHY:
            health.state = ProviderHealth.State.HEALTHY
            health.consecutive_failures = 0
            health.retry_after = None
            health.last_error = ""
            health.save(update_fields=["state", "consecutive_failures", "retry_after", "last_error"])

    @transaction.atomic
    def record_failure(
        self,
        provider: AIProvider,
        *,
        is_rate_limit: bool = False,
        retry_after_seconds: int = 60,
        error_msg: str = "",
    ) -> None:
        health, _ = ProviderHealth.objects.select_for_update().get_or_create(provider=provider)
        health.consecutive_failures += 1
        health.last_error = error_msg[:1000]
        if is_rate_limit:
            health.state = ProviderHealth.State.THROTTLED
            health.retry_after = timezone.now() + timedelta(seconds=retry_after_seconds)
        elif health.consecutive_failures >= self.CIRCUIT_FAILURE_THRESHOLD:
            health.state = ProviderHealth.State.CIRCUIT_OPEN
            health.retry_after = timezone.now() + timedelta(seconds=self.CIRCUIT_COOLDOWN_SECONDS)
        health.save(update_fields=["state", "consecutive_failures", "retry_after", "last_error"])

    def execute_text(
        self,
        *,
        task_class: str,
        system_instruction: str,
        user_prompt: str,
        history: list[dict[str, str]] | None = None,
        temperature: float = 0.3,
        has_private_uploads: bool = False,
        json_mode: bool = False,
        max_tokens: int | None = None,
    ) -> GatewayResponse:
        candidates = self.select_candidates(
            task_class=task_class,
            has_private_uploads=has_private_uploads,
            require_structured_output=json_mode,
        )
        if not candidates:
            # Differentiate policy vs missing keys
            if has_private_uploads and AIModel.objects.filter(is_enabled=True).exists():
                if not AIProvider.objects.filter(is_enabled=True, approved_for_private_uploads=True).exists():
                    raise GatewayPolicyError(
                        "No configured AI provider is approved for private student uploads."
                    )
            raise GatewayConfigurationError(
                "AI service is not configured yet (no active provider API key available on the server)."
            )

        from ai_engine.guardrails import get_max_tokens_for_task

        token_limit = max_tokens or get_max_tokens_for_task(task_class)
        last_exc: Exception | None = None
        for idx, model in enumerate(candidates):
            adapter = get_provider_adapter(model.provider.slug)
            if not adapter:
                continue
            if not self._acquire_rpm_slot(model.provider.slug):
                continue
            if idx > 0 and isinstance(last_exc, GatewayRateLimitError):
                time.sleep(min(0.4, 0.1 * (2 ** min(idx, 2)) + random.uniform(0.0, 0.05)))
            try:
                res = adapter.generate(
                    model_id=model.model_id,
                    system_instruction=system_instruction,
                    user_prompt=user_prompt,
                    history=history,
                    temperature=temperature,
                    json_mode=json_mode,
                    max_tokens=token_limit,
                )
                self._record_latency(model.provider.slug, res.latency_ms)
                units = res.neurons_used or max(1, (res.input_tokens + res.output_tokens) // 100)
                cost = (
                    (res.input_tokens / 1000.0) * float(model.cost_per_1k_input_usd)
                    + (res.output_tokens / 1000.0) * float(model.cost_per_1k_output_usd)
                )
                res.estimated_cost_usd = round(cost, 6)
                self.record_success(model.provider, units=units, cost_usd=cost)
                logger.info(
                    "ai_gateway_call task=%s provider=%s model=%s latency_ms=%d in_tok=%d out_tok=%d neurons=%d",
                    task_class,
                    res.provider_slug,
                    res.model_id,
                    res.latency_ms,
                    res.input_tokens,
                    res.output_tokens,
                    res.neurons_used,
                )
                return res
            except GatewayRateLimitError as exc:
                last_exc = exc
                self.record_failure(model.provider, is_rate_limit=True, error_msg=str(exc))
                continue
            except GatewayConfigurationError as exc:
                last_exc = exc
                continue
            except GatewayError as exc:
                last_exc = exc
                self.record_failure(model.provider, is_rate_limit=False, error_msg=str(exc))
                continue

        if last_exc:
            raise last_exc
        raise GatewayError("All eligible AI providers failed.")

    def execute_structured(
        self,
        *,
        task_class: str,
        system_instruction: str,
        user_prompt: str,
        schema_cls: type[T],
        has_private_uploads: bool = False,
        temperature: float = 0.2,
        max_tokens: int | None = None,
    ) -> tuple[T, GatewayResponse]:
        """
        Execute structured JSON generation validated by Pydantic v2.
        Runs at most ONE constrained repair attempt if JSON parsing/validation fails.
        """
        res = self.execute_text(
            task_class=task_class,
            system_instruction=system_instruction,
            user_prompt=user_prompt,
            temperature=temperature,
            has_private_uploads=has_private_uploads,
            json_mode=True,
            max_tokens=max_tokens,
        )

        try:
            parsed = schema_cls.model_validate_json(_extract_json_text(res.text))
            return parsed, res
        except Exception as first_err:
            logger.warning("Structured JSON validation failed; attempting single constrained repair: %s", first_err)
            repair_prompt = (
                f"Your previous JSON output failed schema validation with error:\n{first_err}\n\n"
                f"Original invalid output:\n{res.text[:4000]}\n\n"
                "Return ONLY valid JSON matching the exact requested schema. No markdown fences or commentary."
            )
            repair_res = self.execute_text(
                task_class=task_class,
                system_instruction=system_instruction,
                user_prompt=repair_prompt,
                temperature=0.1,
                has_private_uploads=has_private_uploads,
                json_mode=True,
            )
            try:
                parsed = schema_cls.model_validate_json(_extract_json_text(repair_res.text))
                repair_res.input_tokens += res.input_tokens
                repair_res.output_tokens += res.output_tokens
                repair_res.neurons_used += res.neurons_used
                repair_res.latency_ms += res.latency_ms
                return parsed, repair_res
            except Exception as second_err:
                raise GatewayError(f"Structured output validation failed after repair: {second_err}") from second_err
