"""Regression tests for contradiction deduplication and client question deduplication."""

from app.pipeline import run_analysis_pipeline
from app.reply_processor import run_reply_pipeline
from app.schemas import (
    CandidateContradiction,
    CandidateExtractionResponse,
    CandidateItem,
    ProjectType,
    QuestionPriority,
    ReplyRequest,
    RequirementCategory,
)


def test_page_count_contradiction_deduplicates_flag_and_question():
    """
    Request: 'Build a three-page website. We need five separate pages for home, menu, gallery, contact and about.'
    Even when AI also proposes an overlapping CandidateContradiction, BriefReady must emit:
    - 1 unique underlying page-count contradiction
    - 0 Confirmed conflicting page counts
    - Both conflicting requirements kept Unclear with exact quotes & spans
    - 1 primary clarification question for the conflict (not repeated in ordinary unclear questions)
    """
    text = (
        "Build a three-page website. We need five separate pages for home, menu, "
        "gallery, contact and about."
    )

    def fake_extractor(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    checklist_key="pages",
                    summary="Three-page website",
                    proposed_status="confirmed",
                    quote="three-page website",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="Five separate pages (home, menu, gallery, contact, about)",
                    proposed_status="confirmed",
                    quote="five separate pages",
                ),
            ],
            contradictions=[
                CandidateContradiction(
                    topic="Page count",
                    quote_a="three-page website",
                    quote_b="five separate pages for home, menu, gallery, contact and about",
                    explanation="Client asks for a three-page website and five separate pages.",
                )
            ],
        )

    result = run_analysis_pipeline(text, ProjectType.WEBSITE, extractor_fn=fake_extractor)

    assert len(result.contradictions) == 1
    flag = result.contradictions[0]
    assert flag.quote_a == "three-page"
    assert flag.quote_b == "five separate pages"
    assert flag.span_a is not None and flag.span_b is not None

    assert result.confirmed == []
    assert len(result.unclear) == 2
    assert {u.quote for u in result.unclear} == {"three-page website", "five separate pages"}
    assert all(u.span is not None for u in result.unclear)

    # Exactly one primary clarification question for the conflict; no duplicate unclear-item repeat
    conflict_questions = [
        q for q in result.client_questions
        if "three-page" in q.question.lower() or "five separate pages" in q.question.lower()
    ]
    assert len(conflict_questions) == 1
    assert conflict_questions[0].priority == QuestionPriority.SCOPE
    assert "contradiction" in conflict_questions[0].reason.lower()


def test_unrelated_unclear_question_preserved_alongside_contradiction():
    """Unrelated vague terms (like 'modern') still produce their own clarification question."""
    text = (
        "Build a modern three-page website. We need five separate pages for home, menu, "
        "gallery, contact and about."
    )

    def fake_extractor(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.STYLE,
                    summary="Modern visual style",
                    proposed_status="unclear",
                    quote="modern",
                ),
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    checklist_key="pages",
                    summary="Three-page website",
                    proposed_status="confirmed",
                    quote="three-page website",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="Five separate pages",
                    proposed_status="confirmed",
                    quote="five separate pages",
                ),
            ]
        )

    result = run_analysis_pipeline(text, ProjectType.WEBSITE, extractor_fn=fake_extractor)
    assert len(result.contradictions) == 1
    assert any("modern" in q.question.lower() for q in result.client_questions)
    conflict_questions = [
        q for q in result.client_questions
        if "three-page" in q.question.lower() and "five separate pages" in q.question.lower()
    ]
    assert len(conflict_questions) == 1


def test_two_or_more_independent_contradictions_stay_distinct():
    """Genuinely independent contradictions (page count, budget, and inclusion/exclusion) are all kept."""
    text = (
        "Build a three-page website with online payment. "
        "We need five separate pages. Our budget is ₹25,000, actually budget is ₹10,000. "
        "No online payment is required."
    )

    def fake_extractor(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="Three-page website",
                    proposed_status="confirmed",
                    quote="three-page website",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="Five separate pages",
                    proposed_status="confirmed",
                    quote="five separate pages",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    summary="Online payment",
                    proposed_status="confirmed",
                    quote="with online payment",
                ),
                CandidateItem(
                    category=RequirementCategory.EXCLUSION,
                    summary="Excluded: online payment",
                    proposed_status="confirmed",
                    quote="No online payment is required",
                    is_exclusion=True,
                ),
                CandidateItem(
                    category=RequirementCategory.BUDGET,
                    checklist_key="budget",
                    summary="Budget ₹25,000",
                    proposed_status="confirmed",
                    quote="budget is ₹25,000",
                ),
                CandidateItem(
                    category=RequirementCategory.BUDGET,
                    checklist_key="budget",
                    summary="Budget ₹10,000",
                    proposed_status="confirmed",
                    quote="budget is ₹10,000",
                ),
            ],
            contradictions=[
                CandidateContradiction(
                    topic="Budget",
                    quote_a="budget is ₹25,000",
                    quote_b="budget is ₹10,000",
                    explanation="Two different budgets stated.",
                )
            ],
        )

    result = run_analysis_pipeline(text, ProjectType.WEBSITE, extractor_fn=fake_extractor)
    assert len(result.contradictions) == 3
    topics = " ".join(f.topic.lower() for f in result.contradictions)
    assert "page" in topics
    assert "budget" in topics
    assert "payment" in topics
    assert result.confirmed == []

    contradiction_questions = [
        q for q in result.client_questions if "contradiction" in q.reason.lower()
    ]
    assert len(contradiction_questions) == 3


def test_repeated_wording_and_multiple_rules_deduplicate_same_conflict():
    """Repeated wording of 3-vs-5 pages and overlapping AI + deterministic inclusion/exclusion rules deduplicate."""
    text = (
        "Build a three-page website with online payment. "
        "We need five separate pages. Also keep it 3 pages, not 5 pages. "
        "No online payment is required."
    )

    def fake_extractor(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="Three-page website",
                    proposed_status="confirmed",
                    quote="three-page website",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="Five separate pages",
                    proposed_status="confirmed",
                    quote="five separate pages",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    summary="Online payment",
                    proposed_status="confirmed",
                    quote="with online payment",
                ),
                CandidateItem(
                    category=RequirementCategory.EXCLUSION,
                    summary="Excluded: online payment",
                    proposed_status="confirmed",
                    quote="No online payment is required",
                    is_exclusion=True,
                ),
            ],
            contradictions=[
                CandidateContradiction(
                    topic="Page count",
                    quote_a="3 pages",
                    quote_b="5 pages",
                    explanation="Repeated conflicting page counts.",
                ),
                CandidateContradiction(
                    topic="Online payment conflict",
                    quote_a="with online payment",
                    quote_b="No online payment is required",
                    explanation="Payment both requested and excluded.",
                ),
            ],
        )

    result = run_analysis_pipeline(text, ProjectType.WEBSITE, extractor_fn=fake_extractor)
    # Only 2 unique conflicts: 1 page-count + 1 online-payment incl/excl
    assert len(result.contradictions) == 2
    assert result.confirmed == []
    contradiction_questions = [
        q for q in result.client_questions if "contradiction" in q.reason.lower()
    ]
    assert len(contradiction_questions) == 2


def test_contradiction_resolution_via_client_reply_loop_without_checklist_key():
    """Resolving a contradiction via Client Reply Loop clears blocked unclear items even without checklist_key."""
    initial_text = "Build a three-page website. We need five separate pages for home, menu, gallery, contact and about."

    def fake_initial(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    checklist_key=None,  # Intentionally omitted on one conflicting item
                    summary="Three-page website",
                    proposed_status="confirmed",
                    quote="three-page website",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="Five separate pages",
                    proposed_status="confirmed",
                    quote="five separate pages",
                ),
            ]
        )

    initial = run_analysis_pipeline(initial_text, ProjectType.WEBSITE, extractor_fn=fake_initial)
    assert len(initial.contradictions) == 1
    assert len(initial.unclear) == 2

    reply_text = "Confirmed: we need five separate pages (Home, Menu, Gallery, Contact, About)."

    def fake_reply(orig: str, reply: str, topics: list[str], ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="Five separate pages: Home, Menu, Gallery, Contact, About",
                    proposed_status="confirmed",
                    quote="five separate pages (Home, Menu, Gallery, Contact, About)",
                )
            ]
        )

    updated = run_reply_pipeline(
        ReplyRequest(
            original_request=initial.original_request,
            project_type=initial.project_type,
            client_reply=reply_text,
            previous_confirmed=initial.confirmed,
            previous_unclear=initial.unclear,
            previous_missing=initial.missing,
            previous_needs_review=initial.needs_review,
            previous_contradictions=initial.contradictions,
        ),
        reply_extractor_fn=fake_reply,
    )

    assert all(flag.resolved for flag in updated.contradictions)
    assert updated.unclear == []
    assert any("Five separate pages" in c.summary for c in updated.confirmed)
    assert not any("contradiction" in q.reason.lower() for q in updated.client_questions)
