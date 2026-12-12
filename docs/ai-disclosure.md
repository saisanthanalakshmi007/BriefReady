# AI, Libraries & External Services Disclosure

In accordance with hackathon submission integrity rules, all external services, AI tools, models, libraries, and reused templates used to create BriefReady are disclosed below.

## 1. Runtime AI Model & API
- **Primary**: **Google Gemini API** via the official **`google-genai` Python SDK** (`>=1.0.0`, tested with `1.75.0`), model `gemini-3.8-flash` (`response_mime_type="application/json"`, `response_json_schema`, `thinking_level="low"`, `attempts=1`).
- **Optional Experimental Backup (Disabled by Default)**: **Groq API** via the official **`groq` Python SDK** (`>=1.0.0`, tested with `1.7.0`), model `openai/gpt-oss-20b` (`strict: True` JSON Schema, `reasoning_effort="low"`, `max_retries=0`), gated behind `ENABLE_GROQ_FALLBACK=false`.
- **Role in Architecture**: The LLM is used solely to propose structured candidate items and candidate contradictions. All quote verification, character-span resolution, vague-term detection, negation checks, missing-decision identification, brief population (`"To be confirmed"`), deliverables filtering, and question priority ranking are executed deterministically in Python.

## 2. AI Development Assistance
- **Claude**: Used during Round 1 to help draft and organize the 12-page Round 1 proposal deck.
- **Antigravity (AI Coding Assistant)**: Used during Round 2 for architecture refinement, backend and frontend code generation, unit/integration/browser test creation, root-cause debugging (`.env` path resolution, IPv4 transport / non-blocking timeout fix, clipboard fallback), and documentation drafting.
- All code, prompts, checklists, tests, and documentation were reviewed and verified locally.

## 3. Open-Source Libraries & Frameworks
- **Backend**: `fastapi`, `uvicorn[standard]`, `pydantic`, `pydantic-settings`, `google-genai`, `httpx`, `pytest`.
- **Frontend**: `react`, `react-dom`, `vite`, `@vitejs/plugin-react`, `tailwindcss`, `@tailwindcss/vite`, `lucide-react`.

## 4. External Hosting / Infrastructure
- **GitHub**: Public source-code repository.
- **Vercel**: Planned/configured static hosting for `frontend/dist` (`vercel.json`).
- **Render**: Planned/configured Python web service hosting for `backend/` (`render.yaml`).
