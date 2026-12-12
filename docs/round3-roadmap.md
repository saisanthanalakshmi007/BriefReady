# Round 3 Roadmap (Three Committed Improvements)

In accordance with the Round 1 proposal and the Round 2 submission form, Round 3 focuses on hardening and deepening the exact three improvements introduced in v1 during Round 2, plus Round 3 testing and usability validation:

## 1. Client Reply Loop (Full Multi-Turn Verification & Evidence Audit)
- **Round 2 v1**: Single stateless reply paste that verifies reply quotes, resolves matching `Unclear`/`Missing`/contradiction items, and preserves unanswered items.
- **Round 3 Goal**:
  - Support iterative multi-reply sessions in browser memory (e.g., Reply 1, Reply 2) with clear attribution per round (`[Reply #1]`, `[Reply #2]`).
  - Detect new contradictions introduced *between* the original request and a client reply (e.g., original says `"budget ₹25,000"` and reply says `"maximum ₹15,000"`).
  - Run Round 3 test check from Slide 10: verify on a multi-turn test set that 100% of status updates cite the reply and unanswered items stay open.

## 2. Contradiction Flags (Broader Semantic Conflict Detection & Benchmark)
- **Round 2 v1**: Deterministic checks for page-count mismatches, single-vs.-separate page conflicts, and inclusion-vs.-exclusion conflicts, merged with quote-verified AI contradiction proposals.
- **Round 3 Goal**:
  - Add deterministic rules for conflicting dates/deadlines, conflicting budgets/currencies, and conflicting platform/hosting constraints.
  - Build a labelled conflicting + non-conflicting benchmark set and report exact conflicts found, missed, and wrongly flagged (Round 1 Slide 10 Round 3 test).

## 3. Project-Type Checklists (Refined Domain Coverage & User-Tested Relevance)
- **Round 2 v1**: Three predefined checklists (`Website`, `Mobile App`, `Design Project`) tailored to each domain's core decisions.
- **Round 3 Goal**:
  - Refine checklist coverage and question wording based on structured user testing with freelancers, student developers, and small business owners (Slide 3 & Slide 10).
  - Measure and report tester relevance ratings per project type, and evaluate question-preparation speed and invented-requirement rate across a larger hand-labelled request corpus.
