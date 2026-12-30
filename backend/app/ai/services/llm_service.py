from __future__ import annotations

import hashlib
import json
import logging
import time
from typing import Any, Dict, List, Optional, Tuple

from config.settings import Settings, get_settings
from app.ai.providers.base import (
    BaseLLMProvider,
    LLMProviderError,
    LLMRequest,
    LLMResponse,
)
from app.ai.providers.factory import create_llm_provider
from app.db.store import AdmitlyStore, get_store

logger = logging.getLogger("admitly.llm.service")


class LLMService:
    """Provider-independent LLM service with caching, logging, and token usage tracking."""

    def __init__(
        self,
        *,
        provider: Optional[BaseLLMProvider] = None,
        store: Optional[AdmitlyStore] = None,
        settings: Optional[Settings] = None,
    ):
        self.settings = settings or get_settings()
        self.provider = provider or create_llm_provider(self.settings)
        self.store = store or get_store(self.settings.sqlite_db_path)
        self._cache: Dict[str, Tuple[float, LLMResponse]] = {}

    def _cache_key(self, request: LLMRequest, student_id: Optional[str]) -> str:
        payload = {
            "provider": self.provider.provider_name,
            "model": request.model or getattr(self.provider, "model", ""),
            "student_id": student_id or "",
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
            "response_format": request.response_format,
            "messages": [{"role": m.role, "content": m.content} for m in request.messages],
        }
        raw = json.dumps(payload, sort_keys=True)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _get_cached(self, key: str) -> Optional[LLMResponse]:
        ttl = self.settings.llm_cache_ttl_seconds
        if ttl <= 0:
            return None
        item = self._cache.get(key)
        if not item:
            return None
        expires_at, response = item
        if time.monotonic() > expires_at:
            self._cache.pop(key, None)
            return None
        return LLMResponse(
            content=response.content,
            provider=response.provider,
            model=response.model,
            usage=response.usage,
            tool_calls=response.tool_calls,
            finish_reason=response.finish_reason,
            cached=True,
            latency_ms=0,
        )

    def _set_cached(self, key: str, response: LLMResponse) -> None:
        ttl = self.settings.llm_cache_ttl_seconds
        if ttl <= 0:
            return
        if len(self._cache) >= 200:
            # Drop oldest inserted item
            oldest = next(iter(self._cache))
            self._cache.pop(oldest, None)
        self._cache[key] = (time.monotonic() + ttl, response)

    async def complete(
        self,
        request: LLMRequest,
        *,
        operation: str = "chat",
        student_id: Optional[str] = None,
        use_cache: bool = False,
    ) -> LLMResponse:
        cache_key = self._cache_key(request, student_id) if use_cache else ""
        if use_cache:
            cached = self._get_cached(cache_key)
            if cached is not None:
                self.store.log_usage(
                    student_id=student_id,
                    provider=cached.provider,
                    model=cached.model,
                    operation=operation,
                    cached=True,
                    latency_ms=0,
                    status="ok",
                )
                return cached

        model_hint = request.model or getattr(self.provider, "model", "") or "unset"
        try:
            response = await self.provider.generate(request)
            self.store.log_usage(
                student_id=student_id,
                provider=response.provider,
                model=response.model,
                operation=operation,
                prompt_tokens=response.usage.prompt_tokens,
                completion_tokens=response.usage.completion_tokens,
                total_tokens=response.usage.total_tokens,
                usage_available=response.usage.available,
                cached=False,
                latency_ms=response.latency_ms,
                status="ok",
            )
            if use_cache:
                self._set_cached(cache_key, response)
            return response
        except LLMProviderError as exc:
            self.store.log_usage(
                student_id=student_id,
                provider=exc.provider,
                model=model_hint,
                operation=operation,
                status="error",
                error_type=type(exc).__name__,
            )
            logger.warning(
                "llm_request_failed operation=%s provider=%s status=%s error=%s",
                operation,
                exc.provider,
                exc.status_code,
                type(exc).__name__,
            )
            raise

    async def list_models(self) -> List[str]:
        return await self.provider.list_models()

    def status(self) -> Dict[str, Any]:
        return self.provider.health_info()
