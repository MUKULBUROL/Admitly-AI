# Admitly AI

> AI-powered college admissions consultant demo featuring Groq-powered conversational workflows, persistent student memory, structured guidance, and human-approved agent tools.

Adapted from [apoorvmaurya/companion](https://github.com/apoorvmaurya/companion) (MIT License) with a **Groq-first, provider-independent LLM architecture**. Gemini is **not** required.

---

## Project Overview

**Problem:** Students applying to universities juggle fragmented advice across strategy, essays, research planning, test preparation, and interviews—often without continuity between sessions or safeguards around academic integrity.

**Solution:** Admitly AI demonstrates a unified, backend-mediated AI admissions consultant that:
- Keeps every LLM API call and secret strictly on the FastAPI backend.
- Uses **Groq API** as the primary LLM provider behind a swappable `BaseLLMProvider` interface.
- Persists student profiles, session summaries, decisions, next actions, action plans, and essay feedback with strict per-student isolation.
- Enforces an explicit **essay integrity policy** (coaching, structure, and reflective questions—never writing submit-ready essays).
- Separates conversational reasoning from future autonomous browser/computer-use tools behind a human-approval queue.
- Works cleanly in **text-only demo mode** when avatar or voice credentials are omitted.

---

## Key Features

- **Provider-Independent Groq Architecture** (`backend/app/ai/providers/`) with typed errors, bounded retries for transient failures only, fail-fast on `401`/`429`, and **no silent fallback to paid providers**.
- **Five Admissions Workflows**: Strategy & action plan, Essay coaching, Research guidance, SAT/ACT prep planner, and Mock interviews.
- **Persistent Student Memory** (SQLite local default + optional Supabase preservation) with compact context selection and session summarization.
- **Cost & Rate-Limit Safeguards**: Token usage tracking per student, safe response caching for deterministic workflow inputs, configurable output token caps, and context character budgets.
- **Human-Approved Agent Tool Registry**: Clearly labels `real`, `mocked`, and `planned` tools (e.g., future Claude computer-use/browser agents) with an explicit student approval queue.
- **Independent Media Layers**: Preserves upstream D-ID avatar and ElevenLabs voice integrations when configured; includes a non-integrated `LemonSliceAvatarProvider` placeholder.
- **Branded React Demo UI**: Interactive tabs for Consultant Chat, all 5 workflows, Profile & Memory, and Agent Tools—plus preserved legacy video-call routes.

---

## Architecture Overview

```mermaid
flowchart LR
    UI["React + Vite Frontend"] -->|HTTP / Socket.IO| API["FastAPI Backend"]
    API --> Orch["Admitly AI Orchestrator"]

    subgraph Orchestration["Context, Prompts & Tools"]
        Prompts["Workflow Prompt Builders & Integrity Policy"]
        Ctx["Context Selection & Session Summarizer"]
        Tools["Agent Tool Registry (real / mocked / planned)"]
        Approvals["Human Approval Queue"]
    end

    Orch --> Prompts
    Orch --> Ctx
    Orch --> Tools
    Tools --> Approvals
    Orch --> DB["AdmitlyStore (SQLite, per-student isolation)"]

    Orch --> LLM["LLM Service (Cache + Usage Logging)"]
    LLM --> Factory["Provider Factory"]
    Factory --> Groq["Groq Provider (Primary)"]
    Factory -.-> Claude["Claude Provider (Optional Stub)"]
    Factory -.-> Gemini["Gemini Provider (Optional Stub)"]
    Groq --> GroqAPI["Groq API"]

    API -.-> Avatar["Avatar Interface (D-ID / LemonSlice Planned)"]
    API -.-> Voice["Voice Interface (ElevenLabs / Text-Only)"]
    API -.-> Supa["Optional Supabase (Legacy Routes)"]
```

### Student Interaction Lifecycle

```mermaid
sequenceDiagram
    actor Student
    participant UI as React Frontend
    participant API as FastAPI (/api/admitly)
    participant DB as SQLite Store
    participant Orch as Conversation Orchestrator
    participant Groq as Groq API

    Student->>UI: Send message / run workflow
    UI->>API: POST /chat or /workflows/* (X-Student-Id)
    API->>DB: Load isolated student profile & recent summaries
    DB-->>Orch: Compact context within char budget
    API->>DB: Persist user message (preserved even on 429)
    Orch->>Groq: Request via LLMService + ProviderFactory
    Groq-->>Orch: Completion + token usage metadata
    Orch->>DB: Save assistant reply / action plan & usage log
    API-->>UI: Response + provider/model/usage metadata
    Student->>UI: Click "Summarize → Profile"
    UI->>API: POST /sessions/{id}/summarize
    API->>DB: Store summary, decisions & next actions on profile
```

---

## Tech Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, Zustand, Socket.IO Client, Lucide React |
| **Backend** | Python 3.12, FastAPI, Uvicorn, Python Socket.IO, Pydantic v2 |
| **LLM** | Groq Python SDK (`groq`) primary; optional Claude/Gemini stubs |
| **Persistence** | SQLite (local demo default) + optional Supabase (PostgreSQL/Auth/Storage) |
| **Media (Optional)** | D-ID (existing repo integration), ElevenLabs (existing repo integration), LemonSlice (planned placeholder) |
| **Testing** | `pytest`, `pytest-asyncio`, `httpx`, TypeScript `tsc`, Vite build |

---

## Five Consultant Workflows

| Workflow | Endpoint | Status | Output |
| --- | --- | --- | --- |
| **Admissions Strategy** | `POST /api/admitly/workflows/strategy` | Implemented (Groq) | Positioning, reach/target/likely categories, timeline, saved action plan |
| **Essay Coaching** | `POST /api/admitly/workflows/essay` | Implemented (Groq) | Strengths, weaknesses, structure blueprint, clarity tips, reflective questions (no full essay written) |
| **Research Guidance** | `POST /api/admitly/workflows/research` | Implemented (Groq) | Methodology, public dataset ideas, coding pipeline, visualization concepts |
| **SAT/ACT Prep** | `POST /api/admitly/workflows/test-prep` | Implemented (Groq) | Score gap assessment, topic priorities, weekly schedule, mock test checkpoints |
| **Mock Interview** | `POST /api/admitly/workflows/mock-interview` | Implemented (Groq) | Tailored questions or answer feedback with natural follow-up question |

---

## Persistent Memory & Human-Approved Tools

- Every student account is isolated by `student_id` (in demo mode via `X-Student-Id` selector switching between fictional students `demo-student-aarav` and `demo-student-maya`).
- Rather than sending full historical transcripts on every turn, `ConversationOrchestrator` injects a compact student profile block, recent session summaries, and bounded recent messages (`LLM_CONTEXT_MAX_CHARS`).
- **Tool Registry Status**:
  - `essay_review` — **real** (Groq coaching workflow)
  - `college_lookup` — **mocked** (local demo catalog placeholder; verify live deadlines on official university portals)
  - `browser_research`, `deadline_verification`, `document_reading`, `research_coding`, `figure_generation`, `application_form_preparation` — **planned** (future Claude agent interfaces; consequential actions gated by student approval queue)

---

## Local Installation & Running

### 1. Environment Configuration

```bash
cp .env.example backend/.env
```

Set your Groq credentials in `backend/.env` (never commit `.env`):

```env
LLM_PROVIDER=groq
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=your_supported_groq_model
LLM_TEMPERATURE=0.5
LLM_MAX_TOKENS=2048
```

Check models currently enabled on your Groq account once the backend is running:

```bash
curl http://localhost:8000/api/admitly/models
```

### 2. Backend Startup

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:socket_app --host 0.0.0.0 --port 8000 --reload
```

### 3. Frontend Startup

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Interactive API docs are available at `http://localhost:8000/docs`.

### Demo Notes
- No API key is needed to explore the UI, switch demo student accounts, inspect saved profiles/plans, or test the tool approval queue.
- Live AI chat/workflow generation requires a valid `GROQ_API_KEY` and `GROQ_MODEL` in `backend/.env`.
- Optional avatar (`DID_API_KEY`) and voice (`ELEVENLABS_API_KEY`) credentials default cleanly to text-only mode when unset.

---

## Key API Endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/admitly/health` | Non-secret status for LLM, avatar, voice, and DB |
| `GET` | `/api/admitly/models` | List models available to configured Groq account |
| `GET` / `PUT` | `/api/admitly/profile` | Read or update isolated student profile |
| `GET` / `POST` | `/api/admitly/sessions` | List or create consultation sessions |
| `GET` | `/api/admitly/sessions/{id}` | Retrieve session metadata and messages |
| `POST` | `/api/admitly/sessions/{id}/summarize` | Summarize session and update profile decisions/actions |
| `POST` | `/api/admitly/chat` | Context-aware consultant conversation |
| `POST` | `/api/admitly/workflows/{type}` | Run `strategy`, `essay`, `research`, `test-prep`, or `mock-interview` |
| `GET` | `/api/admitly/tools` | List tool registry (`real`/`mocked`/`planned`) & approval queue |
| `POST` | `/api/admitly/tools/request-approval` | Queue a tool approval request |
| `POST` | `/api/admitly/tools/approvals/{id}/decide` | Approve or reject a queued tool action |
| `GET` | `/api/admitly/usage` | Per-student token usage and request counts |

Legacy upstream routes (`/api/companions`, `/api/video/rooms`, `/api/webrtc`, `/api/did`, `/api/video/recordings`) remain preserved.

---

## Testing

All ordinary automated tests **mock Groq calls** and consume **zero API quota**:

```bash
# Backend unit & API tests
cd backend
source .venv/bin/activate
pytest -v

# Frontend typecheck & production build
cd frontend
npm run typecheck
npm run build
```

Opt-in live Groq integration test (only when explicitly authorized with a real key):

```bash
RUN_GROQ_INTEGRATION=1 pytest -v tests/test_api_endpoints.py -k test_live_groq_integration
```

---

## Security Considerations

- All provider keys live exclusively in backend environment variables and are never sent to the frontend.
- Logs record model ID, latency, status, token counts, and error class names—never API keys or student essay/chat text.
- `.gitignore` excludes `.env*` (except `.env.example`), `.venv`, `node_modules`, build artifacts, private keys, and runtime SQLite databases (`*.db`, `backend/data/`).
- Demo mode uses `X-Student-Id` for local account isolation; **production deployments must enforce Supabase JWT authentication and Row Level Security**.

---

## Known Limitations & Future Improvements

- See [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) and [docs/FEATURE_VERIFICATION.md](docs/FEATURE_VERIFICATION.md).
- **Planned:** verified live admissions deadline lookup, LemonSlice avatar integration, ElevenLabs voice-cloned consultation flow with consent tracking, and Claude-powered browser/computer-use agent execution behind approval gates.

---

## Documentation

- [AI Architecture](docs/AI_ARCHITECTURE.md)
- [Groq Integration Guide](docs/GROQ_INTEGRATION.md)
- [Feature Verification Matrix](docs/FEATURE_VERIFICATION.md)
- [Known Limitations](docs/KNOWN_LIMITATIONS.md)
- [Third-Party Notices](THIRD_PARTY_NOTICES.md)

---

## Open-Source Attribution & License

Adapted from [apoorvmaurya/companion](https://github.com/apoorvmaurya/companion) (declared MIT License in upstream `README.md`). See [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for full attribution of inherited vs. added components.
