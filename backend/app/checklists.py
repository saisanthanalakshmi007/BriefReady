"""Predefined decision checklists for Website, Mobile App, and Design Projects (Improvement 3)."""

import re
from dataclasses import dataclass

from app.schemas import ProjectType, QuestionPriority, RequirementCategory, VerifiedRequirement
from app.verifier import (
    has_explicit_acceptance_criteria,
    has_explicit_content_evidence,
    has_explicit_hosting_evidence,
    has_explicit_page_details,
)


@dataclass(frozen=True)
class ChecklistItemDefinition:
    """Single predefined decision that must be checked against verified requirements."""

    key: str
    title: str
    missing_summary: str
    question: str
    priority: QuestionPriority
    priority_reason: str
    brief_field_label: str | None = None
    keywords: tuple[str, ...] = ()
    matching_categories: tuple[RequirementCategory, ...] = ()


_COMMON_CORE_ITEMS: dict[str, ChecklistItemDefinition] = {
    "features": ChecklistItemDefinition(
        key="features",
        title="Core features & functionality",
        missing_summary="Required features and user actions are not specified.",
        question="Which specific features or user actions must be included (for example, forms, search, booking, or payments)?",
        priority=QuestionPriority.SCOPE,
        priority_reason="Defines what functionality must be designed and built.",
        keywords=("feature", "form", "login", "payment", "ordering", "order", "booking", "search", "cart", "checkout", "notification", "dashboard", "gallery", "menu"),
        matching_categories=(RequirementCategory.FEATURE,),
    ),
    "content": ChecklistItemDefinition(
        key="content",
        title="Content, copy & media assets",
        missing_summary="Who provides text, photos, or media assets is not stated.",
        question="Who will provide the text copy, photos, logo, and other media assets?",
        priority=QuestionPriority.TIME_AND_COST,
        priority_reason="Content preparation delays timelines and changes whether copywriting/design is in scope.",
        brief_field_label="Content & Assets",
        keywords=("content", "copy", "text copy", "copywriting", "photo", "photos", "image", "images", "logo", "assets", "media", "branding", "illustrations"),
    ),
    "deadline": ChecklistItemDefinition(
        key="deadline",
        title="Target deadline or launch date",
        missing_summary="No concrete launch date or timeline is stated.",
        question="What specific calendar date do you need this completed or launched by?",
        priority=QuestionPriority.TIME_AND_COST,
        priority_reason="Determines scheduling, capacity, and whether phased delivery is required.",
        brief_field_label="Target Deadline",
        keywords=("deadline", "date", "launch", "ready by", "due", "by end of", "timeline", "schedule", "january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december", "within a week", "weeks", "months"),
        matching_categories=(RequirementCategory.DATE,),
    ),
    "budget": ChecklistItemDefinition(
        key="budget",
        title="Budget or spending range",
        missing_summary="No project budget or price range is stated.",
        question="What budget range have you allocated for this project?",
        priority=QuestionPriority.TIME_AND_COST,
        priority_reason="Determines feasible scope, customisation depth, and technical approach.",
        brief_field_label="Budget",
        keywords=("budget", "price", "cost", "spend", "$", "₹", "rs", "inr", "usd", "eur", "£"),
        matching_categories=(RequirementCategory.BUDGET,),
    ),
    "definition_of_done": ChecklistItemDefinition(
        key="definition_of_done",
        title="Definition of done & acceptance criteria",
        missing_summary="How completion will be reviewed and approved ('definition of done') is missing.",
        question="What needs to be true for you to consider the project finished and ready for sign-off?",
        priority=QuestionPriority.TIME_AND_COST,
        priority_reason="Prevents late scope disputes by agreeing on clear sign-off criteria upfront.",
        brief_field_label="Definition of Done",
        keywords=("definition of done", "acceptance criteria", "acceptance test", "sign-off", "sign off", "considered complete", "considered done", "launch criteria"),
    ),
    "constraints": ChecklistItemDefinition(
        key="constraints",
        title="Technical constraints & integrations",
        missing_summary="Technical constraints (platforms, stack, browser support, or integration rules) are not specified.",
        question="Are there any technical constraints, required platforms/CMS, browser requirements, or integrations to include or avoid?",
        priority=QuestionPriority.SCOPE,
        priority_reason="Technical constraints and integrations shape architecture before work starts.",
        brief_field_label="Constraints & Exclusions",
        keywords=("constraint", "platform", "cms", "wordpress", "react", "shopify", "wix", "webflow", "integration", "integrations", "api", "browser", "wcag", "accessibility", "offline", "security", "compliance"),
    ),
    "responsibilities": ChecklistItemDefinition(
        key="responsibilities",
        title="Roles & responsibilities",
        missing_summary="Client vs. builder responsibilities (setup, accounts, approvals, maintenance) are not defined.",
        question="Who will handle account setup, hosting/publishing credentials, reviews, and post-launch updates?",
        priority=QuestionPriority.TIME_AND_COST,
        priority_reason="Clarifies ownership of third-party accounts, approvals, and ongoing tasks.",
        brief_field_label="Responsibilities",
        keywords=("responsible", "responsibility", "client provides", "we will provide", "you will", "maintain", "manage", "owner", "hosting account"),
        matching_categories=(RequirementCategory.RESPONSIBILITY,),
    ),
}

PROJECT_TYPE_CHECKLISTS: dict[ProjectType, tuple[ChecklistItemDefinition, ...]] = {
    ProjectType.WEBSITE: (
        ChecklistItemDefinition(
            key="pages",
            title="Website pages & structure",
            missing_summary="Exact number and names of website pages are missing.",
            question="How many pages do you need, and which specific pages should be included (e.g., Home, Menu, About, Contact)?",
            priority=QuestionPriority.SCOPE,
            priority_reason="Page count and structure directly determine total build scope.",
            brief_field_label="Pages / Structure",
            keywords=("page", "pages", "home", "about", "contact", "menu", "gallery", "landing", "section", "sections"),
        ),
        _COMMON_CORE_ITEMS["features"],
        ChecklistItemDefinition(
            key="hosting_and_domain",
            title="Hosting, domain & deployment",
            missing_summary="Domain ownership, web hosting setup, and deployment responsibilities are not specified.",
            question="Do you already own a domain name and hosting plan, or do you need domain and hosting setup included?",
            priority=QuestionPriority.SCOPE,
            priority_reason="Hosting, domain access, and deployment environment affect architecture and launch readiness.",
            brief_field_label="Hosting & Domain",
            keywords=("hosting", "domain", "dns", "ssl", "server", "netlify", "vercel", "cpanel", "godaddy", "namecheap", "hostinger"),
        ),
        _COMMON_CORE_ITEMS["constraints"],
        _COMMON_CORE_ITEMS["content"],
        _COMMON_CORE_ITEMS["deadline"],
        _COMMON_CORE_ITEMS["budget"],
        _COMMON_CORE_ITEMS["responsibilities"],
        _COMMON_CORE_ITEMS["definition_of_done"],
    ),
    ProjectType.MOBILE_APP: (
        ChecklistItemDefinition(
            key="platforms",
            title="Target mobile platforms (iOS / Android)",
            missing_summary="Target mobile platforms (iOS, Android, or both) are not specified.",
            question="Does the app need to run on iOS, Android, or both platforms?",
            priority=QuestionPriority.SCOPE,
            priority_reason="Supporting both iOS and Android vs. a single platform changes architecture and effort.",
            brief_field_label="Target Platforms",
            keywords=("ios", "android", "iphone", "ipad", "cross-platform", "cross platform", "react native", "flutter", "play store", "app store"),
        ),
        ChecklistItemDefinition(
            key="screens",
            title="Key app screens & user flows",
            missing_summary="Specific screens and user flows in the mobile app are missing.",
            question="What are the main screens and user flows needed in the app (e.g., onboarding, home feed, profile, settings)?",
            priority=QuestionPriority.SCOPE,
            priority_reason="Screen count and navigation flows define the core product scope.",
            brief_field_label="Screens / Flows",
            keywords=("screen", "screens", "flow", "flows", "onboarding", "tab", "profile", "feed", "navigation"),
        ),
        _COMMON_CORE_ITEMS["features"],
        _COMMON_CORE_ITEMS["constraints"],
        _COMMON_CORE_ITEMS["content"],
        _COMMON_CORE_ITEMS["deadline"],
        _COMMON_CORE_ITEMS["budget"],
        _COMMON_CORE_ITEMS["responsibilities"],
        _COMMON_CORE_ITEMS["definition_of_done"],
    ),
    ProjectType.DESIGN_PROJECT: (
        ChecklistItemDefinition(
            key="design_deliverables",
            title="Design deliverables & formats",
            missing_summary="Specific design deliverables (wireframes, mockups, logo, brand kit, file formats) are missing.",
            question="Which exact design deliverables and file formats do you need (e.g., Figma files, SVG/PNG exports, wireframes, or full UI kit)?",
            priority=QuestionPriority.SCOPE,
            priority_reason="Determines the exact artifacts and file formats to be produced.",
            brief_field_label="Design Deliverables",
            keywords=("figma", "wireframe", "wireframes", "mockup", "mockups", "prototype", "brand kit", "style guide", "svg", "pdf", "logo", "ui kit", "design system"),
        ),
        ChecklistItemDefinition(
            key="target_screens_or_assets",
            title="Number of screens, pages, or brand assets",
            missing_summary="The number of screens, pages, or asset variations to design is missing.",
            question="How many screens, pages, or asset variations need to be designed?",
            priority=QuestionPriority.SCOPE,
            priority_reason="Asset count directly governs design effort and revision cycles.",
            brief_field_label="Asset / Screen Count",
            keywords=("screen", "screens", "page", "pages", "variation", "variations", "concept", "concepts", "banner", "post", "slide"),
        ),
        _COMMON_CORE_ITEMS["features"],
        _COMMON_CORE_ITEMS["constraints"],
        _COMMON_CORE_ITEMS["content"],
        _COMMON_CORE_ITEMS["deadline"],
        _COMMON_CORE_ITEMS["budget"],
        _COMMON_CORE_ITEMS["responsibilities"],
        _COMMON_CORE_ITEMS["definition_of_done"],
    ),
}


def get_checklist_for_project_type(project_type: ProjectType) -> tuple[ChecklistItemDefinition, ...]:
    """Return the predefined decision checklist for the selected project type."""
    return PROJECT_TYPE_CHECKLISTS[project_type]


def _item_covers_checklist_key(
    item: VerifiedRequirement,
    definition: ChecklistItemDefinition,
) -> bool:
    """Determine whether a verified Confirmed or Unclear item already addresses a checklist topic."""
    # Definition of Done is ONLY satisfied when the verified quote explicitly states acceptance/sign-off criteria.
    if definition.key == "definition_of_done":
        return has_explicit_acceptance_criteria(item.quote)

    # Content/assets is ONLY satisfied when the verified quote actually mentions content, text copy, photos, logo, or media.
    if definition.key == "content":
        return has_explicit_content_evidence(item.quote)

    # Generic deliverables ("website", "Build a website", "an app") must not cover pages/screens/assets.
    if definition.key in ("pages", "screens", "target_screens_or_assets") and not has_explicit_page_details(
        item.quote, item.summary
    ):
        return False

    combined_text = f"{item.summary} {item.quote or ''}".lower()

    # A responsive UI cue ("mobile-friendly"), pure hosting/domain statement, or an unrelated feature exclusion
    # ("No online payment") must not mark all technical constraints/integrations as covered.
    if definition.key == "constraints":
        if has_explicit_hosting_evidence(item.quote) and not any(
            kw in combined_text for kw in ("cms", "wordpress", "react", "shopify", "integration", "api", "browser", "wcag", "security")
        ):
            return False
        if any(term in combined_text for term in ("mobile-friendly", "mobile friendly", "responsive")):
            if not any(kw in combined_text for kw in ("cms", "wordpress", "react", "shopify", "integration", "api", "browser", "wcag", "security")):
                return False
        if item.is_exclusion:
            return any(
                kw in combined_text
                for kw in ("integration", "integrations", "api", "platform", "cms", "wordpress", "react", "shopify", "login", "auth", "database", "third-party")
            )

    if item.checklist_key and item.checklist_key.strip().lower() == definition.key:
        return True

    # Handle synonyms between project-type keys and common keys.
    if definition.key in ("screens", "target_screens_or_assets") and item.checklist_key == "pages":
        return True
    if definition.key == "design_deliverables" and item.category == RequirementCategory.DELIVERABLE:
        # Only count as covering design_deliverables if concrete format/artifact keywords appear.
        if any(kw in combined_text for kw in definition.keywords):
            return True

    if definition.matching_categories and item.category in definition.matching_categories:
        # Careful: do not mark 'pages' as covered by a generic 'website' deliverable!
        return True

    for kw in definition.keywords:
        if re.search(rf"(?<!\w){re.escape(kw.strip())}(?!\w)", combined_text):
            return True

    return False


def find_missing_checklist_items(
    project_type: ProjectType,
    verified_items: list[VerifiedRequirement],
) -> list[ChecklistItemDefinition]:
    """
    Compare verified Confirmed + Unclear items against the predefined decision checklist.
    Only items with NO coverage are returned as Missing.
    (Needs Review items do NOT satisfy checklist coverage because their quotes are unverified.)
    """
    # Only items with verified quotes (Confirmed or Unclear) can settle or partially address a checklist point.
    active_items = [
        item
        for item in verified_items
        if item.span is not None and item.status.value in ("Confirmed", "Unclear")
    ]

    missing: list[ChecklistItemDefinition] = []
    for definition in get_checklist_for_project_type(project_type):
        covered = any(_item_covers_checklist_key(item, definition) for item in active_items)
        if not covered:
            missing.append(definition)

    return missing
