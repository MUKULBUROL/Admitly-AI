from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from app.ai.orchestrator.prompts import (
    ADMITLY_SYSTEM_PROMPT,
    build_essay_guidance_prompt,
    build_mock_interview_prompt,
    build_research_guidance_prompt,
    build_session_summary_prompt,
    build_strategy_prompt,
    build_student_context_block,
    build_test_prep_prompt,
)
from app.ai.orchestrator.tool_registry import ToolRegistry
from app.ai.providers.base import LLMMessage, LLMProviderError, LLMRequest
from app.ai.services.llm_service import LLMService
from app.db.store import AdmitlyStore


class ConversationOrchestrator:
    """Coordinates student context selection, summarization, and admissions workflows."""

    def __init__(
        self,
        *,
        llm_service: LLMService,
        store: AdmitlyStore,
        tool_registry: Optional[ToolRegistry] = None,
        context_max_chars: int = 12000,
    ):
        self.llm_service = llm_service
        self.store = store
        self.tool_registry = tool_registry or ToolRegistry()
        self.context_max_chars = context_max_chars

    def _build_messages(
        self,
        *,
        student_id: str,
        user_prompt: str,
        session_id: Optional[str] = None,
        history_limit: int = 8,
    ) -> List[LLMMessage]:
        profile = self.store.get_profile(student_id)
        recent_sessions = self.store.list_sessions(student_id, limit=4)
        summaries = [
            s for s in recent_sessions if s["session_id"] != session_id and s.get("summary")
        ]
        context_block = build_student_context_block(profile, summaries)

        system_text = ADMITLY_SYSTEM_PROMPT
        if context_block:
            system_text = f"{ADMITLY_SYSTEM_PROMPT}\n\n{context_block}"

        messages: List[LLMMessage] = [LLMMessage(role="system", content=system_text)]

        if session_id:
            recent_msgs = self.store.get_messages(student_id, session_id, limit=history_limit)
            char_budget = max(2000, self.context_max_chars - len(system_text) - len(user_prompt))
            selected: List[LLMMessage] = []
            used = 0
            for m in reversed(recent_msgs):
                content = m["content"]
                if used + len(content) > char_budget and selected:
                    break
                selected.append(LLMMessage(role=m["role"], content=content))
                used += len(content)
            messages.extend(reversed(selected))

        messages.append(LLMMessage(role="user", content=user_prompt))
        return messages

    async def chat(
        self,
        *,
        student_id: str,
        message: str,
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        if not session_id:
            session = self.store.create_session(
                student_id=student_id,
                title=message[:50] or "Admissions Consultation",
                workflow_type="consultation",
            )
            session_id = session["session_id"]
        else:
            existing = self.store.get_session(student_id, session_id)
            if not existing:
                session = self.store.create_session(
                    student_id=student_id,
                    title="Admissions Consultation",
                    workflow_type="consultation",
                    session_id=session_id,
                )
                session_id = session["session_id"]

        messages = self._build_messages(
            student_id=student_id,
            user_prompt=message,
            session_id=session_id,
        )

        # Persist user message before calling the LLM so state is preserved even on quota error.
        self.store.add_message(student_id, session_id, "user", message)

        response = await self.llm_service.complete(
            LLMRequest(messages=messages),
            operation="chat",
            student_id=student_id,
            use_cache=False,
        )

        assistant_msg = self.store.add_message(
            student_id,
            session_id,
            "assistant",
            response.content,
            metadata={
                "provider": response.provider,
                "model": response.model,
                "total_tokens": response.usage.total_tokens,
                "latency_ms": response.latency_ms,
            },
        )

        return {
            "session_id": session_id,
            "reply": response.content,
            "message": assistant_msg,
            "provider": response.provider,
            "model": response.model,
            "usage": {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens,
                "available": response.usage.available,
            },
            "latency_ms": response.latency_ms,
        }

    async def summarize_session(
        self,
        *,
        student_id: str,
        session_id: str,
    ) -> Dict[str, Any]:
        msgs = self.store.get_messages(student_id, session_id, limit=30)
        if not msgs:
            return {
                "session_id": session_id,
                "summary": "No messages recorded in this session yet.",
                "decisions": [],
                "next_actions": [],
            }

        transcript = "\n".join(f"{m['role'].upper()}: {m['content']}" for m in msgs)
        prompt = build_session_summary_prompt(transcript[:8000])
        response = await self.llm_service.complete(
            LLMRequest(
                messages=[
                    LLMMessage(role="system", content=ADMITLY_SYSTEM_PROMPT),
                    LLMMessage(role="user", content=prompt),
                ],
                response_format={"type": "json_object"},
                temperature=0.2,
            ),
            operation="summarize_session",
            student_id=student_id,
        )

        summary_text = response.content.strip()
        decisions: List[str] = []
        next_actions: List[str] = []
        try:
            parsed = json.loads(summary_text)
            summary_text = str(parsed.get("summary", summary_text))
            decisions = [str(d) for d in parsed.get("decisions", []) if d]
            next_actions = [str(a) for a in parsed.get("next_actions", []) if a]
        except json.JSONDecodeError:
            pass

        updated = self.store.update_session_summary(
            student_id,
            session_id,
            summary=summary_text,
            decisions=decisions,
            next_actions=next_actions,
        )

        # Merge newly extracted decisions/actions into persistent student profile
        profile = self.store.get_profile(student_id)
        if profile and (decisions or next_actions):
            merged_decisions = list(dict.fromkeys([*profile.get("important_decisions", []), *decisions]))[-15:]
            merged_actions = list(dict.fromkeys([*profile.get("next_actions", []), *next_actions]))[-15:]
            self.store.upsert_profile(
                student_id,
                {
                    "important_decisions": merged_decisions,
                    "next_actions": merged_actions,
                },
            )

        return {
            "session_id": session_id,
            "summary": summary_text,
            "decisions": decisions,
            "next_actions": next_actions,
            "session": updated,
            "provider": response.provider,
            "model": response.model,
        }

    async def run_strategy_workflow(self, *, student_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        prompt = build_strategy_prompt(data)
        messages = self._build_messages(student_id=student_id, user_prompt=prompt)
        response = await self.llm_service.complete(
            LLMRequest(messages=messages),
            operation="workflow_strategy",
            student_id=student_id,
            use_cache=True,
        )
        plan = self.store.save_action_plan(
            student_id=student_id,
            plan_type="admissions_strategy",
            title="Admissions Strategy & Action Plan",
            content_markdown=response.content,
            inputs=data,
        )
        return {
            "workflow": "admissions_strategy",
            "output": response.content,
            "saved_plan": plan,
            "provider": response.provider,
            "model": response.model,
            "cached": response.cached,
            "usage": {
                "total_tokens": response.usage.total_tokens,
                "available": response.usage.available,
            },
            "data_note": "Verify current university deadlines, tuition, and admission requirements on official portals.",
        }

    async def run_essay_workflow(self, *, student_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        prompt = build_essay_guidance_prompt(data)
        messages = self._build_messages(student_id=student_id, user_prompt=prompt)
        response = await self.llm_service.complete(
            LLMRequest(messages=messages),
            operation="workflow_essay",
            student_id=student_id,
            use_cache=True,
        )
        revision = self.store.save_essay_revision(
            student_id=student_id,
            prompt=data.get("essay_prompt", ""),
            objective=data.get("objective", ""),
            student_draft=data.get("essay_draft", ""),
            ai_feedback=response.content,
        )
        return {
            "workflow": "essay_guidance",
            "output": response.content,
            "saved_revision": revision,
            "provider": response.provider,
            "model": response.model,
            "cached": response.cached,
            "integrity_policy": "Coaching feedback only — AI never writes a submit-ready admissions essay.",
        }

    async def run_research_workflow(self, *, student_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        prompt = build_research_guidance_prompt(data)
        messages = self._build_messages(student_id=student_id, user_prompt=prompt)
        response = await self.llm_service.complete(
            LLMRequest(messages=messages),
            operation="workflow_research",
            student_id=student_id,
            use_cache=True,
        )
        plan = self.store.save_action_plan(
            student_id=student_id,
            plan_type="research_guidance",
            title=f"Research Plan: {data.get('topic', 'Project')[:40]}",
            content_markdown=response.content,
            inputs=data,
        )
        return {
            "workflow": "research_guidance",
            "output": response.content,
            "saved_plan": plan,
            "provider": response.provider,
            "model": response.model,
            "cached": response.cached,
        }

    async def run_test_prep_workflow(self, *, student_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        prompt = build_test_prep_prompt(data)
        messages = self._build_messages(student_id=student_id, user_prompt=prompt)
        response = await self.llm_service.complete(
            LLMRequest(messages=messages),
            operation="workflow_test_prep",
            student_id=student_id,
            use_cache=True,
        )
        plan = self.store.save_action_plan(
            student_id=student_id,
            plan_type="test_prep",
            title=f"{data.get('exam_type', 'SAT')} Study Plan",
            content_markdown=response.content,
            inputs=data,
        )
        return {
            "workflow": "test_prep",
            "output": response.content,
            "saved_plan": plan,
            "provider": response.provider,
            "model": response.model,
            "cached": response.cached,
        }

    async def run_mock_interview_workflow(self, *, student_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        prompt = build_mock_interview_prompt(data)
        messages = self._build_messages(student_id=student_id, user_prompt=prompt)
        response = await self.llm_service.complete(
            LLMRequest(messages=messages),
            operation="workflow_mock_interview",
            student_id=student_id,
            use_cache=False,
        )
        return {
            "workflow": "mock_interview",
            "mode": data.get("mode", "feedback"),
            "output": response.content,
            "provider": response.provider,
            "model": response.model,
        }
