from __future__ import annotations

import logging
from typing import Optional

from config.settings import get_settings
from app.ai.orchestrator.conversation import ConversationOrchestrator
from app.ai.providers.base import LLMProviderError
from app.ai.services.llm_service import LLMService
from app.db.store import get_store
from app.media.voice_providers import create_voice_provider
from services.memory_service import MemoryService

logger = logging.getLogger("admitly.ai_service")


class AIService:
    """Drop-in replacement for legacy Gemini AIService, now backed by Groq provider abstraction."""

    def __init__(self):
        self.settings = get_settings()
        self.store = get_store(self.settings.sqlite_db_path)
        self.llm_service = LLMService(store=self.store, settings=self.settings)
        self.orchestrator = ConversationOrchestrator(
            llm_service=self.llm_service,
            store=self.store,
            context_max_chars=self.settings.llm_context_max_chars,
        )
        self.memory_service = MemoryService(store=self.store)
        self.voice_provider = create_voice_provider(self.settings)

    async def generate_response(
        self,
        user_message: str,
        companion: dict,
        room_id: str,
        user_id: Optional[str] = None,
    ) -> str:
        student_id = user_id or f"room_{room_id}"
        try:
            result = await self.orchestrator.chat(
                student_id=student_id,
                message=user_message,
                session_id=room_id,
            )
            return result["reply"]
        except LLMProviderError as exc:
            logger.warning("ai_service_provider_error error=%s", type(exc).__name__)
            return exc.user_message
        except Exception as exc:
            logger.warning("ai_service_unexpected_error error=%s", type(exc).__name__)
            return (
                "I'm having trouble generating a response right now. "
                "Your conversation has been saved—please try again shortly."
            )

    async def generate_voice(self, text: str, voice_id: str) -> bytes:
        return await self.voice_provider.synthesize(text, voice_id)
