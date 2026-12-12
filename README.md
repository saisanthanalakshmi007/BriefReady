# BriefReady

**Clear on what was said. Honest about what was not.**

BriefReady turns one vague client project request into a structured, editable project brief, deliverables checklist, and prioritised list of client questions—without presenting guesses or unverified AI claims as facts.

---

## Core Capabilities Implemented

1. **Original Request Preservation**: Displays the pasted client message verbatim with non-overlapping inline highlights (`Confirmed quote`, `Unclear / vague`, `Contradiction`).
2. **Structured Requirement Extraction (`google-genai`)**: Proposes candidate deliverables, features, constraints, dates, budgets, responsibilities, and context from the pasted text treated strictly as untrusted data.
3. **Three-Way Classification + `Needs Review` Quarantine**:
   - **Confirmed**: Supported by a backend-verified exact substring quote and free of flagged vague terms or unresolved contradictions.
   - **Unclear**: Supported by a verified quote containing subjective/vague wording (e.g., `modern`, `simple`, `quickly`, `as soon as possible`, `ASAP`, `affordable`, `professional`) or flagged by a contradiction.
   - **Missing**: Derived deterministically by comparing verified items against a predefined decision checklist.
   - **Needs Review**: Quarantine area for any AI-proposed item whose quote could not be verified verbatim in the source text (strictly excluded from Confirmed outputs).
4. **Negation Protection**: Detects exclusion phrasing (`no`, `not`, `without`, `not required`, `avoid`, `do not include`, etc.) so excluded features (such as `"No online payment is required."`) are recorded as exclusions/constraints and never added to the deliverables checklist.
5. **Editable Project Brief & Deliverables Checklist**: Generated strictly from verified `Confirmed` items; unresolved fields explicitly default to `"To be confirmed"`.
6. **Prioritised Client Questions**: Ranked deterministically by impact (**1. Scope** → **2. Time and Cost** → **3. Style and Polish**), displaying the reason behind each priority and offering separate **Copy Brief & Checklist** and **Copy Client Questions** buttons.
7. **Client Reply Loop (v1)**: Accepts a pasted client reply, verifies new quotes strictly against the reply, updates answered items with `[From client reply]` evidence, and keeps unanswered questions open.
8. **Contradiction Flags (v1)**: Detects conflicting statements (such as `"three-page website"` vs. `"five separate pages"` or `"one page"` vs. `"separate menu page"`), shows both quotes, and blocks conflicting items from `Confirmed`.
9. **Project-Type Checklists (v1)**: Tailored decision checklists for **Website**, **Mobile App**, and **Design Project**.
10. **Failure-Safe Design**: Returns explicit HTTP errors (`400`/`429`/`502`/`503`/`504`) when input is invalid or Gemini fails—never fabricating a brief.

---

## Technology Stack, APIs, Models & Libraries

- **Frontend**: React 19, Vite 6, Tailwind CSS v4, `lucide-react`
- **Backend**: Python 3.13, FastAPI, Pydantic v2, `pydantic-settings`, Uvicorn, `httpx`
- **AI Model & SDK**: Google Gemini API via the official `google-genai` Python SDK (`gemini-3.8-flash` default, JSON Schema structured output with `thinking_level="low"` and `HttpRetryOptions(attempts=1)` so failed/rate-limited requests never auto-retry and burn quota); optional opt-in Groq backup (`openai/gpt-oss-20b` via `groq` SDK, disabled by default with `ENABLE_GROQ_FALLBACK=false`)
- **Testing**: `pytest`, FastAPI `TestClient`, headless Google Chrome CDP verification
- **Hosting Targets**: Vercel (frontend) & Render (backend)
- **Data Persistence**: None — browser memory only, no database, no login, no permanent request storage

See [docs/architecture.md](docs/architecture.md) and [docs/ai-disclosure.md](docs/ai-disclosure.md) for complete details.

---

## Local Setup & Installation

### Prerequisites
- Python 3.11+ (verified on Python 3.13.3)
- Node.js 20+ and npm (verified on Node v24.16.0 / npm 11.13.0)
- A Google Gemini API key

### 1. Backend Setup
```powershell
python -m venv backend\.venv
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
copy backend\.env.example backend\.env
```
Edit `backend\.env` and set your server-side `GEMINI_API_KEY` (never commit `backend\.env`).

Run the backend from the repository root:
```powershell
.\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --port 8000
```

### 2. Frontend Setup
```powershell
npm --prefix frontend install
npm --prefix frontend run dev
```
Open `http://localhost:5173` in your browser.

---

## Environment Variables

### Backend (`backend/.env`)
| Variable | Default | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | *(required)* | Server-side Gemini API key (never exposed to browser) |
| `GEMINI_MODEL` | `gemini-3.8-flash` | Gemini model ID supporting structured JSON schema outputs |
| `ALLOWED_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated allowed CORS origins |
| `MAX_REQUEST_CHARS` | `8000` | Maximum allowed characters per pasted request or reply |
| `MIN_REQUEST_CHARS` | `5` | Minimum required characters |
| `LLM_TIMEOUT_SECONDS` | `60` | Per-provider extraction timeout in seconds |
| `OVERALL_REQUEST_DEADLINE_SECONDS` | `68` | Total backend deadline across primary + optional backup (fits under frontend 75s timeout) |
| `ENABLE_GROQ_FALLBACK` | `false` | Opt-in switch to allow Groq backup on recoverable Gemini errors (`429`/`502`/`503`/`504`) |
| `GROQ_API_KEY` | *(optional)* | Server-side Groq API key (used only when `ENABLE_GROQ_FALLBACK=true`) |
| `GROQ_MODEL` | `openai/gpt-oss-20b` | Experimental backup model on Groq |
| `GROQ_REASONING_EFFORT` | `low` | Reasoning effort sent to Groq (`low`/`medium`/`high`) |
| `RATE_LIMIT_PER_MINUTE` | `30` | In-memory per-IP requests/minute limit |

### Frontend (`frontend/.env`)
| Variable | Default | Purpose |
|---|---|---|
| `VITE_API_BASE_URL` | *(empty in dev)* | Backend base URL for production (e.g. Render URL); empty uses Vite `/api` proxy |

---

## Testing Instructions

Run automated backend tests:
```powershell
.\backend\.venv\Scripts\python.exe -m pytest backend\tests -v
```

Build the production frontend:
```powershell
npm --prefix frontend run build
```

See [docs/testing.md](docs/testing.md) and [docs/evaluation.md](docs/evaluation.md) for actual test results and live Gemini evaluation records.

---

## Known Limitations

See [docs/limitations.md](docs/limitations.md) for current limitations (no saved history across browser refresh, deterministic contradiction coverage limited to counts/page structure/inclusion-exclusion plus AI-proposed conflicts, subtle negation edge cases, and external LLM dependency).

---

## AI Assistance Disclosure & Individual Contribution

- **Hackathon Submission Details**: Team **CodeWarriors** (Individual — Sole Participant), **Sai Santhana Lakshmi S**, II Year Computer Science and Engineering, Easwari Engineering College, TryHackingMe Hackathon 2026.
- **Individual Contribution**: Sole participant responsible for problem research, Round 1 proposal, product design, backend verification logic, frontend implementation, testing, deployment setup, and documentation.
- **AI Assistance Disclosure**:
  - **Claude** was used to help draft and structure the Round 1 proposal presentation.
  - **Antigravity** (AI coding assistant) was used during Round 2 implementation, debugging, test authoring, and documentation drafting.
  - **Gemini API (`gemini-3.8-flash`)** is used at runtime solely for candidate requirement extraction, with all quotes, classifications, briefs, checklists, and question rankings verified/generated deterministically by Python backend code.
  - See [docs/ai-disclosure.md](docs/ai-disclosure.md) for full details.
