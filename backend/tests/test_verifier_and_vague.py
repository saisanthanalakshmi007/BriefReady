"""Automated tests for deterministic quote verification, vague terms, negation guard, and checklists."""

from app.checklists import find_missing_checklist_items
from app.schemas import (
    CandidateItem,
    ProjectType,
    RequirementCategory,
    RequirementStatus,
)
from app.vague_terms import detect_vague_terms
from app.verifier import find_quote_span, verify_candidate_item


def test_exact_quote_verification_and_character_spans():
    request = "Build a modern website for my bakery as soon as possible."
    candidate = CandidateItem(
        category=RequirementCategory.DELIVERABLE,
        summary="A website is needed",
        proposed_status="confirmed",
        quote="website",
        reason="Client explicitly asks for a website.",
    )
    verified = verify_candidate_item(candidate, request, "item-1")
    assert verified.status == RequirementStatus.CONFIRMED
    assert verified.quote == "website"
    assert verified.span is not None
    assert request[verified.span.start : verified.span.end] == "website"


def test_unverified_quote_is_quarantined_to_needs_review():
    request = "Build a modern website for my bakery as soon as possible."
    hallucinated = CandidateItem(
        category=RequirementCategory.FEATURE,
        checklist_key="features",
        summary="Online payment checkout",
        proposed_status="confirmed",
        quote="stripe payment integration",
        reason="Guessed by AI",
    )
    verified = verify_candidate_item(hallucinated, request, "item-2")
    assert verified.status == RequirementStatus.NEEDS_REVIEW
    assert verified.span is None


def test_vague_term_downgrades_confirmed_to_unclear():
    request = "Build a modern website for my bakery as soon as possible."
    modern_candidate = CandidateItem(
        category=RequirementCategory.STYLE,
        summary="Modern visual design",
        proposed_status="confirmed",  # Even if AI proposes confirmed, backend must downgrade!
        quote="modern",
        reason="Design style",
    )
    verified = verify_candidate_item(modern_candidate, request, "item-3")
    assert verified.status == RequirementStatus.UNCLEAR
    assert "modern" in verified.vague_terms
    assert verified.clarification_question is not None

    asap_rules = detect_vague_terms("as soon as possible")
    assert len(asap_rules) == 1
    assert asap_rules[0].term == "as soon as possible"


def test_smart_quote_and_whitespace_normalization_recovers_exact_span():
    request = "We want a ‘simple’   contact   page."
    result = find_quote_span(request, "'simple' contact page")
    assert result is not None
    exact_quote, span = result
    assert exact_quote == "‘simple’   contact   page"
    assert request[span.start : span.end] == exact_quote


def test_negation_protection_prevents_excluded_feature_becoming_deliverable():
    request = "Build a bakery site. No online payment is required."
    # Simulate an AI mistake where it quotes 'online payment' as a positive feature.
    bad_ai_candidate = CandidateItem(
        category=RequirementCategory.FEATURE,
        summary="Online payment",
        proposed_status="confirmed",
        quote="online payment",
        is_exclusion=False,
    )
    verified = verify_candidate_item(bad_ai_candidate, request, "item-4")
    assert verified.is_exclusion is True
    assert verified.category == RequirementCategory.EXCLUSION
    assert "Excluded:" in verified.summary


def test_project_type_checklists_change_missing_decisions():
    request = "Build a mobile app."
    deliverable = verify_candidate_item(
        CandidateItem(
            category=RequirementCategory.DELIVERABLE,
            summary="Mobile app",
            proposed_status="confirmed",
            quote="mobile app",
        ),
        request,
        "item-5",
    )
    web_missing = {m.key for m in find_missing_checklist_items(ProjectType.WEBSITE, [deliverable])}
    app_missing = {m.key for m in find_missing_checklist_items(ProjectType.MOBILE_APP, [deliverable])}
    design_missing = {m.key for m in find_missing_checklist_items(ProjectType.DESIGN_PROJECT, [deliverable])}

    assert "pages" in web_missing
    assert "platforms" in app_missing and "screens" in app_missing
    assert "design_deliverables" in design_missing
