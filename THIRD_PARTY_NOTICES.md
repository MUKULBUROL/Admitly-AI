# Third-Party Notices

## Upstream Open-Source Attribution

Admitly AI is adapted from:

- **companion** — https://github.com/apoorvmaurya/companion (declared **MIT License** in upstream `README.md`; base commit `6ac45e3`).

### Inherited from upstream `companion`
- FastAPI + Socket.IO server skeleton (`backend/routes/companions.py`, `backend/routes/rooms.py`, `backend/routes/webrtc.py`, `backend/routes/did.py`, `backend/routes/recordings.py`, `backend/utils/auth.py`, `backend/models/schemas.py`)
- D-ID avatar streaming service (`backend/services/did_service.py`)
- Supabase SQL migrations (`supabase/migrations/`)
- Legacy React frontend pages & components (`frontend/src/pages/Landing.tsx`, `Login.tsx`, `Signup.tsx`, `Companions.tsx`, `VideoCall.tsx`, `frontend/src/components/`, `frontend/src/hooks/`, `frontend/src/stores/`)

### Added or Modified for Admitly AI
- Provider-independent LLM layer with Groq primary integration (`backend/app/ai/providers/`)
- Admitly AI consultant prompts, integrity policy, context selection, session summarization, and 5 workflows (`backend/app/ai/orchestrator/`, `backend/app/ai/services/`)
- Persistent SQLite store with per-student isolation, action plans, essay revisions, tool approval queue, and token usage tracking (`backend/app/db/store.py`)
- Independent avatar and voice provider abstractions (`backend/app/media/`)
- Graceful fallback adapters in `backend/services/ai_service.py`, `memory_service.py`, `supabase_client.py`, and `backend/websocket/signaling.py`
- Admitly AI REST router (`backend/routes/admitly.py`) and updated `backend/main.py` / `backend/config/settings.py`
- Automated mocked test suite (`backend/tests/`)
- Branded Admitly AI demo UI (`frontend/src/pages/AdmitlyDemo.tsx`, `frontend/src/services/admitlyApi.ts`) and safe optional Supabase initialization (`frontend/src/services/supabase.ts`)
- Project documentation (`README.md`, `docs/`, `.env.example`, `LICENSE`)

## Key Added / Direct Dependencies

| Package | Ecosystem | License |
| --- | --- | --- |
| `fastapi` | Python | MIT |
| `uvicorn` | Python | BSD-3-Clause |
| `groq` | Python | Apache-2.0 |
| `pydantic` / `pydantic-settings` | Python | MIT |
| `python-socketio` | Python | MIT |
| `aiohttp` / `httpx` | Python | Apache-2.0 / BSD-3-Clause |
| `pytest` / `pytest-asyncio` | Python | MIT / Apache-2.0 |
| `react` / `react-dom` | JavaScript | MIT |
| `vite` / `tailwindcss` / `zustand` | JavaScript | MIT |
| `lucide-react` | JavaScript | ISC |
| `@supabase/supabase-js` | JavaScript | MIT |

## Optional External Services (User-Supplied Credentials)

- **Groq API** (primary LLM; requires user's own `GROQ_API_KEY`)
- **D-ID API** (optional avatar streaming; requires `DID_API_KEY`)
- **ElevenLabs API** (optional voice synthesis; requires `ELEVENLABS_API_KEY`)
- **Supabase** (optional PostgreSQL/Auth/Storage; requires project URL and keys)

No API keys, tokens, or personal data are distributed with this repository.
