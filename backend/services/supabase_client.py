from __future__ import annotations

from typing import Any, Optional
from config.settings import get_settings

_supabase_client: Optional[Any] = None
_initialized: bool = False


def get_supabase_client() -> Optional[Any]:
    """Lazily initialize the optional Supabase client without crashing when unconfigured."""
    global _supabase_client, _initialized
    if _initialized:
        return _supabase_client

    _initialized = True
    settings = get_settings()
    if not settings.has_supabase():
        _supabase_client = None
        return None

    try:
        from supabase import create_client
        _supabase_client = create_client(settings.supabase_url, settings.supabase_service_key)
    except Exception:
        _supabase_client = None
    return _supabase_client
