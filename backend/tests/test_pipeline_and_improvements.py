"""End-to-end backend tests covering Tests 1–6, priority ordering, error handling, and HTTP API."""

from fastapi.testclient import TestClient

from app.config import Settings
from app.extractor import ExtractorConfigError, _call_gemini_structured
from app.main import app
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
    RequirementStatus,
)


def test_scenario_1_bakery_vague_request():
    """TEST 1: 'Build a modern website for my bakery as soon as possible.'"""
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
                    category=RequirementCategory.CONTEXT,
                    summary="Business: bakery",
                    proposed_status="confirmed",
                    quote="for my bakery",
                ),
                CandidateItem(
                    category=RequirementCategory.STYLE,
                    summary="Design style",
                    proposed_status="confirmed",  # Must be downgraded by vague-term guardrail!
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

    assert result.original_request == text
    assert [c.summary for c in result.confirmed] == ["Website", "Business: bakery"]
    assert all(c.span is not None for c in result.confirmed)

    unclear_quotes = {u.quote for u in result.unclear}
    assert unclear_quotes == {"modern", "as soon as possible"}

    missing_keys = {m.checklist_key for m in result.missing}
    assert {"pages", "features", "content", "budget", "definition_of_done", "constraints", "responsibilities"} <= missing_keys
    # Deadline was addressed (unclear), so it must NOT appear as Missing.
    assert "deadline" not in missing_keys

    # Brief must use only verified Confirmed items and label gaps "To be confirmed"
    brief_map = {f.key: f.value for f in result.brief_fields}
    assert "Website" in brief_map["project_overview"]
    assert brief_map["pages"] == "To be confirmed"
    assert brief_map["deadline"] == "To be confirmed"
    assert brief_map["budget"] == "To be confirmed"

    # Deliverables checklist contains only confirmed deliverable
    assert [d.label for d in result.deliverables_checklist] == ["Website"]

    # Questions must be ordered Scope (1) -> Time and Cost (2) -> Style and Polish (3)
    ranks = [q.priority_rank for q in result.client_questions]
    assert ranks == sorted(ranks)
    assert result.client_questions[0].priority == QuestionPriority.SCOPE
    assert result.client_questions[-1].priority == QuestionPriority.STYLE_AND_POLISH


def test_scenario_2_detailed_bakery_request():
    """TEST 2: Detailed 5-page bakery website with date and budget."""
    text = (
        "We need a five-page bakery website with a home page, menu, about page, "
        "contact page and gallery. It should be ready by 30 January. Our budget is ₹25,000."
    )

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
                    checklist_key="pages",
                    summary="Five pages: home page, menu, about page, contact page, gallery",
                    proposed_status="confirmed",
                    quote="five-page bakery website with a home page, menu, about page, contact page and gallery",
                ),
                CandidateItem(
                    category=RequirementCategory.DATE,
                    checklist_key="deadline",
                    summary="Ready by 30 January",
                    proposed_status="confirmed",
                    quote="ready by 30 January",
                ),
                CandidateItem(
                    category=RequirementCategory.BUDGET,
                    checklist_key="budget",
                    summary="Budget of ₹25,000",
                    proposed_status="confirmed",
                    quote="budget is ₹25,000",
                ),
            ]
        )

    result = run_analysis_pipeline(text, ProjectType.WEBSITE, extractor_fn=fake_extractor)

    assert len(result.confirmed) == 4
    assert len(result.unclear) == 0
    assert len(result.contradictions) == 0
    missing_keys = {m.checklist_key for m in result.missing}
    assert "pages" not in missing_keys
    assert "deadline" not in missing_keys
    assert "budget" not in missing_keys
    assert "content" in missing_keys
    assert "definition_of_done" in missing_keys

    brief_map = {f.key: f.value for f in result.brief_fields}
    assert "30 January" in brief_map["deadline"]
    assert "25,000" in brief_map["budget"]
    assert brief_map["content"] == "To be confirmed"


def test_scenario_3_contradiction_detection_blocks_confirmed():
    """TEST 3: 'Build a three-page website. We need five separate pages for home, menu, gallery, contact and about.'"""
    text = (
        "Build a three-page website. We need five separate pages for home, menu, gallery, contact and about."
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
            contradictions=[],  # Even if AI misses it, deterministic Python rule catches it!
        )

    result = run_analysis_pipeline(text, ProjectType.WEBSITE, extractor_fn=fake_extractor)
    assert len(result.contradictions) >= 1
    flag = result.contradictions[0]
    assert flag.quote_a == "three-page"
    assert flag.quote_b == "five separate pages"
    assert flag.span_a is not None and flag.span_b is not None

    # Contradictory items MUST NOT remain Confirmed!
    assert len(result.confirmed) == 0
    assert len(result.unclear) == 2
    assert result.deliverables_checklist == []
    assert any("contradiction" in q.reason.lower() for q in result.client_questions)


def test_scenario_4_minimal_mobile_app_request():
    """TEST 4: 'Create an app.'"""
    text = "Create an app."

    def fake_extractor(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    summary="Mobile application",
                    proposed_status="confirmed",
                    quote="an app",
                )
            ]
        )

    result = run_analysis_pipeline(text, ProjectType.MOBILE_APP, extractor_fn=fake_extractor)
    assert [c.summary for c in result.confirmed] == ["Mobile application"]
    missing_keys = {m.checklist_key for m in result.missing}
    assert "platforms" in missing_keys
    assert "screens" in missing_keys
    assert "budget" in missing_keys
    assert "deadline" in missing_keys


def test_scenario_5_negation_exclusion_not_in_deliverables():
    """TEST 5: 'No online payment is required.'"""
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
                    is_exclusion=False,  # Deliberately simulate AI missing negation!
                ),
            ]
        )

    result = run_analysis_pipeline(text, ProjectType.WEBSITE, extractor_fn=fake_extractor)
    deliv_labels = [d.label for d in result.deliverables_checklist]
    assert deliv_labels == ["Bakery website"]
    assert any(c.is_exclusion and "Excluded:" in c.summary for c in result.confirmed)


def test_scenario_6_client_reply_loop_partial_resolution():
    """TEST 6: Client reply resolves some, but not all, missing requirements."""
    initial_text = "Build a modern website for my bakery as soon as possible."

    def fake_initial(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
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
                    summary="Design style",
                    proposed_status="unclear",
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

    initial_res = run_analysis_pipeline(initial_text, ProjectType.WEBSITE, extractor_fn=fake_initial)

    client_reply = "We need 4 pages: Home, Menu, About, and Contact. Launch by 15 February. We will send all photos."

    def fake_reply(orig: str, reply: str, topics: list[str], ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="4 pages: Home, Menu, About, Contact",
                    proposed_status="confirmed",
                    quote="4 pages: Home, Menu, About, and Contact",
                ),
                CandidateItem(
                    category=RequirementCategory.DATE,
                    checklist_key="deadline",
                    summary="Launch by 15 February",
                    proposed_status="confirmed",
                    quote="Launch by 15 February",
                ),
                CandidateItem(
                    category=RequirementCategory.RESPONSIBILITY,
                    checklist_key="content",
                    summary="Client sends all photos",
                    proposed_status="confirmed",
                    quote="We will send all photos",
                ),
                # Hallucinated budget quote not present in reply -> must go to Needs Review!
                CandidateItem(
                    category=RequirementCategory.BUDGET,
                    checklist_key="budget",
                    summary="Budget $1000",
                    proposed_status="confirmed",
                    quote="budget is $1000",
                ),
            ]
        )

    reply_req = ReplyRequest(
        original_request=initial_res.original_request,
        project_type=initial_res.project_type,
        client_reply=client_reply,
        previous_confirmed=initial_res.confirmed,
        previous_unclear=initial_res.unclear,
        previous_missing=initial_res.missing,
        previous_needs_review=initial_res.needs_review,
        previous_contradictions=initial_res.contradictions,
    )

    updated = run_reply_pipeline(reply_req, reply_extractor_fn=fake_reply)

    assert updated.resolved_count >= 3
    assert any(c.evidence_source == "reply" and "15 February" in c.summary for c in updated.confirmed)
    # 'modern' design style was NOT answered, so it must stay Unclear!
    assert any(u.quote == "modern" for u in updated.unclear)
    # 'budget' was hallucinated -> quarantined to Needs Review and STILL Missing!
    assert any(n.quote == "budget is $1000" for n in updated.needs_review)
    assert any(m.checklist_key == "budget" for m in updated.missing)
    assert any(m.checklist_key == "definition_of_done" for m in updated.missing)

    brief_map = {f.key: f.value for f in updated.brief_fields}
    assert "15 February" in brief_map["deadline"]
    assert brief_map["budget"] == "To be confirmed"


def test_api_fails_loudly_without_fabricating_when_key_missing():
    """Condition 7: Never fabricate analysis when Gemini is unconfigured or fails."""
    empty_settings = Settings(gemini_api_key="")
    try:
        _call_gemini_structured("test", "sys", empty_settings)
        assert False, "Expected ExtractorConfigError"
    except ExtractorConfigError as exc:
        assert exc.status_code == 503


def test_fastapi_health_and_validation_endpoints():
    client = TestClient(app)
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    short_res = client.post("/api/analyze", json={"request_text": "hi", "project_type": "website"})
    assert short_res.status_code == 400


def test_single_page_vs_separate_menu_page_contradiction_and_non_overlapping_highlights():
    text = "Build a one page bakery site with a separate menu page."

    def fake_extractor(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="One page site",
                    proposed_status="confirmed",
                    quote="one page",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="Separate menu page",
                    proposed_status="confirmed",
                    quote="separate menu page",
                ),
            ]
        )

    result = run_analysis_pipeline(text, ProjectType.WEBSITE, extractor_fn=fake_extractor)
    assert len(result.contradictions) == 1
    assert result.contradictions[0].quote_a == "one page"
    assert "separate menu page" in result.contradictions[0].quote_b
    assert result.confirmed == []
    # Highlights must be strictly non-overlapping and sorted
    for i in range(len(result.highlights) - 1):
        assert result.highlights[i]["end"] <= result.highlights[i + 1]["start"]


def test_design_project_checklist_and_brief_fields():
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
    assert "target_screens_or_assets" in missing_keys
    brief_keys = {f.key for f in result.brief_fields}
    assert "design_deliverables" in brief_keys
    assert "target_screens_or_assets" in brief_keys


def test_analyze_endpoint_returns_503_when_api_key_missing(monkeypatch):
    monkeypatch.setattr("app.provider_router.get_settings", lambda: Settings(gemini_api_key=""))
    monkeypatch.setattr("app.extractor.get_settings", lambda: Settings(gemini_api_key=""))
    client = TestClient(app)
    res = client.post(
        "/api/analyze",
        json={"request_text": "Build a modern bakery website", "project_type": "website"},
    )
    assert res.status_code == 503
    assert "GEMINI_API_KEY" in res.json()["detail"]
