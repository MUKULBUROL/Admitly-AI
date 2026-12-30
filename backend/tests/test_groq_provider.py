import asyncio
from types import SimpleNamespace
import pytest

from app.ai.providers.base import (
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMMessage,
    LLMModelUnavailableError,
    LLMRateLimitError,
    LLMRequest,
    LLMTimeoutError,
)
from app.ai.providers.groq_provider import GroqProvider


class _FakeCompletions:
    def __init__(self, handler):
        self._handler = handler
        self.calls = 0

    async def create(self, **kwargs):
        self.calls += 1
        return await self._handler(kwargs, self.calls)


class _FakeModels:
    def __init__(self, ids):
        self._ids = ids

    async def list(self):
        return SimpleNamespace(data=[SimpleNamespace(id=i) for i in self._ids])


class _FakeGroqClient:
    def __init__(self, handler, model_ids=None):
        self.completions = _FakeCompletions(handler)
        self.chat = SimpleNamespace(completions=self.completions)
        self.models = _FakeModels(model_ids or ["llama-test-model", "gpt-oss-test"])


def _ok_completion(text="Hello from mocked Groq", model="configured-model", tokens=42):
    return SimpleNamespace(
        model=model,
        choices=[
            SimpleNamespace(
                finish_reason="stop",
                message=SimpleNamespace(content=text, tool_calls=[]),
            )
        ],
        usage=SimpleNamespace(
            prompt_tokens=20,
            completion_tokens=tokens - 20,
            total_tokens=tokens,
        ),
    )


def test_groq_provider_initialization():
    provider = GroqProvider(api_key="", model="")
    assert provider.is_configured() is False

    configured = GroqProvider(api_key="test-key", model="test-model")
    assert configured.is_configured() is True
    info = configured.health_info()
    assert info["provider"] == "groq"
    assert info["configured"] is True
    assert info["model"] == "test-model"
    # Never expose raw API key in health info
    assert "test-key" not in str(info)


@pytest.mark.asyncio
async def test_groq_missing_model_raises_configuration_error():
    client = _FakeGroqClient(lambda kw, n: _ok_completion())
    provider = GroqProvider(api_key="test-key", model="", client=client)
    with pytest.raises(LLMConfigurationError):
        await provider.generate(LLMRequest(messages=[LLMMessage(role="user", content="Hi")]))


@pytest.mark.asyncio
async def test_groq_api_request_handling_and_usage():
    captured = {}

    async def handler(kwargs, call_num):
        captured.update(kwargs)
        return _ok_completion(text="Great question!", model="my-groq-model", tokens=55)

    client = _FakeGroqClient(handler)
    provider = GroqProvider(
        api_key="test-key",
        model="my-groq-model",
        default_temperature=0.4,
        default_max_tokens=1024,
        client=client,
    )
    resp = await provider.generate(
        LLMRequest(messages=[LLMMessage(role="user", content="Help with my college shortlist")])
    )
    assert resp.content == "Great question!"
    assert resp.provider == "groq"
    assert resp.model == "my-groq-model"
    assert resp.usage.available is True
    assert resp.usage.total_tokens == 55
    assert captured["temperature"] == 0.4
    assert captured["max_tokens"] == 1024


@pytest.mark.asyncio
async def test_groq_invalid_credentials():
    class FakeAuthErr(Exception):
        status_code = 401

    async def handler(kwargs, call_num):
        raise FakeAuthErr("Invalid API key sk-secret-should-not-leak")

    client = _FakeGroqClient(handler)
    provider = GroqProvider(api_key="bad-key", model="test-model", max_retries=2, client=client)
    with pytest.raises(LLMAuthenticationError) as exc_info:
        await provider.generate(LLMRequest(messages=[LLMMessage(role="user", content="Hi")]))
    assert client.completions.calls == 1  # No retry on auth error
    assert "sk-secret" not in str(exc_info.value)


@pytest.mark.asyncio
async def test_groq_rate_limit_no_infinite_retry():
    class FakeRateErr(Exception):
        status_code = 429

    async def handler(kwargs, call_num):
        raise FakeRateErr("Rate limit exceeded")

    client = _FakeGroqClient(handler)
    provider = GroqProvider(api_key="key", model="test-model", max_retries=3, client=client)
    with pytest.raises(LLMRateLimitError):
        await provider.generate(LLMRequest(messages=[LLMMessage(role="user", content="Hi")]))
    assert client.completions.calls == 1  # Rate-limit quota errors do not loop indefinitely


@pytest.mark.asyncio
async def test_groq_timeout_bounded_retry():
    async def handler(kwargs, call_num):
        await asyncio.sleep(0.2)
        return _ok_completion()

    client = _FakeGroqClient(handler)
    provider = GroqProvider(
        api_key="key",
        model="test-model",
        timeout_seconds=0.02,
        max_retries=1,
        client=client,
    )
    with pytest.raises(LLMTimeoutError):
        await provider.generate(LLMRequest(messages=[LLMMessage(role="user", content="Hi")]))
    assert client.completions.calls == 2  # initial + 1 retry


@pytest.mark.asyncio
async def test_groq_model_unavailable_error():
    class FakeNotFound(Exception):
        status_code = 404

    async def handler(kwargs, call_num):
        raise FakeNotFound("model_not_found: old-model")

    client = _FakeGroqClient(handler)
    provider = GroqProvider(api_key="key", model="old-model", client=client)
    with pytest.raises(LLMModelUnavailableError):
        await provider.generate(LLMRequest(messages=[LLMMessage(role="user", content="Hi")]))


@pytest.mark.asyncio
async def test_groq_list_models():
    client = _FakeGroqClient(lambda kw, n: _ok_completion(), model_ids=["z-model", "a-model"])
    provider = GroqProvider(api_key="key", model="a-model", client=client)
    models = await provider.list_models()
    assert models == ["a-model", "z-model"]
