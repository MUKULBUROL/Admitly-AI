import pytest

from config.settings import Settings
from app.ai.providers.base import LLMConfigurationError, LLMMessage, LLMRequest
from app.ai.providers.claude_provider import ClaudeProvider
from app.ai.providers.factory import create_llm_provider
from app.ai.providers.gemini_provider import GeminiProvider
from app.ai.providers.groq_provider import GroqProvider


def test_default_provider_is_groq_without_gemini_key():
    settings = Settings(llm_provider="groq", groq_api_key="g-key", groq_model="test-m", gemini_api_key="")
    provider = create_llm_provider(settings)
    assert isinstance(provider, GroqProvider)
    assert provider.model == "test-m"


def test_provider_switching_claude_and_gemini_stubs():
    settings = Settings(llm_provider="claude", anthropic_api_key="", gemini_api_key="")
    assert isinstance(create_llm_provider(settings), ClaudeProvider)
    assert isinstance(create_llm_provider(settings, provider_override="gemini"), GeminiProvider)


def test_invalid_provider_raises_without_silent_fallback():
    settings = Settings(llm_provider="unknown_paid_llm")
    with pytest.raises(LLMConfigurationError):
        create_llm_provider(settings)


@pytest.mark.asyncio
async def test_optional_providers_fail_clearly_when_disabled():
    req = LLMRequest(messages=[LLMMessage(role="user", content="Hi")])
    with pytest.raises(LLMConfigurationError):
        await ClaudeProvider().generate(req)
    with pytest.raises(LLMConfigurationError):
        await GeminiProvider().generate(req)
