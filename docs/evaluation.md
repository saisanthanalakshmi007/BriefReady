# Evaluation Record (Live Gemini 3.8 Flash & Deterministic Checks)

All observations below are factual outputs from running BriefReady against `gemini-3.8-flash` (with `LLM_TIMEOUT_SECONDS=60`, `thinking_level="low"`, `attempts=2`, and IPv4-preferred transport).

---

## 1. Live Scenario Results (Tests 1–6)

| Scenario | Input Summary | Observed Live Latency | Observed Output & Guardrail Behavior |
|---|---|---|---|
| **TEST 1** (Vague Bakery) | `"Build a modern website for my bakery as soon as possible."` | `35.72s` (and `45.28s` in browser E2E) | **Confirmed**: `Website deliverable`, `Client business is a bakery`. **Unclear**: `"modern"`, `"as soon as possible"`. **Missing**: `features`, `content`, `budget`, `responsibilities`, `definition_of_done`. **Needs Review**: `0`. **Invented requirements**: `0`. |
| **TEST 2** (Detailed Bakery) | 5-page bakery site (home, menu, about, contact, gallery), ready by 30 January, ₹25,000 budget | `53.41s` | **Confirmed**: 9 verified items covering all 5 pages, 30 January deadline, and ₹25,000 budget. **Unclear**: `0`. **Missing**: `constraints`, `content`, `responsibilities`, `definition_of_done` (correctly did NOT mark pages, features, deadline, or budget missing). |
| **TEST 3** (Contradiction) | `"Build a three-page website. We need five separate pages for home, menu, gallery, contact and about."` | First batch run: `7.71s` (`503 UNAVAILABLE` from Gemini). Retry: `12.34s` (Success) | On retry: **Confirmed**: `[]` (contradictory items blocked!). **Unclear**: 3 items (`website`, `three-page`, `five separate pages`). **Contradictions**: flagged both `"three-page"` vs `"five separate pages"` (deterministic) and `"three-page website"` vs `"five separate pages for home, menu, gallery, contact and about"` (AI-proposed, quote-verified). |
| **TEST 4** (Minimal App) | `"Create an app."` (`Mobile App` checklist) | `51.97s` | **Confirmed**: `[]`. **Unclear**: `Create an app.`. **Missing**: `platforms`, `screens`, `features`, `constraints`, `content`, `deadline`, `budget`, `responsibilities`, `definition_of_done` (9 Mobile App checklist items). |
| **TEST 5** (Negation) | `"No online payment is required."` | `54.90s` | **Confirmed (Exclusion)**: `Online payment is explicitly not required` (`is_exclusion=True`). **Deliverables Checklist**: `0` items (excluded feature was NOT added as a deliverable). |
| **TEST 6** (Client Reply Loop) | Reply to TEST 1: `"We need 4 pages: Home, Menu, About, and Contact. Launch by 15 February. We will send all photos."` | `34.86s` | **ResolvedCount**: `3` (`4 pages`, `15 February`, `Client will provide all photos`). **Still Unclear**: `"modern"`. **Still Missing**: `budget`, `definition_of_done`. |

---

## 2. Key Findings
- **Zero fabricated Confirmed items**: Across all live runs, `NeedsReview` was `0`, and zero unstated budgets, deadlines, or features entered `Confirmed`, the Brief, or the Deliverables Checklist.
- **Transient Upstream Availability**: During one batch run, `gemini-3.8-flash` returned `503 UNAVAILABLE` (`high demand`) in `7.71s`, which BriefReady surfaced cleanly as an honest retryable error without fabricating results; retrying immediately succeeded in `12.34s`.
- **Latency Profile**: Live `gemini-3.8-flash` structured JSON extraction took `12.34s` to `54.90s` across scenarios, validating the decision to set `LLM_TIMEOUT_SECONDS=60` and frontend `REQUEST_TIMEOUT_MS=75000`.
- **User Testing Status**: Formal interviews and external freelancer usability testing from Round 1 Slide 3 have **not yet been conducted** in Round 2 (planned for Round 3; no user feedback or statistics have been invented).
