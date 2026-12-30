# Admitly AI — Architecture Overview

## Core Principle

Admitly AI separates three independent layers so each provider can be swapped without rewriting business logic:

1. **LLM Provider Layer** (`backend/app/ai/providers/`)
   - Common interface: `BaseLLMProvider` (`base.py`)
   - Primary implemented provider: `GroqProvider` (`groq_provider.py`) using the official `groq` Python SDK
   - Optional future stubs: `ClaudeProvider`, `GeminiProvider`
   - Provider selector: `create_llm_provider()` (`factory.py`) — never silently falls back to a paid provider
2. **Orchestrator & Memory Layer** (`backend/app/ai/orchestrator/`, `backend/app/db/store.py`)
   - Dedicated system prompt & academic integrity rules (`prompts.py`)
   - Compact student context retrieval and session summarization (`conversation.py`)
   - Persistent SQLite store (`store.py`) with strict `student_id` isolation (plus optional Supabase client preservation)
3. **Media Layer** (`backend/app/media/`)
   - Independent avatar abstraction (`avatar_providers.py`): `TextOnlyAvatarProvider`, `DIDAvatarProvider`, and `LemonSliceAvatarProvider` (placeholder only, **not yet integrated**)
   - Independent voice abstraction (`voice_providers.py`): `TextOnlyVoiceProvider`, `ElevenLabsVoiceProvider`

## Agent Tool Separation

`backend/app/ai/orchestrator/tool_registry.py` keeps the conversational brain separate from future Claude-powered computer-use/browser automation agents. Each tool explicitly declares:

- `execution_target`: `groq_local` vs `claude_agent_future`
- `implementation_status`: `real` | `mocked` | `planned`
- `requires_approval`: `true` for consequential actions

Every consequential action requires explicit student approval stored in `tool_approvals`.

## Data Flow

```text
Frontend (React/Vite) --HTTP/WS--> FastAPI Backend
                                      ├── /api/admitly/chat -> ConversationOrchestrator -> LLMService -> GroqProvider -> Groq API
                                      ├── /api/admitly/workflows/* -> Strategy / Essay / Research / Test Prep / Interview
                                      ├── /api/admitly/tools/* -> ToolRegistry + Approval Queue
                                      └── AdmitlyStore (SQLite, per-student isolation) + Optional Supabase
```

All API keys remain strictly server-side.
