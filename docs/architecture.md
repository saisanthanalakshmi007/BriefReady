# BriefReady Architecture

## High-Level System Overview

BriefReady uses a stateless, single-page React frontend communicating over JSON/HTTPS with a FastAPI backend. No database or user authentication is used; all session state lives in browser memory only.

```text
User Browser (React + Vite + Tailwind)
   │  POST /api/analyze  { request_text, project_type }
   ▼
FastAPI API Layer (backend/app/main.py)
   │  1. Rate limit + input length validation
   │  2. Preserve exact original_request string
   ▼
Provider Router (backend/app/provider_router.py)
   │  Primary: Gemini Extractor (backend/app/extractor.py -> gemini-3.8-flash)
   │  Optional backup (ENABLE_GROQ_FALLBACK=false by default):
   │     Groq Extractor (backend/app/groq_extractor.py -> openai/gpt-oss-20b)
   │     Triggered ONLY on recoverable Gemini upstream errors (429/502/503/504)
   │     Bounded per-process 429 cooldown + 68s overall backend deadline
   │  Returns candidate items + candidate contradictions ONLY
   ▼
Deterministic Python Verification & Generation Pipeline
   ├── verifier.py       -> Exact/normalized quote matching, [start, end] spans,
   │                        Needs Review quarantine, negation protection
   ├── vague_terms.py    -> Curated vague-expression rules (Confirmed -> Unclear)
   ├── contradictions.py -> Deterministic + quote-verified conflict flags
   ├── checklists.py     -> Project-type checklists (Website, Mobile App, Design)
   └── generator.py      -> Template Brief ("To be confirmed" defaults),
                            Deliverables Checklist, Impact-ranked Questions
   ▼
JSON Response -> Frontend Workspace (Highlights, 3 Columns + Alerts, Editable Brief, Copy, Reply Loop)
```

## Key Technical Decisions

1. **AI Proposes; Backend Verifies ("No Quote, No Confirmed")**:
   - LLMs can hallucinate plausible requirements or soften vague wording.
   - `extractor.py` isolates pasted text inside `<client_request>` delimiters and asks Gemini only for candidate items with verbatim quotes.
   - `verifier.py` checks every quote against the original string, recovers exact `[start, end]` character spans, quarantines unmatched quotes into `Needs Review`, applies negation protection, and downgrades quotes containing curated vague terms from `Confirmed` to `Unclear`.
2. **Template-Driven Brief & Checklist Generation**:
   - The LLM never writes free-text briefs or checklists.
   - `generator.py` populates brief fields strictly from verified `Confirmed` items and sets every unresolved field to `"To be confirmed"`.
3. **Deterministic Checklist Gap Detection & Impact Question Ranking**:
   - Missing items are identified by comparing verified `Confirmed`/`Unclear` items against predefined project-type checklists (`checklists.py`).
   - Questions are sorted strictly by `Scope` (1) → `Time and Cost` (2) → `Style and Polish` (3) with an explanation for each rank.
4. **IPv4-Preferred Transport, Overall Deadline & Per-Process Cooldown**:
   - Live diagnostics on Windows showed broken local IPv6 routes stalling `httpx` inside `google-genai`, and `ThreadPoolExecutor.__exit__(wait=True)` blocking FastAPI past timeouts.
   - `extractor.py` caches the SSL context, binds IPv4 when available, enforces SDK `HttpOptions(timeout=..., retry_options=HttpRetryOptions(attempts=1))` (preventing automatic repeated calls on `429`), uses `thinking_level="low"` on Gemini 3 models, preserves `Retry-After` headers on `429`, and shuts down executor threads with `wait=False`.
   - `provider_router.py` enforces an overall `68s` backend deadline (under the frontend's `75s` timeout) and a bounded `[1s, 120s]` Groq `429` cooldown (`60s` default) stored **in-memory per backend process** (matching BriefReady's stateless, no-database design).
5. **Privacy-First Statelessness**:
   - No database, no `localStorage` persistence of client requests, and no logging of pasted request text on the backend.
