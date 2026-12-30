from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Header, HTTPException, Query
from pydantic import BaseModel, Field

from config.settings import get_settings
from app.ai.orchestrator.conversation import ConversationOrchestrator
from app.ai.orchestrator.tool_registry import ToolRegistry
from app.ai.providers.base import LLMProviderError
from app.ai.services.llm_service import LLMService
from app.db.store import DEFAULT_DEMO_STUDENT_ID, get_store
from app.media.avatar_providers import create_avatar_provider
from app.media.voice_providers import create_voice_provider

router = APIRouter(prefix="/api/admitly", tags=["Admitly AI"])


def _get_orchestrator() -> ConversationOrchestrator:
    settings = get_settings()
    store = get_store(settings.sqlite_db_path)
    llm_service = LLMService(store=store, settings=settings)
    return ConversationOrchestrator(
        llm_service=llm_service,
        store=store,
        context_max_chars=settings.llm_context_max_chars,
    )


def _resolve_student_id(x_student_id: Optional[str]) -> str:
    """Resolve authenticated/demo student ID for strict record isolation."""
    student_id = (x_student_id or "").strip()
    if student_id:
        return student_id
    return DEFAULT_DEMO_STUDENT_ID


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    grade_level: Optional[str] = None
    gpa: Optional[str] = None
    curriculum: Optional[str] = None
    test_scores: Optional[str] = None
    academic_interests: Optional[List[str]] = None
    extracurriculars: Optional[List[str]] = None
    preferred_countries: Optional[List[str]] = None
    budget_range: Optional[str] = None
    target_universities: Optional[List[str]] = None
    important_decisions: Optional[List[str]] = None
    next_actions: Optional[List[str]] = None


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=6000)
    session_id: Optional[str] = None


class CreateSessionRequest(BaseModel):
    title: str = "Admissions Consultation"
    workflow_type: str = "consultation"


class StrategyWorkflowRequest(BaseModel):
    academic_profile: str
    interests: str
    preferred_countries: str
    budget: str
    target_universities: str


class EssayWorkflowRequest(BaseModel):
    essay_prompt: str
    essay_draft: str = Field(..., min_length=1)
    objective: str = ""


class ResearchWorkflowRequest(BaseModel):
    topic: str
    research_question: str
    skill_level: str = "Intermediate"


class TestPrepWorkflowRequest(BaseModel):
    exam_type: str = "SAT"
    current_level: str
    target_score: str
    available_study_time: str


class MockInterviewWorkflowRequest(BaseModel):
    mode: str = "feedback"  # "generate_questions" | "feedback"
    target_school: str = "Selective Research University"
    interests: str = ""
    background: str = ""
    question: str = ""
    student_answer: str = ""


class ToolApprovalRequest(BaseModel):
    tool_name: str
    parameters: Dict[str, Any] = Field(default_factory=dict)
    reason: str = ""


class ToolDecisionRequest(BaseModel):
    approved: bool


def _raise_for_llm_error(exc: LLMProviderError) -> None:
    status = exc.status_code or 503
    if status not in {400, 401, 403, 404, 429, 500, 502, 503, 504}:
        status = 503
    raise HTTPException(
        status_code=status,
        detail={
            "error_type": type(exc).__name__,
            "provider": exc.provider,
            "message": exc.user_message,
        },
    )


@router.get("/health")
async def admitly_health():
    settings = get_settings()
    store = get_store(settings.sqlite_db_path)
    store.ensure_demo_profile()
    avatar = create_avatar_provider(settings)
    voice = create_voice_provider(settings)
    return {
        "status": "healthy",
        "app": "Admitly AI",
        "llm": settings.safe_status(),
        "avatar": avatar.status(),
        "voice": voice.status(),
        "database": "supabase+sqlite" if settings.has_supabase() else "sqlite_local",
    }


@router.get("/models")
async def list_supported_models():
    orch = _get_orchestrator()
    try:
        models = await orch.llm_service.list_models()
        return {
            "provider": orch.llm_service.provider.provider_name,
            "configured_model": orch.llm_service.settings.groq_model or None,
            "available_models": models,
        }
    except LLMProviderError as exc:
        _raise_for_llm_error(exc)


@router.get("/profile")
async def get_profile(x_student_id: Optional[str] = Header(default=None)):
    student_id = _resolve_student_id(x_student_id)
    store = get_store()
    if student_id == DEFAULT_DEMO_STUDENT_ID:
        return store.ensure_demo_profile(student_id)
    profile = store.get_profile(student_id)
    if not profile:
        profile = store.upsert_profile(student_id, {"full_name": student_id})
    return profile


@router.put("/profile")
async def update_profile(
    payload: ProfileUpdateRequest,
    x_student_id: Optional[str] = Header(default=None),
):
    student_id = _resolve_student_id(x_student_id)
    store = get_store()
    data = {k: v for k, v in payload.model_dump().items() if v is not None}
    return store.upsert_profile(student_id, data)


@router.get("/sessions")
async def list_sessions(
    limit: int = Query(default=20, ge=1, le=50),
    x_student_id: Optional[str] = Header(default=None),
):
    student_id = _resolve_student_id(x_student_id)
    store = get_store()
    return {"sessions": store.list_sessions(student_id, limit=limit)}


@router.post("/sessions")
async def create_session(
    payload: CreateSessionRequest,
    x_student_id: Optional[str] = Header(default=None),
):
    student_id = _resolve_student_id(x_student_id)
    store = get_store()
    store.ensure_demo_profile(student_id) if student_id == DEFAULT_DEMO_STUDENT_ID else None
    return store.create_session(student_id, title=payload.title, workflow_type=payload.workflow_type)


@router.get("/sessions/{session_id}")
async def get_session_detail(
    session_id: str,
    x_student_id: Optional[str] = Header(default=None),
):
    student_id = _resolve_student_id(x_student_id)
    store = get_store()
    session = store.get_session(student_id, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    messages = store.get_messages(student_id, session_id, limit=50)
    return {"session": session, "messages": messages}


@router.post("/sessions/{session_id}/summarize")
async def summarize_session(
    session_id: str,
    x_student_id: Optional[str] = Header(default=None),
):
    student_id = _resolve_student_id(x_student_id)
    orch = _get_orchestrator()
    if not orch.store.get_session(student_id, session_id):
        raise HTTPException(status_code=404, detail="Session not found")
    try:
        return await orch.summarize_session(student_id=student_id, session_id=session_id)
    except LLMProviderError as exc:
        _raise_for_llm_error(exc)


@router.post("/chat")
async def consultant_chat(
    payload: ChatRequest,
    x_student_id: Optional[str] = Header(default=None),
):
    student_id = _resolve_student_id(x_student_id)
    orch = _get_orchestrator()
    if student_id == DEFAULT_DEMO_STUDENT_ID:
        orch.store.ensure_demo_profile(student_id)
    try:
        return await orch.chat(
            student_id=student_id,
            message=payload.message,
            session_id=payload.session_id,
        )
    except LLMProviderError as exc:
        _raise_for_llm_error(exc)


@router.get("/plans")
async def list_action_plans(x_student_id: Optional[str] = Header(default=None)):
    student_id = _resolve_student_id(x_student_id)
    return {"plans": get_store().list_action_plans(student_id)}


@router.get("/essays")
async def list_essay_revisions(x_student_id: Optional[str] = Header(default=None)):
    student_id = _resolve_student_id(x_student_id)
    return {"revisions": get_store().list_essay_revisions(student_id)}


@router.post("/workflows/strategy")
async def workflow_strategy(
    payload: StrategyWorkflowRequest,
    x_student_id: Optional[str] = Header(default=None),
):
    student_id = _resolve_student_id(x_student_id)
    orch = _get_orchestrator()
    try:
        return await orch.run_strategy_workflow(student_id=student_id, data=payload.model_dump())
    except LLMProviderError as exc:
        _raise_for_llm_error(exc)


@router.post("/workflows/essay")
async def workflow_essay(
    payload: EssayWorkflowRequest,
    x_student_id: Optional[str] = Header(default=None),
):
    student_id = _resolve_student_id(x_student_id)
    orch = _get_orchestrator()
    try:
        return await orch.run_essay_workflow(student_id=student_id, data=payload.model_dump())
    except LLMProviderError as exc:
        _raise_for_llm_error(exc)


@router.post("/workflows/research")
async def workflow_research(
    payload: ResearchWorkflowRequest,
    x_student_id: Optional[str] = Header(default=None),
):
    student_id = _resolve_student_id(x_student_id)
    orch = _get_orchestrator()
    try:
        return await orch.run_research_workflow(student_id=student_id, data=payload.model_dump())
    except LLMProviderError as exc:
        _raise_for_llm_error(exc)


@router.post("/workflows/test-prep")
async def workflow_test_prep(
    payload: TestPrepWorkflowRequest,
    x_student_id: Optional[str] = Header(default=None),
):
    student_id = _resolve_student_id(x_student_id)
    orch = _get_orchestrator()
    try:
        return await orch.run_test_prep_workflow(student_id=student_id, data=payload.model_dump())
    except LLMProviderError as exc:
        _raise_for_llm_error(exc)


@router.post("/workflows/mock-interview")
async def workflow_mock_interview(
    payload: MockInterviewWorkflowRequest,
    x_student_id: Optional[str] = Header(default=None),
):
    student_id = _resolve_student_id(x_student_id)
    orch = _get_orchestrator()
    try:
        return await orch.run_mock_interview_workflow(student_id=student_id, data=payload.model_dump())
    except LLMProviderError as exc:
        _raise_for_llm_error(exc)


@router.get("/tools")
async def list_tools(x_student_id: Optional[str] = Header(default=None)):
    student_id = _resolve_student_id(x_student_id)
    registry = ToolRegistry()
    return {
        "tools": registry.list_public(),
        "approvals": get_store().list_tool_approvals(student_id),
    }


@router.post("/tools/request-approval")
async def request_tool_approval(
    payload: ToolApprovalRequest,
    x_student_id: Optional[str] = Header(default=None),
):
    student_id = _resolve_student_id(x_student_id)
    registry = ToolRegistry()
    tool = registry.get(payload.tool_name)
    if not tool:
        raise HTTPException(status_code=404, detail=f"Unknown tool: {payload.tool_name}")
    approval = get_store().create_tool_approval(
        student_id=student_id,
        tool_name=payload.tool_name,
        parameters=payload.parameters,
        reason=payload.reason or f"Requested execution of {payload.tool_name}",
    )
    return {
        "approval": approval,
        "message": "Explicit student approval is required before any consequential external action.",
    }


@router.post("/tools/approvals/{approval_id}/decide")
async def decide_tool_approval(
    approval_id: str,
    payload: ToolDecisionRequest,
    x_student_id: Optional[str] = Header(default=None),
):
    student_id = _resolve_student_id(x_student_id)
    result = get_store().decide_tool_approval(student_id, approval_id, payload.approved)
    if not result:
        raise HTTPException(status_code=404, detail="Approval request not found")
    return {"approval": result}


@router.get("/usage")
async def get_usage(x_student_id: Optional[str] = Header(default=None)):
    student_id = _resolve_student_id(x_student_id)
    return {
        "student_id": student_id,
        "usage": get_store().get_usage_summary(student_id),
    }
