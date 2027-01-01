from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import json
import logging
import time
from typing import Iterator

import httpx
from django.conf import settings

logger = logging.getLogger(__name__)


class GatewayError(Exception):
    """Base error for provider-neutral AI gateway operations."""


class GatewayConfigurationError(GatewayError):
    """Raised when no eligible provider is configured with valid credentials."""


class GatewayRateLimitError(GatewayError):
    """Raised when provider rate limits (429) or quotas are exhausted."""


class GatewayBudgetError(GatewayError):
    """Raised when global provider budget guard trips."""


class GatewayPolicyError(GatewayError):
    """Raised when a task violates provider policy (e.g. private uploads on unapproved tier)."""


@dataclass
class GatewayResponse:
    text: str
    provider_slug: str
    model_id: str
    input_tokens: int = 0
    output_tokens: int = 0
    neurons_used: int = 0
    latency_ms: int = 0
    estimated_cost_usd: float = 0.0
    raw_metadata: dict = field(default_factory=dict)


def _coerce_text(value: object) -> str:
    """Normalize provider text or pre-parsed JSON objects into stripped text."""
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False).strip()
    return str(value).strip()


class BaseAIProvider(ABC):
    slug: str

    @abstractmethod
    def is_configured(self) -> bool:
        ...

    @abstractmethod
    def generate(
        self,
        *,
        model_id: str,
        system_instruction: str,
        user_prompt: str,
        history: list[dict[str, str]] | None = None,
        temperature: float = 0.3,
        json_mode: bool = False,
        max_tokens: int | None = None,
    ) -> GatewayResponse:
        ...

    def stream(
        self,
        *,
        model_id: str,
        system_instruction: str,
        user_prompt: str,
        history: list[dict[str, str]] | None = None,
        temperature: float = 0.3,
    ) -> Iterator[str]:
        res = self.generate(
            model_id=model_id,
            system_instruction=system_instruction,
            user_prompt=user_prompt,
            history=history,
            temperature=temperature,
        )
        yield res.text

    def embed(self, *, model_id: str, texts: list[str]) -> list[list[float]]:
        raise GatewayConfigurationError(f"Provider '{self.slug}' does not support embeddings.")


def _build_openai_messages(
    system_instruction: str,
    user_prompt: str,
    history: list[dict[str, str]] | None = None,
) -> list[dict[str, str]]:
    msgs = [{"role": "system", "content": system_instruction}]
    for item in history or []:
        role = "user" if item.get("sender") == "user" else "assistant"
        msgs.append({"role": role, "content": item.get("content", "")})
    msgs.append({"role": "user", "content": user_prompt})
    return msgs


class CloudflareWorkersAIAdapter(BaseAIProvider):
    slug = "cloudflare"

    def is_configured(self) -> bool:
        return bool(
            getattr(settings, "CLOUDFLARE_ACCOUNT_ID", "")
            and getattr(settings, "CLOUDFLARE_AI_TOKEN", "")
        )

    def generate(
        self,
        *,
        model_id: str,
        system_instruction: str,
        user_prompt: str,
        history: list[dict[str, str]] | None = None,
        temperature: float = 0.3,
        json_mode: bool = False,
        max_tokens: int | None = None,
    ) -> GatewayResponse:
        account_id = getattr(settings, "CLOUDFLARE_ACCOUNT_ID", "")
        token = getattr(settings, "CLOUDFLARE_AI_TOKEN", "")
        if not account_id or not token:
            raise GatewayConfigurationError("Cloudflare Workers AI credentials are not configured.")

        url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model_id}"
        payload: dict = {
            "messages": _build_openai_messages(system_instruction, user_prompt, history),
            "temperature": temperature,
        }
        if max_tokens:
            payload["max_tokens"] = max_tokens
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        t0 = time.monotonic()
        try:
            resp = httpx.post(
                url,
                headers={"Authorization": f"Bearer {token}"},
                json=payload,
                timeout=float(getattr(settings, "GEMINI_TIMEOUT_SECONDS", 45)),
            )
        except httpx.TimeoutException as exc:
            raise GatewayError("Cloudflare Workers AI request timed out.") from exc
        except httpx.HTTPError as exc:
            raise GatewayError(f"Cloudflare Workers AI network error: {exc}") from exc

        latency_ms = int((time.monotonic() - t0) * 1000)
        if resp.status_code == 429:
            raise GatewayRateLimitError("Cloudflare Workers AI rate limit reached.")
        if resp.status_code in (401, 403):
            raise GatewayConfigurationError("Cloudflare Workers AI authentication failed.")
        if resp.status_code >= 400:
            raise GatewayError(f"Cloudflare Workers AI returned HTTP {resp.status_code}.")

        data = resp.json()
        result = data.get("result") or {}
        text = _coerce_text(result.get("response"))
        if not text:
            raise GatewayError("Cloudflare Workers AI returned an empty response.")
        usage = result.get("usage") or {}
        in_tok = int(usage.get("prompt_tokens") or max(1, len(user_prompt) // 4))
        out_tok = int(usage.get("completion_tokens") or max(1, len(text) // 4))
        neurons = max(1, (in_tok + out_tok) // 10)
        return GatewayResponse(
            text=text,
            provider_slug=self.slug,
            model_id=model_id,
            input_tokens=in_tok,
            output_tokens=out_tok,
            neurons_used=neurons,
            latency_ms=latency_ms,
        )

    def embed(self, *, model_id: str, texts: list[str]) -> list[list[float]]:
        account_id = getattr(settings, "CLOUDFLARE_ACCOUNT_ID", "")
        token = getattr(settings, "CLOUDFLARE_AI_TOKEN", "")
        if not account_id or not token:
            raise GatewayConfigurationError("Cloudflare Workers AI credentials are not configured.")
        url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model_id}"
        resp = httpx.post(
            url,
            headers={"Authorization": f"Bearer {token}"},
            json={"text": texts},
            timeout=float(getattr(settings, "GEMINI_TIMEOUT_SECONDS", 45)),
        )
        if resp.status_code == 429:
            raise GatewayRateLimitError("Cloudflare Workers AI embedding rate limit reached.")
        if resp.status_code >= 400:
            raise GatewayError(f"Cloudflare Workers AI embedding error HTTP {resp.status_code}.")
        vectors = (resp.json().get("result") or {}).get("data") or []
        if len(vectors) != len(texts):
            raise GatewayError("Incomplete embedding response from Cloudflare Workers AI.")
        return [list(v) for v in vectors]


class OpenRouterAdapter(BaseAIProvider):
    slug = "openrouter"

    def is_configured(self) -> bool:
        return bool(getattr(settings, "OPENROUTER_API_KEY", ""))

    def generate(
        self,
        *,
        model_id: str,
        system_instruction: str,
        user_prompt: str,
        history: list[dict[str, str]] | None = None,
        temperature: float = 0.3,
        json_mode: bool = False,
        max_tokens: int | None = None,
    ) -> GatewayResponse:
        api_key = getattr(settings, "OPENROUTER_API_KEY", "")
        if not api_key:
            raise GatewayConfigurationError("OpenRouter API key is not configured.")

        payload: dict = {
            "model": model_id,
            "messages": _build_openai_messages(system_instruction, user_prompt, history),
            "temperature": temperature,
            # Keep free reasoning models from exhausting short token budgets before emitting answer text.
            "reasoning": {"effort": "low", "exclude": True},
        }
        if max_tokens:
            payload["max_tokens"] = max(max_tokens, 256) if model_id == "openrouter/free" else max_tokens
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        t0 = time.monotonic()
        try:
            resp = httpx.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "HTTP-Referer": "https://examate.local",
                    "X-Title": "ExamAte",
                },
                json=payload,
                timeout=float(getattr(settings, "GEMINI_TIMEOUT_SECONDS", 45)),
            )
        except httpx.TimeoutException as exc:
            raise GatewayError("OpenRouter request timed out.") from exc
        except httpx.HTTPError as exc:
            raise GatewayError(f"OpenRouter network error: {exc}") from exc

        latency_ms = int((time.monotonic() - t0) * 1000)
        if resp.status_code == 429:
            raise GatewayRateLimitError("OpenRouter rate limit exceeded.")
        if resp.status_code in (401, 403):
            raise GatewayConfigurationError("OpenRouter authentication failed.")
        if resp.status_code >= 400:
            raise GatewayError(f"OpenRouter returned HTTP {resp.status_code}.")

        data = resp.json()
        choices = data.get("choices") or []
        text = _coerce_text((choices[0].get("message") or {}).get("content")) if choices else ""
        if not text:
            raise GatewayError("OpenRouter returned an empty response.")
        usage = data.get("usage") or {}
        return GatewayResponse(
            text=text,
            provider_slug=self.slug,
            model_id=model_id,
            input_tokens=int(usage.get("prompt_tokens") or 0),
            output_tokens=int(usage.get("completion_tokens") or 0),
            latency_ms=latency_ms,
        )


class CohereAdapter(BaseAIProvider):
    slug = "cohere"

    def is_configured(self) -> bool:
        return bool(getattr(settings, "COHERE_API_KEY", ""))

    def generate(
        self,
        *,
        model_id: str,
        system_instruction: str,
        user_prompt: str,
        history: list[dict[str, str]] | None = None,
        temperature: float = 0.3,
        json_mode: bool = False,
        max_tokens: int | None = None,
    ) -> GatewayResponse:
        api_key = getattr(settings, "COHERE_API_KEY", "")
        if not api_key:
            raise GatewayConfigurationError("Cohere API key is not configured.")

        payload: dict = {
            "model": model_id,
            "messages": _build_openai_messages(system_instruction, user_prompt, history),
            "temperature": temperature,
        }
        if max_tokens:
            payload["max_tokens"] = max_tokens
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        t0 = time.monotonic()
        resp = httpx.post(
            "https://api.cohere.com/v2/chat",
            headers={"Authorization": f"Bearer {api_key}"},
            json=payload,
            timeout=float(getattr(settings, "GEMINI_TIMEOUT_SECONDS", 45)),
        )
        latency_ms = int((time.monotonic() - t0) * 1000)
        if resp.status_code == 429:
            raise GatewayRateLimitError("Cohere rate limit reached.")
        if resp.status_code >= 400:
            raise GatewayError(f"Cohere returned HTTP {resp.status_code}.")

        data = resp.json()
        content = ((data.get("message") or {}).get("content") or [])
        text = "".join(part.get("text", "") for part in content if isinstance(part, dict)).strip()
        if not text:
            raise GatewayError("Cohere returned an empty response.")
        return GatewayResponse(
            text=text,
            provider_slug=self.slug,
            model_id=model_id,
            latency_ms=latency_ms,
        )


class GeminiAdapter(BaseAIProvider):
    slug = "gemini"

    def is_configured(self) -> bool:
        return bool(getattr(settings, "GEMINI_API_KEY", ""))

    def _get_client(self):
        api_key = getattr(settings, "GEMINI_API_KEY", "") or ""
        if not api_key:
            raise GatewayConfigurationError(
                "AI service is not configured yet (missing GEMINI_API_KEY on the server)."
            )
        from google import genai
        from google.genai import types

        timeout_ms = int(getattr(settings, "GEMINI_TIMEOUT_SECONDS", 45)) * 1000
        return genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=timeout_ms))

    def _classify(self, exc: Exception) -> GatewayError:
        lower = str(exc).lower()
        if "429" in lower or "resource_exhausted" in lower or "rate limit" in lower or "quota" in lower:
            return GatewayRateLimitError("The AI service is temporarily busy (rate limit reached).")
        if "401" in lower or "403" in lower or "api key" in lower or "permission" in lower:
            return GatewayConfigurationError("AI service authentication failed.")
        if "timeout" in lower or "timed out" in lower or "deadline" in lower:
            return GatewayError("AI service request timed out.")
        return GatewayError("AI service could not complete the request.")

    def generate(
        self,
        *,
        model_id: str,
        system_instruction: str,
        user_prompt: str,
        history: list[dict[str, str]] | None = None,
        temperature: float = 0.3,
        json_mode: bool = False,
        max_tokens: int | None = None,
    ) -> GatewayResponse:
        from google.genai import types

        client = self._get_client()
        contents = []
        for item in history or []:
            role = "user" if item.get("sender") == "user" else "model"
            contents.append(types.Content(role=role, parts=[types.Part.from_text(text=item.get("content", ""))]))
        contents.append(types.Content(role="user", parts=[types.Part.from_text(text=user_prompt)]))

        config_kwargs: dict = {
            "system_instruction": system_instruction,
            "temperature": temperature,
        }
        if max_tokens:
            config_kwargs["max_output_tokens"] = max_tokens
        if json_mode:
            config_kwargs["response_mime_type"] = "application/json"

        t0 = time.monotonic()
        try:
            response = client.models.generate_content(
                model=model_id,
                contents=contents,
                config=types.GenerateContentConfig(**config_kwargs),
            )
        except GatewayError:
            raise
        except Exception as exc:
            raise self._classify(exc) from exc

        latency_ms = int((time.monotonic() - t0) * 1000)
        text = (getattr(response, "text", None) or "").strip()
        if not text:
            raise GatewayError("Gemini returned an empty response.")
        usage = getattr(response, "usage_metadata", None)
        in_tok = int(getattr(usage, "prompt_token_count", 0) or 0)
        out_tok = int(getattr(usage, "candidates_token_count", 0) or 0)
        return GatewayResponse(
            text=text,
            provider_slug=self.slug,
            model_id=model_id,
            input_tokens=in_tok,
            output_tokens=out_tok,
            latency_ms=latency_ms,
        )

    def embed(self, *, model_id: str, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        client = self._get_client()
        all_vectors: list[list[float]] = []
        for start in range(0, len(texts), 32):
            batch = texts[start : start + 32]
            try:
                result = client.models.embed_content(model=model_id, contents=batch)
            except Exception as exc:
                raise self._classify(exc) from exc
            embeddings = getattr(result, "embeddings", None) or []
            if len(embeddings) != len(batch):
                raise GatewayError("Incomplete embedding response from Gemini.")
            for emb in embeddings:
                values = list(getattr(emb, "values", None) or [])
                if not values:
                    raise GatewayError("Empty embedding vector returned by Gemini.")
                all_vectors.append(values)
        return all_vectors


PROVIDER_ADAPTERS: dict[str, BaseAIProvider] = {
    "cloudflare": CloudflareWorkersAIAdapter(),
    "openrouter": OpenRouterAdapter(),
    "cohere": CohereAdapter(),
    "gemini": GeminiAdapter(),
}


def get_provider_adapter(slug: str) -> BaseAIProvider | None:
    return PROVIDER_ADAPTERS.get(slug)
