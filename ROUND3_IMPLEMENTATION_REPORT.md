# BriefReady — Round 3 Final Implementation Report

**Product:** BriefReady — AI-Powered Evidence-Verified Project Briefing Platform  
**Team:** CodeWarriors (Individual Entry — Sai Santhana Lakshmi S)  
**Hackathon:** TryHackingMe Hackathon 2026 (Round 3 Final)

---

## 1. Original Round 2 Baseline
- **Stack:** React 19 + Vite 6 + Tailwind CSS v4 frontend (Vercel); Python 3.13 + FastAPI + Pydantic v2 backend (Render); Gemini `gemini-3.8-flash` primary + optional Groq `openai/gpt-oss-20b` backup.
- **Baseline Tests:** 62 automated `pytest` tests passing; Vite 6.4.6 production build passing; live Round 2 deployment verified on Vercel + Render.
- **Round 2 Limitations Addressed in Round 3:**
  - Generic/website-leaning phrasing in Mobile App and Design Project briefs.
  - Client Reply Loop failing to resolve some Definition of Done phrasings, dropping trailing years on dates, and repeating duplicate budget/deadline entries.
  - False-positive contradictions between unrelated statements (e.g., `"online enquiry form"` vs `"No online payment is required"`), plus missing deterministic rules for pricing and launch-window conflicts.

---

## 2. Files Modified & Created

### Modified Files
- `backend/app/checklists.py` — Added `ProjectTypeProfile` (`PROJECT_TYPE_PROFILES`), domain-specific checklists for Mobile App (`app_deployment`, mobile `constraints`, mobile `features`) and Design Project (`brand_guidelines`, design `constraints`, `responsibilities`), and `is_verified_definition_of_done` check.
- `backend/app/extractor.py` — Injected `ProjectTypeProfile.extraction_focus` and `allowed_checklist_keys` into both initial and reply Gemini prompts without duplicating extraction logic.
- `backend/app/groq_extractor.py` — Injected `ProjectTypeProfile.extraction_focus` and `allowed_checklist_keys` into Groq backup prompts.
- `backend/app/schemas.py` — Added `related_question: Optional[str]` on `VerifiedRequirement` for reply-loop question traceability.
- `backend/app/verifier.py` — Expanded `_ACCEPTANCE_CRITERIA_RE`, added `has_sentence_acceptance_context()`, `is_verified_definition_of_done()`, `_preserve_explicit_date_year()`, and deterministic promotion of explicit DoD quotes while rejecting vague `"please proceed"` statements.
- `backend/app/generator.py` — Built project-type-specific `build_brief_fields()` using `ProjectTypeProfile` and added `_deduplicate_brief_items()` to consolidate duplicate budgets and year-refined deadlines while keeping distinct milestones.
- `backend/app/reply_processor.py` — Added duplicate-reply suppression, `related_question` traceability, and pricing/timeline contradiction resolution.
- `backend/app/contradictions.py` — Added deterministic pricing (`free` vs `mandatory subscription`) and launch-window (`before` vs `after`) conflict rules, expanded `_GENERIC_CONFLICT_STOPWORDS` (removing `"online"` false matches), and added `_is_plausible_ai_contradiction()`.
- `backend/app/provider_router.py` — Reserved `_MIN_GROQ_RESERVE_SECONDS = 22` under the 68s overall backend deadline (`gemini_budget = 46s`, leaving >=21s for Groq backup on recoverable Gemini `429/502/503/504` errors).
- `backend/app/extractor.py` — Added explicit `504 DEADLINE_EXCEEDED` `APIError` handling so Gemini upstream timeouts return clean `504` and trigger Groq backup when enabled.
- `backend/tests/test_provider_router.py` — Added `test_independent_timeout_budgets_give_groq_22s_reserve_on_reply`.
- `frontend/src/App.jsx` — Added double-submit guards (`isAnalyzing` / `isReplying`) and tab-scoped `sessionStorage` persistence (`briefready_session_v1`, 2-hour TTL, safe malformed-JSON fallback, cleared via **Clear Session**).
- `frontend/src/components/Footer.jsx` — Updated footer text to reflect temporary tab-scoped session persistence.
- `frontend/src/components/RequestForm.jsx` — Updated privacy notice to explicitly mention Gemini API and Groq backup (if enabled).
- `frontend/src/components/ClassificationBoard.jsx` — Displayed `Resolved question` traceability on reply-verified `Confirmed` items and styled explicit exclusions with a distinct `Explicit Exclusion` badge.
- `README.md` — Updated with complete Round 3 features, architecture, setup, API endpoints, testing, deployment, and security notes.

### New Files Created
- `backend/app/domains.py` — Universal dynamic domain detector (`detect_domains_from_request`) supporting Website, Mobile App, Design & Branding, Software, AI/ML, Cybersecurity, Hardware/IoT, Digital Marketing, Data Analytics, E-Commerce, and neutral `general` fallback when no domain is evidenced.
- `backend/tests/test_round3_improvements.py` — Automated regression and integration tests for Improvements 1, 2, and 3 and API input validation.
- `backend/tests/test_universal_engine.py` — Comprehensive cross-domain regression suite (Tests A through M: Mobile App, Branding, Contradictions/Phases/Revisions, Simple Website, Software, AI/ML, Marketing, IoT, Partial/Revised/Duplicate Replies, False Positives, API Validation).
- `backend/tests/test_final_qa_corrections.py` — Final QA regression tests covering Tests 1–7 (Clothing Store Website `Products` page, Mobile App platform vs. publishing separation & delivery without pickup assumption, 11-field Design brief template independent of dropdown state, neutral `general` template for budget conflict / phased delivery / exclusion, and deterministic Client Reply Loop).
- `ROUND3_IMPLEMENTATION_REPORT.md` — This implementation report.

---

## 3. Improvement 1: Project-Type-Specific Brief Generation
- **Implemented:** `ProjectTypeProfile` in `backend/app/checklists.py` drives domain-focused extraction prompts (`extractor.py`, `groq_extractor.py`), checklists (`checklists.py`), and brief field templates (`generator.py`).
- **Website:** Purpose, Pages/Structure, Hosting & Domain, Confirmed Features, Constraints & Exclusions, Content, Deadline, Budget, Responsibilities, Definition of Done.
- **Mobile App:** App Purpose & Target Users, Target Platforms, Screens / User Flows, App Store / Play Store Deployment, App Features/Push/Offline, Permissions/Security/Integrations (zero website `pages` or `hosting_and_domain`).
- **Design Project:** Design Objective & Brand Context, Design Deliverables & Formats, Screens/Layouts/Dimensions, Colour/Typography/Brand Guidelines, Scope & Revisions, Tools & Technical Constraints, Approval Workflow & Handover.

---

## 4. Improvement 2: Advanced Evidence-Verified Client Reply Loop
- **Definition of Done Detection:** Recognises `"considered complete when..."`, `"project is complete when..."`, `"must pass all ... tests"`, `"accepted after approval of..."`, and `"approve the final website"`, while explicitly rejecting `"please proceed"`.
- **Full Date Preservation:** `_preserve_explicit_date_year()` extends `"15 February"` to `"15 February 2027"` when `"2027"` appears in the source text, without ever inventing an unstated year.
- **Duplicate Requirement Detection & Consolidation:** `_deduplicate_brief_items()` consolidates repeated budgets (`"Budget ₹25,000"` + `"₹25,000 budget"`) and year-refined dates (`"15 February"` -> `"15 February 2027"`) in brief fields while preserving both verified items in `Confirmed`; `reply_processor.py` suppresses repeated identical replies.
- **Answer Resolution & Traceability:** Resolved `Confirmed` reply items store `related_question`, which is rendered in `ClassificationBoard.jsx`, while unanswered questions remain open.

---

## 5. Improvement 3: Intelligent Contradiction Detection & Resolution
- **Genuine Conflicts Added:** Deterministic detection for pricing/monetization conflicts (`free` vs `mandatory subscription`) and impossible launch-date windows (`launch before 15 February` vs `launch after 1 March`), alongside page-count, single-vs-separate page, and concrete inclusion-vs-exclusion conflicts.
- **False-Positive Reduction:** Removed generic modifiers (`"online"`, `"digital"`, `"system"`, `"feature"`, etc.) from inclusion/exclusion overlap matching and added `_is_plausible_ai_contradiction()` so `"online enquiry form"` + `"No online payment is required"` never triggers a false conflict.
- **Reply Resolution:** `_reply_resolves_contradiction()` resolves pricing and timeline contradictions when the client provides a concrete decision.

---

## 6. Tests Executed & Actual Results

### 1. Automated Tests (Verified)
- **Backend Automated Suite (`.\backend\.venv\Scripts\python.exe -m pytest backend\tests -v`):**
  - **Result:** **85 passed, 0 failed** (1 Starlette `TestClient` deprecation warning) in 8.71s (including `test_round3_improvements.py`, `test_universal_engine.py`, and `test_final_qa_corrections.py`). Uses controlled mock extractors for deterministic guardrail verification of Tests 1–7, cross-domain brief mapping, neutral `general` checklists, phased deliverables, exclusions, and Client Reply Loop.
- **Frontend Production Build (`npm.cmd --prefix frontend run build`):**
  - **Result:** **Passed** (`vite v6.4.6`, 1593 modules transformed, `dist/index.html` 0.84 kB, CSS 26.54 kB, JS 310.99 kB, built in 7.73s).

### 2. Live API Tests (Local FastAPI Backend)
- **Provider Attribution:** On the local test `.env`, primary Gemini `gemini-3.8-flash` returned `429 RESOURCE_EXHAUSTED`, so `provider_router.py` routed live requests to the configured Groq backup (`openai/gpt-oss-20b`, `ENABLE_GROQ_FALLBACK=true`).
- **`GET /health`:** `200 OK` (`{"status": "ok", "service": "briefready-api"}`).
- **Scenarios A–G (`POST /api/analyze`):**
  - **A. Mobile App:** `200 OK` (Groq backup). `detected_domains: ['ecommerce', 'mobile_app']`; `Android and iOS`, `15 March 2027 deadline`, `₹2,00,000 budget` Confirmed; zero website fields.
  - **B. Design & Branding:** `200 OK` (Groq backup). `detected_domains: ['design_branding']`; 4 deliverables (`Logo`, `Business card`, `Packaging`, `Five social media templates`); `AI and PNG formats` placed in constraints rather than deliverables; `₹15,000` and `two weeks` preserved.
  - **C. Budget Conflict (`"The total budget is ₹40,000, but the maximum amount we can spend is ₹25,000."`):** `200 OK` (Groq backup). `Budget conflict` detected with both quotes preserved (`total budget is ₹40,000,` vs `maximum amount we can spend is ₹25,000`); neither marked Confirmed (`confirmed_budget: []`, both in `unclear`); brief `Budget` kept `To be confirmed`; **1** budget clarification question generated.
  - **C2. Phased Delivery (`"Build three pages initially and add two more in the second phase."`):** `200 OK` (Groq backup). `phased` captured `Build three pages initially` (`Phase 1 / Initial`); `0` contradictions.
  - **D. Explicit Revision:** `200 OK` (Groq backup). `revised` preserved `Previously planned three pages` (`three pages`); `confirmed` `Five pages to be delivered` (`five pages`); no false contradiction.
  - **E. Genuine Exclusion (`"We need exactly three pages, not five."`):** `200 OK` (Groq backup). `three pages` Confirmed and `not five` marked excluded (`is_exclusion=True`) without false negation or false contradiction card.
  - **F. Mixed-Domain Request:** `200 OK` (Groq backup). `AI-powered analytics dashboard` and `mobile application integration` Confirmed.
  - **G. Unfamiliar IoT Request:** `200 OK` (Groq backup). `detected_domains: ['iot_hardware']`; `smart agriculture IoT monitoring solution` Confirmed (Groq also emitted one `unclear` item `"Order confirmation delivery method"` anchored to the full sentence).
- **Client Reply Loop (`POST /api/reply`, 5-step spaced live sequence):**
  - **Base Analyze:** `200 OK` (`6` open questions).
  - **Step 1 (Partial multi-answer: Hostinger + Razorpay UPI):** `200 OK` (`hosting_and_domain` and Razorpay resolved; questions `6 -> 4`).
  - **Step 2 (Explicit revision):** `200 OK` (revised deadline and budget recorded in `revised`).
  - **Step 3 (Duplicate reply / budget & `20 March 2027`):** `200 OK` (`Launch by 20 March 2027` and `Budget ₹25,000` consolidated cleanly).
  - **Step 4 (Definition of Done retry):** `503 Service Unavailable` (Gemini `429` + Groq upstream `502` — **Blocked by external provider availability**; returned safe error without fabricating results).
  - **Step 5 (New page-count revision/conflict):** `200 OK` (`Four pages` moved to `revised` and `five-page website` updated in brief).
  - **Final QA Test 7 Live Retry (`POST /api/analyze` + `POST /api/reply`):** Test 7a initial bakery request returned `200 OK` via Groq backup (Gemini `503 UNAVAILABLE` -> Groq `budget=62s`); Test 7b `POST /api/reply` (WordPress, client photos/text, enquiry form, `20 February 2027`, DoD) returned `503 Service Unavailable` (Gemini `504 DEADLINE_EXCEEDED` + Groq `status=502` — **Blocked by external provider availability**). Deterministically verified in `test_qa7_client_reply_loop_wordpress_content_enquiry_deadline_dod_and_dedup`.

### 3. Manual Browser Tests
1. Website analysis and Client Reply Loop successfully tested locally (`7` Client Reply updates applied).
2. Original request, updated brief, deliverables, and reply results restored cleanly after browser refresh (`sessionStorage`).
3. Corrupted session test: malformed JSON injected into `sessionStorage` and the application reloaded cleanly to its initial interface without a visible crash *(note: `sessionStorage` key removal/cleanup itself was not independently inspected in DevTools storage)*.
4. Mobile layout manually inspected at `390 × 844` with no layout problems reported.
5. **Not Performed in Final Pass:** Automated browser verification of the new Universal UI cards (`Detected Domains`, `Revised Requirements`, `Phased Delivery Scope`, `Contradiction Alerts`, Copy buttons, and console errors) was blocked because the browser subagent reached its individual usage quota (`429`).

---

## 7. Remaining Limitations & Future Work
- **External AI Availability:** Gemini `gemini-3.8-flash` free-tier limits (`429 RESOURCE_EXHAUSTED`) and Groq free-tier limits (`8,000 TPM` / occasional `502`) can trigger `503` when both providers fail concurrently; Demo Mode and safe error recovery prevent fabricated output.
- **Implicit Semantic Nuances:** Sarcasm or implicit exclusions without negation cues (e.g., `"cash only in store"`) can still require human review in the editable brief.
- **Stateless Tab Session:** Temporary `sessionStorage` preserves active work across tab refresh (2-hour TTL), but closing the tab or clicking **Clear Session** discards it (no database or permanent project history by design).
- **Pending Live Browser Check for New UI Cards:** `Detected Domains`, `Revised Requirements`, and `Phased Delivery Scope` cards compiled cleanly in Vite (`npm run build`), but live browser rendering/interaction checks remain to be run once browser automation quota resets or via manual inspection.
- **External User Testing:** Formal usability benchmarking with external freelancers/clients remains planned for post-hackathon evaluation.

---

## 8. Deployment Instructions
1. Commit and push verified Round 3 changes to `origin/main` on GitHub (never commit `backend/.env`).
2. Render automatically redeploys `briefready-api` from `render.yaml` (`rootDir: backend`, `plan: free`).
3. Vercel automatically redeploys the frontend from `vercel.json` with `VITE_API_BASE_URL` pointing to Render.
4. Verify `/health`, `POST /api/analyze`, `POST /api/reply`, and `https://brief-ready-rust-tau.vercel.app/` in an Incognito browser window.
