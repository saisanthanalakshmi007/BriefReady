"""Comprehensive cross-domain regression tests (Tests A through M) for BriefReady's Universal Requirement Intelligence Engine."""

from fastapi.testclient import TestClient

from app.main import app
from app.pipeline import run_analysis_pipeline
from app.reply_processor import run_reply_pipeline
from app.schemas import (
    CandidateExtractionResponse,
    CandidateItem,
    ProjectType,
    ReplyRequest,
    RequirementCategory,
    RequirementStatus,
)


def test_a_mobile_app_food_delivery_preserves_scope_and_responsibilities():
    text = (
        "Build an Android and iOS food delivery mobile app with user login, restaurant listings, "
        "search, cart, online payment, and live order tracking. Client will provide the logo; "
        "developer will create all app UI designs. Launch by 20 March 2027. Budget is ₹80,000."
    )

    def fake_extractor(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.CONSTRAINT,
                    checklist_key="platforms",
                    summary="Android and iOS",
                    proposed_status="confirmed",
                    quote="Android and iOS",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="features",
                    summary="Login, restaurant listings, search, cart, online payment, order tracking",
                    proposed_status="confirmed",
                    quote="user login, restaurant listings, search, cart, online payment, and live order tracking",
                ),
                CandidateItem(
                    category=RequirementCategory.RESPONSIBILITY,
                    checklist_key="content",
                    summary="Client provides logo",
                    proposed_status="confirmed",
                    quote="Client will provide the logo",
                ),
                CandidateItem(
                    category=RequirementCategory.RESPONSIBILITY,
                    checklist_key="responsibilities",
                    summary="Developer creates all app UI designs",
                    proposed_status="confirmed",
                    quote="developer will create all app UI designs",
                ),
                CandidateItem(
                    category=RequirementCategory.DATE,
                    checklist_key="deadline",
                    summary="Launch by 20 March 2027",
                    proposed_status="confirmed",
                    quote="Launch by 20 March 2027",
                ),
                CandidateItem(
                    category=RequirementCategory.BUDGET,
                    checklist_key="budget",
                    summary="₹80,000",
                    proposed_status="confirmed",
                    quote="Budget is ₹80,000",
                ),
            ]
        )

    res = run_analysis_pipeline(text, ProjectType.MOBILE_APP, extractor_fn=fake_extractor)
    brief_map = {f.key: f for f in res.brief_fields}
    assert brief_map["platforms"].is_confirmed is True
    assert "Android and iOS" in brief_map["platforms"].value
    assert "20 March 2027" in brief_map["deadline"].value
    assert "₹80,000" in brief_map["budget"].value
    assert "Client provides logo" in brief_map["content"].value
    assert "Developer creates all app UI designs" in brief_map["responsibilities"].value

    missing_keys = {m.checklist_key for m in res.missing}
    assert "pages" not in missing_keys
    assert "hosting_and_domain" not in missing_keys
    assert not any("domain name and hosting" in q.question.lower() for q in res.client_questions)

    confirmed_blob = " ".join(c.summary.lower() for c in res.confirmed)
    assert "pickup" not in confirmed_blob
    assert "push notification" not in confirmed_blob
    assert "offline" not in confirmed_blob


def test_b_branding_separates_deliverables_quantities_and_formats():
    text = (
        "Branding project for a clothing brand: design a logo, business card, packaging, "
        "and 5 social media templates. Deliver in AI and PNG formats. "
        "First draft due in 2 weeks. Budget is ₹15,000."
    )

    def fake_extractor(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    checklist_key="design_deliverables",
                    summary="Logo",
                    proposed_status="confirmed",
                    quote="logo",
                ),
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    checklist_key="design_deliverables",
                    summary="Business card",
                    proposed_status="confirmed",
                    quote="business card",
                ),
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    checklist_key="design_deliverables",
                    summary="Packaging",
                    proposed_status="confirmed",
                    quote="packaging",
                ),
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    checklist_key="target_screens_or_assets",
                    summary="5 social media templates",
                    proposed_status="confirmed",
                    quote="5 social media templates",
                ),
                CandidateItem(
                    category=RequirementCategory.CONSTRAINT,
                    checklist_key="design_deliverables",
                    summary="AI and PNG formats",
                    proposed_status="confirmed",
                    quote="AI and PNG formats",
                ),
                CandidateItem(
                    category=RequirementCategory.DATE,
                    checklist_key="deadline",
                    summary="First draft due in 2 weeks",
                    proposed_status="confirmed",
                    quote="First draft due in 2 weeks",
                ),
                CandidateItem(
                    category=RequirementCategory.BUDGET,
                    checklist_key="budget",
                    summary="₹15,000",
                    proposed_status="confirmed",
                    quote="Budget is ₹15,000",
                ),
            ]
        )

    res = run_analysis_pipeline(text, ProjectType.DESIGN_PROJECT, extractor_fn=fake_extractor)
    deliv_labels = [d.label for d in res.deliverables_checklist]
    assert deliv_labels == ["Logo", "Business card", "Packaging", "5 social media templates"]
    assert not any("AI and PNG" in label for label in deliv_labels)

    missing_keys = {m.checklist_key for m in res.missing}
    assert "brand_guidelines" in missing_keys
    assert "pages" not in missing_keys
    assert "platforms" not in missing_keys
    assert "hosting_and_domain" not in missing_keys


def test_c_contradictions_sequencing_and_phased_vs_revised():
    # C1: Budget conflict + ambiguous page-count sequencing + valid launch date
    text = (
        "Build a three-page website. Later, we also need five pages. "
        "Our ₹40,000 total budget is set, though ₹25,000 maximum budget applies. "
        "Launch on 10 March 2027."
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
                    summary="Five pages",
                    proposed_status="confirmed",
                    quote="five pages",
                ),
                CandidateItem(
                    category=RequirementCategory.BUDGET,
                    checklist_key="budget",
                    summary="₹40,000 total budget",
                    proposed_status="confirmed",
                    quote="₹40,000 total budget",
                ),
                CandidateItem(
                    category=RequirementCategory.BUDGET,
                    checklist_key="budget",
                    summary="₹25,000 maximum budget",
                    proposed_status="confirmed",
                    quote="₹25,000 maximum budget",
                ),
                CandidateItem(
                    category=RequirementCategory.DATE,
                    checklist_key="deadline",
                    summary="Launch on 10 March 2027",
                    proposed_status="confirmed",
                    quote="Launch on 10 March 2027",
                ),
            ]
        )

    res = run_analysis_pipeline(text, ProjectType.WEBSITE, extractor_fn=fake_extractor)
    topics = " | ".join(f.topic.lower() for f in res.contradictions)
    assert "budget" in topics
    assert "sequencing" in topics
    # Launch date must remain Confirmed!
    assert any(c.quote == "Launch on 10 March 2027" for c in res.confirmed)

    # C2: Explicit phased delivery must NOT trigger a contradiction
    phased_text = "Build three pages initially. Later, expand the website to five pages."

    def fake_phased(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="Three pages initially",
                    proposed_status="confirmed",
                    quote="three pages",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="Expand to five pages",
                    proposed_status="confirmed",
                    quote="five pages",
                ),
            ]
        )

    phased_res = run_analysis_pipeline(phased_text, ProjectType.WEBSITE, extractor_fn=fake_phased)
    assert phased_res.contradictions == []
    assert len(phased_res.phased) == 2

    # C3: Explicit revision must mark old statement REVISED and keep new statement Confirmed
    rev_text = "We originally planned three pages, but have now changed the scope to five pages."
    rev_res = run_analysis_pipeline(rev_text, ProjectType.WEBSITE, extractor_fn=fake_phased)
    assert rev_res.contradictions == []
    assert len(rev_res.revised) == 1
    assert rev_res.revised[0].previous_quote == "three pages"
    assert any(c.quote == "five pages" for c in rev_res.confirmed)


def test_d_simple_website_no_false_contradictions():
    text = "Build a three-page website with Home, About, and Contact pages. Ready by 30 January 2027. Budget is ₹20,000."

    def fake_extractor(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="3 pages: Home, About, Contact",
                    proposed_status="confirmed",
                    quote="three-page website with Home, About, and Contact pages",
                ),
                CandidateItem(
                    category=RequirementCategory.DATE,
                    checklist_key="deadline",
                    summary="Ready by 30 January 2027",
                    proposed_status="confirmed",
                    quote="Ready by 30 January 2027",
                ),
                CandidateItem(
                    category=RequirementCategory.BUDGET,
                    checklist_key="budget",
                    summary="₹20,000",
                    proposed_status="confirmed",
                    quote="Budget is ₹20,000",
                ),
            ]
        )

    res = run_analysis_pipeline(text, ProjectType.WEBSITE, extractor_fn=fake_extractor)
    assert res.contradictions == []
    assert len(res.confirmed) == 3


def test_e_to_h_universal_domains_software_aiml_marketing_iot():
    # Test E: Software
    sw_res = run_analysis_pipeline(
        "Build an internal HR portal software with payroll and leave modules.",
        ProjectType.WEBSITE,
        extractor_fn=lambda r, p: CandidateExtractionResponse(
            items=[CandidateItem(category=RequirementCategory.DELIVERABLE, summary="HR portal software", proposed_status="confirmed", quote="HR portal software")]
        ),
    )
    assert "software" in sw_res.detected_domains
    assert any(m.checklist_key == "software_modules_roles" for m in sw_res.missing)
    assert not any(m.checklist_key == "design_deliverables" for m in sw_res.missing)

    # Test F: AI/ML
    ml_res = run_analysis_pipeline(
        "Build a machine learning prediction model for customer churn.",
        ProjectType.WEBSITE,
        extractor_fn=lambda r, p: CandidateExtractionResponse(
            items=[CandidateItem(category=RequirementCategory.DELIVERABLE, summary="ML churn prediction model", proposed_status="confirmed", quote="machine learning prediction model")]
        ),
    )
    assert "ai_ml" in ml_res.detected_domains
    ml_missing = {m.checklist_key for m in ml_res.missing}
    assert {"ml_dataset_metrics", "ml_deployment"} <= ml_missing
    assert "pages" not in ml_missing
    assert "hosting_and_domain" not in ml_missing

    # Test G: Digital Marketing
    mkt_res = run_analysis_pipeline(
        "Run a digital marketing and Meta Ads lead generation campaign.",
        ProjectType.DESIGN_PROJECT,
        extractor_fn=lambda r, p: CandidateExtractionResponse(
            items=[CandidateItem(category=RequirementCategory.DELIVERABLE, summary="Meta Ads campaign", proposed_status="confirmed", quote="Meta Ads lead generation campaign")]
        ),
    )
    assert "digital_marketing" in mkt_res.detected_domains
    assert any(m.checklist_key == "marketing_channels_kpis" for m in mkt_res.missing)

    # Test H: Hardware / IoT
    iot_res = run_analysis_pipeline(
        "Build an IoT greenhouse monitor using ESP32 sensors over MQTT.",
        ProjectType.MOBILE_APP,
        extractor_fn=lambda r, p: CandidateExtractionResponse(
            items=[CandidateItem(category=RequirementCategory.DELIVERABLE, summary="IoT greenhouse monitor", proposed_status="confirmed", quote="IoT greenhouse monitor")]
        ),
    )
    assert "iot_hardware" in iot_res.detected_domains
    assert any(m.checklist_key == "iot_hardware_firmware" for m in iot_res.missing)


def test_i_to_k_reply_partial_revision_and_duplicate():
    initial_text = "Build a website with Home and Contact pages. Launch by 15 February."
    initial = run_analysis_pipeline(
        initial_text,
        ProjectType.WEBSITE,
        extractor_fn=lambda r, p: CandidateExtractionResponse(
            items=[
                CandidateItem(category=RequirementCategory.FEATURE, checklist_key="pages", summary="Home and Contact pages", proposed_status="confirmed", quote="Home and Contact pages"),
                CandidateItem(category=RequirementCategory.DATE, checklist_key="deadline", summary="Launch by 15 February", proposed_status="confirmed", quote="Launch by 15 February"),
            ]
        ),
    )

    # Test I + J: Reply revises deadline and leaves budget Missing
    reply_text = "Instead of 15 February, we changed to Launch by 20 March 2027."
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
            previous_revised=initial.revised,
            previous_phased=initial.phased,
        ),
        reply_extractor_fn=lambda o, r, t, p: CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.DATE,
                    checklist_key="deadline",
                    summary="Launch by 20 March 2027",
                    proposed_status="confirmed",
                    quote="Launch by 20 March 2027",
                )
            ]
        ),
    )
    assert len(updated.revised) == 1
    assert updated.revised[0].previous_quote == "Launch by 15 February"
    assert any(c.quote == "Launch by 20 March 2027" for c in updated.confirmed)
    assert any(m.checklist_key == "budget" for m in updated.missing)

    # Test K: Duplicate reply adds 0 duplicates
    dup = run_reply_pipeline(
        ReplyRequest(
            original_request=updated.original_request,
            project_type=updated.project_type,
            client_reply=reply_text,
            previous_confirmed=updated.confirmed,
            previous_unclear=updated.unclear,
            previous_missing=updated.missing,
            previous_needs_review=updated.needs_review,
            previous_contradictions=updated.contradictions,
            previous_revised=updated.revised,
            previous_phased=updated.phased,
        ),
        reply_extractor_fn=lambda o, r, t, p: CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.DATE,
                    checklist_key="deadline",
                    summary="Launch by 20 March 2027",
                    proposed_status="confirmed",
                    quote="Launch by 20 March 2027",
                )
            ]
        ),
    )
    assert len(dup.confirmed) == len(updated.confirmed)
    assert dup.resolved_count == 0


def test_l_and_m_false_positives_and_api_validation():
    # Test L: Unrelated numbers & dates do not trigger false contradictions
    res = run_analysis_pipeline(
        "Create 5 social media templates in 2 weeks for ₹15,000. Support 3 user roles.",
        ProjectType.DESIGN_PROJECT,
        extractor_fn=lambda r, p: CandidateExtractionResponse(
            items=[
                CandidateItem(category=RequirementCategory.DELIVERABLE, checklist_key="target_screens_or_assets", summary="5 social media templates", proposed_status="confirmed", quote="5 social media templates"),
                CandidateItem(category=RequirementCategory.DATE, checklist_key="deadline", summary="2 weeks", proposed_status="confirmed", quote="2 weeks"),
                CandidateItem(category=RequirementCategory.BUDGET, checklist_key="budget", summary="₹15,000", proposed_status="confirmed", quote="₹15,000"),
            ]
        ),
    )
    assert res.contradictions == []

    # Test M: API validation safety
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    assert client.post("/api/analyze", json={"request_text": "   ", "project_type": "website"}).status_code == 400
    assert client.post("/api/analyze", json={"request_text": "a" * 8001, "project_type": "website"}).status_code == 400


def test_comma_contrast_does_not_negate_preceding_positive_and_ai_does_not_override_revision():
    from app.schemas import CandidateContradiction

    # 1. "We need exactly three pages, not five." -> "exactly three pages" stays positive Confirmed (not Excluded)
    text_e = "We need exactly three pages, not five."
    res_e = run_analysis_pipeline(
        text_e,
        ProjectType.WEBSITE,
        extractor_fn=lambda r, p: CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="Three pages",
                    proposed_status="confirmed",
                    quote="exactly three pages",
                ),
                CandidateItem(
                    category=RequirementCategory.EXCLUSION,
                    summary="Exclude five pages",
                    proposed_status="confirmed",
                    quote="not five",
                    is_exclusion=True,
                ),
            ]
        ),
    )
    three_item = next(c for c in res_e.confirmed if c.quote == "exactly three pages")
    assert three_item.is_exclusion is False
    assert three_item.summary == "Three pages"

    # 2. Explicit revision with noisy AI contradiction -> 0 contradictions, 1 Revised, 1 Confirmed
    text_d = "We originally planned three pages, but have changed the requirement to five pages."
    res_d = run_analysis_pipeline(
        text_d,
        ProjectType.WEBSITE,
        extractor_fn=lambda r, p: CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="Three pages",
                    proposed_status="confirmed",
                    quote="three pages",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="Five pages",
                    proposed_status="confirmed",
                    quote="five pages",
                ),
            ],
            contradictions=[
                CandidateContradiction(
                    topic="Number of pages",
                    quote_a="three pages",
                    quote_b="five pages",
                    explanation="AI flagged conflict despite explicit revision.",
                )
            ],
        ),
    )
    assert res_d.contradictions == []
    assert len(res_d.revised) == 1
    assert any(c.quote == "five pages" for c in res_d.confirmed)


def test_c_budget_conflict_phased_and_exclusion_preserved():
    # 1. Test C budget conflict: "The total budget is ₹40,000, but the maximum amount we can spend is ₹25,000."
    budget_text = "The total budget is ₹40,000, but the maximum amount we can spend is ₹25,000."
    res_budget = run_analysis_pipeline(
        budget_text,
        ProjectType.WEBSITE,
        extractor_fn=lambda r, p: CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.BUDGET,
                    checklist_key="budget",
                    summary="Total budget ₹40,000",
                    proposed_status="confirmed",
                    quote="total budget is ₹40,000",
                ),
                CandidateItem(
                    category=RequirementCategory.BUDGET,
                    checklist_key="budget",
                    summary="Maximum spend ₹25,000",
                    proposed_status="confirmed",
                    quote="maximum amount we can spend is ₹25,000",
                ),
            ]
        ),
    )
    assert len(res_budget.contradictions) == 1
    flag = res_budget.contradictions[0]
    assert "40,000" in flag.quote_a and "25,000" in flag.quote_b
    assert not any(c.checklist_key == "budget" for c in res_budget.confirmed)
    assert len([u for u in res_budget.unclear if u.checklist_key == "budget"]) == 2
    budget_field = next(f for f in res_budget.brief_fields if f.key == "budget")
    assert budget_field.is_confirmed is False
    assert budget_field.value == "To be confirmed"
    budget_questions = [q for q in res_budget.client_questions if q.related_checklist_key == "budget" or "40,000" in q.question]
    assert len(budget_questions) == 1

    # 2. Phased delivery preserved: "Build three pages initially and add two more in the second phase."
    phased_text = "Build three pages initially and add two more in the second phase."
    res_phased = run_analysis_pipeline(
        phased_text,
        ProjectType.WEBSITE,
        extractor_fn=lambda r, p: CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="Three pages initially",
                    proposed_status="confirmed",
                    quote="three pages initially",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="Add two more in the second phase",
                    proposed_status="confirmed",
                    quote="add two more in the second phase",
                ),
            ]
        ),
    )
    assert res_phased.contradictions == []
    assert len(res_phased.phased) == 2

    # 3. Exclusion preserved: "We need exactly three pages, not five."
    excl_text = "We need exactly three pages, not five."
    res_excl = run_analysis_pipeline(
        excl_text,
        ProjectType.WEBSITE,
        extractor_fn=lambda r, p: CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="Three pages",
                    proposed_status="confirmed",
                    quote="three pages",
                    is_exclusion=False,
                ),
                CandidateItem(
                    category=RequirementCategory.EXCLUSION,
                    checklist_key="constraints",
                    summary="Exclude five pages",
                    proposed_status="confirmed",
                    quote="not five",
                    is_exclusion=True,
                ),
            ]
        ),
    )
    assert res_excl.contradictions == []
    assert any(c.quote == "three pages" and not c.is_exclusion for c in res_excl.confirmed)
    assert any(c.quote == "not five" and c.is_exclusion for c in res_excl.confirmed)
