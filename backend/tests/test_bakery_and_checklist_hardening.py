"""Regression tests for operational clarifications, Definition of Done guardrails, and checklist hardening."""

from app.pipeline import run_analysis_pipeline
from app.reply_processor import run_reply_pipeline
from app.schemas import (
    CandidateExtractionResponse,
    CandidateItem,
    ProjectType,
    QuestionPriority,
    ReplyRequest,
    RequirementCategory,
)
from app.verifier import has_explicit_acceptance_criteria


def test_1_vague_bakery_request_preserves_single_website_deliverable_and_missing():
    text = "Build a modern website for my bakery as soon as possible."

    def fake_extractor(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    summary="Website",
                    proposed_status="confirmed",
                    quote="website",
                ),
                CandidateItem(
                    category=RequirementCategory.STYLE,
                    summary="Modern style",
                    proposed_status="confirmed",
                    quote="modern",
                ),
                CandidateItem(
                    category=RequirementCategory.DATE,
                    checklist_key="deadline",
                    summary="Deadline",
                    proposed_status="unclear",
                    quote="as soon as possible",
                ),
            ]
        )

    result = run_analysis_pipeline(text, ProjectType.WEBSITE, extractor_fn=fake_extractor)
    assert [d.label for d in result.deliverables_checklist] == ["Website"]
    missing_keys = {m.checklist_key for m in result.missing}
    assert {"pages", "features", "hosting_and_domain", "constraints", "content", "budget", "responsibilities", "definition_of_done"} <= missing_keys
    assert "deadline" not in missing_keys


def test_2_detailed_bakery_request_operational_gaps_dod_guard_and_no_generic_deliverables():
    text = (
        "Build a mobile-friendly bakery website with Home, Menu, About, and Contact pages. "
        "Support delivery and pickup, UPI payment, and order confirmation."
    )

    def fake_extractor(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                # Generic wrappers that should be pruned when specific items exist
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    checklist_key="definition_of_done",  # Flawed LLM tag: must NOT verify DoD!
                    summary="Website",
                    proposed_status="confirmed",
                    quote="website",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="Website pages",
                    proposed_status="confirmed",
                    quote="pages",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="4 pages: Home, Menu, About, Contact",
                    proposed_status="confirmed",
                    quote="Home, Menu, About, and Contact pages",
                ),
                CandidateItem(
                    category=RequirementCategory.STYLE,  # Even if tagged STYLE, mobile-friendly must be Scope!
                    checklist_key="constraints",
                    summary="Mobile-friendly layout",
                    proposed_status="confirmed",
                    quote="mobile-friendly",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="features",
                    summary="Delivery and pickup",
                    proposed_status="confirmed",
                    quote="delivery and pickup",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="features",
                    summary="UPI payment",
                    proposed_status="confirmed",
                    quote="UPI payment",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="features",
                    summary="Order confirmation",
                    proposed_status="confirmed",
                    quote="order confirmation",
                ),
            ]
        )

    result = run_analysis_pipeline(text, ProjectType.WEBSITE, extractor_fn=fake_extractor)

    # 1. Definition of Done MUST NOT be Verified
    brief_map = {f.key: f for f in result.brief_fields}
    assert brief_map["definition_of_done"].is_confirmed is False
    assert brief_map["definition_of_done"].value == "To be confirmed"
    assert brief_map["hosting_and_domain"].is_confirmed is False
    assert brief_map["hosting_and_domain"].value == "To be confirmed"

    # 2. Missing checklist includes hosting_and_domain, constraints, responsibilities, definition_of_done, content, budget, deadline
    missing_keys = {m.checklist_key for m in result.missing}
    assert {
        "hosting_and_domain",
        "constraints",
        "content",
        "deadline",
        "budget",
        "responsibilities",
        "definition_of_done",
    } <= missing_keys

    # 3. mobile-friendly is in Unclear (not rejected to Needs Review), with concrete Scope question
    assert result.needs_review == []
    mobile_item = next(u for u in result.unclear if u.quote == "mobile-friendly")
    assert mobile_item.span is not None
    assert "devices" in (mobile_item.clarification_question or "").lower()
    mobile_q = next(q for q in result.client_questions if "mobile-friendly" in q.question.lower())
    assert mobile_q.priority == QuestionPriority.SCOPE

    # 4. Operational implementation gaps appear in Unclear & Client Questions while features stay Confirmed
    confirmed_summaries = {c.summary for c in result.confirmed}
    assert {"Delivery and pickup", "UPI payment", "Order confirmation"} <= confirmed_summaries

    unclear_summaries = {u.summary for u in result.unclear}
    assert "Payment processing implementation details" in unclear_summaries
    assert "Delivery and pickup operational rules" in unclear_summaries
    assert "Order confirmation delivery method" in unclear_summaries

    # 5. Deliverables checklist excludes generic "Website" and "Website pages"
    deliv_labels = [d.label for d in result.deliverables_checklist]
    assert "Website" not in deliv_labels
    assert "Website pages" not in deliv_labels
    assert "4 pages: Home, Menu, About, Contact" in deliv_labels
    assert "UPI payment" in deliv_labels


def test_3_contradicting_page_counts_preserved():
    text = "Build a three-page website. We need five separate pages for home, menu, gallery, contact and about."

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
            ]
        )

    result = run_analysis_pipeline(text, ProjectType.WEBSITE, extractor_fn=fake_extractor)
    assert len(result.contradictions) == 1
    assert result.confirmed == []
    assert len(result.unclear) == 2


def test_4_excluded_payment_does_not_trigger_payment_operational_question():
    text = "Build a bakery website. No online payment is required."

    def fake_extractor(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    summary="Bakery website",
                    proposed_status="confirmed",
                    quote="bakery website",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="constraints",
                    summary="Online payment",
                    proposed_status="confirmed",
                    quote="online payment",
                    is_exclusion=False,
                ),
            ]
        )

    result = run_analysis_pipeline(text, ProjectType.WEBSITE, extractor_fn=fake_extractor)
    assert [d.label for d in result.deliverables_checklist] == ["Bakery website"]
    assert not any("payment processing" in u.summary.lower() for u in result.unclear)
    missing_keys = {m.checklist_key for m in result.missing}
    assert "hosting_and_domain" in missing_keys
    assert "constraints" in missing_keys
    assert "definition_of_done" in missing_keys


def test_5_minimal_mobile_app_checklist_has_no_website_hosting_item():
    text = "Create an app."

    def fake_extractor(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    checklist_key="definition_of_done",  # Flawed tag must not mark DoD Verified
                    summary="Mobile application",
                    proposed_status="confirmed",
                    quote="an app",
                )
            ]
        )

    result = run_analysis_pipeline(text, ProjectType.MOBILE_APP, extractor_fn=fake_extractor)
    missing_keys = {m.checklist_key for m in result.missing}
    assert {"platforms", "screens", "definition_of_done", "constraints"} <= missing_keys
    assert "hosting_and_domain" not in missing_keys
    brief_map = {f.key: f for f in result.brief_fields}
    assert brief_map["definition_of_done"].is_confirmed is False


def test_6_design_project_checklist_has_no_website_hosting_item():
    text = "Design a logo and Figma wireframes for our cafe."

    def fake_extractor(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    checklist_key="design_deliverables",
                    summary="Logo and Figma wireframes",
                    proposed_status="confirmed",
                    quote="logo and Figma wireframes",
                )
            ]
        )

    result = run_analysis_pipeline(text, ProjectType.DESIGN_PROJECT, extractor_fn=fake_extractor)
    missing_keys = {m.checklist_key for m in result.missing}
    assert "design_deliverables" not in missing_keys
    assert {"target_screens_or_assets", "definition_of_done"} <= missing_keys
    assert "hosting_and_domain" not in missing_keys


def test_7_and_8_client_reply_resolves_operational_hosting_and_explicit_acceptance_criteria():
    assert has_explicit_acceptance_criteria("Build a website.") is False
    assert has_explicit_acceptance_criteria("Ready by 30 January.") is False
    assert has_explicit_acceptance_criteria(
        "Acceptance criteria: all 4 pages tested on mobile and desktop with final client sign-off."
    ) is True

    initial_text = "Build a bakery website with UPI payment."

    def fake_initial(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    summary="Bakery website",
                    proposed_status="confirmed",
                    quote="bakery website",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="features",
                    summary="UPI payment",
                    proposed_status="confirmed",
                    quote="UPI payment",
                ),
            ]
        )

    initial = run_analysis_pipeline(initial_text, ProjectType.WEBSITE, extractor_fn=fake_initial)
    assert any("Payment processing" in u.summary for u in initial.unclear)
    assert any(m.checklist_key == "definition_of_done" for m in initial.missing)
    assert any(m.checklist_key == "hosting_and_domain" for m in initial.missing)

    reply_text = (
        "Use Razorpay gateway for UPI payments. We already own domain and hosting on Hostinger. "
        "Acceptance criteria: all pages tested on phone and desktop with final client sign-off."
    )

    def fake_reply(orig: str, reply: str, topics: list[str], ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="features",
                    summary="Razorpay gateway for UPI payments",
                    proposed_status="confirmed",
                    quote="Use Razorpay gateway for UPI payments",
                ),
                CandidateItem(
                    category=RequirementCategory.CONSTRAINT,
                    checklist_key="hosting_and_domain",
                    summary="Client owns domain and hosting on Hostinger",
                    proposed_status="confirmed",
                    quote="We already own domain and hosting on Hostinger",
                ),
                CandidateItem(
                    category=RequirementCategory.CONSTRAINT,
                    checklist_key="definition_of_done",
                    summary="All pages tested on phone and desktop with final client sign-off",
                    proposed_status="confirmed",
                    quote="Acceptance criteria: all pages tested on phone and desktop with final client sign-off",
                ),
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

    assert not any("Payment processing" in u.summary for u in updated.unclear)
    updated_missing_keys = {m.checklist_key for m in updated.missing}
    assert "hosting_and_domain" not in updated_missing_keys
    assert "definition_of_done" not in updated_missing_keys

    brief_map = {f.key: f for f in updated.brief_fields}
    assert brief_map["hosting_and_domain"].is_confirmed is True
    assert "Hostinger" in brief_map["hosting_and_domain"].value
    assert brief_map["definition_of_done"].is_confirmed is True
    assert "sign-off" in brief_map["definition_of_done"].value
