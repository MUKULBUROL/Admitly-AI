# Groq Integration Guide

## Why Groq

Admitly AI uses **Groq API** as the default primary LLM provider (`LLM_PROVIDER=groq`). Gemini is **not** required.

## Setup

1. Create an account at https://console.groq.com and generate an API key.
2. Copy `.env.example` to `backend/.env`.
3. Set `GROQ_API_KEY` (never commit `backend/.env`).
4. Check which models are currently available to your Groq account:
   - Via API: `GET http://localhost:8000/api/admitly/models`
   - Or directly via curl:
     `curl -H "Authorization: Bearer $GROQ_API_KEY" https://api.groq.com/openai/v1/models`
5. Set `GROQ_MODEL` in `backend/.env` to a currently active model supporting chat completions (and tool calling / JSON mode where needed).

## Free-Tier & Rate-Limit Safeguards

- **Token usage tracking**: Stored in `usage_logs` per student (`GET /api/admitly/usage`).
- **Response caching**: Safe workflow calls (`strategy`, `essay`, `research`, `test-prep`) cache identical requests for `LLM_CACHE_TTL_SECONDS` (default 300s).
- **Compact context**: Only student profile metadata, recent session summaries, and bounded recent messages (`LLM_CONTEXT_MAX_CHARS`) are sent per turn.
- **No infinite retries**: `max_retries=0` is passed to the Groq SDK; `GroqProvider` retries only transient timeouts/5xx up to `LLM_MAX_RETRIES` (capped at 3). Rate-limit (`429`) and auth (`401`) errors fail fast with user-friendly messages and preserve the student's message in SQLite.
- **No silent paid fallback**: If Groq is unavailable or out of quota, the backend returns a clear error instead of switching to Claude or Gemini.

## Logging & Security

Logs record only `model`, `latency_ms`, `status`, `tokens`, and error class names — never API keys or student essay/chat text.
