from functools import lru_cache
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Primary LLM configuration (Groq default; no Gemini key required)
    llm_provider: str = "groq"
    groq_api_key: str = ""
    groq_model: str = ""
    llm_temperature: float = 0.5
    llm_max_tokens: int = 2048
    llm_timeout_seconds: float = 30.0
    llm_max_retries: int = 2
    llm_context_max_chars: int = 12000
    llm_cache_ttl_seconds: int = 300

    # Optional future LLM providers (never auto-switched silently)
    anthropic_api_key: str = ""
    claude_model: str = ""
    gemini_api_key: str = ""
    gemini_model: str = ""

    # Persistence: local SQLite default + optional Supabase
    sqlite_db_path: str = "data/admitly.db"
    supabase_url: str = ""
    supabase_service_key: str = ""
    supabase_jwt_secret: str = ""

    # Optional avatar & voice providers (independent of LLM)
    avatar_provider: str = "none"  # none | did | lemonslice
    did_api_key: str = ""
    lemonslice_api_key: str = ""
    voice_provider: str = "none"  # none | elevenlabs
    elevenlabs_api_key: str = ""

    # Optional infrastructure
    redis_url: str = "redis://localhost:6379"
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""

    # Auth / demo settings
    demo_mode: bool = True
    require_auth: bool = False

    # Server URLs
    frontend_url: str = "http://localhost:5173"
    backend_url: str = "http://localhost:8000"
    port: int = 8000

    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=False,
        extra="ignore",
    )

    def has_supabase(self) -> bool:
        return bool(self.supabase_url and self.supabase_service_key)

    def has_groq(self) -> bool:
        return bool(self.groq_api_key)

    def has_did(self) -> bool:
        return bool(self.did_api_key)

    def has_elevenlabs(self) -> bool:
        return bool(self.elevenlabs_api_key)

    def safe_status(self) -> dict:
        """Return non-secret configuration status for health/debug endpoints."""
        return {
            "llm_provider": self.llm_provider,
            "groq_configured": self.has_groq(),
            "groq_model": self.groq_model or None,
            "llm_temperature": self.llm_temperature,
            "llm_max_tokens": self.llm_max_tokens,
            "avatar_provider": self.avatar_provider,
            "did_configured": self.has_did(),
            "lemonslice_configured": bool(self.lemonslice_api_key),
            "voice_provider": self.voice_provider,
            "elevenlabs_configured": self.has_elevenlabs(),
            "supabase_configured": self.has_supabase(),
            "demo_mode": self.demo_mode,
        }


@lru_cache()
def get_settings() -> Settings:
    return Settings()


def reset_settings_cache() -> None:
    get_settings.cache_clear()
