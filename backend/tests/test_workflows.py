import json
import pytest

from config.settings import Settings
from app.ai.orchestrator.conversation import ConversationOrchestrator
from app.ai.providers.base import BaseLLMProvider, LLMRequest, LLMResponse, LLMUsage
from app.ai.services.llm_service import LLMService


class _MockProvider(BaseLLMProvider):
    provider_name = "groq"
    model = "mock-groq-model"

    def __init__(self, reply_text="Mocked consultant reply"):
        self.reply_text = reply_text
        self.calls = 0
        self.last_request = None

    def is_configured(self):
        return True

    async def list_models(self):
        return [self.model]

    async def generate(self, request: LLMRequest) -> LLMResponse:
        self.calls += 1
        self.last_request = request
        return LLMResponse(
            content=self.reply_text,
            provider="groq",
            model=self.model,
            usage=LLMUsage(prompt_tokens=15, completion_tokens=25, total_tokens=40, available=True),
            latency_ms=12,
        )


@pytest.mark.asyncio
async def test_chat_context_injection_and_persistence(temp_store):
    temp_store.ensure_demo_profile("demo-1")
    mock = _MockProvider("Focus on your clinic data project as your narrative anchor.")
    settings = Settings(llm_provider="groq", groq_api_key="k", groq_model="mock-groq-model")
    service = LLMService(provider=mock, store=temp_store, settings=settings)
    orch = ConversationOrchestrator(llm_service=service, store=temp_store)

    res = await orch.chat(student_id="demo-1", message="How should I position my profile?")
    assert res["provider"] == "groq"
    assert "clinic data project" in res["reply"]
    # Verify student context was injected into system prompt
    system_msg = mock.last_request.messages[0].content
    assert "Aarav Mehta" in system_msg
    assert "Johns Hopkins" in system_msg
    # Verify usage logged
    assert temp_store.get_usage_summary("demo-1")["total_tokens"] == 40


@pytest.mark.asyncio
async def test_summarize_session_updates_profile(temp_store):
    temp_store.ensure_demo_profile("demo-1")
    summary_payload = json.dumps(
        {
            "summary": "Student selected computational biology focus and balanced 3 reach schools.",
            "decisions": ["Prioritize public health research poster by October."],
            "next_actions": ["Draft Common App story outline."],
        }
    )
    mock = _MockProvider(summary_payload)
    settings = Settings(llm_provider="groq", groq_api_key="k", groq_model="mock-groq-model")
    service = LLMService(provider=mock, store=temp_store, settings=settings)
    orch = ConversationOrchestrator(llm_service=service, store=temp_store)

    sess = temp_store.create_session("demo-1", title="Strategy Call")
    temp_store.add_message("demo-1", sess["session_id"], "user", "Let's focus on public health.")
    temp_store.add_message("demo-1", sess["session_id"], "assistant", "Great choice.")

    out = await orch.summarize_session(student_id="demo-1", session_id=sess["session_id"])
    assert "computational biology" in out["summary"]
    profile = temp_store.get_profile("demo-1")
    assert "Prioritize public health research poster by October." in profile["important_decisions"]
    assert "Draft Common App story outline." in profile["next_actions"]


@pytest.mark.asyncio
async def test_all_workflows_and_caching(temp_store):
    mock = _MockProvider("Structured workflow output.")
    settings = Settings(llm_provider="groq", groq_api_key="k", groq_model="mock-groq-model", llm_cache_ttl_seconds=300)
    service = LLMService(provider=mock, store=temp_store, settings=settings)
    orch = ConversationOrchestrator(llm_service=service, store=temp_store)

    strat1 = await orch.run_strategy_workflow(
        student_id="demo-2",
        data={
            "academic_profile": "3.8 GPA",
            "interests": "CS",
            "preferred_countries": "US",
            "budget": "$40k",
            "target_universities": "UIUC",
        },
    )
    strat2 = await orch.run_strategy_workflow(
        student_id="demo-2",
        data={
            "academic_profile": "3.8 GPA",
            "interests": "CS",
            "preferred_countries": "US",
            "budget": "$40k",
            "target_universities": "UIUC",
        },
    )
    assert strat1["cached"] is False
    assert strat2["cached"] is True
    assert mock.calls == 1

    essay = await orch.run_essay_workflow(
        student_id="demo-2",
        data={"essay_prompt": "Prompt", "essay_draft": "My draft", "objective": "Clarity"},
    )
    assert essay["workflow"] == "essay_guidance"
    assert len(temp_store.list_essay_revisions("demo-2")) == 1

    research = await orch.run_research_workflow(
        student_id="demo-2",
        data={"topic": "NLP", "research_question": "Bias?", "skill_level": "Beginner"},
    )
    assert research["workflow"] == "research_guidance"

    prep = await orch.run_test_prep_workflow(
        student_id="demo-2",
        data={"exam_type": "SAT", "current_level": "1300", "target_score": "1480", "available_study_time": "6h/wk"},
    )
    assert prep["workflow"] == "test_prep"

    interview = await orch.run_mock_interview_workflow(
        student_id="demo-2",
        data={"mode": "feedback", "target_school": "MIT", "question": "Why CS?", "student_answer": "I enjoy systems."},
    )
    assert interview["workflow"] == "mock_interview"
