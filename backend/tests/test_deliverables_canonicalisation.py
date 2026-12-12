"""Regression tests for safe umbrella-deliverable canonicalisation."""

from app.pipeline import run_analysis_pipeline
from app.schemas import (
    CandidateExtractionResponse,
    CandidateItem,
    ProjectType,
    RequirementCategory,
)


def test_deliverables_vague_bakery_keeps_single_umbrella():
    text = "Build a modern website for my bakery as soon as possible."

    def fake_extractor(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    summary="Build a website",
                    proposed_status="confirmed",
                    quote="website",
                ),
                CandidateItem(
                    category=RequirementCategory.STYLE,
                    summary="Modern style",
                    proposed_status="unclear",
                    quote="modern",
                ),
            ]
        )

    result = run_analysis_pipeline(text, ProjectType.WEBSITE, extractor_fn=fake_extractor)
    assert [d.label for d in result.deliverables_checklist] == ["Build a website"]


def test_deliverables_detailed_bakery_drops_contextual_bakery_website_wrapper():
    text = (
        "Build a bakery website with Home, Menu, About, and Contact pages, "
        "product browsing, and online ordering."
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
                    summary="Home, Menu, About, and Contact pages",
                    proposed_status="confirmed",
                    quote="Home, Menu, About, and Contact pages",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="features",
                    summary="Product browsing",
                    proposed_status="confirmed",
                    quote="product browsing",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="features",
                    summary="Online ordering",
                    proposed_status="confirmed",
                    quote="online ordering",
                ),
            ]
        )

    result = run_analysis_pipeline(text, ProjectType.WEBSITE, extractor_fn=fake_extractor)
    labels = [d.label for d in result.deliverables_checklist]
    assert "Bakery website" not in labels
    assert labels == ["Home, Menu, About, and Contact pages", "Product browsing", "Online ordering"]


def test_deliverables_mobile_friendly_bakery_drops_umbrella_wrapper_consistently():
    text = (
        "Build a mobile-friendly bakery website with Home, Menu, About, and Contact pages. "
        "Support delivery and pickup, UPI payment, and order confirmation."
    )

    def fake_extractor(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    summary="Build a mobile-friendly bakery website",
                    proposed_status="confirmed",
                    quote="website",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="Four pages: Home, Menu, About, Contact",
                    proposed_status="confirmed",
                    quote="Home, Menu, About, and Contact pages",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="features",
                    summary="Delivery and pickup support",
                    proposed_status="confirmed",
                    quote="delivery and pickup",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="features",
                    summary="UPI payment feature",
                    proposed_status="confirmed",
                    quote="UPI payment",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="features",
                    summary="Order confirmation feature",
                    proposed_status="confirmed",
                    quote="order confirmation",
                ),
            ]
        )

    result = run_analysis_pipeline(text, ProjectType.WEBSITE, extractor_fn=fake_extractor)
    labels = [d.label for d in result.deliverables_checklist]
    assert "Build a mobile-friendly bakery website" not in labels
    assert labels == [
        "Four pages: Home, Menu, About, Contact",
        "Delivery and pickup support",
        "UPI payment feature",
        "Order confirmation feature",
    ]
    assert any(u.quote == "mobile-friendly" for u in result.unclear)


def test_deliverables_website_with_standalone_logo_and_integrations_preserved():
    text = (
        "Build a bakery website with logo design, payment integration, "
        "WhatsApp integration, and a photo gallery."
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
                    category=RequirementCategory.DELIVERABLE,
                    summary="Logo design",
                    proposed_status="confirmed",
                    quote="logo design",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="features",
                    summary="Payment integration",
                    proposed_status="confirmed",
                    quote="payment integration",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="features",
                    summary="WhatsApp integration",
                    proposed_status="confirmed",
                    quote="WhatsApp integration",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="features",
                    summary="Photo gallery",
                    proposed_status="confirmed",
                    quote="photo gallery",
                ),
            ]
        )

    result = run_analysis_pipeline(text, ProjectType.WEBSITE, extractor_fn=fake_extractor)
    labels = [d.label for d in result.deliverables_checklist]
    assert "Bakery website" not in labels
    assert labels == ["Logo design", "Payment integration", "WhatsApp integration", "Photo gallery"]


def test_deliverables_single_generic_website_only_preserved():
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
                    category=RequirementCategory.EXCLUSION,
                    summary="No online payment is required",
                    proposed_status="confirmed",
                    quote="No online payment is required",
                    is_exclusion=True,
                ),
            ]
        )

    result = run_analysis_pipeline(text, ProjectType.WEBSITE, extractor_fn=fake_extractor)
    assert [d.label for d in result.deliverables_checklist] == ["Bakery website"]
