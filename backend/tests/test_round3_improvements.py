"""Round 3 automated tests for Improvements 1, 2, and 3 plus reliability edge cases."""

from fastapi.testclient import TestClient

from app.main import app
from app.pipeline import run_analysis_pipeline
from app.reply_processor import run_reply_pipeline
from app.schemas import (
    CandidateContradiction,
    CandidateExtractionResponse,
    CandidateItem,
    ProjectType,
    ReplyRequest,
    RequirementCategory,
    RequirementStatus,
)
from app.verifier import has_explicit_acceptance_criteria


# ---------------------------------------------------------------------------
# Improvement 1: Project-Type-Specific Intelligent Brief Generation
# ---------------------------------------------------------------------------

def test_round3_imp1_mobile_app_workflow_has_no_website_fields_or_questions():
    text = (
        "Build a mobile app for Android and iOS with Login, Home, and Booking screens, "
        "push notifications, and offline caching, published on Play Store and App Store."
    )

    def fake_extractor(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.CONSTRAINT,
                    checklist_key="platforms",
                    summary="Android and iOS platforms",
                    proposed_status="confirmed",
                    quote="Android and iOS",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="screens",
                    summary="Login, Home, and Booking screens",
                    proposed_status="confirmed",
                    quote="Login, Home, and Booking screens",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="features",
                    summary="Push notifications and offline caching",
                    proposed_status="confirmed",
                    quote="push notifications, and offline caching",
                ),
                CandidateItem(
                    category=RequirementCategory.CONSTRAINT,
                    checklist_key="app_deployment",
                    summary="Publish on Play Store and App Store",
                    proposed_status="confirmed",
                    quote="Play Store and App Store",
                ),
            ]
        )

    result = run_analysis_pipeline(text, ProjectType.MOBILE_APP, extractor_fn=fake_extractor)
    brief_keys = [f.key for f in result.brief_fields]
    assert "platforms" in brief_keys
    assert "screens" in brief_keys
    assert "app_deployment" in brief_keys
    assert "pages" not in brief_keys
    assert "hosting_and_domain" not in brief_keys

    missing_keys = {m.checklist_key for m in result.missing}
    assert "hosting_and_domain" not in missing_keys
    assert "pages" not in missing_keys
    assert not any("domain name and hosting" in q.question.lower() for q in result.client_questions)


def test_round3_imp1_design_project_workflow_uses_design_fields_and_checklists():
    text = "Design a brand kit, SVG logo, and 6 Figma screens using our navy and teal palette."

    def fake_extractor(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    checklist_key="design_deliverables",
                    summary="Brand kit, SVG logo, and Figma screens",
                    proposed_status="confirmed",
                    quote="brand kit, SVG logo, and 6 Figma screens",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="target_screens_or_assets",
                    summary="6 Figma screens",
                    proposed_status="confirmed",
                    quote="6 Figma screens",
                ),
                CandidateItem(
                    category=RequirementCategory.STYLE,
                    checklist_key="brand_guidelines",
                    summary="Navy and teal colour palette",
                    proposed_status="confirmed",
                    quote="navy and teal palette",
                ),
            ]
        )

    result = run_analysis_pipeline(text, ProjectType.DESIGN_PROJECT, extractor_fn=fake_extractor)
    brief_keys = [f.key for f in result.brief_fields]
    assert {"design_deliverables", "target_screens_or_assets", "brand_guidelines"} <= set(brief_keys)
    assert "pages" not in brief_keys
    assert "hosting_and_domain" not in brief_keys

    brief_map = {f.key: f for f in result.brief_fields}
    assert brief_map["brand_guidelines"].is_confirmed is True
    assert "navy and teal" in brief_map["brand_guidelines"].value.lower()


# ---------------------------------------------------------------------------
# Improvement 2: Advanced Evidence-Verified Client Reply Loop
# ---------------------------------------------------------------------------

def test_round3_imp2_dod_phrasings_and_please_proceed_negative_control():
    assert has_explicit_acceptance_criteria("The project is complete when all five pages work on mobile.") is True
    assert has_explicit_acceptance_criteria("The application must pass all checkout tests.") is True
    assert has_explicit_acceptance_criteria("Delivery is accepted after approval of all design screens.") is True
    assert has_explicit_acceptance_criteria("Looks good, please proceed.") is False
    assert has_explicit_acceptance_criteria("Please proceed with the build.") is False


def test_round3_imp2_reply_resolves_dod_preserves_year_deduplicates_and_traces_question():
    initial_text = (
        "Build a bakery website with Home, Menu, About, and Contact pages. "
        "Launch by 15 February. Budget is ₹25,000."
    )

    def fake_initial(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="Home, Menu, About, Contact pages",
                    proposed_status="confirmed",
                    quote="Home, Menu, About, and Contact pages",
                ),
                CandidateItem(
                    category=RequirementCategory.DATE,
                    checklist_key="deadline",
                    summary="Launch by 15 February",
                    proposed_status="confirmed",
                    quote="Launch by 15 February",
                ),
                CandidateItem(
                    category=RequirementCategory.BUDGET,
                    checklist_key="budget",
                    summary="Budget ₹25,000",
                    proposed_status="confirmed",
                    quote="Budget is ₹25,000",
                ),
            ]
        )

    initial = run_analysis_pipeline(initial_text, ProjectType.WEBSITE, extractor_fn=fake_initial)
    assert any(m.checklist_key == "definition_of_done" for m in initial.missing)

    # First, test a vague "please proceed" reply -> must NOT verify Definition of Done
    vague_reply_res = run_reply_pipeline(
        ReplyRequest(
            original_request=initial.original_request,
            project_type=initial.project_type,
            client_reply="Looks good, please proceed.",
            previous_confirmed=initial.confirmed,
            previous_unclear=initial.unclear,
            previous_missing=initial.missing,
            previous_needs_review=initial.needs_review,
            previous_contradictions=initial.contradictions,
        ),
        reply_extractor_fn=lambda o, r, t, p: CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.CONSTRAINT,
                    checklist_key="definition_of_done",
                    summary="Client said please proceed",
                    proposed_status="confirmed",
                    quote="Looks good, please proceed.",
                )
            ]
        ),
    )
    vague_brief = {f.key: f for f in vague_reply_res.brief_fields}
    assert vague_brief["definition_of_done"].is_confirmed is False
    assert vague_brief["definition_of_done"].value == "To be confirmed"
    assert any(m.checklist_key == "definition_of_done" for m in vague_reply_res.missing)

    # Now send explicit DoD + full year date + repeated budget
    reply_text = (
        "Launch by 15 February 2027. Our budget is ₹25,000. "
        "The website will be considered complete when all four pages work correctly, "
        "customers can place orders and complete test payments, and we approve the final website."
    )

    def fake_reply(orig: str, reply: str, topics: list[str], ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.DATE,
                    checklist_key="deadline",
                    summary="Launch by 15 February",  # Year omitted by AI -> verifier must preserve 2027!
                    proposed_status="confirmed",
                    quote="Launch by 15 February",
                ),
                CandidateItem(
                    category=RequirementCategory.BUDGET,
                    checklist_key="budget",
                    summary="₹25,000 budget",
                    proposed_status="confirmed",
                    quote="budget is ₹25,000",
                ),
                CandidateItem(
                    category=RequirementCategory.CONSTRAINT,
                    checklist_key=None,  # Even if AI forgets checklist_key, verifier promotes DoD!
                    summary="All four pages work, test payments pass, and final website approved",
                    proposed_status="confirmed",
                    quote="The website will be considered complete when all four pages work correctly, customers can place orders and complete test payments, and we approve the final website.",
                ),
            ]
        )

    req_payload = ReplyRequest(
        original_request=initial.original_request,
        project_type=initial.project_type,
        client_reply=reply_text,
        previous_confirmed=initial.confirmed,
        previous_unclear=initial.unclear,
        previous_missing=initial.missing,
        previous_needs_review=initial.needs_review,
        previous_contradictions=initial.contradictions,
    )
    updated = run_reply_pipeline(req_payload, reply_extractor_fn=fake_reply)

    brief_map = {f.key: f for f in updated.brief_fields}
    assert brief_map["definition_of_done"].is_confirmed is True
    assert "All four pages work" in brief_map["definition_of_done"].value
    assert not any(m.checklist_key == "definition_of_done" for m in updated.missing)
    assert not any(q.related_checklist_key == "definition_of_done" for q in updated.client_questions)

    # Full date year preserved and consolidated in brief (no duplicate "15 February; 15 February 2027")
    assert "15 February 2027" in brief_map["deadline"].value
    assert brief_map["deadline"].value.count("15 February") == 1
    # Budget consolidated without duplicating ₹25,000
    assert brief_map["budget"].value.count("25,000") == 1

    # Evidence traceability: both original and reply items preserved, reply DoD cites resolved question
    dod_confirmed = next(c for c in updated.confirmed if c.checklist_key == "definition_of_done")
    assert dod_confirmed.evidence_source == "reply"
    assert dod_confirmed.related_question is not None
    assert "sign-off" in dod_confirmed.related_question.lower()

    # Duplicate reply submission must not duplicate confirmed items
    repeated = run_reply_pipeline(
        ReplyRequest(
            original_request=updated.original_request,
            project_type=updated.project_type,
            client_reply=reply_text,
            previous_confirmed=updated.confirmed,
            previous_unclear=updated.unclear,
            previous_missing=updated.missing,
            previous_needs_review=updated.needs_review,
            previous_contradictions=updated.contradictions,
        ),
        reply_extractor_fn=fake_reply,
    )
    assert len(repeated.confirmed) == len(updated.confirmed)
    assert repeated.resolved_count == 0


# ---------------------------------------------------------------------------
# Improvement 3: Intelligent Contradiction Detection & False-Positive Guard
# ---------------------------------------------------------------------------

def test_round3_imp3_genuine_pricing_and_launch_window_contradictions():
    text = (
        "Build a fitness app. The application must be free for users, "
        "but users must pay a mandatory subscription. "
        "It must launch before 15 February, and launch after 1 March."
    )

    def fake_extractor(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.CONSTRAINT,
                    summary="App must be free",
                    proposed_status="confirmed",
                    quote="must be free",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    summary="Mandatory subscription",
                    proposed_status="confirmed",
                    quote="users must pay a mandatory subscription",
                ),
                CandidateItem(
                    category=RequirementCategory.DATE,
                    checklist_key="deadline",
                    summary="Launch before 15 February",
                    proposed_status="confirmed",
                    quote="launch before 15 February",
                ),
                CandidateItem(
                    category=RequirementCategory.DATE,
                    checklist_key="deadline",
                    summary="Launch after 1 March",
                    proposed_status="confirmed",
                    quote="launch after 1 March",
                ),
            ]
        )

    result = run_analysis_pipeline(text, ProjectType.MOBILE_APP, extractor_fn=fake_extractor)
    assert len(result.contradictions) == 2
    topics = " | ".join(f.topic.lower() for f in result.contradictions)
    assert "pricing" in topics
    assert "timeline" in topics
    assert result.confirmed == []
    assert len(result.unclear) == 4


def test_round3_imp3_no_false_contradiction_for_enquiry_form_and_no_online_payment():
    """
    Regression: 'The client wants an online enquiry form. No online payment is required.'
    must NEVER be flagged as a contradiction, even if AI proposes one.
    """
    text = "Build a bakery website. The client wants an online enquiry form. No online payment is required."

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
                    checklist_key="features",
                    summary="Online enquiry form",
                    proposed_status="confirmed",
                    quote="online enquiry form",
                ),
                CandidateItem(
                    category=RequirementCategory.EXCLUSION,
                    summary="No online payment is required",
                    proposed_status="confirmed",
                    quote="No online payment is required",
                    is_exclusion=True,
                ),
            ],
            contradictions=[
                # Simulate noisy AI proposing a bogus conflict between form and no online payment
                CandidateContradiction(
                    topic="Online capability",
                    quote_a="online enquiry form",
                    quote_b="No online payment is required",
                    explanation="Both mention online.",
                )
            ],
        )

    result = run_analysis_pipeline(text, ProjectType.WEBSITE, extractor_fn=fake_extractor)
    assert result.contradictions == []
    assert len(result.confirmed) == 3
    assert [d.label for d in result.deliverables_checklist] == ["Online enquiry form"]


def test_round3_api_invalid_project_type_and_whitespace_rejected():
    client = TestClient(app)
    bad_type = client.post(
        "/api/analyze",
        json={"request_text": "Build a bakery website.", "project_type": "invalid_type"},
    )
    assert bad_type.status_code == 422

    blank = client.post(
        "/api/analyze",
        json={"request_text": "     ", "project_type": "website"},
    )
    assert blank.status_code == 400


def test_round3_generic_budget_and_date_labels_consolidated_with_specific_values():
    from app.generator import build_brief_fields
    from app.schemas import VerifiedRequirement

    items = [
        VerifiedRequirement(
            id="r1",
            category=RequirementCategory.BUDGET,
            checklist_key="budget",
            summary="Budget",
            status=RequirementStatus.CONFIRMED,
            quote="budget",
            reason="Verified quote.",
        ),
        VerifiedRequirement(
            id="r2",
            category=RequirementCategory.BUDGET,
            checklist_key="budget",
            summary="Budget ₹25,000",
            status=RequirementStatus.CONFIRMED,
            quote="Budget is ₹25,000",
            reason="Verified quote.",
        ),
        VerifiedRequirement(
            id="r3",
            category=RequirementCategory.DATE,
            checklist_key="deadline",
            summary="Launch date",
            status=RequirementStatus.CONFIRMED,
            quote="launched",
            reason="Verified quote.",
        ),
        VerifiedRequirement(
            id="r4",
            category=RequirementCategory.DATE,
            checklist_key="deadline",
            summary="Launch by 15 February 2027",
            status=RequirementStatus.CONFIRMED,
            quote="15 February 2027",
            reason="Verified quote.",
        ),
    ]
    fields = {f.key: f.value for f in build_brief_fields(ProjectType.WEBSITE, items)}
    assert fields["budget"] == "Budget ₹25,000"
    assert fields["deadline"] == "Launch by 15 February 2027"
