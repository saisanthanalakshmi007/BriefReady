"""Regression tests for Round 2 defects (Fixes 1-3)."""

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


def test_fix1_generic_website_never_satisfies_pages_and_pruned_when_specific_pages_exist():
    """
    'Build a website' (quote='website') must NEVER populate Pages / Structure or satisfy
    the pages checklist, and must be pruned from Deliverables when specific pages exist.
    """
    vague_text = "Build a modern website for my bakery as soon as possible."

    def fake_vague_extractor(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    checklist_key="pages",  # Flawed LLM classification
                    summary="Build a website",
                    proposed_status="confirmed",
                    quote="website",
                ),
                CandidateItem(
                    category=RequirementCategory.CONTEXT,
                    summary="Bakery context",
                    proposed_status="confirmed",
                    quote="for my bakery",
                ),
            ]
        )

    vague_res = run_analysis_pipeline(vague_text, ProjectType.WEBSITE, extractor_fn=fake_vague_extractor)
    brief_map = {f.key: f for f in vague_res.brief_fields}
    assert brief_map["pages"].is_confirmed is False
    assert brief_map["pages"].value == "To be confirmed"
    assert any(m.checklist_key == "pages" for m in vague_res.missing)
    assert [d.label for d in vague_res.deliverables_checklist] == ["Build a website"]

    detailed_text = (
        "Build a mobile-friendly bakery website with Home, Menu, About, and Contact pages."
    )

    def fake_detailed_extractor(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    checklist_key="pages",
                    summary="Build a website",
                    proposed_status="confirmed",
                    quote="website",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="Home page",
                    proposed_status="confirmed",
                    quote="Home",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="Menu page",
                    proposed_status="confirmed",
                    quote="Menu",
                ),
            ]
        )

    detailed_res = run_analysis_pipeline(
        detailed_text, ProjectType.WEBSITE, extractor_fn=fake_detailed_extractor
    )
    deliv_labels = [d.label for d in detailed_res.deliverables_checklist]
    assert "Build a website" not in deliv_labels
    assert deliv_labels == ["Home page", "Menu page"]


def test_fix2_client_reply_hostinger_maps_to_hosting_and_quarantines_misattributed_content():
    """
    A Hostinger domain/hosting reply must map to hosting_and_domain (not constraints),
    and a misattributed 'content' claim on that quote must be quarantined to Needs Review.
    """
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

    reply_text = (
        "We already own domain and hosting on Hostinger. Use Razorpay gateway for UPI payments. "
        "Delivery within 5 km radius, WhatsApp order confirmation. Budget is ₹25,000, launch by 30 January."
    )

    def fake_reply(orig: str, reply: str, topics: list[str], ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                # Simulated Groq misattribution: claims content using Hostinger quote
                CandidateItem(
                    category=RequirementCategory.RESPONSIBILITY,
                    checklist_key="content",
                    summary="The client will provide all text, photos, or media assets.",
                    proposed_status="confirmed",
                    quote="We already own domain and hosting on Hostinger.",
                ),
                # Simulated Groq tagging Hostinger as constraints instead of hosting_and_domain
                CandidateItem(
                    category=RequirementCategory.CONSTRAINT,
                    checklist_key="constraints",
                    summary="Domain and hosting already owned on Hostinger.",
                    proposed_status="confirmed",
                    quote="We already own domain and hosting on Hostinger.",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="features",
                    summary="UPI payment via Razorpay gateway",
                    proposed_status="confirmed",
                    quote="Use Razorpay gateway for UPI payments",
                ),
                CandidateItem(
                    category=RequirementCategory.BUDGET,
                    checklist_key="budget",
                    summary="₹25,000 budget",
                    proposed_status="confirmed",
                    quote="Budget is ₹25,000",
                ),
                CandidateItem(
                    category=RequirementCategory.DATE,
                    checklist_key="deadline",
                    summary="Launch by 30 January",
                    proposed_status="confirmed",
                    quote="launch by 30 January",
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

    # Misattributed content claim must be quarantined to Needs Review
    assert any("text, photos, or media" in nr.summary for nr in updated.needs_review)

    # Content and Constraints must still be Missing; hosting_and_domain must be resolved
    missing_keys = {m.checklist_key for m in updated.missing}
    assert "content" in missing_keys
    assert "constraints" in missing_keys
    assert "hosting_and_domain" not in missing_keys

    brief_map = {f.key: f for f in updated.brief_fields}
    assert brief_map["content"].is_confirmed is False
    assert brief_map["content"].value == "To be confirmed"
    assert brief_map["hosting_and_domain"].is_confirmed is True
    assert "Hostinger" in brief_map["hosting_and_domain"].value

    # Verified reply item must point to exact character span in client_reply
    hosting_item = next(c for c in updated.confirmed if "Hostinger" in c.summary)
    assert hosting_item.span is not None
    assert hosting_item.span.source == "reply"
    assert reply_text[hosting_item.span.start : hosting_item.span.end] == hosting_item.quote


def test_fix3_consistent_mobile_friendly_extraction_across_repeated_runs():
    """
    Even if an LLM omits 'mobile-friendly' on some runs and includes it on others,
    the deterministic pipeline must consistently surface 'mobile-friendly' in Unclear
    with an exact quote/span and Scope priority.
    """
    text = (
        "Build a mobile-friendly bakery website with Home, Menu, About, and Contact pages. "
        "Support delivery and pickup, UPI payment, and order confirmation."
    )

    def extractor_omitting_mobile(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="Home, Menu, About, Contact pages",
                    proposed_status="confirmed",
                    quote="Home, Menu, About, and Contact pages",
                ),
            ]
        )

    def extractor_including_mobile(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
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
                    category=RequirementCategory.STYLE,
                    summary="Mobile-friendly design",
                    proposed_status="unclear",
                    quote="mobile-friendly",
                ),
            ]
        )

    runs = [
        run_analysis_pipeline(text, ProjectType.WEBSITE, extractor_fn=extractor_omitting_mobile),
        run_analysis_pipeline(text, ProjectType.WEBSITE, extractor_fn=extractor_omitting_mobile),
        run_analysis_pipeline(text, ProjectType.WEBSITE, extractor_fn=extractor_including_mobile),
    ]

    for res in runs:
        mobile_items = [u for u in res.unclear if u.quote == "mobile-friendly"]
        assert len(mobile_items) == 1
        assert mobile_items[0].span is not None
        assert text[mobile_items[0].span.start : mobile_items[0].span.end] == "mobile-friendly"
        mobile_qs = [q for q in res.client_questions if "mobile-friendly" in q.question.lower()]
        assert len(mobile_qs) == 1
        assert mobile_qs[0].priority == QuestionPriority.SCOPE
