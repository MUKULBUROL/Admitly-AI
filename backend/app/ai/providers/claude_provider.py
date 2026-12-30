from __future__ import annotations

from typing import List

from app.ai.providers.base import (
    BaseLLMProvider,
    LLMConfigurationError,
    LLMRequest,
    LLMResponse,
)


class ClaudeProvider(BaseLLMProvider):
    """Optional future provider stub for Anthropic Claude (e.g. complex agent/computer-use tasks)."""

    provider_name = "claude"

    def __init__(self, *, api_key: str = "", model: str = ""):
        self.api_key = api_key.strip()
        self.model = model.strip()

    def is_configured(self) -> bool:
        return bool(self.api_key and self.model)

    async def generate(self, request: LLMRequest) -> LLMResponse:
        raise LLMConfigurationError(
            "ClaudeProvider is prepared as an optional future provider and is not enabled in this demo.",
            provider=self.provider_name,
            user_message=(
                "Claude provider is not active in this demo. "
                "Set LLM_PROVIDER=groq to use the configured Groq primary provider."
            ),
        )

    async def list_models(self) -> List[str]:
        if not self.is_configured():
            return []
        return [self.model]
