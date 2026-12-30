from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any, Dict, List, Optional

from app.ai.providers.base import (
    BaseLLMProvider,
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMModelUnavailableError,
    LLMProviderError,
    LLMRateLimitError,
    LLMRequest,
    LLMResponse,
    LLMTimeoutError,
    LLMToolCall,
    LLMUsage,
)

logger = logging.getLogger("admitly.llm.groq")


def _safe_error_text(exc: Exception) -> str:
    """Return a concise error class/message without leaking secrets or payloads."""
    status = getattr(exc, "status_code", None)
    return f"{type(exc).__name__}(status={status})"


class GroqProvider(BaseLLMProvider):
    """Primary LLM provider backed by the official Groq Python SDK."""

    provider_name = "groq"

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        default_temperature: float = 0.5,
        default_max_tokens: int = 2048,
        timeout_seconds: float = 30.0,
        max_retries: int = 2,
        client: Optional[Any] = None,
    ):
        self.api_key = api_key.strip() if api_key else ""
        self.model = model.strip() if model else ""
        self.default_temperature = default_temperature
        self.default_max_tokens = default_max_tokens
        self.timeout_seconds = timeout_seconds
        self.max_retries = max(0, min(max_retries, 3))
        self._injected_client = client
        self._client = client

    def is_configured(self) -> bool:
        return bool(self.api_key and self.model) or self._injected_client is not None

    def health_info(self) -> Dict[str, Any]:
        return {
            "provider": self.provider_name,
            "configured": bool(self.api_key or self._injected_client is not None),
            "model_configured": bool(self.model),
            "model": self.model or None,
        }

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client

        if not self.api_key:
            raise LLMConfigurationError(
                "GROQ_API_KEY is not configured.",
                provider=self.provider_name,
                user_message=(
                    "Groq API key is not configured on the server. "
                    "Set GROQ_API_KEY and GROQ_MODEL in backend/.env."
                ),
            )

        try:
            from groq import AsyncGroq
        except ImportError as exc:
            raise LLMConfigurationError(
                "Official 'groq' Python SDK is not installed.",
                provider=self.provider_name,
                user_message=(
                    "The Groq SDK is not installed on the server. "
                    "Run `pip install -r requirements.txt`."
                ),
            ) from exc

        # Disable SDK's hidden retries so our bounded retry policy is deterministic.
        self._client = AsyncGroq(
            api_key=self.api_key,
            timeout=self.timeout_seconds,
            max_retries=0,
        )
        return self._client

    def _resolve_model(self, request_model: Optional[str]) -> str:
        selected = (request_model or self.model or "").strip()
        if not selected:
            raise LLMConfigurationError(
                "GROQ_MODEL is not configured.",
                provider=self.provider_name,
                user_message=(
                    "No Groq model is configured. Set GROQ_MODEL in backend/.env "
                    "to a model currently supported by your Groq account."
                ),
            )
        return selected

    def _build_messages(self, request: LLMRequest) -> List[Dict[str, Any]]:
        payload: List[Dict[str, Any]] = []
        for msg in request.messages:
            entry: Dict[str, Any] = {"role": msg.role, "content": msg.content}
            if msg.name:
                entry["name"] = msg.name
            if msg.tool_call_id:
                entry["tool_call_id"] = msg.tool_call_id
            payload.append(entry)
        return payload

    def _map_exception(self, exc: Exception, model: str) -> LLMProviderError:
        if isinstance(exc, LLMProviderError):
            return exc

        exc_name = type(exc).__name__.lower()
        status_code = getattr(exc, "status_code", None)
        raw_msg = str(exc).lower()

        if status_code == 401 or "authentication" in exc_name or "invalid api key" in raw_msg:
            return LLMAuthenticationError(
                f"Groq authentication failed ({_safe_error_text(exc)})",
                provider=self.provider_name,
                status_code=401,
                retryable=False,
                user_message=(
                    "The server's Groq API key was rejected. "
                    "Please verify GROQ_API_KEY in backend/.env."
                ),
            )

        if status_code == 429 or "ratelimit" in exc_name or "rate limit" in raw_msg:
            return LLMRateLimitError(
                f"Groq rate limit exceeded ({_safe_error_text(exc)})",
                provider=self.provider_name,
                status_code=429,
                retryable=False,
                user_message=(
                    "Groq API rate limit or quota has been reached. "
                    "Your conversation has been saved—please wait a moment and try again."
                ),
            )

        if (
            "timeout" in exc_name
            or isinstance(exc, (TimeoutError, asyncio.TimeoutError))
            or "timed out" in raw_msg
        ):
            return LLMTimeoutError(
                f"Groq request timed out ({_safe_error_text(exc)})",
                provider=self.provider_name,
                status_code=504,
                retryable=True,
                user_message=(
                    "The AI consultant took too long to respond. "
                    "Please try sending your message again."
                ),
            )

        if (
            status_code == 404
            or "model_not_found" in raw_msg
            or "does not exist" in raw_msg
            or "decommissioned" in raw_msg
            or "not found" in raw_msg and "model" in raw_msg
        ):
            return LLMModelUnavailableError(
                f"Groq model '{model}' is unavailable ({_safe_error_text(exc)})",
                provider=self.provider_name,
                status_code=status_code or 404,
                retryable=False,
                user_message=(
                    f"The configured Groq model '{model}' is currently unavailable "
                    "for this account. Check /api/admitly/models and update GROQ_MODEL."
                ),
            )

        is_transient = status_code in {500, 502, 503, 504} or "connection" in exc_name
        return LLMProviderError(
            f"Groq API request failed ({_safe_error_text(exc)})",
            provider=self.provider_name,
            status_code=status_code,
            retryable=is_transient,
            user_message=(
                "The AI consultant encountered a temporary service error. "
                "Your conversation has been preserved—please try again shortly."
            ),
        )

    async def generate(self, request: LLMRequest) -> LLMResponse:
        client = self._get_client()
        model = self._resolve_model(request.model)
        temperature = (
            request.temperature
            if request.temperature is not None
            else self.default_temperature
        )
        max_tokens = (
            request.max_tokens
            if request.max_tokens is not None
            else self.default_max_tokens
        )
        timeout = request.timeout_seconds or self.timeout_seconds

        kwargs: Dict[str, Any] = {
            "model": model,
            "messages": self._build_messages(request),
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if request.response_format is not None:
            kwargs["response_format"] = request.response_format
        if request.tools:
            kwargs["tools"] = request.tools
            if request.tool_choice is not None:
                kwargs["tool_choice"] = request.tool_choice

        last_error: Optional[LLMProviderError] = None
        for attempt in range(self.max_retries + 1):
            start = time.monotonic()
            try:
                completion = await asyncio.wait_for(
                    client.chat.completions.create(**kwargs),
                    timeout=timeout,
                )
                latency_ms = int((time.monotonic() - start) * 1000)

                choice = completion.choices[0]
                message = choice.message
                content = message.content or ""

                tool_calls: List[LLMToolCall] = []
                raw_tool_calls = getattr(message, "tool_calls", None) or []
                for tc in raw_tool_calls:
                    fn = getattr(tc, "function", None)
                    args: Dict[str, Any] = {}
                    raw_args = getattr(fn, "arguments", None) if fn else None
                    if isinstance(raw_args, str) and raw_args.strip():
                        try:
                            args = json.loads(raw_args)
                        except json.JSONDecodeError:
                            args = {"_raw": raw_args}
                    elif isinstance(raw_args, dict):
                        args = raw_args
                    tool_calls.append(
                        LLMToolCall(
                            id=getattr(tc, "id", ""),
                            name=getattr(fn, "name", "") if fn else "",
                            arguments=args,
                        )
                    )

                raw_usage = getattr(completion, "usage", None)
                if raw_usage is not None:
                    usage = LLMUsage(
                        prompt_tokens=getattr(raw_usage, "prompt_tokens", 0) or 0,
                        completion_tokens=getattr(raw_usage, "completion_tokens", 0) or 0,
                        total_tokens=getattr(raw_usage, "total_tokens", 0) or 0,
                        available=True,
                    )
                else:
                    usage = LLMUsage(available=False)

                logger.info(
                    "groq_completion_ok model=%s latency_ms=%d tokens=%d available=%s attempt=%d",
                    model,
                    latency_ms,
                    usage.total_tokens,
                    usage.available,
                    attempt + 1,
                )

                return LLMResponse(
                    content=content,
                    provider=self.provider_name,
                    model=getattr(completion, "model", model) or model,
                    usage=usage,
                    tool_calls=tool_calls,
                    finish_reason=getattr(choice, "finish_reason", None),
                    cached=False,
                    latency_ms=latency_ms,
                )
            except Exception as exc:
                mapped = self._map_exception(exc, model)
                last_error = mapped
                logger.warning(
                    "groq_completion_error model=%s status=%s retryable=%s attempt=%d/%d error=%s",
                    model,
                    mapped.status_code,
                    mapped.retryable,
                    attempt + 1,
                    self.max_retries + 1,
                    _safe_error_text(exc),
                )
                if not mapped.retryable or attempt >= self.max_retries:
                    raise mapped from exc
                await asyncio.sleep(min(2.0, 0.5 * (2**attempt)))

        assert last_error is not None
        raise last_error

    async def list_models(self) -> List[str]:
        client = self._get_client()
        try:
            response = await asyncio.wait_for(
                client.models.list(),
                timeout=self.timeout_seconds,
            )
            models = [m.id for m in getattr(response, "data", []) if getattr(m, "id", None)]
            return sorted(models)
        except Exception as exc:
            mapped = self._map_exception(exc, self.model or "unknown")
            logger.warning("groq_list_models_error status=%s error=%s", mapped.status_code, _safe_error_text(exc))
            raise mapped from exc
