# Testing Evidence & Verification Log

All test results recorded here were actually executed and observed on the final codebase.

---

## 1. Automated Backend Suite (`pytest`)

- **Command**: `.\backend\.venv\Scripts\python.exe -m pytest backend\tests -v`
- **Result**: **42 passed, 0 failed** (with 1 Starlette `TestClient`/`httpx` deprecation warning).
- **Coverage**:
  - **Config & Environment Resolution** (`tests/test_config.py`):
    - `backend/.env` absolute path resolution regardless of working directory.
    - Default `llm_timeout_seconds == 60` and SDK `HttpOptions(timeout=60000, retry_options=HttpRetryOptions(attempts=1))`.
  - **Demo Mode & Failure Safety** (`tests/test_demo_mode_and_failures.py`):
    - Validates `frontend/src/data/demoSamples.json` against `AnalyzeResponse` across all 3 sample types (`website`, `mobile_app`, `design_project`) and verifies exact quote character spans.
    - Verifies both-provider failure hides API keys and raw upstream provider details while never fabricating brief fields.
    - Verifies invalid input (`400`), Gemini-only success, missing/invalid key isolation (`503`/`502`, zero Groq calls), and Gemini `503` + Groq `429` (`Retry-After` preserved).
  - **Experimental Groq Extractor** (`tests/test_groq_extractor.py`):
    - Checklist-key sanitization rejecting invented and cross-project keys.
    - `reasoning_effort="low"`, `strict: True` JSON schema, and `max_retries=0`.
    - Missing key (`503`), mocked `429` (`Retry-After` / ms delay parsing, single attempt, key redacted), mocked `500` (`502`), and mocked `APITimeoutError` (`504`).
  - **Provider Router & Fallback Safety** (`tests/test_provider_router.py`):
    - Default `enable_groq_fallback=False` and `overall_request_deadline_seconds=68` (< frontend `75s`).
    - Non-recoverable errors (`ExtractorConfigError`, `ExtractorAuthError`, app-level `429` rate limit, `KeyError`) never trigger Groq fallback.
    - Recoverable Gemini `503`/`429`/`504` with `enable_groq_fallback=True` routes both `/api/analyze` and `/api/reply` through Groq + full Python verifier (`Needs Review` quarantines unverified quotes).
    - Bounded per-process Groq `429` cooldown (`60s` default, capped `[1, 120]`), overall backend deadline enforcement, and log privacy check (no keys or full user requests logged).
  - **Quote Verification, Vague Terms & Checklists** (`tests/test_verifier_and_vague.py`):
    - Exact quote verification + `[start, end]` character span offsets.
    - Quarantine of unverified/hallucinated quotes to `Needs Review`.
    - Vague-term downgrade (`Confirmed` → `Unclear` for `"modern"`, `"as soon as possible"`).
    - Smart-quote and whitespace normalization recovering exact source indices.
    - Negation protection preventing excluded features from entering deliverables.
    - Project-Type Checklists (`Website`, `Mobile App`, `Design Project`) producing distinct missing decisions.
  - **End-to-End Scenarios 1–6 & HTTP API** (`tests/test_pipeline_and_improvements.py`):
    - Tests 1–6 deterministic pipeline behavior (with controlled fake extractors for offline repeatability).
    - `GET /health` (`200 OK`), input length validation (`400`), missing `GEMINI_API_KEY` (`503` without fabricating output).
    - `"one page"` vs. `"separate menu page"` contradiction blocking `Confirmed` and producing non-overlapping highlights.
  - **Reliability & Edge Cases** (`tests/test_reliability_edge_cases.py`):
    - Empty/whitespace (`400`), >8,000 chars (`400`), >10,000 chars (`422`).
    - Non-conflicting repeated count (`"five-page"` + `"5 pages"`) does not trigger false contradiction.
    - Multiple exclusions in one sentence (`"Do not include login, blog, or user registration."`).
    - Contradiction resolved via Client Reply Loop.
    - Unverified AI requirements blocked from `Confirmed`, Brief, and Deliverables Checklist.
    - Malformed JSON (`502`), generic SDK exceptions (`502`), Gemini `503 UNAVAILABLE` (`503` without exposing API key), and non-blocking `504` timeout (<2s exit on 1s timeout).
    - HTTP `429` handling: temporary rate limit vs. exhausted quota vs. ambiguous `429`, `Retry-After` header propagation, single-attempt (`call_count == 1`, zero automatic retries), and secret-key privacy.

---

## 2. Frontend Production Build

- **Command**: `npm --prefix frontend run build`
- **Result**: **Passed** (`vite build` succeeded cleanly, producing `dist/index.html`, CSS, and JS bundles).

---

## 3. Browser UI & Responsive Testing (Headless Google Chrome)

1. **Interactive UI & Responsive Check (`1280x900` desktop & `390x844` mobile)**:
   - Verified `BriefReady` title and `Created by Sai Santhana Lakshmi S` footer, with zero hackathon/team/college text in the public DOM.
   - Verified client-side validation on empty submit (`"Please paste at least 5 characters..."`).
   - Verified live `503` non-fabrication error banner against FastAPI when `GEMINI_API_KEY` was absent.
   - Verified full rendered workflow (using controlled browser `fetch` interception for `200` payloads): inline `<mark>` highlights (`2` marks), `Contradiction Flags`, `Needs Review`, `Confirmed` / `Unclear` / `Missing` columns, editable brief field updates, both **Copy Brief & Checklist** and **Copy Client Questions** buttons (uncovering and fixing a clipboard fallback bug), **Client Reply Loop**, **Clear Session**, and `0px` horizontal overflow on `390x844` mobile.
2. **Live End-to-End Browser + Gemini API Check**:
   - **Sample tested**: `"Build a modern website for my bakery as soon as possible."` (`Website` project type) via Vite preview + FastAPI + live `gemini-3.8-flash` (`LLM_TIMEOUT_SECONDS=60`).
   - **Result**: **Passed (`LIVE_BROWSER_GEMINI_OK=True`, `ELAPSED=45.28s`, `MARKS=3`)** — confirmed the real Gemini-extracted brief, highlights, checklist, and questions rendered cleanly in Chrome.
3. **Demo Mode & Failure Recovery Check (Headless Google Chrome)**:
   - Verified both-provider `503` failure displays the error banner without silently entering Demo Mode or showing sample results for the user's request.
   - Verified explicit click on `Open Demo Mode (Sample Data)` displays `"DEMO MODE – SAMPLE DATA"`, preserves the user's pasted text separately in Section 1, switches across **Bakery Website**, **Mobile Application**, and **Design Project**, supports brief editing and both Copy buttons, blocks live Client Reply Loop submission in Demo Mode, and exits Demo Mode cleanly on `Retry Live Analysis` (`DEMO_MODE_BROWSER_E2E_OK=True`).
