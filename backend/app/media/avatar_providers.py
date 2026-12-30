from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

from config.settings import Settings


class BaseAvatarProvider(ABC):
    """Independent avatar provider abstraction (decoupled from LLM and voice)."""

    provider_name: str = "none"

    @abstractmethod
    def status(self) -> Dict[str, Any]:
        """Return safe readiness status for UI display."""

    @abstractmethod
    async def create_session(self, presenter_id: str, session_id: str) -> Optional[Dict[str, Any]]:
        """Start an avatar stream session if configured."""


class TextOnlyAvatarProvider(BaseAvatarProvider):
    provider_name = "none"

    def status(self) -> Dict[str, Any]:
        return {
            "provider": "none",
            "configured": False,
            "mode": "text_only",
            "message": "Avatar credentials not configured; running in text-only demo mode.",
        }

    async def create_session(self, presenter_id: str, session_id: str) -> Optional[Dict[str, Any]]:
        return None


class DIDAvatarProvider(BaseAvatarProvider):
    """Adapter around the existing repository's D-ID integration."""

    provider_name = "did"

    def __init__(self, api_key: str):
        self.api_key = api_key.strip()

    def status(self) -> Dict[str, Any]:
        return {
            "provider": "did",
            "configured": bool(self.api_key),
            "implementation_status": "existing_repo_integration",
            "mode": "video_avatar" if self.api_key else "text_only",
        }

    async def create_session(self, presenter_id: str, session_id: str) -> Optional[Dict[str, Any]]:
        if not self.api_key:
            return None
        from services.did_service import DIDService
        return await DIDService().create_stream(presenter_id, session_id)


class LemonSliceAvatarProvider(BaseAvatarProvider):
    """Future placeholder for LemonSlice consultant avatar (NOT yet integrated)."""

    provider_name = "lemonslice"

    def __init__(self, api_key: str = ""):
        self.api_key = api_key.strip()

    def status(self) -> Dict[str, Any]:
        return {
            "provider": "lemonslice",
            "configured": False,
            "implementation_status": "planned_not_integrated",
            "mode": "text_only",
            "message": "LemonSlice avatar adapter is prepared for future integration only.",
        }

    async def create_session(self, presenter_id: str, session_id: str) -> Optional[Dict[str, Any]]:
        return None


def create_avatar_provider(settings: Settings) -> BaseAvatarProvider:
    choice = (settings.avatar_provider or "none").strip().lower()
    if choice == "did" or (choice == "none" and settings.did_api_key):
        return DIDAvatarProvider(settings.did_api_key)
    if choice == "lemonslice":
        return LemonSliceAvatarProvider(settings.lemonslice_api_key)
    return TextOnlyAvatarProvider()
