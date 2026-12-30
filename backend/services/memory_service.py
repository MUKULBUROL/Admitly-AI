from __future__ import annotations

from typing import Dict, List, Optional

from app.db.store import AdmitlyStore, get_store


class MemoryService:
    """Preserves repository MemoryService interface backed by persistent AdmitlyStore."""

    def __init__(self, store: Optional[AdmitlyStore] = None):
        self.store = store or get_store()

    async def store_interaction(
        self,
        user_id: str,
        companion_id: str,
        room_id: str,
        user_message: str,
        ai_response: str,
    ) -> bool:
        try:
            session_id = room_id or f"companion_{companion_id}"
            existing = self.store.get_session(user_id, session_id)
            if not existing:
                self.store.create_session(
                    student_id=user_id,
                    title=f"Session {session_id}",
                    workflow_type="consultation",
                    session_id=session_id,
                )
            self.store.add_message(user_id, session_id, "user", user_message)
            self.store.add_message(user_id, session_id, "assistant", ai_response)
            return True
        except Exception:
            return False

    async def get_context(
        self,
        user_id: str,
        companion_id: str,
        limit: int = 10,
    ) -> List[Dict]:
        try:
            sessions = self.store.list_sessions(user_id, limit=5)
            results: List[Dict] = []
            for s in sessions:
                msgs = self.store.get_messages(user_id, s["session_id"], limit=limit)
                for m in msgs:
                    results.append(
                        {
                            "role": m["role"],
                            "content": m["content"],
                            "session_id": s["session_id"],
                            "timestamp": m["created_at"],
                        }
                    )
            return results[-limit:]
        except Exception:
            return []

    async def clear_context(self, user_id: str, companion_id: str) -> bool:
        # Preserved for API compatibility; persistent history is intentionally retained unless deleted explicitly.
        return True

    async def get_summary(
        self,
        user_id: str,
        companion_id: str,
    ) -> Optional[str]:
        sessions = self.store.list_sessions(user_id, limit=3)
        summaries = [s["summary"] for s in sessions if s.get("summary")]
        return "\n".join(summaries) if summaries else None
