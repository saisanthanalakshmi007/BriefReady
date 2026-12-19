"""Regression tests for Final Round 3 QA Corrections (Tests 1 through 7)."""

from app.pipeline import run_analysis_pipeline
from app.reply_processor import run_reply_pipeline
from app.schemas import (
    CandidateExtractionResponse,
    CandidateItem,
    ProjectType,
    ReplyRequest,
    RequirementCategory,
)


def test_qa1_clothing_store_website_includes_products_page_and_no_ecommerce_invention():
    text = (
        "Build a clothing store website with Home, About, Products and Contact pages. "
        "Budget ₹40,000. Launch by 15 February 2027."
    )
    res = run_analysis_pipeline(
        text,
        ProjectType.WEBSITE,
        extractor_fn=lambda r, p: CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.CONTEXT,
                    checklist_key=None,
                    summary="Clothing store website",
                    proposed_status="confirmed",
                    quote="clothing store website",
                ),
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    checklist_key="pages",
                    summary="Home page",
                    proposed_status="confirmed",
                    quote="Home",
                ),
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    checklist_key="pages",
                    summary="About page",
                    proposed_status="confirmed",
                    quote="About",
                ),
                # Simulate LLM omitting checklist_key on Products
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    checklist_key=None,
                    summary="Products",
                    proposed_status="confirmed",
                    quote="Products",
                ),
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    checklist_key="pages",
                    summary="Contact page",
                    proposed_status="confirmed",
                    quote="Contact pages",
                ),
                CandidateItem(
                    category=RequirementCategory.BUDGET,
                    checklist_key="budget",
                    summary="Budget ₹40,000",
                    proposed_status="confirmed",
                    quote="Budget ₹40,000",
                ),
                CandidateItem(
                    category=RequirementCategory.DATE,
                    checklist_key="deadline",
                    summary="Launch by 15 February 2027",
                    proposed_status="confirmed",
                    quote="Launch by 15 February 2027",
                ),
            ]
        ),
    )
    assert res.detected_domains == ["website"]
    pages_field = next(f for f in res.brief_fields if f.key == "pages")
    assert pages_field.is_confirmed is True
    for page in ("Home", "About", "Products", "Contact"):
        assert page in pages_field.value
    deliv_labels = " ".join(d.label for d in res.deliverables_checklist)
    assert "Products" in deliv_labels
    assert "cart" not in deliv_labels.lower()
    assert "checkout" not in deliv_labels.lower()


def test_qa2_mobile_app_platforms_deployment_guard_and_no_pickup_assumption():
    text = (
        "Build an Android and iOS food delivery app with login, restaurant listings, "
        "cart, online payment and order tracking. Budget ₹2,00,000."
    )
    res = run_analysis_pipeline(
        text,
        ProjectType.MOBILE_APP,
        extractor_fn=lambda r, p: CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.CONTEXT,
                    # Simulate LLM misclassifying Android and iOS as app_deployment
                    checklist_key="app_deployment",
                    summary="Android and iOS platforms",
                    proposed_status="confirmed",
                    quote="Android and iOS",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="screens",
                    summary="User login",
                    proposed_status="confirmed",
                    quote="login",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="features",
                    summary="Restaurant listings",
                    proposed_status="confirmed",
                    quote="restaurant listings",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="features",
                    summary="Shopping cart",
                    proposed_status="confirmed",
                    quote="cart",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="features",
                    summary="Online payment",
                    proposed_status="confirmed",
                    quote="online payment",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="features",
                    summary="Order tracking",
                    proposed_status="confirmed",
                    quote="order tracking",
                ),
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    checklist_key=None,
                    summary="Food delivery app",
                    proposed_status="confirmed",
                    quote="food delivery app",
                ),
                CandidateItem(
                    category=RequirementCategory.BUDGET,
                    checklist_key="budget",
                    summary="Budget ₹2,00,000",
                    proposed_status="confirmed",
                    quote="Budget ₹2,00,000",
                ),
            ]
        ),
    )
    platforms_field = next(f for f in res.brief_fields if f.key == "platforms")
    assert platforms_field.is_confirmed is True
    assert "Android and iOS" in platforms_field.value

    deploy_field = next(f for f in res.brief_fields if f.key == "app_deployment")
    assert deploy_field.is_confirmed is False
    assert deploy_field.value == "To be confirmed"
    assert any(m.checklist_key == "app_deployment" for m in res.missing)

    # Delivery question must not assume pickup when pickup is not mentioned
    delivery_qs = [u.clarification_question or "" for u in res.unclear if "delivery" in (u.summary or "").lower()]
    assert delivery_qs
    assert all("pickup" not in q.lower() for q in delivery_qs)

    # Payment capability confirmed, implementation details in unclear
    assert any(c.quote == "online payment" for c in res.confirmed)
    assert any("payment" in u.summary.lower() for u in res.unclear)


def test_qa3_design_project_uses_design_template_even_if_mobile_dropdown_selected():
    text = (
        "Design a logo, business card, product packaging and five social media templates "
        "for a new clothing brand. Deliver files in AI and PNG formats. "
        "Budget ₹15,000. First draft within two weeks."
    )
    res = run_analysis_pipeline(
        text,
        # Simulate user leaving Mobile App selected in dropdown
        ProjectType.MOBILE_APP,
        extractor_fn=lambda r, p: CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.CONTEXT,
                    checklist_key=None,
                    summary="New clothing brand",
                    proposed_status="confirmed",
                    quote="new clothing brand",
                ),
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
                    summary="Product packaging",
                    proposed_status="confirmed",
                    quote="product packaging",
                ),
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    checklist_key="design_deliverables",
                    summary="Five social media templates",
                    proposed_status="confirmed",
                    quote="five social media templates",
                ),
                CandidateItem(
                    category=RequirementCategory.CONSTRAINT,
                    checklist_key="constraints",
                    summary="Deliver files in AI and PNG formats",
                    proposed_status="confirmed",
                    quote="AI and PNG formats",
                ),
                CandidateItem(
                    category=RequirementCategory.BUDGET,
                    checklist_key="budget",
                    summary="Budget ₹15,000",
                    proposed_status="confirmed",
                    quote="Budget ₹15,000",
                ),
                CandidateItem(
                    category=RequirementCategory.DATE,
                    checklist_key="deadline",
                    summary="First draft within two weeks",
                    proposed_status="confirmed",
                    quote="First draft within two weeks",
                ),
            ]
        ),
    )
    assert res.detected_domains == ["design_branding"]
    field_labels = [f.label for f in res.brief_fields]
    assert field_labels == [
        "Project Overview",
        "Brand & Design Scope",
        "Social Media Deliverables",
        "File Formats & Delivery Specifications",
        "Brand Guidelines",
        "Design Dimensions and Variations",
        "Concepts and Revision Rounds",
        "First Draft Timeline",
        "Budget",
        "Responsibilities",
        "Definition of Done",
    ]
    social_field = next(f for f in res.brief_fields if f.key == "social_media_deliverables")
    assert "Five social media templates" in social_field.value
    format_field = next(f for f in res.brief_fields if f.key == "file_formats")
    assert "AI and PNG formats" in format_field.value
    assert not any("app store" in q.question.lower() or "screens" in q.question.lower() for q in res.client_questions)


def test_qa4_qa5_qa6_neutral_domain_never_invents_mobile_app():
    # Test 4: Budget conflict with mobile_app dropdown -> neutral general domain
    res4 = run_analysis_pipeline(
        "The total budget is ₹40,000, but the maximum amount we can spend is ₹25,000.",
        ProjectType.MOBILE_APP,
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
    assert res4.detected_domains == ["general"]
    assert not any(f.key in ("platforms", "screens", "app_deployment") for f in res4.brief_fields)
    assert not any(m.checklist_key in ("platforms", "screens", "app_deployment") for m in res4.missing)
    assert len(res4.contradictions) == 1

    # Test 5: Phased delivery -> neutral general domain, phased deliverables in checklist
    res5 = run_analysis_pipeline(
        "Build three pages initially and add two more in the second phase.",
        ProjectType.MOBILE_APP,
        extractor_fn=lambda r, p: CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    checklist_key="pages",
                    summary="Three pages",
                    proposed_status="phased",
                    quote="three pages initially",
                ),
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    checklist_key="pages",
                    summary="Two additional pages",
                    proposed_status="phased",
                    quote="add two more in the second phase",
                ),
            ]
        ),
    )
    assert res5.detected_domains == ["general"]
    assert res5.contradictions == []
    assert len(res5.phased) == 2
    assert len(res5.deliverables_checklist) == 2
    assert any("Phase 1" in d.label for d in res5.deliverables_checklist)
    assert any("Phase 2" in d.label for d in res5.deliverables_checklist)
    pages_field = next(f for f in res5.brief_fields if f.key == "pages")
    assert pages_field.label == "Pages / Deliverables"

    # Test 6: Explicit exclusion -> neutral general domain, no app screens, exclusion kept out of deliverables
    res6 = run_analysis_pipeline(
        "We need exactly three pages, not five.",
        ProjectType.MOBILE_APP,
        extractor_fn=lambda r, p: CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    checklist_key="pages",
                    summary="Exactly three pages",
                    proposed_status="confirmed",
                    quote="three pages",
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
    assert res6.detected_domains == ["general"]
    assert res6.contradictions == []
    assert any(c.quote == "three pages" and not c.is_exclusion for c in res6.confirmed)
    assert any(c.quote == "not five" and c.is_exclusion for c in res6.confirmed)
    assert all("five" not in d.label.lower() for d in res6.deliverables_checklist)
    assert not any(f.key == "screens" for f in res6.brief_fields)


def test_qa7_client_reply_loop_wordpress_content_enquiry_deadline_dod_and_dedup():
    initial_text = "Build a website for a bakery with Home, Menu and Contact pages. Budget ₹30,000."
    initial = run_analysis_pipeline(
        initial_text,
        ProjectType.WEBSITE,
        extractor_fn=lambda r, p: CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    checklist_key="pages",
                    summary="Home, Menu and Contact pages",
                    proposed_status="confirmed",
                    quote="Home, Menu and Contact pages",
                ),
                CandidateItem(
                    category=RequirementCategory.BUDGET,
                    checklist_key="budget",
                    summary="Budget ₹30,000",
                    proposed_status="confirmed",
                    quote="Budget ₹30,000",
                ),
            ]
        ),
    )

    reply_text = (
        "We will use WordPress. The client will provide all photos and text. "
        "Include an enquiry form. The website should launch by 20 February 2027. "
        "The project is complete when all three pages and the enquiry form work correctly."
    )
    reply_items = [
        CandidateItem(
            category=RequirementCategory.CONSTRAINT,
            checklist_key="constraints",
            summary="Use WordPress",
            proposed_status="confirmed",
            quote="WordPress",
        ),
        CandidateItem(
            category=RequirementCategory.RESPONSIBILITY,
            checklist_key="content",
            summary="Client provides all photos and text",
            proposed_status="confirmed",
            quote="client will provide all photos and text",
        ),
        CandidateItem(
            category=RequirementCategory.FEATURE,
            checklist_key="features",
            summary="Enquiry form",
            proposed_status="confirmed",
            quote="enquiry form",
        ),
        CandidateItem(
            category=RequirementCategory.DATE,
            checklist_key="deadline",
            summary="Launch by 20 February",
            proposed_status="confirmed",
            quote="launch by 20 February",
        ),
        CandidateItem(
            category=RequirementCategory.CONSTRAINT,
            checklist_key="definition_of_done",
            summary="All three pages and the enquiry form work correctly",
            proposed_status="confirmed",
            quote="project is complete when all three pages and the enquiry form work correctly",
        ),
    ]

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
        reply_extractor_fn=lambda o, r, t, p: CandidateExtractionResponse(items=reply_items),
    )

    brief_map = {f.key: f for f in updated.brief_fields}
    assert "WordPress" in brief_map["constraints"].value
    assert "photos and text" in brief_map["content"].value
    assert "Enquiry form" in brief_map["features"].value
    assert "20 February 2027" in brief_map["deadline"].value
    assert brief_map["definition_of_done"].is_confirmed is True
    assert "Home, Menu and Contact pages" in brief_map["pages"].value
    assert "₹30,000" in brief_map["budget"].value
    assert not any(m.checklist_key == "definition_of_done" for m in updated.missing)
    # Unanswered hosting_and_domain remains open
    assert any(m.checklist_key == "hosting_and_domain" for m in updated.missing)

    # Duplicate reply produces 0 duplicates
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
        reply_extractor_fn=lambda o, r, t, p: CandidateExtractionResponse(items=reply_items),
    )
    assert len(dup.confirmed) == len(updated.confirmed)
    assert dup.resolved_count == 0
