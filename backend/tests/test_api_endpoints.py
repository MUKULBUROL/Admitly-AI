import os
import pytest
from fastapi.testclient import TestClient

from main import app


def test_health_and_tools_endpoints():
    client = TestClient(app)
    res = client.get("/api/admitly/health")
    assert res.status_code == 200
    body = res.json()
    assert body["app"] == "Admitly AI"
    assert body["llm"]["llm_provider"] == "groq"
    assert "groq_api_key" not in str(body).lower()

    tools_res = client.get("/api/admitly/tools")
    assert tools_res.status_code == 200
    tool_names = [t["name"] for t in tools_res.json()["tools"]]
    assert "browser_research" in tool_names
    assert "college_lookup" in tool_names
    assert "application_form_preparation" in tool_names


def test_profile_endpoint_isolation():
    client = TestClient(app)
    r1 = client.get("/api/admitly/profile", headers={"X-Student-Id": "test-iso-1"})
    r2 = client.get("/api/admitly/profile", headers={"X-Student-Id": "test-iso-2"})
    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.json()["student_id"] == "test-iso-1"
    assert r2.json()["student_id"] == "test-iso-2"


@pytest.mark.skipif(
    os.environ.get("RUN_GROQ_INTEGRATION") != "1",
    reason="Opt-in live Groq API test; set RUN_GROQ_INTEGRATION=1 with GROQ_API_KEY and GROQ_MODEL.",
)
@pytest.mark.asyncio
async def test_live_groq_integration():
    from config.settings import get_settings
    from app.ai.providers.base import LLMMessage, LLMRequest
    from app.ai.providers.factory import create_llm_provider

    settings = get_settings()
    provider = create_llm_provider(settings)
    models = await provider.list_models()
    assert len(models) > 0
    resp = await provider.generate(
        LLMRequest(
            messages=[LLMMessage(role="user", content="Reply with the single word: ready")],
            max_tokens=16,
        )
    )
    assert resp.content.strip()
