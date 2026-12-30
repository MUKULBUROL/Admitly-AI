# Known Limitations

1. **Live Groq API key not bundled**: Live LLM responses require setting `GROQ_API_KEY` and `GROQ_MODEL` in `backend/.env`.
2. **Groq free-tier limits**: Rate limits and daily token quotas vary by account/model. The app preserves conversation state and shows clear messages on `429` errors.
3. **Optional avatar & voice credentials**: Without `DID_API_KEY` and `ELEVENLABS_API_KEY`, the demo runs in text-only mode.
4. **LemonSlice not integrated**: `LemonSliceAvatarProvider` is a placeholder adapter prepared for future integration.
5. **External admissions verification**: The demo does not scrape live university portals. Always verify current deadlines, tuition, and acceptance requirements on official university admissions websites.
6. **Future Claude agents**: `browser_research`, `deadline_verification`, `document_reading`, `research_coding`, `figure_generation`, and `application_form_preparation` are interfaces marked `planned` and are not executed autonomously.
7. **Demo auth mode**: By default (`DEMO_MODE=true`), the frontend uses a student account selector (`X-Student-Id`) to demonstrate record isolation without requiring a Supabase project. Production deployments must enable Supabase JWT auth and Row Level Security.
