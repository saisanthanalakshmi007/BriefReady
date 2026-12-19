# BriefReady

**Clear on what was said. Honest about what was not.**

BriefReady turns one vague client project request into a structured, evidence-verified project brief, deliverables checklist, and prioritised list of client questions—without presenting guesses or unverified AI claims as facts.

---

## Official Problem Statement

> "Build a system that turns vague project requests into clear briefs, highlighting confirmed requirements, missing details, and client questions."

Core principle: **No quote, no Confirmed.**

---

## Key Features (Round 2 Baseline + Round 3 Improvements)

1. **Original Request Preservation**: Displays the pasted client message verbatim with non-overlapping inline highlights (`Confirmed quote`, `Unclear / vague`, `Contradiction`).
2. **Universal Domain-Aware Briefing Engine (`domains.py` + `checklists.py`)**:
   - Dynamically detects project domains from the client's request (**Website**, **Mobile App**, **Design & Branding**, **Software**, **AI/ML**, **Cybersecurity**, **Hardware/IoT**, **Digital Marketing**, **Data Analytics**, **E-Commerce**, or mixed domains) without forcing unfamiliar requests into rigid templates.
   - **Website**: Purpose, Pages/Structure, Hosting & Domain, Features, Constraints, Content, Deadline, Budget, Responsibilities, Definition of Done.
   - **Mobile App**: App Purpose & Target Users, Target Platforms (`iOS`/`Android`), Screens & User Flows, App Store / Play Store Deployment, App Features/Push/Offline, Permissions/Security/Integrations (zero website leakage).
   - **Design & Branding**: Design Objective & Brand Context, Deliverables & Formats (kept separate from file formats like AI/PNG), Screens/Layouts/Dimensions, Colour/Typography/Brand Guidelines, Scope & Revisions, Tools & Constraints, Approval Workflow & Handover.
   - **Extended Domains**: Generates relevant checklists for Software, AI/ML, Cybersecurity, Hardware/IoT, Digital Marketing, and Data Analytics without injecting irrelevant website/app/design questions.
3. **Deterministic Evidence Verification & `Needs Review` Quarantine**:
   - Every `Confirmed` or `Unclear` item must match a verbatim substring (or whitespace/smart-quote-normalized match) with exact `[start, end]` character offsets.
   - Unmatched AI quotes are quarantined to **Needs Review** and excluded from the brief and deliverables.
4. **Vague-Term & Operational Gap Detection**: Curated rules (`modern`, `mobile-friendly`, `simple`, `quickly`, `ASAP`, `affordable`, `professional`, etc.) plus operational clarification checks (payment gateway vs. QR, delivery/pickup rules, order confirmation channel).
5. **Negation Protection**: Clause-level exclusion detection (`no`, `not`, `without`, `not required`, `avoid`, `do not include`) prevents excluded features from entering Deliverables.
6. **Advanced Evidence-Verified Client Reply Loop (Improvement 2)**:
   - Recognises explicit Definition of Done / completion criteria sentences while rejecting vague phrases like `"please proceed"`.
   - Preserves complete dates including explicit years (`15 February 2027`) without inventing unstated years.
   - Deduplicates equivalent budget/deadline entries and repeated replies while keeping evidence and `related_question` traceability.
7. **Intelligent Contradiction Detection & Resolution (Improvement 3)**:
   - Detects page-count mismatches, single-vs-separate page conflicts, pricing conflicts (`free` vs `mandatory subscription`), impossible launch windows (`before 15 Feb` vs `after 1 Mar`), and concrete feature inclusion-vs-exclusion conflicts.
   - Prevents false positives between unrelated statements (such as `"online enquiry form"` and `"No online payment is required"`).
8. **Failure-Safe Provider Routing & Explicit Demo Mode**:
   - Returns explicit HTTP errors (`400`/`422`/`429`/`502`/`503`/`504`) without fabricating briefs; offers opt-in **DEMO MODE – SAMPLE DATA** when live providers are unavailable.

---

## Architecture & Directory Structure

```text
BriefReady/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI routes (/health, /api/analyze, /api/reply), CORS, rate limit
│   │   ├── config.py            # Pydantic Settings loading backend/.env safely
│   │   ├── schemas.py           # Request/response & AI candidate Pydantic schemas
│   │   ├── checklists.py        # ProjectTypeProfile & per-domain decision checklists
│   │   ├── extractor.py         # Gemini (gemini-3.8-flash) structured JSON extractor
│   │   ├── groq_extractor.py    # Optional Groq (openai/gpt-oss-20b) backup extractor
│   │   ├── provider_router.py   # Deadline & recoverable fallback router
│   │   ├── verifier.py          # Quote/span matching, Needs Review, DoD, year preservation, negation
│   │   ├── vague_terms.py       # 33 curated vague-term rules
│   │   ├── contradictions.py    # Deterministic + verified AI conflict detection & false-positive guard
│   │   ├── generator.py         # Project-type brief fields, brief deduplication, deliverables, questions
│   │   ├── pipeline.py          # 8-stage initial analysis orchestrator
│   │   └── reply_processor.py   # Stateless Client Reply Loop orchestrator
│   ├── tests/                   # 69 automated pytest tests
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── public/                  # BriefReady SVG logo & favicon
│   ├── src/
│   │   ├── App.jsx              # Session state (browser memory only) & workflow coordination
│   │   ├── api.js               # Fetch client with 75s timeout & Retry-After parsing
│   │   └── components/          # Header, RequestForm, HighlightedOriginal, AlertsSection,
│   │                            # ClassificationBoard, BriefAndChecklist, ClientQuestions,
│   │                            # ClientReplyLoop, DemoModeBanner, Footer
│   ├── package.json
│   └── .env.example
├── docs/                        # Architecture, testing, evaluation, limitations, AI disclosure
├── render.yaml                  # Render Python web service config (free plan)
├── vercel.json                  # Vercel static build & SPA rewrite config
└── ROUND3_IMPLEMENTATION_REPORT.md
```

---

## Technology Stack

- **Frontend**: React 19, Vite 6, Tailwind CSS v4, `lucide-react`
- **Backend**: Python 3.13, FastAPI, Pydantic v2, `pydantic-settings`, Uvicorn, `httpx`
- **AI Providers**: Google Gemini (`gemini-3.8-flash` via `google-genai` SDK) primary; optional Groq (`openai/gpt-oss-20b` via `groq` SDK, `ENABLE_GROQ_FALLBACK=false` by default)
- **Deployment**: Vercel (frontend) & Render (backend)

---

## Local Setup & Startup

### Prerequisites
- Python 3.11+ (tested on Python 3.13.3)
- Node.js 20+ and npm
- A Google Gemini API key (and optional Groq API key)

### 1. Backend Setup & Startup
```powershell
python -m venv backend\.venv
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
copy backend\.env.example backend\.env
```
Edit `backend\.env` and add your server-side `GEMINI_API_KEY` (never commit `backend\.env`).

Start the backend from the project root:
```powershell
.\backend\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --reload --port 8000
```

### 2. Frontend Setup & Startup
```powershell
npm --prefix frontend install
npm --prefix frontend run dev
```
Open `http://localhost:5173`.

---

## Environment Variables

### Backend (`backend/.env`)
- `GEMINI_API_KEY` *(required)* — Server-side Gemini API key (never exposed to browser)
- `GEMINI_MODEL` — Default `gemini-3.8-flash`
- `ALLOWED_ORIGINS` — Comma-separated CORS origins (default `http://localhost:5173,http://127.0.0.1:5173`)
- `ENABLE_GROQ_FALLBACK` — Default `false` (`true` enables Groq backup on recoverable `429`/`502`/`503`/`504`)
- `GROQ_API_KEY` *(optional)* — Server-side Groq API key
- `GROQ_MODEL` — Default `openai/gpt-oss-20b`
- `GROQ_REASONING_EFFORT` — Default `low`
- `LLM_TIMEOUT_SECONDS` — Default `60`
- `OVERALL_REQUEST_DEADLINE_SECONDS` — Default `68`
- `MAX_REQUEST_CHARS` / `MIN_REQUEST_CHARS` — `8000` / `5`
- `RATE_LIMIT_PER_MINUTE` — Default `30`

### Frontend (`frontend/.env`)
- `VITE_API_BASE_URL` — Backend URL in production (leave empty locally to use Vite `/api` proxy)

---

## API Endpoints

- `GET /health` — Service health check (`{"status": "ok", "service": "briefready-api"}`)
- `POST /api/analyze` — Accepts `{ "request_text": "...", "project_type": "website" | "mobile_app" | "design_project" }`, returns `AnalyzeResponse`
- `POST /api/reply` — Accepts `ReplyRequest` (`original_request`, `project_type`, `client_reply`, previous state), returns `ReplyResponse`

---

## Testing & Build Commands

```powershell
# Run all backend tests
.\backend\.venv\Scripts\python.exe -m pytest backend\tests -v

# Build production frontend
npm.cmd --prefix frontend run build
```

---

## Deployment (Render + Vercel)

1. **Render (Backend)**: Connect the GitHub repository using `render.yaml` (`rootDir: backend`, `startCommand: uvicorn app.main:app --host 0.0.0.0 --port $PORT`, `plan: free`). Set `GEMINI_API_KEY` (and optional `GROQ_API_KEY` / `ENABLE_GROQ_FALLBACK`) and `ALLOWED_ORIGINS` (your Vercel URL) in Render's private Environment settings.
2. **Vercel (Frontend)**: Connect the GitHub repository using `vercel.json`. Set `VITE_API_BASE_URL` to your Render backend URL and redeploy.

---

## Security, Privacy & Known Limitations

- **Server-Side Keys**: API keys live exclusively in `backend/.env` / Render environment variables and are never sent to the browser.
- **Stateless Tab Session**: BriefReady has no database or user accounts; temporary session state is stored in browser `sessionStorage` (tab-scoped, 2-hour TTL, cleared on **Clear Session**). Refreshing the tab restores the active brief, while closing the tab or clearing session discards it.
- **External AI Processing**: Submitted text is sent to Gemini (and Groq if fallback is enabled) for candidate extraction; BriefReady does not promise zero third-party retention.
- **Known Limitations**: Subtle sarcasm or implicit exclusions without negation words can still be misread; Render free-tier instances experience ~30–60s cold starts after inactivity; external user-research studies have not yet been conducted.
