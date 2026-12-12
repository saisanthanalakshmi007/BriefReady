# Round 2 Google Form Draft Answers, Demo Script & Judge Q&A

*(Private submission preparation document — keep hackathon/team/submission details out of the public BriefReady website.)*

---

## A. Round 2 Google Form — Draft Answers

> **Important**: Replace `[DEPLOYED_FRONTEND_URL]`, `[PUBLIC_GITHUB_REPO_URL]`, and `[GOOGLE_DRIVE_PDF_URL]` only after you deploy, push publicly, upload your updated PDF, and verify every link in an Incognito/Private browser window.

### Hackathon & Team Details
- **Enter the name of the hackathon**: `TryHackingMe Hackathon`
- **Team Name**: `CodeWarriors`
- **Team Leader — Full Name**: `Sai Santhana Lakshmi S`
- **Team Leader — Email Address**: `saisanthanalakshmi007@gmail.com` *(verify this matches Round 1)*
- **Team Member Name**: `Sai Santhana Lakshmi S`

### Your Product Links
- **Link to the functioning project**: `[DEPLOYED_FRONTEND_URL]`
- **Source-code repository (PUBLIC)**: `[PUBLIC_GITHUB_REPO_URL]`
- **Google Drive link to your updated project PDF**: `[GOOGLE_DRIVE_PDF_URL]`

### What You Built

#### The list of features you completed
*(One feature per line — strictly features working in the live product)*
```text
Original request preservation with inline character-span highlights
Structured requirement extraction via Google Gemini API (google-genai SDK)
Three-way requirement classification (Confirmed, Unclear, Missing) with exact source quotations
Backend quote verification and Needs Review quarantine for unverified AI proposals
Vague-term detection with plain-language explanations (modern, simple, quickly, ASAP, affordable, etc.)
Negation protection so excluded features are not treated as positive deliverables
Predefined missing-decision detection across 8 core project decisions
Project-Type Checklists for Website, Mobile App, and Design Project (v1)
Contradiction Flags showing both conflicting quotes and blocking Confirmed status (v1)
Editable project brief strictly generated from verified items with "To be confirmed" defaults
Deliverables checklist built only from verified non-excluded deliverables
Prioritised client questions (Scope, Time and Cost, Style and Polish) with priority reasons
Client Reply Loop to verify new reply quotes and update unresolved items while keeping unanswered items open (v1)
Separate one-click Copy Brief & Checklist and Copy Client Questions buttons plus Clear Session
Privacy warning, browser-memory-only session state, and explicit error handling without fake fallback briefs
```

#### Technology and implementation details
BriefReady is built with a React + Vite + Tailwind CSS frontend and a Python + FastAPI + Pydantic backend, using the official `google-genai` Python SDK (`gemini-3.8-flash`) for structured JSON candidate extraction. The hardest technical problem was ensuring AI cannot silently invent or promote unverified claims: the backend treats pasted text inside `<client_request>` delimiters as untrusted data, verifies every AI-proposed quote against the original string (recovering exact `[start, end]` character offsets with whitespace/smart-quote normalization), quarantines unmatched quotes to Needs Review, applies clause-level negation protection (`no`, `not`, `without`, `not required`), downgrades quotes containing curated vague terms to Unclear, checks for contradictions, compares verified items against predefined project-type checklists to compute Missing items, and builds the editable brief and impact-ranked questions from verified code templates. During live debugging, I also resolved a `.env` path resolution issue relative to `config.py`, Windows IPv6 connection stalls via IPv4-preferred `httpx` transport, non-blocking `ThreadPoolExecutor` timeout handling, and clipboard permission fallbacks.

#### What changed from your original proposal, and why?
1. Built working v1 implementations of the three named improvements (Client Reply Loop, Contradiction Flags, and Project-Type Checklists) in Round 2 instead of deferring them completely to Round 3, because Round 2 judging awards 15 points to these three improvements and Round 3 will deepen and benchmark them further.
2. Added a stateless `/api/reply` endpoint (for the Client Reply Loop) and `/health` endpoint alongside `/api/analyze`.
3. Added `[start, end]` character-span offsets to verified quotes for exact inline highlighting, plus deterministic negation protection (`verifier.py`).
4. Used `google-genai` with `gemini-3.8-flash`, `thinking_level="low"`, IPv4-preferred `httpx` transport, and `LLM_TIMEOUT_SECONDS=60` after live testing showed IPv6 connection stalls and 35–55s latency under demand spikes.
5. Kept the public UI strictly branded as BriefReady (`Created by Sai Santhana Lakshmi S`) with hackathon/team metadata isolated to documentation.

#### What does NOT work yet?
- Live user testing with external freelancers/small business owners has not been conducted yet (planned for Round 3).
- Complex multi-sentence implicit negations (e.g., `"payments happen offline in cash"`) or sarcasm can still be misclassified.
- Deterministic contradiction detection currently targets conflicting page counts, single-vs.-separate page conflicts, and inclusion-vs.-exclusion conflicts; other semantic contradictions rely on Gemini proposing quote-verified conflicts.
- Client Reply Loop currently processes one pasted reply at a time without a multi-turn reply history log, and no saved session history exists across page refreshes (by design).
- Occasional upstream Gemini `503 UNAVAILABLE` high-demand spikes require the user to click retry (BriefReady displays an honest error rather than fabricating output).

### Your Three Improvements for Round 3
- **Improvement 1**: **Client Reply Loop (Multi-Turn & Cross-Reply Conflict Check)** — Expand v1 into multi-turn browser-memory reply tracking where each status update cites its specific reply turn, detect contradictions introduced between the original request and a reply, and verify on a Round 3 test set that unanswered items always stay open.
- **Improvement 2**: **Contradiction Flags (Expanded Semantic Rules & Benchmark)** — Add deterministic rules for conflicting deadlines, budgets, and technical constraints alongside page/feature conflicts, and benchmark conflicts found, missed, and wrongly flagged on a labelled conflicting/non-conflicting test set.
- **Improvement 3**: **Project-Type Checklists (User-Tested Refinement)** — Refine the Website, Mobile App, and Design Project decision checklists and question phrasing through structured user testing with freelancers, student developers, and small business owners, measuring tester relevance ratings and question-prep speed.

---

## B. Two-Minute Live Demonstration Script

- **0:00–0:20 (The Problem & Branding)**: Open BriefReady (`[DEPLOYED_FRONTEND_URL]`). Point out the clean SaaS layout, privacy notice (browser-memory only, no database), and Project Type selector (`Website`, `Mobile App`, `Design Project`).
- **0:20–0:55 (Vague Request End-to-End — TEST 1)**: Click **Vague Bakery Website** (`"Build a modern website for my bakery as soon as possible."`) and click **Analyze Request**. Show:
  1. Preserved verbatim request with color+text highlights (`website`, `for my bakery`, `modern`, `as soon as possible`).
  2. Three-column split: **Confirmed** (`website`, `bakery`), **Unclear** (`"modern"`, `"as soon as possible"` with reasons), **Missing** (checklist gaps).
  3. **Editable Draft Brief** where every unstated field honestly says **`To be confirmed`**, and **Prioritised Client Questions** ranked `Scope` → `Time and Cost` → `Style and Polish`.
- **0:55–1:25 (Guardrails & Contradictions — TEST 3 / TEST 5)**: Click **Contradicting Page Count** (`"Build a three-page website. We need five separate pages..."`) and run Analyze. Point out the **Contradiction Flags** banner quoting both statements and blocking `Confirmed` status. Briefly note **Negation Protection** (`"No online payment is required"` stays out of Deliverables Checklist).
- **1:25–1:50 (Client Reply Loop + Edit & Copy)**: In **Client Reply Loop**, click **Load sample client reply** (`"Let's go with five separate pages..."` or reply to TEST 1) and click **Update Brief from Reply**. Show resolved items tagged `[From client reply]` while unanswered items remain `To be confirmed`. Edit one brief field and click **Copy Brief & Checklist** / **Copy Client Questions**.
- **1:50–2:00 (Closing)**: Click **Clear Session** to show browser-only state resets cleanly. Summarize: *"BriefReady lets the AI propose, while deterministic code verifies every quote and keeps assumptions out of the brief."*

---

## C. Likely Judge Questions & Concise Technical Answers

1. **How is BriefReady different from pasting the request into ChatGPT/Gemini directly?**
   - A chatbot writes free text and frequently fills gaps with plausible guesses. In BriefReady, Gemini only proposes structured JSON candidates; Python backend code verifies every quote against the exact source text (`Needs Review` if missing), downgrades vague terms, checks negations, compares against a fixed project-type checklist for Missing gaps, and populates the brief strictly from verified items.
2. **What happens if the LLM hallucinates a quote or invents a budget?**
   - `verifier.py` runs `find_quote_span()` against the original text. If the quote does not exist verbatim (even after whitespace/smart-quote normalization), the item is quarantined to **Needs Review** and excluded from `Confirmed`, the Brief, and the Deliverables Checklist.
3. **What happens if the Gemini API fails or times out?**
   - BriefReady never fabricates a fallback brief. `extractor.py` returns an explicit HTTP `429`/`502`/`503`/`504` diagnostic (without exposing the API key), and the UI displays an error banner so the user can retry safely.
4. **How did you prevent `"No online payment is required"` from becoming a deliverable?**
   - Both the Gemini prompt (`is_exclusion`) and `has_negation_context()` in `verifier.py` scan the quote and an 80-character same-sentence window for exclusion terms (`no`, `not`, `without`, `not required`, `avoid`). Negated items are typed as `EXCLUSION` and filtered out of `build_deliverables_checklist()`.
5. **What did you use AI tools for vs. write/verify yourself?**
   - Claude helped draft the Round 1 proposal; Antigravity assisted with Round 2 coding, debugging, tests, and docs; Gemini (`gemini-3.8-flash`) runs at runtime for extraction. Every architectural constraint, test scenario, live browser check, and bug fix (`.env` path resolution, IPv4 transport, non-blocking timeouts, clipboard fallback) was tested and verified directly.
