from __future__ import annotations

import json
import os
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


DEFAULT_DEMO_STUDENT_ID = "demo-student-aarav"

DEFAULT_DEMO_PROFILE: Dict[str, Any] = {
    "student_id": DEFAULT_DEMO_STUDENT_ID,
    "full_name": "Aarav Mehta (Fictional Demo Student)",
    "email": "aarav.demo@example.edu",
    "grade_level": "11th Grade (Junior)",
    "gpa": "3.85 / 4.0 UW",
    "curriculum": "IB Diploma (HL Math AA, Physics, Economics)",
    "test_scores": "PSAT 1380 (target SAT 1520+)",
    "academic_interests": ["Computational Biology", "Applied Mathematics", "Health Equity"],
    "extracurriculars": [
        "Lead organizer, high school robotics outreach club",
        "Volunteer data analyst for local community health clinic",
        "Varsity cross-country runner",
    ],
    "preferred_countries": ["United States", "United Kingdom", "Canada"],
    "budget_range": "$35,000 - $50,000/year (seeking merit/need aid)",
    "target_universities": [
        "Johns Hopkins University",
        "University of Michigan",
        "University of Toronto",
        "Imperial College London",
        "UC San Diego",
    ],
    "important_decisions": [
        "Focus primary passion project on low-cost malaria risk mapping using public datasets.",
        "Aim for first SAT attempt in August and backup in October.",
    ],
    "next_actions": [
        "Finalize 6-8 balanced college shortlist (reach / target / likely).",
        "Draft 3 Personal Statement story hooks for next essay session.",
        "Verify current application deadlines on official university admissions portals.",
    ],
}


class AdmitlyStore:
    """Thread-safe persistent SQLite store with strict per-student isolation."""

    def __init__(self, db_path: str = "data/admitly.db"):
        self.db_path = db_path
        self._lock = threading.RLock()
        if db_path != ":memory:":
            parent = os.path.dirname(db_path)
            if parent:
                os.makedirs(parent, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            cur.executescript(
                """
                CREATE TABLE IF NOT EXISTS student_profiles (
                    student_id TEXT PRIMARY KEY,
                    full_name TEXT NOT NULL DEFAULT '',
                    email TEXT NOT NULL DEFAULT '',
                    grade_level TEXT NOT NULL DEFAULT '',
                    gpa TEXT NOT NULL DEFAULT '',
                    curriculum TEXT NOT NULL DEFAULT '',
                    test_scores TEXT NOT NULL DEFAULT '',
                    academic_interests_json TEXT NOT NULL DEFAULT '[]',
                    extracurriculars_json TEXT NOT NULL DEFAULT '[]',
                    preferred_countries_json TEXT NOT NULL DEFAULT '[]',
                    budget_range TEXT NOT NULL DEFAULT '',
                    target_universities_json TEXT NOT NULL DEFAULT '[]',
                    important_decisions_json TEXT NOT NULL DEFAULT '[]',
                    next_actions_json TEXT NOT NULL DEFAULT '[]',
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    student_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    workflow_type TEXT NOT NULL DEFAULT 'consultation',
                    summary TEXT NOT NULL DEFAULT '',
                    decisions_json TEXT NOT NULL DEFAULT '[]',
                    next_actions_json TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (student_id) REFERENCES student_profiles(student_id)
                );

                CREATE INDEX IF NOT EXISTS idx_sessions_student ON sessions(student_id, updated_at DESC);

                CREATE TABLE IF NOT EXISTS messages (
                    message_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    student_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES sessions(session_id)
                );

                CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, created_at ASC);

                CREATE TABLE IF NOT EXISTS action_plans (
                    plan_id TEXT PRIMARY KEY,
                    student_id TEXT NOT NULL,
                    plan_type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    content_markdown TEXT NOT NULL,
                    inputs_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS essay_revisions (
                    revision_id TEXT PRIMARY KEY,
                    student_id TEXT NOT NULL,
                    prompt TEXT NOT NULL,
                    objective TEXT NOT NULL DEFAULT '',
                    student_draft TEXT NOT NULL,
                    ai_feedback TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS tool_approvals (
                    approval_id TEXT PRIMARY KEY,
                    student_id TEXT NOT NULL,
                    tool_name TEXT NOT NULL,
                    parameters_json TEXT NOT NULL DEFAULT '{}',
                    status TEXT NOT NULL DEFAULT 'pending',
                    reason TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    decided_at TEXT
                );

                CREATE TABLE IF NOT EXISTS usage_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id TEXT,
                    provider TEXT NOT NULL,
                    model TEXT NOT NULL,
                    operation TEXT NOT NULL,
                    prompt_tokens INTEGER NOT NULL DEFAULT 0,
                    completion_tokens INTEGER NOT NULL DEFAULT 0,
                    total_tokens INTEGER NOT NULL DEFAULT 0,
                    usage_available INTEGER NOT NULL DEFAULT 0,
                    cached INTEGER NOT NULL DEFAULT 0,
                    latency_ms INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL DEFAULT 'ok',
                    error_type TEXT,
                    created_at TEXT NOT NULL
                );
                """
            )
            self._conn.commit()

    def ensure_demo_profile(self, student_id: str = DEFAULT_DEMO_STUDENT_ID) -> Dict[str, Any]:
        existing = self.get_profile(student_id)
        if existing:
            return existing
        profile = dict(DEFAULT_DEMO_PROFILE)
        profile["student_id"] = student_id
        return self.upsert_profile(student_id, profile)

    def _row_to_profile(self, row: sqlite3.Row) -> Dict[str, Any]:
        return {
            "student_id": row["student_id"],
            "full_name": row["full_name"],
            "email": row["email"],
            "grade_level": row["grade_level"],
            "gpa": row["gpa"],
            "curriculum": row["curriculum"],
            "test_scores": row["test_scores"],
            "academic_interests": json.loads(row["academic_interests_json"] or "[]"),
            "extracurriculars": json.loads(row["extracurriculars_json"] or "[]"),
            "preferred_countries": json.loads(row["preferred_countries_json"] or "[]"),
            "budget_range": row["budget_range"],
            "target_universities": json.loads(row["target_universities_json"] or "[]"),
            "important_decisions": json.loads(row["important_decisions_json"] or "[]"),
            "next_actions": json.loads(row["next_actions_json"] or "[]"),
            "updated_at": row["updated_at"],
        }

    def get_profile(self, student_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM student_profiles WHERE student_id = ?",
                (student_id,),
            ).fetchone()
            return self._row_to_profile(row) if row else None

    def upsert_profile(self, student_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        now = _utc_now()
        current = self.get_profile(student_id) or {}
        merged = {
            "full_name": data.get("full_name", current.get("full_name", "")),
            "email": data.get("email", current.get("email", "")),
            "grade_level": data.get("grade_level", current.get("grade_level", "")),
            "gpa": data.get("gpa", current.get("gpa", "")),
            "curriculum": data.get("curriculum", current.get("curriculum", "")),
            "test_scores": data.get("test_scores", current.get("test_scores", "")),
            "academic_interests": data.get(
                "academic_interests", current.get("academic_interests", [])
            ),
            "extracurriculars": data.get(
                "extracurriculars", current.get("extracurriculars", [])
            ),
            "preferred_countries": data.get(
                "preferred_countries", current.get("preferred_countries", [])
            ),
            "budget_range": data.get("budget_range", current.get("budget_range", "")),
            "target_universities": data.get(
                "target_universities", current.get("target_universities", [])
            ),
            "important_decisions": data.get(
                "important_decisions", current.get("important_decisions", [])
            ),
            "next_actions": data.get("next_actions", current.get("next_actions", [])),
        }
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO student_profiles (
                    student_id, full_name, email, grade_level, gpa, curriculum, test_scores,
                    academic_interests_json, extracurriculars_json, preferred_countries_json,
                    budget_range, target_universities_json, important_decisions_json,
                    next_actions_json, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(student_id) DO UPDATE SET
                    full_name=excluded.full_name,
                    email=excluded.email,
                    grade_level=excluded.grade_level,
                    gpa=excluded.gpa,
                    curriculum=excluded.curriculum,
                    test_scores=excluded.test_scores,
                    academic_interests_json=excluded.academic_interests_json,
                    extracurriculars_json=excluded.extracurriculars_json,
                    preferred_countries_json=excluded.preferred_countries_json,
                    budget_range=excluded.budget_range,
                    target_universities_json=excluded.target_universities_json,
                    important_decisions_json=excluded.important_decisions_json,
                    next_actions_json=excluded.next_actions_json,
                    updated_at=excluded.updated_at
                """,
                (
                    student_id,
                    merged["full_name"],
                    merged["email"],
                    merged["grade_level"],
                    merged["gpa"],
                    merged["curriculum"],
                    merged["test_scores"],
                    json.dumps(merged["academic_interests"]),
                    json.dumps(merged["extracurriculars"]),
                    json.dumps(merged["preferred_countries"]),
                    merged["budget_range"],
                    json.dumps(merged["target_universities"]),
                    json.dumps(merged["important_decisions"]),
                    json.dumps(merged["next_actions"]),
                    now,
                ),
            )
            self._conn.commit()
        result = self.get_profile(student_id)
        assert result is not None
        return result

    def create_session(
        self,
        student_id: str,
        title: str = "Admissions Consultation",
        workflow_type: str = "consultation",
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        sid = session_id or f"sess_{uuid.uuid4().hex[:12]}"
        now = _utc_now()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO sessions (
                    session_id, student_id, title, workflow_type, summary,
                    decisions_json, next_actions_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, '', '[]', '[]', ?, ?)
                """,
                (sid, student_id, title, workflow_type, now, now),
            )
            self._conn.commit()
        return self.get_session(student_id, sid)  # type: ignore[return-value]

    def get_session(self, student_id: str, session_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM sessions WHERE session_id = ? AND student_id = ?",
                (session_id, student_id),
            ).fetchone()
            if not row:
                return None
            return {
                "session_id": row["session_id"],
                "student_id": row["student_id"],
                "title": row["title"],
                "workflow_type": row["workflow_type"],
                "summary": row["summary"],
                "decisions": json.loads(row["decisions_json"] or "[]"),
                "next_actions": json.loads(row["next_actions_json"] or "[]"),
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }

    def list_sessions(self, student_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT * FROM sessions
                WHERE student_id = ?
                ORDER BY updated_at DESC
                LIMIT ?
                """,
                (student_id, limit),
            ).fetchall()
            return [
                {
                    "session_id": r["session_id"],
                    "student_id": r["student_id"],
                    "title": r["title"],
                    "workflow_type": r["workflow_type"],
                    "summary": r["summary"],
                    "decisions": json.loads(r["decisions_json"] or "[]"),
                    "next_actions": json.loads(r["next_actions_json"] or "[]"),
                    "created_at": r["created_at"],
                    "updated_at": r["updated_at"],
                }
                for r in rows
            ]

    def update_session_summary(
        self,
        student_id: str,
        session_id: str,
        *,
        summary: str,
        decisions: Optional[List[str]] = None,
        next_actions: Optional[List[str]] = None,
    ) -> Optional[Dict[str, Any]]:
        now = _utc_now()
        existing = self.get_session(student_id, session_id)
        if not existing:
            return None
        new_decisions = decisions if decisions is not None else existing["decisions"]
        new_actions = next_actions if next_actions is not None else existing["next_actions"]
        with self._lock:
            self._conn.execute(
                """
                UPDATE sessions
                SET summary = ?, decisions_json = ?, next_actions_json = ?, updated_at = ?
                WHERE session_id = ? AND student_id = ?
                """,
                (
                    summary,
                    json.dumps(new_decisions),
                    json.dumps(new_actions),
                    now,
                    session_id,
                    student_id,
                ),
            )
            self._conn.commit()
        return self.get_session(student_id, session_id)

    def add_message(
        self,
        student_id: str,
        session_id: str,
        role: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        msg_id = f"msg_{uuid.uuid4().hex[:12]}"
        now = _utc_now()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO messages (message_id, session_id, student_id, role, content, metadata_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (msg_id, session_id, student_id, role, content, json.dumps(metadata or {}), now),
            )
            self._conn.execute(
                "UPDATE sessions SET updated_at = ? WHERE session_id = ? AND student_id = ?",
                (now, session_id, student_id),
            )
            self._conn.commit()
        return {
            "message_id": msg_id,
            "session_id": session_id,
            "student_id": student_id,
            "role": role,
            "content": content,
            "metadata": metadata or {},
            "created_at": now,
        }

    def get_messages(
        self,
        student_id: str,
        session_id: str,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT * FROM (
                    SELECT * FROM messages
                    WHERE student_id = ? AND session_id = ?
                    ORDER BY created_at DESC
                    LIMIT ?
                ) sub
                ORDER BY created_at ASC
                """,
                (student_id, session_id, limit),
            ).fetchall()
            return [
                {
                    "message_id": r["message_id"],
                    "session_id": r["session_id"],
                    "student_id": r["student_id"],
                    "role": r["role"],
                    "content": r["content"],
                    "metadata": json.loads(r["metadata_json"] or "{}"),
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    def save_action_plan(
        self,
        student_id: str,
        plan_type: str,
        title: str,
        content_markdown: str,
        inputs: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        plan_id = f"plan_{uuid.uuid4().hex[:12]}"
        now = _utc_now()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO action_plans (plan_id, student_id, plan_type, title, content_markdown, inputs_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (plan_id, student_id, plan_type, title, content_markdown, json.dumps(inputs or {}), now),
            )
            self._conn.commit()
        return {
            "plan_id": plan_id,
            "student_id": student_id,
            "plan_type": plan_type,
            "title": title,
            "content_markdown": content_markdown,
            "inputs": inputs or {},
            "created_at": now,
        }

    def list_action_plans(self, student_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT * FROM action_plans
                WHERE student_id = ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (student_id, limit),
            ).fetchall()
            return [
                {
                    "plan_id": r["plan_id"],
                    "student_id": r["student_id"],
                    "plan_type": r["plan_type"],
                    "title": r["title"],
                    "content_markdown": r["content_markdown"],
                    "inputs": json.loads(r["inputs_json"] or "{}"),
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    def save_essay_revision(
        self,
        student_id: str,
        prompt: str,
        objective: str,
        student_draft: str,
        ai_feedback: str,
    ) -> Dict[str, Any]:
        rev_id = f"rev_{uuid.uuid4().hex[:12]}"
        now = _utc_now()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO essay_revisions (revision_id, student_id, prompt, objective, student_draft, ai_feedback, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (rev_id, student_id, prompt, objective, student_draft, ai_feedback, now),
            )
            self._conn.commit()
        return {
            "revision_id": rev_id,
            "student_id": student_id,
            "prompt": prompt,
            "objective": objective,
            "student_draft": student_draft,
            "ai_feedback": ai_feedback,
            "created_at": now,
        }

    def list_essay_revisions(self, student_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT * FROM essay_revisions
                WHERE student_id = ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (student_id, limit),
            ).fetchall()
            return [
                {
                    "revision_id": r["revision_id"],
                    "student_id": r["student_id"],
                    "prompt": r["prompt"],
                    "objective": r["objective"],
                    "student_draft": r["student_draft"],
                    "ai_feedback": r["ai_feedback"],
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    def create_tool_approval(
        self,
        student_id: str,
        tool_name: str,
        parameters: Dict[str, Any],
        reason: str,
    ) -> Dict[str, Any]:
        aid = f"apr_{uuid.uuid4().hex[:12]}"
        now = _utc_now()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO tool_approvals (approval_id, student_id, tool_name, parameters_json, status, reason, created_at)
                VALUES (?, ?, ?, ?, 'pending', ?, ?)
                """,
                (aid, student_id, tool_name, json.dumps(parameters), reason, now),
            )
            self._conn.commit()
        return {
            "approval_id": aid,
            "student_id": student_id,
            "tool_name": tool_name,
            "parameters": parameters,
            "status": "pending",
            "reason": reason,
            "created_at": now,
            "decided_at": None,
        }

    def decide_tool_approval(
        self,
        student_id: str,
        approval_id: str,
        approved: bool,
    ) -> Optional[Dict[str, Any]]:
        now = _utc_now()
        status = "approved" if approved else "rejected"
        with self._lock:
            cur = self._conn.execute(
                """
                UPDATE tool_approvals
                SET status = ?, decided_at = ?
                WHERE approval_id = ? AND student_id = ?
                """,
                (status, now, approval_id, student_id),
            )
            self._conn.commit()
            if cur.rowcount == 0:
                return None
            row = self._conn.execute(
                "SELECT * FROM tool_approvals WHERE approval_id = ? AND student_id = ?",
                (approval_id, student_id),
            ).fetchone()
            return {
                "approval_id": row["approval_id"],
                "student_id": row["student_id"],
                "tool_name": row["tool_name"],
                "parameters": json.loads(row["parameters_json"] or "{}"),
                "status": row["status"],
                "reason": row["reason"],
                "created_at": row["created_at"],
                "decided_at": row["decided_at"],
            }

    def list_tool_approvals(self, student_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM tool_approvals WHERE student_id = ? ORDER BY created_at DESC LIMIT 20",
                (student_id,),
            ).fetchall()
            return [
                {
                    "approval_id": r["approval_id"],
                    "student_id": r["student_id"],
                    "tool_name": r["tool_name"],
                    "parameters": json.loads(r["parameters_json"] or "{}"),
                    "status": r["status"],
                    "reason": r["reason"],
                    "created_at": r["created_at"],
                    "decided_at": r["decided_at"],
                }
                for r in rows
            ]

    def log_usage(
        self,
        *,
        student_id: Optional[str],
        provider: str,
        model: str,
        operation: str,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        total_tokens: int = 0,
        usage_available: bool = False,
        cached: bool = False,
        latency_ms: int = 0,
        status: str = "ok",
        error_type: Optional[str] = None,
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO usage_logs (
                    student_id, provider, model, operation,
                    prompt_tokens, completion_tokens, total_tokens,
                    usage_available, cached, latency_ms, status, error_type, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    student_id,
                    provider,
                    model,
                    operation,
                    prompt_tokens,
                    completion_tokens,
                    total_tokens,
                    1 if usage_available else 0,
                    1 if cached else 0,
                    latency_ms,
                    status,
                    error_type,
                    _utc_now(),
                ),
            )
            self._conn.commit()

    def get_usage_summary(self, student_id: Optional[str] = None) -> Dict[str, Any]:
        with self._lock:
            if student_id:
                row = self._conn.execute(
                    """
                    SELECT
                        COUNT(*) AS requests,
                        SUM(CASE WHEN cached = 1 THEN 1 ELSE 0 END) AS cached_requests,
                        SUM(CASE WHEN status != 'ok' THEN 1 ELSE 0 END) AS error_requests,
                        COALESCE(SUM(prompt_tokens), 0) AS prompt_tokens,
                        COALESCE(SUM(completion_tokens), 0) AS completion_tokens,
                        COALESCE(SUM(total_tokens), 0) AS total_tokens
                    FROM usage_logs WHERE student_id = ?
                    """,
                    (student_id,),
                ).fetchone()
            else:
                row = self._conn.execute(
                    """
                    SELECT
                        COUNT(*) AS requests,
                        SUM(CASE WHEN cached = 1 THEN 1 ELSE 0 END) AS cached_requests,
                        SUM(CASE WHEN status != 'ok' THEN 1 ELSE 0 END) AS error_requests,
                        COALESCE(SUM(prompt_tokens), 0) AS prompt_tokens,
                        COALESCE(SUM(completion_tokens), 0) AS completion_tokens,
                        COALESCE(SUM(total_tokens), 0) AS total_tokens
                    FROM usage_logs
                    """
                ).fetchone()
            return {
                "requests": row["requests"] or 0,
                "cached_requests": row["cached_requests"] or 0,
                "error_requests": row["error_requests"] or 0,
                "prompt_tokens": row["prompt_tokens"] or 0,
                "completion_tokens": row["completion_tokens"] or 0,
                "total_tokens": row["total_tokens"] or 0,
            }

    def close(self) -> None:
        with self._lock:
            self._conn.close()


_default_store: Optional[AdmitlyStore] = None


def get_store(db_path: Optional[str] = None) -> AdmitlyStore:
    global _default_store
    if _default_store is None:
        if db_path is None:
            from config.settings import get_settings
            db_path = get_settings().sqlite_db_path
        _default_store = AdmitlyStore(db_path=db_path)
    return _default_store
