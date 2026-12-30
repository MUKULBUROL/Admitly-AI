from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


class LLMProviderError(Exception):
    """Base error for provider-independent LLM failures."""

    def __init__(
        self,
        message: str,
        *,
        provider: str = "unknown",
        status_code: Optional[int] = None,
        retryable: bool = False,
        user_message: Optional[str] = None,
    ):
        super().__init__(message)
        self.provider = provider
        self.status_code = status_code
        self.retryable = retryable
        self.user_message = user_message or message


class LLMConfigurationError(LLMProviderError):
    """Raised when required provider configuration or credentials are missing."""


class LLMAuthenticationError(LLMProviderError):
    """Raised when provider API credentials are invalid or rejected."""


class LLMRateLimitError(LLMProviderError):
    """Raised when the provider rate limit or quota has been exceeded."""


class LLMTimeoutError(LLMProviderError):
    """Raised when a provider request times out."""


class LLMModelUnavailableError(LLMProviderError):
    """Raised when the configured model is missing, deprecated, or inaccessible."""


@dataclass
class LLMMessage:
    role: str  # "system" | "user" | "assistant" | "tool"
    content: str
    name: Optional[str] = None
    tool_call_id: Optional[str] = None


@dataclass
class LLMToolCall:
    id: str
    name: str
    arguments: Dict[str, Any] = field(default_factory=dict)


@dataclass
class LLMUsage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    available: bool = False


@dataclass
class LLMRequest:
    messages: List[LLMMessage]
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    model: Optional[str] = None
    response_format: Optional[Dict[str, Any]] = None  # e.g. {"type": "json_object"}
    tools: Optional[List[Dict[str, Any]]] = None
    tool_choice: Optional[Any] = None
    timeout_seconds: Optional[float] = None


@dataclass
class LLMResponse:
    content: str
    provider: str
    model: str
    usage: LLMUsage = field(default_factory=LLMUsage)
    tool_calls: List[LLMToolCall] = field(default_factory=list)
    finish_reason: Optional[str] = None
    cached: bool = False
    latency_ms: int = 0


class BaseLLMProvider(ABC):
    """Common interface implemented by all LLM providers."""

    provider_name: str = "base"

    @abstractmethod
    async def generate(self, request: LLMRequest) -> LLMResponse:
        """Generate a completion using this provider."""

    @abstractmethod
    async def list_models(self) -> List[str]:
        """Return model IDs currently available to the configured account."""

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if credentials/configuration are present."""

    def health_info(self) -> Dict[str, Any]:
        return {
            "provider": self.provider_name,
            "configured": self.is_configured(),
        }
