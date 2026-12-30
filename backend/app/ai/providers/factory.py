from __future__ import annotations

from typing import Optional

from config.settings import Settings
from app.ai.providers.base import BaseLLMProvider, LLMConfigurationError
from app.ai.providers.claude_provider import ClaudeProvider
from app.ai.providers.gemini_provider import GeminiProvider
from app.ai.providers.groq_provider import GroqProvider


SUPPORTED_PROVIDERS = ("groq", "claude", "gemini")


def create_llm_provider(
    settings: Settings,
    *,
    provider_override: Optional[str] = None,
) -> BaseLLMProvider:
    """Instantiate the configured LLM provider without silently falling back to a paid provider."""
    provider_name = (provider_override or settings.llm_provider or "groq").strip().lower()

    if provider_name == "groq":
        return GroqProvider(
            api_key=settings.groq_api_key,
            model=settings.groq_model,
            default_temperature=settings.llm_temperature,
            default_max_tokens=settings.llm_max_tokens,
            timeout_seconds=settings.llm_timeout_seconds,
            max_retries=settings.llm_max_retries,
        )

    if provider_name == "claude":
        return ClaudeProvider(
            api_key=settings.anthropic_api_key,
            model=settings.claude_model,
        )

    if provider_name == "gemini":
        return GeminiProvider(
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
        )

    raise LLMConfigurationError(
        f"Unsupported LLM_PROVIDER '{provider_name}'. Supported: {', '.join(SUPPORTED_PROVIDERS)}",
        provider=provider_name,
        user_message=(
            f"Unsupported LLM provider '{provider_name}'. "
            f"Choose one of: {', '.join(SUPPORTED_PROVIDERS)}."
        ),
    )
