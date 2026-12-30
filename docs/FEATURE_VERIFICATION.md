# Feature Verification Matrix

| Feature | Status | Verification Method | Notes |
| --- | --- | --- | --- |
| Provider abstraction (`BaseLLMProvider`, `factory.py`) | Implemented | Automated pytest | No silent paid fallback |
| Groq primary provider (`GroqProvider`) | Implemented | Mocked pytest suite | Live call requires `GROQ_API_KEY` + `GROQ_MODEL` |
| Auth / timeout / rate-limit / model error handling | Implemented | Mocked pytest suite | Verified bounded retries & safe error messages |
| Optional Claude / Gemini stubs | Implemented | Automated pytest | Disabled unless explicitly configured |
| Persistent SQLite student profiles & sessions | Implemented | Automated pytest | Strict `student_id` isolation tested |
| Context retrieval & session summarization | Implemented | Mocked pytest suite | Updates profile `important_decisions` & `next_actions` |
| Admissions Strategy / Essay / Research / SAT-ACT / Interview workflows | Implemented | Mocked pytest suite | Essay policy enforced in prompt |
| Agent Tool Registry & Approval Queue | Implemented | Automated pytest | Clearly labels `real` / `mocked` / `planned` |
| D-ID avatar integration | Preserved from repo | Code audit | Requires `DID_API_KEY` for live streaming |
| ElevenLabs voice integration | Preserved from repo | Code audit | Requires `ELEVENLABS_API_KEY` for live TTS |
| LemonSlice avatar integration | Planned placeholder | Code audit | **Not integrated or tested** |
| Live Groq API integration test | Opt-in only | `RUN_GROQ_INTEGRATION=1 pytest` | Skipped when `GROQ_API_KEY` is unset |
