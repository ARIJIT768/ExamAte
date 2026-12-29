import hashlib
import logging
from typing import Sequence

from django.conf import settings
from django.core.cache import cache

from ai_gateway.adapters import (
    GatewayBudgetError,
    GatewayConfigurationError,
    GatewayError,
    GatewayPolicyError,
    GatewayRateLimitError,
    get_provider_adapter,
)
from ai_gateway.router import AIRouter

logger = logging.getLogger(__name__)


class GeminiServiceError(GatewayError):
    """Compatibility alias for AI service transient/service errors."""


class GeminiConfigurationError(GatewayConfigurationError, GeminiServiceError):
    """Compatibility alias for missing API key / provider configuration errors."""


class GeminiRateLimitError(GatewayRateLimitError, GeminiServiceError):
    """Compatibility alias for upstream 429 rate-limit errors."""


def generate_embeddings_batch(texts: Sequence[str], batch_size: int = 32) -> list[list[float]]:
    """
    Generate vector embeddings using the pinned active embedding model via ai_gateway adapters.
    """
    if not texts:
        return []

    model_name = getattr(
        settings,
        "EMBEDDING_MODEL_NAME",
        getattr(settings, "GEMINI_EMBEDDING_MODEL", "gemini-embedding-001"),
    )

    # Select appropriate adapter based on pinned embedding model
    if model_name.startswith("@cf/"):
        adapter = get_provider_adapter("cloudflare")
    else:
        adapter = get_provider_adapter("gemini")
        if (not adapter or not adapter.is_configured()) and get_provider_adapter("cloudflare").is_configured():
            adapter = get_provider_adapter("cloudflare")
            model_name = getattr(settings, "CLOUDFLARE_EMBEDDING_MODEL", "@cf/baai/bge-base-en-v1.5")

    if not adapter or not adapter.is_configured():
        raise GeminiConfigurationError(
            "AI embedding service is not configured yet (missing GEMINI_API_KEY or CLOUDFLARE_AI_TOKEN on the server)."
        )

    all_vectors: list[list[float]] = []
    text_list = list(texts)
    for start in range(0, len(text_list), batch_size):
        batch = text_list[start : start + batch_size]
        try:
            vectors = adapter.embed(model_id=model_name, texts=batch)
            all_vectors.extend(vectors)
        except GatewayRateLimitError as exc:
            raise GeminiRateLimitError(str(exc)) from exc
        except GatewayConfigurationError as exc:
            raise GeminiConfigurationError(str(exc)) from exc
        except GatewayError as exc:
            raise GeminiServiceError(str(exc)) from exc

    return all_vectors


def generate_embedding(text: str) -> list[float]:
    """Generate a single embedding vector for a query string, cached by normalized query + model version."""
    normalized = " ".join((text or "").strip().lower().split())
    model_name = getattr(
        settings,
        "EMBEDDING_MODEL_NAME",
        getattr(settings, "GEMINI_EMBEDDING_MODEL", "gemini-embedding-001"),
    )
    model_version = getattr(settings, "EMBEDDING_MODEL_VERSION", "v1")
    cache_key = f"qemb:{model_name}:{model_version}:{hashlib.sha256(normalized.encode('utf-8')).hexdigest()}"
    cached = cache.get(cache_key)
    if isinstance(cached, list) and cached:
        return cached

    vectors = generate_embeddings_batch([text], batch_size=1)
    if not vectors:
        raise GeminiServiceError("Failed to generate query embedding.")
    cache.set(cache_key, vectors[0], timeout=3600)
    return vectors[0]


def generate_academic_response(
    system_instruction: str,
    user_prompt: str,
    history: list[dict[str, str]] | None = None,
    temperature: float = 0.3,
    task_class: str = "rag_tutor",
    has_private_uploads: bool = False,
    max_tokens: int | None = None,
) -> tuple[str, str]:
    """
    Generate an academic response via the provider-neutral AIRouter.
    Returns (response_text, model_name).
    """
    router = AIRouter()
    try:
        res = router.execute_text(
            task_class=task_class,
            system_instruction=system_instruction,
            user_prompt=user_prompt,
            history=history,
            temperature=temperature,
            has_private_uploads=has_private_uploads,
            max_tokens=max_tokens,
        )
        return res.text, f"{res.provider_slug}:{res.model_id}"
    except GatewayRateLimitError as exc:
        raise GeminiRateLimitError(str(exc)) from exc
    except (GatewayConfigurationError, GatewayPolicyError, GatewayBudgetError) as exc:
        raise GeminiConfigurationError(str(exc)) from exc
    except GatewayError as exc:
        raise GeminiServiceError(str(exc)) from exc
