from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict

from config.settings import Settings


class BaseVoiceProvider(ABC):
    """Independent voice/TTS provider abstraction (decoupled from LLM and avatar)."""

    provider_name: str = "none"

    @abstractmethod
    def status(self) -> Dict[str, Any]:
        """Return safe readiness status for UI display."""

    @abstractmethod
    async def synthesize(self, text: str, voice_id: str) -> bytes:
        """Synthesize text to audio bytes, or return empty bytes if unavailable."""


class TextOnlyVoiceProvider(BaseVoiceProvider):
    provider_name = "none"

    def status(self) -> Dict[str, Any]:
        return {
            "provider": "none",
            "configured": False,
            "mode": "text_only",
            "message": "Voice credentials not configured; responses are text-only.",
        }

    async def synthesize(self, text: str, voice_id: str) -> bytes:
        return b""


class ElevenLabsVoiceProvider(BaseVoiceProvider):
    """Preserves repository's ElevenLabs TTS integration when ELEVENLABS_API_KEY is set."""

    provider_name = "elevenlabs"

    def __init__(self, api_key: str):
        self.api_key = api_key.strip()

    def status(self) -> Dict[str, Any]:
        return {
            "provider": "elevenlabs",
            "configured": bool(self.api_key),
            "implementation_status": "existing_repo_integration",
            "mode": "voice" if self.api_key else "text_only",
        }

    async def synthesize(self, text: str, voice_id: str) -> bytes:
        if not self.api_key:
            return b""
        try:
            from elevenlabs import generate
            return generate(text=text, voice=voice_id, api_key=self.api_key)
        except Exception:
            return b""


def create_voice_provider(settings: Settings) -> BaseVoiceProvider:
    choice = (settings.voice_provider or "none").strip().lower()
    if choice == "elevenlabs" or (choice == "none" and settings.elevenlabs_api_key):
        return ElevenLabsVoiceProvider(settings.elevenlabs_api_key)
    return TextOnlyVoiceProvider()
