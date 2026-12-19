"""Predefined decision checklists for Website, Mobile App, and Design Projects (Improvement 3)."""

import re
from dataclasses import dataclass

from app.domains import detect_domains_from_request
from app.schemas import ProjectType, QuestionPriority, RequirementCategory, VerifiedRequirement
from app.verifier import (
    has_explicit_acceptance_criteria,
    has_explicit_app_deployment_evidence,
    has_explicit_content_evidence,
    has_explicit_hosting_evidence,
    has_explicit_page_details,
    is_verified_definition_of_done,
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


@dataclass(frozen=True)
class ProjectTypeProfile:
    """Maintainable per-project-type configuration for extraction prompts, checklists, and brief labels."""

    project_type: ProjectType
    display_name: str
    extraction_focus: str
    allowed_checklist_keys: tuple[str, ...]
    overview_label: str
    features_label: str
    constraints_label: str
    content_label: str
    responsibilities_label: str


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
        ChecklistItemDefinition(
            key="features",
            title="Core mobile app features, push & offline behaviour",
            missing_summary="Required app features (such as authentication, push notifications, offline access, or payments) are not specified.",
            question="Which core features are needed in the mobile app (e.g., login/auth, push notifications, offline mode, APIs, or in-app payments)?",
            priority=QuestionPriority.SCOPE,
            priority_reason="Core mobile capabilities determine API, storage, and client-side engineering scope.",
            brief_field_label="App Features, Push & Offline",
            keywords=("feature", "login", "auth", "push", "notification", "notifications", "offline", "sync", "payment", "booking", "search", "cart", "profile", "tracking", "camera", "gps", "location"),
            matching_categories=(RequirementCategory.FEATURE,),
        ),
        ChecklistItemDefinition(
            key="constraints",
            title="Device permissions, security, storage & API integrations",
            missing_summary="Device permissions, data storage, security rules, or backend API integration constraints are not specified.",
            question="Does the app require specific device permissions (camera, GPS, notifications), offline storage, security standards, or third-party API integrations?",
            priority=QuestionPriority.SCOPE,
            priority_reason="Permissions, security, and API integrations shape mobile architecture before build starts.",
            brief_field_label="Permissions, Security & Integrations",
            keywords=("permission", "permissions", "camera", "gps", "location", "biometric", "security", "encryption", "storage", "sqlite", "firebase", "api", "integration", "integrations", "offline"),
        ),
        ChecklistItemDefinition(
            key="app_deployment",
            title="App Store / Play Store deployment & distribution",
            missing_summary="App store publishing accounts and release distribution requirements (App Store, Google Play, or internal) are not specified.",
            question="Will the app be published to the Apple App Store, Google Play Store, or distributed internally, and who owns the developer accounts?",
            priority=QuestionPriority.SCOPE,
            priority_reason="Store review requirements and developer account ownership affect release timeline and compliance.",
            brief_field_label="App Deployment",
            keywords=("app store", "play store", "google play", "testflight", "apk", "ipa", "publish", "publishing", "developer account", "distribution", "release"),
        ),
        ChecklistItemDefinition(
            key="content",
            title="App copy, icons & media assets",
            missing_summary="Who provides app text copy, icons, illustrations, or media assets is not stated.",
            question="Who will provide the app icon, splash assets, copy, and media content?",
            priority=QuestionPriority.TIME_AND_COST,
            priority_reason="Missing app assets delay store builds and UI implementation.",
            brief_field_label="Content & Brand Assets",
            keywords=("content", "copy", "text copy", "copywriting", "photo", "photos", "image", "images", "logo", "icon", "assets", "media", "branding"),
        ),
        _COMMON_CORE_ITEMS["deadline"],
        _COMMON_CORE_ITEMS["budget"],
        _COMMON_CORE_ITEMS["responsibilities"],
        _COMMON_CORE_ITEMS["definition_of_done"],
    ),
    ProjectType.DESIGN_PROJECT: (
        ChecklistItemDefinition(
            key="design_deliverables",
            title="Brand & design deliverables & formats",
            missing_summary="Specific design deliverables (logo, packaging, templates, brand kit, file formats) are missing.",
            question="Which exact design deliverables and file formats do you need (e.g., AI, SVG, PNG exports, print-ready PDF, or Figma files)?",
            priority=QuestionPriority.SCOPE,
            priority_reason="Determines the exact artifacts and file formats to be produced.",
            brief_field_label="Brand & Design Scope",
            keywords=("figma", "wireframe", "wireframes", "mockup", "mockups", "prototype", "brand kit", "style guide", "svg", "png", "pdf", "logo", "ui kit", "design system", "packaging", "illustrator", "psd", "business card", "social media", "template"),
        ),
        ChecklistItemDefinition(
            key="target_screens_or_assets",
            title="Design dimensions and variations",
            missing_summary="Required asset dimensions, aspect ratios, or layout variations are missing.",
            question="What dimensions, aspect ratios, or asset variations are needed for each design deliverable?",
            priority=QuestionPriority.SCOPE,
            priority_reason="Asset count and dimensions directly govern design effort and revision cycles.",
            brief_field_label="Design Dimensions and Variations",
            keywords=("layout", "layouts", "variation", "variations", "concept", "concepts", "banner", "post", "slide", "dimension", "dimensions", "size", "px", "a4", "aspect ratio"),
        ),
        ChecklistItemDefinition(
            key="brand_guidelines",
            title="Colour, typography, references & brand guidelines",
            missing_summary="Colour palette, typography preferences, reference designs, or existing brand guidelines are not stated.",
            question="Do you have existing brand guidelines, colour/typography preferences, or reference designs we should follow?",
            priority=QuestionPriority.STYLE_AND_POLISH,
            priority_reason="Visual direction and brand rules align design concepts before rounds of revisions.",
            brief_field_label="Brand Guidelines",
            keywords=("color", "colour", "palette", "font", "fonts", "typography", "brand guide", "brand guidelines", "reference", "references", "style", "moodboard"),
        ),
        ChecklistItemDefinition(
            key="features",
            title="Concepts and revision rounds",
            missing_summary="Expected number of initial design concepts or revision rounds is not specified.",
            question="How many initial concepts and revision rounds should be included in the design scope?",
            priority=QuestionPriority.SCOPE,
            priority_reason="Clarifies design iteration boundaries before work starts.",
            brief_field_label="Concepts and Revision Rounds",
            keywords=("revision", "revisions", "iteration", "iterations", "concept", "concepts", "interactive", "prototype", "responsive"),
            matching_categories=(RequirementCategory.FEATURE,),
        ),
        ChecklistItemDefinition(
            key="constraints",
            title="Design tools, print/export & technical constraints",
            missing_summary="Preferred design tools (e.g., Figma, Illustrator), print specs, or technical export constraints are not specified.",
            question="Are there required design tools (e.g., Figma, Adobe Illustrator), print/CMYK specs, or accessibility/export constraints?",
            priority=QuestionPriority.SCOPE,
            priority_reason="Tooling and export constraints affect how final files are built and handed over.",
            brief_field_label="Tools & Constraints",
            keywords=("figma", "illustrator", "photoshop", "canva", "sketch", "xd", "cmyk", "rgb", "dpi", "wcag", "accessibility", "constraint"),
        ),
        ChecklistItemDefinition(
            key="content",
            title="Reference designs, copy & source brand assets",
            missing_summary="Who provides existing logos, product photos, copy, or reference assets is not stated.",
            question="Who will provide existing logos, brand assets, copy text, or reference materials for the design?",
            priority=QuestionPriority.TIME_AND_COST,
            priority_reason="Missing source assets or copy blocks final layout completion.",
            brief_field_label="Reference & Source Assets",
            keywords=("content", "copy", "text copy", "photo", "photos", "image", "images", "logo", "assets", "media", "branding", "reference"),
        ),
        _COMMON_CORE_ITEMS["deadline"],
        _COMMON_CORE_ITEMS["budget"],
        ChecklistItemDefinition(
            key="responsibilities",
            title="Approval workflow & final asset delivery",
            missing_summary="Review/approval workflow and final asset handover responsibilities are not defined.",
            question="Who reviews and approves design milestones, and how should final editable/export assets be delivered?",
            priority=QuestionPriority.TIME_AND_COST,
            priority_reason="Clarifies sign-off ownership and final handover format.",
            brief_field_label="Approval Workflow & Handover",
            keywords=("responsible", "responsibility", "approval", "approve", "review", "feedback", "deliver", "handover", "handoff"),
            matching_categories=(RequirementCategory.RESPONSIBILITY,),
        ),
        _COMMON_CORE_ITEMS["definition_of_done"],
    ),
}

PROJECT_TYPE_PROFILES: dict[ProjectType, ProjectTypeProfile] = {
    ProjectType.WEBSITE: ProjectTypeProfile(
        project_type=ProjectType.WEBSITE,
        display_name="Website",
        extraction_focus=(
            "Focus on website purpose, target audience, specific pages/navigation, functional features "
            "(forms, user roles, authentication, online payments, integrations), content ownership, "
            "design/responsive preferences, hosting/domain/deployment, budget, deadline, and acceptance criteria."
        ),
        allowed_checklist_keys=tuple(d.key for d in PROJECT_TYPE_CHECKLISTS[ProjectType.WEBSITE]),
        overview_label="Website Purpose & Context",
        features_label="Confirmed Features",
        constraints_label="Constraints & Exclusions",
        content_label="Content & Media Ownership",
        responsibilities_label="Responsibilities",
    ),
    ProjectType.MOBILE_APP: ProjectTypeProfile(
        project_type=ProjectType.MOBILE_APP,
        display_name="Mobile App",
        extraction_focus=(
            "Focus on iOS/Android/cross-platform targets, target users, app screens and core user journeys, "
            "authentication, device permissions (camera, GPS, push notifications), offline functionality, "
            "backend APIs/integrations, data storage, security, app store deployment, budget, deadline, and acceptance criteria. "
            "Do NOT invent website pages or web hosting requirements."
        ),
        allowed_checklist_keys=tuple(d.key for d in PROJECT_TYPE_CHECKLISTS[ProjectType.MOBILE_APP]),
        overview_label="App Purpose & Target Users",
        features_label="App Features, Push & Offline",
        constraints_label="Permissions, Security & Integrations",
        content_label="Content & Brand Assets",
        responsibilities_label="Responsibilities",
    ),
    ProjectType.DESIGN_PROJECT: ProjectTypeProfile(
        project_type=ProjectType.DESIGN_PROJECT,
        display_name="Design Project",
        extraction_focus=(
            "Focus on design objective, brand identity, target audience, specific design assets/deliverables, "
            "required screens/layouts, dimensions and file formats (Figma, SVG, PNG, PDF), colour/typography preferences, "
            "reference designs, brand guidelines, design tools, revision rounds, approval workflow, final asset delivery, "
            "budget, deadline, and acceptance criteria. Do NOT invent web hosting or website-only deployment requirements."
        ),
        allowed_checklist_keys=tuple(d.key for d in PROJECT_TYPE_CHECKLISTS[ProjectType.DESIGN_PROJECT]),
        overview_label="Design Objective & Brand Context",
        features_label="Scope & Revisions",
        constraints_label="Tools & Technical Constraints",
        content_label="Reference & Source Assets",
        responsibilities_label="Approval Workflow & Handover",
    ),
}


def get_project_type_profile(project_type: ProjectType) -> ProjectTypeProfile:
    """Return the configuration profile for the selected project type."""
    return PROJECT_TYPE_PROFILES[project_type]


def get_checklist_for_project_type(project_type: ProjectType) -> tuple[ChecklistItemDefinition, ...]:
    """Return the predefined decision checklist for the selected project type."""
    return PROJECT_TYPE_CHECKLISTS[project_type]


def _item_covers_checklist_key(
    item: VerifiedRequirement,
    definition: ChecklistItemDefinition,
) -> bool:
    """Determine whether a verified Confirmed or Unclear item already addresses a checklist topic."""
    # Definition of Done is ONLY satisfied when the verified quote/sentence explicitly states acceptance/sign-off criteria.
    if definition.key == "definition_of_done":
        return is_verified_definition_of_done(item)

    # Content/assets is ONLY satisfied when the verified quote actually mentions content, text copy, photos, logo, or media.
    if definition.key == "content":
        return has_explicit_content_evidence(item.quote)

    # App Store / Play Store publishing is ONLY satisfied when the quote explicitly discusses publishing or developer accounts.
    if definition.key == "app_deployment":
        return has_explicit_app_deployment_evidence(item.quote)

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

    # Handle synonyms between project-type keys and common keys (never convert bare pages into app screens).
    if definition.key == "target_screens_or_assets" and item.checklist_key == "pages":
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


_EXTENDED_DOMAIN_ITEMS: dict[str, tuple[ChecklistItemDefinition, ...]] = {
    "software": (
        ChecklistItemDefinition(
            key="software_modules_roles",
            title="Core modules, user roles & workflows",
            missing_summary="Required software modules, user roles, or core system workflows are not specified.",
            question="Which core software modules, user roles (e.g., admin, staff, customer), and key workflows must be built?",
            priority=QuestionPriority.SCOPE,
            priority_reason="Modules and role permissions define the primary software architecture and effort.",
            keywords=("module", "modules", "role", "roles", "workflow", "workflows", "admin", "dashboard", "rbac", "permissions"),
        ),
        ChecklistItemDefinition(
            key="software_integrations_security",
            title="Integrations, security & testing standards",
            missing_summary="External API integrations, security standards, or testing/deployment requirements are not specified.",
            question="Which external APIs/systems must integrate, and what security, testing, and deployment environments are required?",
            priority=QuestionPriority.SCOPE,
            priority_reason="Integration contracts and security/testing requirements govern architecture and release readiness.",
            keywords=("api", "integration", "integrations", "sso", "oauth", "security", "audit", "encryption", "testing", "staging", "ci/cd"),
        ),
    ),
    "ai_ml": (
        ChecklistItemDefinition(
            key="ml_dataset_metrics",
            title="Training dataset, model inputs/outputs & evaluation metrics",
            missing_summary="Dataset source/size, expected model outputs, or evaluation metrics (accuracy, F1, latency) are not specified.",
            question="Where will the training/evaluation dataset come from, what exact model outputs are expected, and what target evaluation metrics define success?",
            priority=QuestionPriority.SCOPE,
            priority_reason="Data availability and evaluation metrics determine ML feasibility and iteration effort.",
            keywords=("dataset", "training data", "labelled", "labeled", "accuracy", "f1", "precision", "recall", "auc", "metric", "metrics", "benchmark", "ground truth"),
        ),
        ChecklistItemDefinition(
            key="ml_deployment",
            title="Model hosting, inference latency & deployment",
            missing_summary="Model deployment target (cloud API, batch pipeline, on-device) and inference latency requirements are not specified.",
            question="How will the model be deployed (REST API, batch job, edge/on-device), and what latency or hardware constraints apply?",
            priority=QuestionPriority.SCOPE,
            priority_reason="Inference architecture and compute requirements affect cost and engineering scope.",
            keywords=("inference", "latency", "gpu", "endpoint", "batch", "on-device", "hugging face", "docker", "sagemaker", "vertex"),
        ),
    ),
    "cybersecurity": (
        ChecklistItemDefinition(
            key="security_scope_auth",
            title="Systems in scope, threat model & testing authorisation",
            missing_summary="Target systems in scope, threat model, or written testing authorisation are not specified.",
            question="Which specific systems, domains, or repositories are in scope, and is formal written testing authorisation in place?",
            priority=QuestionPriority.SCOPE,
            priority_reason="Security engagements require strict scope boundaries and explicit authorisation before testing.",
            keywords=("scope", "target", "threat model", "authorisation", "authorization", "rules of engagement", "remediation", "compliance", "owasp"),
        ),
    ),
    "iot_hardware": (
        ChecklistItemDefinition(
            key="iot_hardware_firmware",
            title="Devices, sensors, connectivity, firmware & power",
            missing_summary="Target sensors/microcontrollers, connectivity protocol, firmware scope, or power constraints are not specified.",
            question="Which sensors or hardware boards are used, what connectivity (Wi-Fi, BLE, LoRa, MQTT) and power/battery limits apply, and is firmware included?",
            priority=QuestionPriority.SCOPE,
            priority_reason="Hardware, connectivity, and power constraints dictate firmware architecture and field reliability.",
            keywords=("sensor", "sensors", "esp32", "arduino", "raspberry pi", "firmware", "mqtt", "ble", "bluetooth", "lora", "wifi", "battery", "power", "voltage", "enclosure"),
        ),
    ),
    "digital_marketing": (
        ChecklistItemDefinition(
            key="marketing_channels_kpis",
            title="Target audience, campaign duration & KPIs",
            missing_summary="Target audience, campaign duration, or success KPIs/reporting cadence are not specified.",
            question="Who is the target audience, how long will the campaign run, and which KPIs (e.g., ROAS, CTR, CPL) define success?",
            priority=QuestionPriority.SCOPE,
            priority_reason="Audience, duration, and KPIs determine creative deliverables and ad-spend allocation.",
            keywords=("target audience", "demographic", "campaign duration", "campaign period", "kpi", "kpis", "roas", "ctr", "cpl", "reporting"),
        ),
    ),
    "data_analytics": (
        ChecklistItemDefinition(
            key="analytics_sources_kpis",
            title="Data sources, refresh cadence & KPI definitions",
            missing_summary="Source databases/files, data refresh cadence, or exact KPI formulas are not specified.",
            question="Which data sources will feed the analytics pipeline, how often must data refresh, and which KPIs/dashboards are needed?",
            priority=QuestionPriority.SCOPE,
            priority_reason="Source schemas and KPI definitions drive ETL and dashboard design.",
            keywords=("data source", "csv", "sql", "warehouse", "refresh", "etl", "kpi", "dashboard", "metrics", "power bi", "tableau"),
        ),
    ),
    "ecommerce": (
        ChecklistItemDefinition(
            key="ecommerce_catalog_fulfillment",
            title="Product catalog, checkout, taxes & shipping rules",
            missing_summary="Catalog size, payment gateway, tax/GST rules, or shipping/fulfillment workflows are not specified.",
            question="How many products/SKUs are included, which payment gateways are required, and what shipping, tax, and order-tracking rules apply?",
            priority=QuestionPriority.SCOPE,
            priority_reason="Catalog complexity and fulfillment rules drive checkout and inventory architecture.",
            keywords=("sku", "catalog", "products", "cart", "checkout", "payment", "shipping", "delivery", "tax", "gst", "inventory"),
        ),
    ),
}


def get_dynamic_checklist(
    project_type: ProjectType,
    request_text: str = "",
) -> tuple[list[ChecklistItemDefinition], list[str], list[str]]:
    """
    Build a domain-appropriate checklist dynamically from the client's request text
    and selected project type, avoiding irrelevant fields (e.g. no website hosting
    for AI/ML, IoT, Branding, or Marketing requests).

    Returns (checklist_definitions, domain_keys, domain_labels).
    """
    if not request_text.strip():
        defs = list(PROJECT_TYPE_CHECKLISTS[project_type])
        domain_keys, domain_labels, _ = detect_domains_from_request("", project_type)
        return defs, domain_keys, domain_labels

    domain_keys, domain_labels, _ = detect_domains_from_request(request_text, project_type)

    # Purely within one of the 3 classic project types -> preserve their refined checklists
    if domain_keys == ["website"]:
        return list(PROJECT_TYPE_CHECKLISTS[ProjectType.WEBSITE]), domain_keys, domain_labels
    if domain_keys == ["mobile_app"]:
        return list(PROJECT_TYPE_CHECKLISTS[ProjectType.MOBILE_APP]), domain_keys, domain_labels
    if domain_keys == ["design_branding"]:
        return list(PROJECT_TYPE_CHECKLISTS[ProjectType.DESIGN_PROJECT]), domain_keys, domain_labels

    # Neutral general-project checklist when no domain is evidenced in the request
    if domain_keys == ["general"]:
        general_defs: list[ChecklistItemDefinition] = []
        if re.search(r"\bpages?\b", request_text, re.IGNORECASE):
            general_defs.append(
                ChecklistItemDefinition(
                    key="pages",
                    title="Pages & deliverables structure",
                    missing_summary="Exact page names or deliverable breakdown are missing.",
                    question="Which specific pages or deliverable items should be included?",
                    priority=QuestionPriority.SCOPE,
                    priority_reason="Defines the concrete deliverable scope.",
                    brief_field_label="Pages / Deliverables",
                    keywords=("page", "pages", "home", "about", "contact", "products", "menu", "gallery", "section", "sections"),
                )
            )
        for core_key in ("features", "constraints", "content", "deadline", "budget", "responsibilities", "definition_of_done"):
            general_defs.append(_COMMON_CORE_ITEMS[core_key])
        return general_defs, domain_keys, domain_labels

    # Universal base + domain-relevant extensions (never inject irrelevant website/mobile/design fields)
    definitions: list[ChecklistItemDefinition] = []
    seen_keys: set[str] = set()

    def _add(defn: ChecklistItemDefinition) -> None:
        if defn.key not in seen_keys:
            seen_keys.add(defn.key)
            definitions.append(defn)

    for dkey in domain_keys:
        if dkey == "website":
            for item in PROJECT_TYPE_CHECKLISTS[ProjectType.WEBSITE][:3]:  # pages, features, hosting_and_domain
                _add(item)
        elif dkey == "mobile_app":
            for item in PROJECT_TYPE_CHECKLISTS[ProjectType.MOBILE_APP][:2]:  # platforms, screens
                _add(item)
            _add(PROJECT_TYPE_CHECKLISTS[ProjectType.MOBILE_APP][4])  # app_deployment
        elif dkey == "design_branding":
            for item in PROJECT_TYPE_CHECKLISTS[ProjectType.DESIGN_PROJECT][:3]:  # design_deliverables, target_screens_or_assets, brand_guidelines
                _add(item)
        elif dkey in _EXTENDED_DOMAIN_ITEMS:
            for item in _EXTENDED_DOMAIN_ITEMS[dkey]:
                _add(item)

    # Universal core decisions common to any project
    for core_key in ("features", "constraints", "content", "deadline", "budget", "responsibilities", "definition_of_done"):
        _add(_COMMON_CORE_ITEMS[core_key])

    return definitions, domain_keys, domain_labels


def find_missing_checklist_items(
    project_type: ProjectType,
    verified_items: list[VerifiedRequirement],
    request_text: str = "",
) -> list[ChecklistItemDefinition]:
    """
    Compare verified Confirmed + Unclear items against the dynamic domain checklist
    (or selected project-type checklist when `request_text` is empty).
    Only items with NO coverage are returned as Missing.
    (Needs Review items do NOT satisfy checklist coverage because their quotes are unverified.)
    """
    # Only items with verified quotes (Confirmed or Unclear) can settle or partially address a checklist point.
    active_items = [
        item
        for item in verified_items
        if item.span is not None and item.status.value in ("Confirmed", "Unclear", "Phased")
    ]

    if request_text.strip():
        checklist_defs, _, _ = get_dynamic_checklist(project_type, request_text)
    else:
        checklist_defs = list(get_checklist_for_project_type(project_type))

    missing: list[ChecklistItemDefinition] = []
    for definition in checklist_defs:
        covered = any(_item_covers_checklist_key(item, definition) for item in active_items)
        if not covered:
            missing.append(definition)

    return missing
