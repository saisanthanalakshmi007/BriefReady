# Implementation Details

## Backend (`backend/app/`)

| File | Responsibility |
|---|---|
| `config.py` | Loads settings via `pydantic-settings`, resolving `backend/.env` with `pathlib.Path(__file__).resolve().parent.parent / ".env"` regardless of terminal CWD. |
| `schemas.py` | Defines Pydantic models for API requests/responses, Gemini JSON schema (`CandidateExtractionResponse`), verified requirements, spans, contradictions, brief fields, deliverables, and questions. |
| `vague_terms.py` | Curated dictionary of 29 vague expressions (`as soon as possible`, `asap`, `modern`, `simple`, `user-friendly`, `quickly`, `affordable`, `professional`, etc.) matched via longest-first word-boundary regexes. |
| `verifier.py` | Implements two-stage quote matching (exact/case-insensitive substring, then whitespace & smart-quote normalization mapped back to original indices), `Needs Review` quarantine, negation lookback/lookahead protection, and vague-term downgrade. |
| `checklists.py` | Defines project-type decision checklists for `website`, `mobile_app`, and `design_project` and computes uncovered `Missing` items. |
| `contradictions.py` | Detects page-count mismatches, single-page vs. separate-page conflicts, and inclusion-vs.-exclusion conflicts; verifies AI-proposed contradictions against exact quotes; prevents conflicting items from staying `Confirmed`. |
| `generator.py` | Builds `BriefField` objects (`"To be confirmed"` fallback), positive-only `ChecklistDeliverable` items, and impact-ranked `ClientQuestion` items. |
| `extractor.py` | Integrates `google-genai` (`gemini-3.8-flash`) with strict JSON schema, cached SSL context + IPv4 transport, `HttpOptions` timeout/retry cap (`attempts=1`), `thinking_level="low"`, non-blocking executor cleanup, distinct `ExtractorConfigError`/`ExtractorAuthError`, and sanitized `APIError` handling. |
| `groq_extractor.py` | Experimental Groq backup extractor (`openai/gpt-oss-20b`, `strict: True` JSON Schema, `reasoning_effort="low"`, `max_retries=0`, checklist-key sanitization, `429 Retry-After` parsing, distinct `ExtractorAuthError`). |
| `provider_router.py` | Routes initial analysis and Client Reply Loop through Gemini primary first; triggers Groq backup only when `ENABLE_GROQ_FALLBACK=true` and Gemini fails with a recoverable upstream status (`429`/`502`/`503`/`504`), enforcing the `68s` overall backend deadline and a bounded per-backend-process Groq `429` cooldown. |
| `pipeline.py` | Orchestrates Stages 1–8 (`run_analysis_pipeline`) and merges non-overlapping inline highlight spans (`Contradiction` > `Unclear` > `Confirmed`). |
| `reply_processor.py` | Implements stateless Client Reply Loop (`run_reply_pipeline`), verifying new quotes strictly against `client_reply`, resolving matching `Unclear`/`Missing`/contradiction items, and keeping unanswered items open. |
| `main.py` | FastAPI app with CORS, in-memory per-IP rate limiting, text length validation, `GET /health`, `POST /api/analyze`, and `POST /api/reply`. |

## Frontend (`frontend/src/`)

| File | Responsibility |
|---|---|
| `api.js` | Fetch wrapper with 75-second `AbortController` timeout, FastAPI string & array `detail` error parsing, and `/api/analyze` + `/api/reply` helpers. |
| `data/samples.js` | Fictional sample requests (including Scenarios 1–6) and Project Type metadata. |
| `utils/clipboard.js` | Clipboard helper using `navigator.clipboard.writeText` with automatic `document.execCommand("copy")` fallback. |
| `components/Header.jsx` | BriefReady header + `Clear Session` action. |
| `components/RequestForm.jsx` | Privacy/external-AI notice, accessible Project-Type radio group, sample loader buttons, character counter, validation, loading & slow-wake-up hint, and non-fabrication error banner. |
| `components/HighlightedOriginal.jsx` | Preserved verbatim request with non-overlapping `<mark>` highlights and text legend. |
| `components/AlertsSection.jsx` | Renders **Contradiction Flags** (both quotes) and **Needs Review** quarantined items. |
| `components/ClassificationBoard.jsx` | 3-column **Confirmed**, **Unclear**, **Missing** view with text status badges and quotes. |
| `components/BriefAndChecklist.jsx` | Editable brief fields, tickable/editable deliverables checklist, and **Copy Brief & Checklist** button. |
| `components/ClientQuestions.jsx` | Priority-badged questions with reasons, editable textareas, and **Copy Client Questions** button. |
| `components/ClientReplyLoop.jsx` | Client reply input, sample reply loader, update summary banner, and error handling. |
| `components/Footer.jsx` | Displays `BriefReady` session notice and `Created by Sai Santhana Lakshmi S`. |
