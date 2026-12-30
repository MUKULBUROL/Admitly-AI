from __future__ import annotations

from typing import List

from app.ai.providers.base import (
    BaseLLMProvider,
    LLMConfigurationError,
    LLMRequest,
    LLMResponse,
)


class GeminiProvider(BaseLLMProvider):
    """Optional future/legacy provider stub for Google Gemini. Never required or auto-selected."""

    provider_name = "gemini"

    def __init__(self, *, api_key: str = "", model: str = ""):
        self.api_key = api_key.strip()
        self.model = model.strip()

    def is_configured(self) -> bool:
        return bool(self.api_key and self.model)

    async def generate(self, request: LLMRequest) -> LLMResponse:
        raise LLMConfigurationError(
            "GeminiProvider is retained only as an optional provider stub and is disabled by default.",
            provider=self.provider_name,
            user_message=(
                "Gemini provider is not active. Admitly AI uses Groq as the primary LLM provider "
                "(LLM_PROVIDER=groq)."
            ),
        )

    async def list_models(self) -> List[str]:
        if not self.is_configured():
            return []
        return [self.model]
